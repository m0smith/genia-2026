"""E32-9 SQLite proof for R32 §12 TS1–TS7, E12/E13 and q-1 through q-5."""

import sqlite3

import pytest

from genia import datastore as ds, make_global_env, run_source
from genia.utf8 import format_debug
from genia.values import GeniaBytes, GeniaConfigProvider, GeniaOptionErr, GeniaOptionSome, make_none, symbol


@pytest.fixture
def database(tmp_path):
    """Give each test a real file, a spare index and a nullable column."""
    path = tmp_path / "store.db"
    connection = sqlite3.connect(path)
    try:
        connection.executescript("""
            CREATE TABLE users(id INTEGER PRIMARY KEY, email TEXT UNIQUE);
            CREATE INDEX emails ON users(email);
            INSERT INTO users VALUES(1, 'first'), (2, NULL);
        """)
    finally:
        connection.close()
    return path


def binding(path):
    """Import inside the test so every RED case is collected."""
    from hosts.python.sqlite_datastore import sqlite_binding

    return sqlite_binding(path)


def request(sql, params=None):
    """Construct through the public request boundary."""
    return ds.datastore_request(symbol("sqlite_sql"), sql, [] if params is None else params).value


def program(path, work):
    """Execute Genia with explicit, host-created authority and no global database."""
    env = make_global_env([])
    env.set_host("db_binding", binding(path), visibility="entry-only")
    env.set_host("db_config", GeniaConfigProvider(()), visibility="entry-only")
    source = """p = apply_raw(datastore_peer, [quote(db), db_binding, db_config, nil])
tx = datastore_transaction_peer(quote(tx), quote(db))
q(sql, params) = unwrap_or(nil, datastore_request(quote(sqlite_sql), sql, params))
d(s) = unwrap_or(nil, lifecycle_context(s, quote(tx)))
"""
    return format_debug(run_source(source + work, env))


def test_empty_and_repeated_columns(database):
    """E12: empty rows keep column order and repeated names fail at position one."""
    assert program(database, '''o = lifecycle_scope([p, tx], (s) -> {
      sh = unwrap_or(nil, datastore_read_sheet(d(s), q("select email, id from users where id = ?", [9])))
      dup = datastore_read_sheet(d(s), q("select a.id, b.id from users a join users b on a.id=b.id", []))
      [columns(sh), shape(sh), dup]
    })
    o.result''') == ('some([["email", "id"], [[rows, 0], [columns, 2]], '
                     'err("datastore-columns-ambiguous", {position: 1})])')


UPDATE = "UPDATE users SET email = ? WHERE id = 1"


@pytest.fixture
def live(database):
    """Use the actual runtime handle and all normal validation before provider callbacks."""
    provider = binding(database)
    session = provider.acquire(())
    handle = ds._Handle(provider.provider, provider, session)
    try:
        yield handle
    finally:
        handle.expire()
        provider.release(session)


def sheet(handle, sql, params=None):
    """Execute an eager Sheet request."""
    return ds.datastore_read_sheet(handle, request(sql, params))


@pytest.mark.parametrize("transaction", [False, True])
@pytest.mark.parametrize("sql", [
    UPDATE, "COMMIT", "ROLLBACK", "SAVEPOINT s", "PRAGMA user_version", "PRAGMA query_only = OFF",
    "ATTACH DATABASE ? AS other", "ANALYZE", "VACUUM INTO ?", "REINDEX", "REINDEX users",
    "REINDEX emails", "DELETE FROM users RETURNING id", "CREATE TABLE unexpected(x)",
])
def test_guards_and_restoration(live, tmp_path, transaction, sql):
    """E13: reject effects even on cached SQL and restore both layers before a successful write."""
    provider, session = live.binding, live.session
    db = session.connection
    if transaction:
        provider.begin(session)
    assert isinstance(ds.datastore_submit(live, request(UPDATE, ["before"])), GeniaOptionSome)
    target = tmp_path / "forbidden.db"
    params = ["changed"] if sql == UPDATE else [str(target)] if "?" in sql else []
    files = set(tmp_path.iterdir())
    schema = db.execute("SELECT * FROM sqlite_master").fetchall()
    databases = db.execute("PRAGMA database_list").fetchall()
    result = sheet(live, sql, params)
    assert format_debug(result) == 'err("datastore-request-invalid", {cause: not_read_only})'
    assert db.in_transaction is transaction
    assert db.execute("PRAGMA query_only").fetchone() == (0,)
    assert db.execute("PRAGMA database_list").fetchall() == databases
    assert db.execute("SELECT * FROM sqlite_master").fetchall() == schema
    assert db.execute("SELECT * FROM users ORDER BY id").fetchall() == [(1, "before"), (2, None)]
    assert set(tmp_path.iterdir()) == files
    assert isinstance(ds.datastore_submit(live, request(UPDATE, ["after"])), GeniaOptionSome)
    if transaction:
        provider.commit(session)
    assert db.execute("SELECT email FROM users WHERE id=1").fetchone() == ("after",)


def test_refused_commit_does_not_escape_rollback(database):
    """§16: real transaction peer rolls back earlier writes after a refused COMMIT."""
    out = program(database, '''o = lifecycle_scope([p, tx], (s) -> {
      datastore_submit(d(s), q("update users set email = ? where id = 1", ["changed"]))
      datastore_read_sheet(d(s), q("COMMIT", []))
      1 / 0
    })
    [o.phase, o.cleanup_failures]''')
    assert out == "[work, []]"
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT email FROM users WHERE id=1").fetchone() == ("first",)
    db.close()


def test_success_restores_and_binds(database):
    """TS5: parameterized Sheet reads see writes, preserve nil, and leave later writes usable."""
    out = program(database, '''o = lifecycle_scope([p, tx], (s) -> {
      datastore_submit(d(s), q("update users set email = :v where id=1", {v: "a'b"}))
      sh = unwrap_or(nil, datastore_read_sheet(d(s), q("select upper(email) as v from users order by id", [])))
      saved = datastore_submit(d(s), q("update users set email = ? where id = 1", ["last"]))
      [rows(sh), saved]
    })
    [o.status, o.result]''')
    assert out == """[ok, some([[[["v", "A'B"]], [["v", none("nil")]]], some({applied: 1})])]"""


def test_extension_and_diagnostics(live):
    """q-1 and S3: no extension loading and no SQL or driver text in errors."""
    for sql in ("select load_extension('x')", "SELECT * FROM synthetic_missing_table"):
        result = sheet(live, sql)
        assert isinstance(result, GeniaOptionErr)
        assert result.reason == "datastore-request-invalid"
        assert "synthetic" not in format_debug(result)
    assert isinstance(ds.datastore_submit(live, request(UPDATE, ["ok"])), GeniaOptionSome)


def test_no_columns(live):
    """q-5: a statement with no effects or column description reports no_columns."""
    assert format_debug(sheet(live, "-- empty")) == 'err("datastore-request-invalid", {cause: no_columns})'


def test_prior_readonly_setting(live):
    """q-2: a connection that started query-only stays that way."""
    db = live.session.connection
    db.execute("PRAGMA query_only = ON")
    assert isinstance(sheet(live, "select 1"), GeniaOptionSome)
    assert db.execute("PRAGMA query_only").fetchone() == (1,)


@pytest.mark.parametrize("layer", ["authorizer", "query_only"])
def test_restore_fault_retires_session(live, layer):
    """q-2: neither an authorizer nor a pragma restore failure can leave a usable session."""
    db = live.session.connection

    class Fault:
        """Inject a failure only during guard removal."""

        def __getattr__(self, name):
            """Delegate ordinary connection operations."""
            return getattr(db, name)

        def set_authorizer(self, callback):
            """Fail the second authorizer installation."""
            if layer == "authorizer" and getattr(self, "installed", False):
                raise sqlite3.DatabaseError("synthetic")
            self.installed = True
            db.set_authorizer(callback)

        def execute(self, sql, *args):
            """Fail only when switching query_only off."""
            if layer == "query_only" and sql.replace(" ", "").upper() in ("PRAGMAQUERY_ONLY=OFF", "PRAGMAQUERY_ONLY=0"):
                raise sqlite3.DatabaseError("synthetic")
            return db.execute(sql, *args)

    items = iter(ds.datastore_read(live, request("SELECT id FROM users ORDER BY id")).consume())
    assert next(items).value.get("id") == 1
    live.session.connection = Fault()
    with pytest.raises(RuntimeError, match="^datastore-expired: datastore_read_sheet$"):  # e-3
        sheet(live, "select 1")
    with pytest.raises(TypeError, match="datastore-expired: datastore_read"):
        next(items)
    with pytest.raises(TypeError, match="datastore-expired: datastore_submit"):
        ds.datastore_submit(live, request(UPDATE, ["bad"]))
    with pytest.raises(TypeError, match="datastore-expired: datastore_capabilities"):
        ds.capabilities(live)


def test_atomic_submission_conflict(live):
    """A partial SQLite OR FAIL update cannot leak through a failed submission."""
    result = ds.datastore_submit(live, request("UPDATE OR FAIL users SET email = 'duplicate'"))
    assert result.reason == "datastore-conflict"
    assert live.session.connection.execute("SELECT email FROM users ORDER BY id").fetchall() == [("first",), (None,)]


def test_bounded_values_and_lazy_read(live):
    """Bind blobs and nulls without coercion and reject out-of-range integers before SQLite."""
    assert sheet(live, "SELECT ?", [2**63]).reason == "datastore-value-unrepresentable"
    flow = ds.datastore_read(live, request("SELECT ? AS b, ? AS n", [GeniaBytes(b"abc"), make_none("nil")]))
    row = list(flow.consume())[0].value
    assert row.get("b").value == b"abc"
    assert row.get("n").reason == "nil"


def test_busy_is_conflict(live, database):
    """T6: contention is one failed attempt with a portable diagnostic."""
    other = sqlite3.connect(database)
    try:
        other.execute("BEGIN IMMEDIATE")
        assert ds.datastore_submit(live, request(UPDATE, ["busy"])).reason == "datastore-conflict"
    finally:
        other.close()


def test_reindex_without_indexes_has_no_columns(tmp_path):
    """q-5: a bare no-op on an unindexed schema has no result description."""
    provider = binding(tmp_path / "unindexed.db")
    session = provider.acquire(())
    try:
        session.connection.execute("CREATE TABLE t (n INTEGER)")
        handle = ds._Handle(provider.provider, provider, session)
        result = sheet(handle, "REINDEX")
        assert format_debug(result) == 'err("datastore-request-invalid", {cause: no_columns})'
    finally:
        provider.release(session)


def test_read_only_success_then_commit_and_reopen(database):
    """A successful guarded read must leave a later committed write durable."""
    out = program(database, '''o = lifecycle_scope([p, tx], (s) -> {
      datastore_read_sheet(d(s), q("select id from users", []))
      datastore_submit(d(s), q("update users set email=? where id=1", ["durable"]))
    })
    o.status''')
    assert out == "ok"
    db = sqlite3.connect(database)
    try:
        assert db.execute("SELECT email FROM users WHERE id=1").fetchone() == ("durable",)
    finally:
        db.close()


def test_non_finite_sheet_cell(live):
    """TS5: reject infinity with structural positions instead of leaking a column name."""
    result = sheet(live, "SELECT 1, 1e999 AS synthetic")
    assert format_debug(result) == ('err("datastore-value-unrepresentable", '
                                    '{path: [{row: 1}, {column: 2}], kind: float64})')


def test_transient_sql_errors_never_disable_guards(live):
    """After a syntax error, enforce guards again and restore them for normal submission."""
    assert sheet(live, "SELECT FROM").reason == "datastore-request-invalid"
    assert format_debug(sheet(live, "DROP TABLE users")) == 'err("datastore-request-invalid", {cause: not_read_only})'
    assert isinstance(ds.datastore_submit(live, request(UPDATE, ["next"])), GeniaOptionSome)


@pytest.mark.parametrize("operation", ["sheet", "submit"])
def test_multiple_statements_are_invalid(live, operation):
    """SQLite 3.10 may report multiple statements with Warning instead of Error."""
    if operation == "sheet":
        result = sheet(live, "SELECT 1; SELECT 2")
    else:
        result = ds.datastore_submit(live, request(UPDATE + "; SELECT 1", ["changed"]))
    assert format_debug(result) == 'err("datastore-request-invalid", {cause: body})'
    assert live.session.connection.execute("SELECT email FROM users WHERE id = 1").fetchone() == ("first",)


def test_invalid_text_is_a_cell_failure(live):
    """TS5: invalid TEXT carries only its position and kind. BLOB remains bytes."""
    result = sheet(live, "SELECT x'ff' AS b, 'ok' AS t UNION ALL SELECT NULL, CAST(x'ff' AS TEXT)")
    assert format_debug(result) == ('err("datastore-value-unrepresentable", '
                                    '{path: [{row: 2}, {column: 2}], kind: string})')
    assert isinstance(sheet(live, "SELECT x'ff' AS b"), GeniaOptionSome)


def test_implicit_rollback_retires_transaction(live):
    """SQLite can abort the transaction itself. No later write may run in autocommit."""
    live.binding.begin(live.session)
    assert isinstance(ds.datastore_submit(live, request(UPDATE, ["pending"])), GeniaOptionSome)
    failed = ds.datastore_submit(live, request("UPDATE OR ROLLBACK users SET email = 'duplicate'"))
    assert failed.reason == "datastore-conflict"
    with pytest.raises(TypeError, match="datastore-expired"):
        ds.datastore_submit(live, request(UPDATE, ["unexpected"]))
    assert live.session.connection.execute("SELECT email FROM users WHERE id=1").fetchone() == ("first",)


@pytest.mark.parametrize("raise_in_work", [False, True])
def test_peer_after_implicit_abort(database, raise_in_work):
    """A physical abort completes rollback but must never count as a successful commit."""
    ending = "1 / 0" if raise_in_work else "1"
    out = program(database, '''o = lifecycle_scope([p, tx], (s) -> {
      datastore_submit(d(s), q("update users set email=? where id=1", ["pending"]))
      datastore_submit(d(s), q("update or rollback users set email=?", ["duplicate"]))
      ''' + ending + '''
    })
    f = o.primary_failure
    [o.status, o.phase, o.cleanup_failures, f.reason == "datastore-commit-failed"]''')
    assert out == ("[error, work, [], false]" if raise_in_work else "[error, exit, [], true]")
    db = sqlite3.connect(database)
    try:
        assert db.execute("SELECT email FROM users WHERE id=1").fetchone() == ("first",)
    finally:
        db.close()


def test_transaction_loss_outside_submission(live):
    """Simulate SQLite ending the transaction during another operation."""
    live.binding.begin(live.session)
    live.session.connection.rollback()
    with pytest.raises(TypeError, match="datastore-expired: datastore_read_sheet"):
        sheet(live, "SELECT 1")


def test_a_restore_fault_during_submit_names_submit(live):
    """e-3: the guard also wraps writes, and the raise names the function that was called."""
    db = live.session.connection

    class Fault:
        """Fail only the authorizer restore after the write guard."""

        def __getattr__(self, name):
            """Delegate ordinary connection operations."""
            return getattr(db, name)

        def set_authorizer(self, callback):
            """Fail the second authorizer installation."""
            if getattr(self, "installed", False):
                raise sqlite3.DatabaseError("synthetic")
            self.installed = True
            db.set_authorizer(callback)

    live.session.connection = Fault()
    with pytest.raises(RuntimeError, match="^datastore-expired: datastore_submit$"):
        ds.datastore_submit(live, request(UPDATE, ["x"]))


def test_a_retired_session_names_the_operation(live):
    """S3: the provider's own liveness check names the operation, not "sqlite session"."""
    session = live.session
    session.close()
    with pytest.raises(RuntimeError, match="^datastore-expired: datastore_submit$"):
        session.submit(request(UPDATE, ["x"]))
