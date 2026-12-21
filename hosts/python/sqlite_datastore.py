"""E32-9 SQLite proving provider. Only the embedding host selects the database."""

from contextlib import contextmanager
import sqlite3
from threading import RLock

from genia.datastore import Binding, ProviderFailure, record
from genia.datastore_values import INVALID_TEXT, admissions, check_storable
from genia.values import GeniaBytes, GeniaMap, GeniaOptionNone, make_none, symbol

_READ = frozenset({sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION,
                   sqlite3.SQLITE_RECURSIVE})
_WRITE = _READ | {sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE, sqlite3.SQLITE_INSERT}
_ERRORS = (sqlite3.Error, sqlite3.Warning, UnicodeError, OverflowError, ValueError)


def _invalid(cause):
    """Keep SQL, parameters and SQLite diagnostics outside Genia results."""
    return ProviderFailure("datastore-request-invalid", record(cause=symbol(cause)))


def _failure(error):
    """Use the primary SQLite result code, with message fallbacks for Python 3.10."""
    code = getattr(error, "sqlite_errorcode", 0) & 255
    if (code in (5, 6, 19) or isinstance(error, sqlite3.IntegrityError)
            or "database is locked" in str(error) or "database table is locked" in str(error)):
        return ProviderFailure("datastore-conflict", record())
    if code in (13, 18) or isinstance(error, sqlite3.DataError):
        return ProviderFailure("datastore-limit", record())
    return _invalid("body")


def _param(value):
    """V3 already checked scalar kinds and bounds. SQLite cannot bind nested containers."""
    if isinstance(value, GeniaOptionNone):
        return None
    if isinstance(value, GeniaBytes):
        return value.value
    if isinstance(value, (list, GeniaMap)):
        raise _invalid("body")
    return value


def _statement(request):
    """Bind data through sqlite3, without interpolating either keys or values."""
    if not isinstance(request.body, str):
        raise _invalid("body")
    if isinstance(request.params, GeniaMap):
        return request.body, {key: _param(value) for key, value in request.params.items()}
    return request.body, tuple(_param(value) for value in request.params)


def _text(raw):
    """Decode TEXT only. Keep malformed cells in order for the common TS5 path check."""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return INVALID_TEXT


def _cell(value):
    """Decode SQL NULL and BLOB distinctly from text and numbers."""
    if value is None:
        return make_none("nil")
    if isinstance(value, bytes):
        return GeniaBytes(value)
    return value


def _normal(*args):
    """Restore the host's ordinary authorizer, including on Python 3.10."""
    return sqlite3.SQLITE_OK


class _Session:
    """An exclusively owned connection. Serialize SQLite calls, including guard restoration."""

    def __init__(self, path):
        """Use explicit transaction boundaries, one attempt and no extension or function hooks."""
        self.lock = RLock()
        self.closed = False
        self.transaction = False
        self.connection = sqlite3.connect(path, isolation_level=None, timeout=0, check_same_thread=False)
        try:
            if hasattr(self.connection, "enable_load_extension"):
                self.connection.enable_load_extension(False)
            self.connection.text_factory = _text
            self.connection.set_authorizer(_normal)
        except BaseException:
            self.close()
            raise

    def close(self):
        """Retire the session, including both handles if restoration failed."""
        with self.lock:
            if not self.closed:
                self.closed = True
                self.connection.close()

    def retired(self):
        """Check SQLite's local transaction flag, including aborts outside submit."""
        with self.lock:
            return self.closed or (self.transaction and not self.connection.in_transaction)

    def check(self, operation):
        """Reject use after a failed restore or an implicit transaction abort, naming the operation (S3)."""
        if self.retired():
            raise RuntimeError(f"datastore-expired: {operation}")

    @contextmanager
    def guard(self, *, reading, operation):
        """Install both TS1 layers on reads. Only host code can control transactions.

        If restoring either layer fails, the session is retired and the call raises
        `datastore-expired: <operation>` (TS1, e-3).
        """
        db = self.connection
        refused = False

        def authorize(action, first, second, database, source):
            """Refuse all unlisted prepare actions, including transaction and session changes."""
            nonlocal refused
            if action in (_READ if reading else _WRITE):
                return sqlite3.SQLITE_OK
            refused = True
            return sqlite3.SQLITE_DENY

        previous = None
        try:
            if reading:
                previous = db.execute("PRAGMA query_only").fetchone()[0]
                db.execute("PRAGMA query_only = ON")
            db.set_authorizer(authorize)
            yield
        except _ERRORS as error:
            # SQLite can reject VACUUM before invoking the authorizer in a transaction.
            if reading and (refused or "cannot VACUUM from within a transaction" in str(error)
                            or "readonly database" in str(error)):
                raise _invalid("not_read_only") from None
            raise _failure(error) from None
        finally:
            try:
                db.set_authorizer(_normal)
                if previous is not None:
                    db.execute("PRAGMA query_only = ON" if previous else "PRAGMA query_only = OFF")
            except sqlite3.Error:
                self.close()
                raise RuntimeError(f"datastore-expired: {operation}") from None

    def begin(self):
        """Open one transaction on the same connection used by the parent session."""
        with self.lock:
            self.check("datastore_transaction_peer")
            self.connection.execute("BEGIN")
            self.transaction = True
            return self

    def finish(self, commit):
        """End the transaction once. Discard pending work if SQLite refuses commit."""
        with self.lock:
            try:
                if not commit and not self.closed and self.transaction and not self.connection.in_transaction:
                    # SQLite already rolled back. A commit in this state still fails below.
                    return
                self.check("datastore_transaction_peer")
                self.connection.execute("COMMIT" if commit else "ROLLBACK")
            except sqlite3.Error:
                self.close()
                raise
            finally:
                self.transaction = False

    def submit(self, request):
        """One native statement per submission. A savepoint also undoes OR FAIL partial effects."""
        with self.lock:
            self.check("datastore_submit")
            sql, params = _statement(request)
            db = self.connection
            try:
                db.execute("SAVEPOINT genia_submit")
                try:
                    with self.guard(reading=False, operation="datastore_submit"):
                        cursor = db.execute(sql, params)
                        cursor.close()
                    db.execute("RELEASE genia_submit")
                except BaseException:
                    if not self.closed and db.in_transaction:
                        try:
                            db.execute("ROLLBACK TO genia_submit")
                            db.execute("RELEASE genia_submit")
                        except sqlite3.Error:
                            self.close()
                            raise
                    raise
            except sqlite3.Error as error:
                raise _failure(error) from None
            return 1


class _Cursor:
    """A read cursor with bounded fetches and column metadata even for empty results."""

    def __init__(self, session, request, values, *, sheet, limit=None):
        """Prepare under the read guard. The generic Sheet builder checks duplicate names."""
        self.session = session
        self.row_limit = limit
        self.values = values
        self.sheet = sheet
        self.closed = False
        self.operation = "datastore_read_sheet" if sheet else "datastore_read"
        with session.lock:
            session.check(self.operation)
            with session.guard(reading=True, operation=self.operation):
                self.cursor = session.connection.execute(*_statement(request))
                if self.cursor.description is None:
                    self.cursor.close()
                    raise _invalid("no_columns")
                self.columns = [item[0] for item in self.cursor.description]
                if not sheet and len(set(self.columns)) != len(self.columns):
                    self.cursor.close()
                    raise _invalid("body")

    def next_page(self):
        """Protect each fetch, including a possible SQLite reprepare, without holding locks over yields."""
        with self.session.lock:
            self.session.check(self.operation)
            if self.closed:
                return None
            with self.session.guard(reading=True, operation=self.operation):
                rows = self.cursor.fetchmany(64)
        page = []
        for row in rows:
            item = GeniaMap()
            for name, value in zip(self.columns, row):
                item = item.put(name, _cell(value))
            if not self.sheet:
                failure = check_storable(item, self.values, "read")
                if failure is not None:
                    raise ProviderFailure(failure.reason, failure.context)
            page.append(item)
        return page or None

    def close(self):
        """Close once, even when scope expiry races a pull."""
        with self.session.lock:
            if not self.closed and not self.session.closed:
                self.cursor.close()
            self.closed = True


def sqlite_binding(path, *, sheet_row_limit=None):
    """Mint an explicit SQLite binding for a trusted host-selected database.

    Each acquisition owns a fresh connection. The host provisions the schema.
    The sqlite_sql dialect accepts one statement with positional or named scalars.
    """
    values = admissions(nil=True, string=True, bytes=True, float64=True, list=True, map=True,
                        integer=record(min=-(2**63), max=2**63 - 1))
    caps = record(read=True, key_lookup=False, tabular_read=True, submit=True, atomic_submit=True,
                  transaction=True, change_feed=False, resume=False, dialects=[symbol("sqlite_sql")],
                  values=values)
    return Binding("sqlite", (), lambda credentials: _Session(path), _Session.close,
                   capabilities=caps, read=lambda s, r: _Cursor(s, r, values, sheet=False),
                   read_sheet=lambda s, r: _Cursor(s, r, values, sheet=True, limit=sheet_row_limit),
                   change_data=lambda request: (), apply_change=_Session.submit,
                   retired=_Session.retired, begin=_Session.begin,
                   commit=lambda s: s.finish(True), rollback=lambda s: s.finish(False))
