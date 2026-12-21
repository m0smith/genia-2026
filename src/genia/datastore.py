"""R32 acquisition, reads and key lookup. Host bindings own all credentials and session effects."""

from threading import Lock, get_ident

from .configuration import (
    _valid_key, declassify, get_secret_configuration, reject_declassification_authority, reject_protected,
)
from .datastore_values import check_storable
from .sheet import make_sheet
from .lifecycle_runtime import GeniaLifecycleScope, lookup_lifecycle_context
from .values import (
    GeniaConfigProvider, GeniaDeclassificationAuthority, GeniaFlow, GeniaMap, GeniaOptionErr,
    GeniaOptionNone, GeniaOptionSome, GeniaSymbol, make_none, symbol,
)

_PURPOSE = "datastore_connect"


def record(**fields):
    """Build a fresh Genia record in declaration order."""
    result = GeniaMap()
    for key, value in fields.items():
        result = result.put(key, value)
    return result


class ProviderFailure(Exception):
    """A failure the provider itself reports, carried as a §13 reason and closed context."""

    def __init__(self, reason, context):
        """Keep only the portable reason and its data-free context."""
        super().__init__(reason)
        self.reason, self.context = reason, context


ABSENT = object()


class Binding:
    """A host fixes credential names, endpoint behavior and diagnostic family.

    `capabilities` is the §4 record minus `provider` (None: nothing supported).
    `read(session, request)` returns a cursor with `next_page()`, giving a list
    of values or None at the end, and `close()`. `get(session, key)` returns the
    value or ABSENT. `read_sheet(session, request)` returns a cursor that also
    has `columns` (names in the provider's order) and `row_limit` (an Integer
    or None), after refusing a request that would write or that produces no
    column description. All raise ProviderFailure for provider-reported failures.
    A cursor's `close()` may run on another thread while `next_page()` is running,
    when the owning scope exits during a pull. Before closing a read because its
    owner's exit began, the shared code sets `cursor.closing_at_exit = True`; a
    provider may ignore it (the fixture's `fail_close` uses it, e-1).
    Likewise `release(session)` may run on another thread while `apply_change` is
    running, when the owning scope exits during a submit.

    Writes (§8, w-1 to w-9) use three callbacks. `change_data(request)` lists,
    without contacting the provider, each op's `(key, value)` it can find, with
    ABSENT for a missing part, for the V3 check. `check_change(request)` returns
    a provider-local refusal as an err, or None. `apply_change(session, request)` is
    the one provider call: it applies the whole change set or nothing, returns
    the number of ops applied, or raises ProviderFailure.

    Transactions (§9, x-1 to x-10) use three more. `begin(session)` returns a
    provider transaction, which the transactional DataStore passes wherever a
    session would go; `commit(transaction)` and `rollback(transaction)` end it.
    Each is one provider call and may raise.
    """

    def __init__(self, provider, keys, acquire, release, *, capabilities=None, read=None, get=None,
                 read_sheet=None, change_data=None, check_change=None, apply_change=None,
                 begin=None, commit=None, rollback=None, retired=None):
        """Capture trusted callbacks without contacting the provider."""
        self.provider = provider
        self.keys = tuple(keys)
        self.acquire = acquire
        self.release = release
        self.capabilities = capabilities
        self.read = read
        self.get = get
        self.read_sheet = read_sheet
        self.change_data, self.check_change, self.apply_change = change_data, check_change, apply_change
        self.begin, self.commit, self.rollback = begin, commit, rollback
        self.retired = retired  # Optional local session flag, never a provider call (q-2).

    def __repr__(self):
        """Keep keys, callbacks and credentials out of rendering."""
        return "<datastore-binding>"


class _Handle:
    """Opaque per-entry identity. The peer owns the underlying session."""

    def __init__(self, provider, binding=None, session=None, outer=None):
        """Expose only the provider family and lifetime internally.

        A transactional handle names its `outer` handle; an outer handle holds
        its open transaction in `open_tx` (x-3, x-4).
        """
        self.provider = provider
        self.binding = binding
        self.session = session
        self.outer = outer
        self.open_tx = None
        self.live = True
        self.reads = set()
        self.lock = Lock()

    def is_live(self):
        """A failed guard restore retires every handle sharing that session (q-2)."""
        return self.live and not (self.binding is not None and self.binding.retired is not None
                                   and self.session is not None and self.binding.retired(self.session))

    def expire(self):
        """End the handle, then finalize every unfinished read and drop its buffered rows (R4).

        Returns whether any read failed to close, so the owning exit reports it (e-1).
        Every read is still finalized, and the failure never blocks release or commit.
        """
        with self.lock:
            self.live = False
            reads, self.reads = list(self.reads), set()
        failed = False
        for read in reads:
            try:
                read.finalize(at_exit=True)
            except Exception:  # noqa: BLE001 - reported by the owning exit, without provider text (e-1, S3)
                failed = True
        return failed

    def __repr__(self):
        """Do not render session details."""
        return "<datastore>"


def capabilities(handle):
    """Report only currently implemented operations on a live handle."""
    _live(handle, "datastore_capabilities")
    declared = handle.binding.capabilities if handle.binding is not None else None
    if declared is not None:
        return _with_provider(handle.provider, declared)
    values = record(nil=False, string=False, boolean=False, bytes=False,
                    integer=make_none("unsupported"), decimal=make_none("unsupported"),
                    rational=False, float64=False, list=False, map=False, map_keys=symbol("string"))
    return record(provider=symbol(handle.provider), read=False, key_lookup=False, tabular_read=False,
                  submit=False, atomic_submit=False, transaction=False, change_feed=False,
                  resume=False, dialects=[], values=values)


def _with_provider(provider, declared):
    """Prefix the declared capability record with the provider family."""
    result = record(provider=symbol(provider))
    for key, value in declared.items():
        result = result.put(key, value)
    return result


def _live(handle, operation):
    """Raise misuse for a non-handle and expiry for an ended one."""
    if not isinstance(handle, _Handle):
        raise TypeError(f"datastore-misuse: {operation}")
    if not handle.is_live():
        raise TypeError(f"datastore-expired: {operation}")
    if handle.open_tx is not None:
        raise TypeError(f"datastore-misuse: {operation}")  # x-4: use the transactional DataStore


class _Request:
    """An opaque request; it never renders its body or params."""

    def __init__(self, dialect, body, params):
        """Keep the shape-checked parts for use at the call."""
        self.dialect, self.body, self.params = dialect, body, params

    def __repr__(self):
        """Hide the body and params."""
        return "<datastore-request>"


def datastore_request(dialect, body, params):
    """Check only the dialect and params shapes (r-4); everything else runs at use (Q2)."""
    if not isinstance(dialect, GeniaSymbol) or not isinstance(params, (list, GeniaMap)):
        return GeniaOptionErr("datastore-request-invalid", record(cause=symbol("shape")))
    return GeniaOptionSome(_Request(dialect, body, params))


def _capability(handle, name):
    """Read one declared capability, false when the binding declares none."""
    declared = handle.binding.capabilities if handle.binding is not None else None
    return declared.get(name) if declared is not None else None


def _secure(value, operation):
    """V3 step 1: an authority, then a protected value, raises before anything else."""
    reject_declassification_authority(value, f"datastore.{operation}")
    reject_protected(value, f"datastore.{operation}")


def _unsupported(capability):
    """The §4 err for an absent capability."""
    return GeniaOptionErr("datastore-unsupported", record(capability=symbol(capability)))


class _Read:
    """One read's provider cursor, owned by its handle and finalized exactly once."""

    def __init__(self, handle, request, operation="datastore_read"):
        """Nothing contacts the provider until the first pull (R1)."""
        self.handle, self.request, self.operation = handle, request, operation
        self.cursor = None
        self.done = False

    def finalize(self, at_exit=False):
        """Close the cursor once, whoever calls first; later calls do nothing (R3).

        `at_exit` marks a close caused by the owner's exit beginning (R4, e-1).
        """
        with self.handle.lock:
            if self.done:
                return
            self.done = True
            self.handle.reads.discard(self)
            cursor = self.cursor
        if cursor is not None:
            if at_exit:
                try:
                    cursor.closing_at_exit = True
                except Exception:  # noqa: BLE001 - a cursor that refuses the hint is still closed below
                    pass
            cursor.close()

    def _register(self):
        """Check liveness and join the handle's reads in one step, so expiry cannot miss this read (R4)."""
        with self.handle.lock:
            if not self.handle.is_live():
                raise TypeError(f"datastore-expired: {self.operation}")
            if self.handle.open_tx is not None:
                raise TypeError(f"datastore-misuse: {self.operation}")  # x-4
            self.handle.reads.add(self)

    def _open(self):
        """Open the provider cursor, unless expiry has already finalized this read."""
        cursor = self.handle.binding.read(self.handle.session, self.request)
        with self.handle.lock:
            if not self.done:
                self.cursor = cursor
                return
        # Only expiry finalizes a read before its cursor opens. As in expire(),
        # a failure to close is ignored so the read still reports expiry.
        try:
            cursor.close()
        except Exception:  # noqa: BLE001 - expiry is the error this pull reports
            pass
        raise TypeError(f"datastore-expired: {self.operation}")

    def items(self):
        """Yield `some(value)` items, then one final `err` on a provider failure (R2).

        Liveness is checked before every provider page and every item, so any
        pull after the owner's exit raises, even at a page boundary (R4).
        """
        primary = False
        try:
            self._register()
            try:
                self._open()
                while True:
                    self._check()
                    page = self.cursor.next_page()
                    if page is None:
                        self._check()
                        return
                    for value in page:
                        self._check()
                        yield GeniaOptionSome(value)
            except ProviderFailure as failure:
                self._check()
                yield GeniaOptionErr(failure.reason, failure.context)
        except GeneratorExit:
            raise  # early termination (`take`) is not a primary error (R3)
        except BaseException:
            primary = True
            raise
        finally:
            self._finish(primary)

    def _finish(self, primary):
        """Finalize; a close failure is suppressed only while a primary error propagates (R3)."""
        try:
            self.finalize()
        except Exception:
            if not primary:
                raise

    def _check(self):
        """Any pull after the owner's exit raises, discarding buffered rows (R4).

        A pull on an outer DataStore while a transaction is open raises misuse (x-4).
        """
        if not self.handle.is_live():
            raise TypeError(f"datastore-expired: {self.operation}")
        if self.handle.open_tx is not None:
            raise TypeError(f"datastore-misuse: {self.operation}")


def _single(handle, item):
    """Record the local failure at the call, but enforce ownership on pull (R1a, R4, x-4)."""
    def items():
        """Check both the error item and the pull that observes exhaustion."""
        _live(handle, "datastore_read")
        yield item
        _live(handle, "datastore_read")

    return GeniaFlow(items, label="datastore_read")


def datastore_read(handle, request):
    """Run every local check at the call, then return a lazy, single-use read Flow (R1, R1a)."""
    _live(handle, "datastore_read")
    if not isinstance(request, _Request):
        raise TypeError("datastore-misuse: datastore_read")
    _secure([request.body, request.params], "read")
    if _capability(handle, "read") is not True:
        return _single(handle, _unsupported("read"))
    if request.dialect not in (_capability(handle, "dialects") or []):
        return _single(handle, GeniaOptionErr("datastore-unsupported", record(capability=symbol("dialects"))))
    failure = check_storable(request.params, _capability(handle, "values"), "read")
    if failure is not None:
        return _single(handle, failure)
    read = _Read(handle, request)
    return GeniaFlow(read.items, label="datastore_read")


def _first_repeat(columns):
    """The zero-based position of the first repeated column name, or None (TS3)."""
    seen = set()
    for position, name in enumerate(columns):
        if name in seen:
            return position
        seen.add(name)
    return None


def _cell_failure(failure, row, column):
    """Prefix a cell's V3 failure path with its row and column, both from 1 (s-2)."""
    context = failure.context
    path = [record(row=row), record(column=column)] + list(context.get("path"))
    return GeniaOptionErr(failure.reason, record(path=path, kind=context.get("kind")))


def _sheet_rows(cursor, read):
    """Read every page, stopping at the first page past the row limit (TS4, s-4, s-5).

    Liveness is checked before each page, so a page is never requested after
    the owner's exit (s-8).
    """
    rows = []
    while True:
        read._check()
        page = cursor.next_page()
        if page is None:
            return rows
        rows.extend(page)
        if cursor.row_limit is not None and len(rows) > cursor.row_limit:
            return None


def _build_sheet(columns, rows, values):
    """Check each cell in row then column order, then build the Sheet (TS5, s-3)."""
    cells = [[] for _ in columns]
    for row_number, row in enumerate(rows, start=1):
        for column_number, name in enumerate(columns, start=1):
            cell = row.get(name)
            failure = check_storable(cell, values, "read_sheet")
            if failure is not None:
                return _cell_failure(failure, row_number, column_number)
            cells[column_number - 1].append(cell)
    return GeniaOptionSome(make_sheet([[name, column] for name, column in zip(columns, cells)]))


def datastore_read_sheet(handle, request):
    """Read a whole result into a Sheet, eagerly; every failure is a returned err (§12 TS1–TS7)."""
    _live(handle, "datastore_read_sheet")
    if not isinstance(request, _Request):
        raise TypeError("datastore-misuse: datastore_read_sheet")
    _secure([request.body, request.params], "read_sheet")
    if _capability(handle, "tabular_read") is not True:
        return _unsupported("tabular_read")
    if request.dialect not in (_capability(handle, "dialects") or []):
        return GeniaOptionErr("datastore-unsupported", record(capability=symbol("dialects")))
    values = _capability(handle, "values")
    failure = check_storable(request.params, values, "read_sheet")
    if failure is not None:
        return failure
    if handle.binding.read_sheet is None:
        raise TypeError("datastore-misuse: datastore_read_sheet")
    read = _Read(handle, request, "datastore_read_sheet")
    read._register()
    primary = False
    try:
        try:
            cursor = handle.binding.read_sheet(handle.session, request)
        except ProviderFailure as failure:
            read._check()
            return GeniaOptionErr(failure.reason, failure.context)
        with handle.lock:
            late = read.done
            if not late:
                read.cursor = cursor
        if late:
            try:
                cursor.close()
            except Exception:  # noqa: BLE001 - expiry is the error this call reports
                pass
            read._check()
        columns = list(cursor.columns)
        repeat = _first_repeat(columns)
        if repeat is not None:
            return GeniaOptionErr("datastore-columns-ambiguous", record(position=repeat))
        try:
            rows = _sheet_rows(cursor, read)
        except ProviderFailure as failure:
            read._check()
            return GeniaOptionErr(failure.reason, failure.context)
        read._check()  # s-8: nothing is returned after the owner's exit
        if rows is None:
            return GeniaOptionErr("datastore-limit", record(limit=symbol("sheet_rows")))
        return _build_sheet(columns, rows, values)
    except BaseException:
        primary = True
        raise
    finally:
        try:
            read.finalize()
        except Exception:
            if not primary:
                raise  # R3: a close failure surfaces only when nothing else is propagating


def _prefixed(failure, steps):
    """Prefix a V3 failure's path with structural steps; the context stays closed."""
    context = failure.context
    path = list(steps) + list(context.get("path"))
    return GeniaOptionErr(failure.reason, record(path=path, kind=context.get("kind")))


def _check_change_data(handle, request, values):
    """V3 on each op's key, then value, op by op (w-3 step 5, w-4)."""
    for position, (key, value) in enumerate(handle.binding.change_data(request), start=1):
        for field, part in (("key", key), ("value", value)):
            if part is ABSENT:
                continue
            failure = check_storable(part, values, "submit")
            if failure is not None:
                return _prefixed(failure, [record(item=position), record(field=symbol(field))])
    return None


def datastore_submit(handle, request):
    """Submit one provider-dialect change set: `some({applied: n})` or `err` (§8, w-1 to w-9).

    Every local check runs before any effect and without a provider call
    (w-3). One attempt, with no retries (W3).
    """
    _live(handle, "datastore_submit")
    if not isinstance(request, _Request):
        raise TypeError("datastore-misuse: datastore_submit")
    _secure([request.body, request.params], "submit")
    if _capability(handle, "submit") is not True:
        return _unsupported("submit")
    if request.dialect not in (_capability(handle, "dialects") or []):
        return GeniaOptionErr("datastore-unsupported", record(capability=symbol("dialects")))
    binding = handle.binding
    if binding.apply_change is None or binding.change_data is None:
        raise TypeError("datastore-misuse: datastore_submit")
    values = _capability(handle, "values")
    failure = check_storable(request.params, values, "submit")
    if failure is None:
        failure = _check_change_data(handle, request, values)
    if failure is None and binding.check_change is not None:
        failure = binding.check_change(request)
    if failure is not None:
        return failure
    _live(handle, "datastore_submit")  # never write on a session released during the checks
    try:
        applied = binding.apply_change(handle.session, request)
    except ProviderFailure as failure:
        return GeniaOptionErr(failure.reason, failure.context)
    return GeniaOptionSome(record(applied=applied))


def datastore_get(handle, key):
    """Look up one key: `some(value)`, `none("datastore-absent")` or `err` (R5)."""
    _live(handle, "datastore_get")
    _secure(key, "get")
    if _capability(handle, "key_lookup") is not True:
        return _unsupported("key_lookup")
    failure = check_storable(key, _capability(handle, "values"), "get")
    if failure is not None:
        return failure
    try:
        value = handle.binding.get(handle.session, key)
    except ProviderFailure as failure:
        return GeniaOptionErr(failure.reason, failure.context)
    return make_none("datastore-absent") if value is ABSENT else GeniaOptionSome(value)


def _unavailable(cause):
    """Normalize acquisition failures without carrying provider messages."""
    return GeniaOptionErr("datastore-unavailable", record(stage=symbol("acquire"), cause=symbol(cause)))


def datastore_peer(name, binding, config, authority):
    """Validate identity and purpose before a scope can perform any lookup."""
    misuse = "datastore-misuse: datastore_peer"
    for value in (name, binding, config):  # S1: the acquisition path is a protected sink, checked first
        _secure(value, "peer")
    reject_protected(authority, "datastore.peer")  # the authority slot may hold only the designated authority (A2)
    if not (isinstance(name, GeniaSymbol) and name.name and isinstance(binding, Binding)
            and isinstance(config, GeniaConfigProvider)
            and all(_valid_key(key) for key in binding.keys)):
        raise TypeError(misuse)
    if binding.keys:
        if not (isinstance(authority, GeniaOptionSome)
                and isinstance(authority.value, GeniaDeclassificationAuthority)
                and authority.value._allows(config._identity, _PURPOSE)):
            raise TypeError(misuse)
    elif not isinstance(authority, GeniaOptionNone) or authority.reason != "nil":
        raise TypeError(misuse)

    sessions = {}
    lock = Lock()

    def enter(scope):
        """Finish all lookups before auditing, then acquire exactly once.

        Acquisition is refused unless the scope is entering a descriptor whose
        enter and exit are both this peer's own, so R14 records the handle for
        the paired release. A wrapper could otherwise acquire and then fail,
        which R14 does not unwind. The call must also come from the thread R14
        is entering with, so a scope handed to another thread cannot acquire.
        """
        if not _owns(scope, enter, exit_):
            raise TypeError(misuse)
        with lock:
            if scope in sessions:
                raise TypeError(misuse)
            sessions[scope] = None
        try:
            return acquire(scope)
        finally:
            with lock:
                if sessions.get(scope) is None:
                    sessions.pop(scope, None)

    def acquire(scope):
        """Reserve the scope before calling any provider, without holding the lock."""
        protected = []
        # Only a lookup err Outcome is a configuration error (contract §3, enter
        # step 2). Keys were validated at construction, so a raising lookup is a
        # host fault; it raises misuse with no foreign message (S3, R14 reason).
        for key in binding.keys:
            try:
                outcome = get_secret_configuration(config, key, symbol(_PURPOSE))
            except Exception:
                raise TypeError(misuse) from None
            if isinstance(outcome, GeniaOptionNone) and outcome.reason == "config-missing":
                return _unavailable("config_missing")
            if not isinstance(outcome, GeniaOptionSome):
                return _unavailable("config_error")
            protected.append(outcome.value)
        # Construction already checked provider identity and purpose, so declassify
        # can fail here only through its audit recorder. Report it as audit_error,
        # without the recorder's message, and never acquire after it.
        try:
            credentials = tuple(declassify(authority.value, value) for value in protected)
        except Exception:
            return _unavailable("audit_error")
        try:
            session = binding.acquire(credentials)
        except Exception:
            return _unavailable("unavailable")
        handle = _Handle(binding.provider, binding, session)
        with lock:
            sessions[scope] = handle, session
        return GeniaOptionSome(handle)

    def exit_(scope, summary):
        """Expire the handle before cleanup even when provider release fails."""
        if not _owns_exit(scope, enter, exit_):
            raise TypeError(misuse)
        with lock:
            if sessions.get(scope) is None:
                raise TypeError(misuse)
            handle, session = sessions.pop(scope)
        close_failed = handle.expire()
        try:
            binding.release(session)
        except Exception:
            return GeniaOptionErr("datastore-other", record(stage=symbol("exit")))
        if close_failed:  # e-1: reported once release, the exit's own work, is done
            return GeniaOptionErr("datastore-other", record(stage=symbol("finalize")))
        return GeniaOptionSome("nil")

    return record(name=name, enter=enter, exit=exit_)


def _owns(scope, enter, exit_):
    """Whether R14 is entering this exact peer on this thread, so its exit is paired."""
    return (isinstance(scope, GeniaLifecycleScope) and scope.lifetime == "entering"
            and isinstance(scope.entering_peer, GeniaMap)
            and scope.entering_peer.get("enter") is enter
            and scope.entering_peer.get("exit") is exit_
            and scope.entering_thread == get_ident())


def _owns_exit(scope, enter, exit_):
    """Reject sibling attempts to release a session or supply a forged transaction summary."""
    return (isinstance(scope, GeniaLifecycleScope) and scope.lifetime == "exiting"
            and isinstance(scope.exiting_peer, GeniaMap)
            and scope.exiting_peer.get("enter") is enter
            and scope.exiting_peer.get("exit") is exit_
            and scope.exiting_thread == get_ident())


def _tx_misuse(cause):
    """A returned enter failure (T5, x-2, x-3)."""
    return GeniaOptionErr("datastore-misuse", record(cause=symbol(cause)))


def datastore_transaction_peer(name, datastore_name):
    """A peer that wraps its scope's work in one provider transaction (§9, x-1 to x-10)."""
    if not all(isinstance(value, GeniaSymbol) and value.name for value in (name, datastore_name)):
        raise TypeError("datastore-misuse: datastore_transaction_peer")  # x-1
    misuse = "datastore-misuse: datastore_transaction_peer"
    open_by_scope = {}
    lock = Lock()

    def enter(scope):
        """Look up, refuse nesting, check the capability, then begin (x-2, x-3, x-6)."""
        if not _owns(scope, enter, exit_):
            raise TypeError(misuse)
        found = lookup_lifecycle_context(scope, datastore_name)
        outer = found.value if isinstance(found, GeniaOptionSome) else None
        if not (isinstance(outer, _Handle) and outer.is_live() and outer.binding is not None):
            return _tx_misuse("no_datastore")
        tx = _Handle(outer.provider, outer.binding, None, outer=outer)
        with outer.lock:
            if outer.outer is not None or outer.open_tx is not None:
                return _tx_misuse("nested_transaction")
            if _capability(outer, "transaction") is not True or outer.binding.begin is None:
                return _unsupported("transaction")
            outer.open_tx = tx  # reserved before the provider call, so a second enter is nested (x-3)
        try:
            tx.session = outer.binding.begin(outer.session)
        except Exception:  # noqa: BLE001 - a foreign failure carries no text (S3)
            with outer.lock:
                outer.open_tx = None
            return GeniaOptionErr("datastore-unavailable", record(stage=symbol("begin")))
        with lock:
            open_by_scope[scope] = tx
        return GeniaOptionSome(tx)

    def exit_(scope, summary):
        """Expire the transactional DataStore, then commit or roll back from the summary (T2, T7, x-9)."""
        if not _owns_exit(scope, enter, exit_):
            raise TypeError(misuse)
        with lock:
            tx = open_by_scope.pop(scope, None)
        if tx is None:
            raise TypeError(misuse)
        close_failed = tx.expire()
        binding, outer = tx.binding, tx.outer
        ok = isinstance(summary, GeniaMap) and summary.get("status") == symbol("ok")
        try:
            (binding.commit if ok else binding.rollback)(tx.session)
        except Exception:  # noqa: BLE001 - closed context, no provider text (x-7)
            return GeniaOptionErr("datastore-commit-failed" if ok else "datastore-rollback-failed", record())
        finally:
            with outer.lock:
                outer.open_tx = None
        if close_failed:  # e-1: the commit or rollback T2 decided has already happened
            return GeniaOptionErr("datastore-other", record(stage=symbol("finalize")))
        return GeniaOptionSome("nil")

    return record(name=name, enter=enter, exit=exit_)
