"""E32-12 truth audit: provider substitution where capabilities match (contract §1, §4, §9, §13; issue #1393).

§1 promises that a provider never changes the meaning of a contract-defined operation two providers
both support. The fixture (a document store) and the SQLite proving provider share no dialect, so
each gets a three-line prelude: its peer, how to put one item, and how to scan. The program body that follows is
identical, and so must be everything it observes.
"""

import sqlite3

import pytest

from genia import make_global_env, run_source
from genia.utf8 import format_debug
from genia.values import GeniaConfigProvider

FIXTURE_PRELUDE = """p = datastore_peer(quote(db), datastore_fixture_binding, datastore_fixture_config, some(datastore_fixture_authority))
put_one(k) = unwrap_or(nil, datastore_request(quote(fixture), {op: quote(put), collection: "t", key: k, value: {x: k}, if_absent: false}, []))
scan_all() = unwrap_or(nil, datastore_request(quote(fixture), {op: quote(scan), collection: "t"}, []))
"""
SQLITE_PRELUDE = """p = apply_raw(datastore_peer, [quote(db), db_binding, db_config, nil])
put_one(k) = unwrap_or(nil, datastore_request(quote(sqlite_sql), "INSERT INTO t(x) VALUES (?)", [k]))
scan_all() = unwrap_or(nil, datastore_request(quote(sqlite_sql), "SELECT x FROM t ORDER BY x", []))
"""
BODY = """tx = datastore_transaction_peer(quote(tx), quote(db))
h(s, n) = unwrap_or(nil, lifecycle_context(s, n))
brief(o) = { f = o.primary_failure
 [o.status, f.phase, f.reason, f.context] }
has(r, id) = contains(r, id)
reason_of(o) = { f = o.primary_failure
 f.reason }
items(d) = datastore_read(d, scan_all()) |> collect
committed = lifecycle_scope([p, tx], (s) -> { datastore_submit(h(s, quote(tx)), put_one(1))
 0 })
rolled_back = lifecycle_scope([p, tx], (s) -> { datastore_submit(h(s, quote(tx)), put_one(2))
 1 / 0 })
outer = lifecycle_scope([p, tx], (s) -> datastore_capabilities(h(s, quote(db))))
nested = lifecycle_scope([p, tx, datastore_transaction_peer(quote(tx2), quote(tx))], (s) -> 0)
escaped = lifecycle_scope([p], (s) -> h(s, quote(db))) |> (o) -> o.result |> unwrap_or(nil)
late = lifecycle_scope([], (s) -> datastore_capabilities(escaped))
after = lifecycle_scope([p], (s) -> items(h(s, quote(db))))
caps = lifecycle_scope([p], (s) -> { c = datastore_capabilities(h(s, quote(db)))
 [length(map_keys(c)), c.transaction, c.change_feed, c.resume] })
[committed.status, [rolled_back.status, rolled_back.phase], has(reason_of(outer), "datastore-misuse: datastore_capabilities"),
 brief(nested), has(reason_of(late), "datastore-expired: datastore_capabilities"), after.result, caps.result]
"""
EXPECTED = ('[ok, [error, work], true, [error, enter, "datastore-misuse", {cause: nested_transaction}], '
            'true, some([some({x: 1})]), some([11, true, false, false])]')


def _fixture():
    """The non-relational fixture with an empty collection `t`."""
    from hosts.python.exec_datastore_fixture import fixture_env

    return fixture_env({"collections": {"t": {"items": []}}}), FIXTURE_PRELUDE


def _sqlite(tmp_path):
    """The SQLite proving provider over a fresh file with one table."""
    from hosts.python.sqlite_datastore import sqlite_binding

    path = tmp_path / "audit.db"
    connection = sqlite3.connect(path)
    try:
        connection.execute("CREATE TABLE t(x INTEGER)")
        connection.commit()
    finally:
        connection.close()
    env = make_global_env([])
    env.set_host("db_binding", sqlite_binding(path), visibility="entry-only")
    env.set_host("db_config", GeniaConfigProvider(()), visibility="entry-only")
    return env, SQLITE_PRELUDE


@pytest.mark.parametrize("provider", ["fixture", "sqlite"])
def test_one_program_observes_the_same_contract_on_both_providers(provider, tmp_path):
    """Commit, rollback, x-4 outer misuse, T5 nesting, expiry, read-back and the capability shape agree."""
    env, prelude = _fixture() if provider == "fixture" else _sqlite(tmp_path)
    assert format_debug(run_source(prelude + BODY, env)) == EXPECTED


def test_no_provider_text_reaches_a_rendering(tmp_path):
    """§2, r-4, S3: the DataStore and a SQL request render opaquely; SQL text never shows."""
    env, prelude = _sqlite(tmp_path)
    out = format_debug(run_source(prelude + 'h(s, n) = unwrap_or(nil, lifecycle_context(s, n))\n'
                                  'o = lifecycle_scope([p], (s) -> [h(s, quote(db)), scan_all()])\no.result', env))
    assert out == "some([<datastore>, <datastore-request>])"
    assert "SELECT" not in out and "audit.db" not in out
