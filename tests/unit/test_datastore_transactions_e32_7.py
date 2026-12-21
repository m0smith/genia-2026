"""R32 transaction peer on the fixture (contract §9 T1–T7, T3a, v3.14 x-1 to x-10; §16; issue #1393 E32-7)."""

import pytest

from genia import run_source
from genia.utf8 import format_debug

PEER = ("p = datastore_peer(quote(db), datastore_fixture_binding, datastore_fixture_config, "
        "some(datastore_fixture_authority))\n"
        "tx = datastore_transaction_peer(quote(tx), quote(db))\n"
        "st() = datastore_fixture_stats(datastore_fixture_binding)\n"
        "scan_req(c) = unwrap_or(nil, datastore_request(quote(fixture), {op: quote(scan), collection: c}, []))\n"
        "items_of(d, c) = datastore_read(d, scan_req(c)) |> collect\n"
        "handle(s, n) = unwrap_or(nil, lifecycle_context(s, n))\n"
        "brief(f) = [f.phase, f.reason, f.context]\n"
        "peer_name(f) = unwrap_or(nil, f.peer)\n"
        "calls() = { c = st()\n c.provider_calls }\n"
        "result_of(o) = o.result\n"
        "reason_of(o) = { f = o.primary_failure\n f.reason }\n"
        "status_of(o) = o.status\n"
        "test_peer(n, exited) = { m = {name: n, enter: (s) -> some(n), exit: (s, r) -> exited}\n m }\n"
        "after() = lifecycle_scope([datastore_peer(quote(db9), datastore_fixture_binding, datastore_fixture_config, "
        "some(datastore_fixture_authority))], (s) -> items_of(handle(s, quote(db9)), \"users\")) |> result_of |> unwrap_or(nil)\n"
        "put(k, v) = unwrap_or(nil, datastore_request(quote(fixture), "
        "{op: quote(put), collection: \"users\", key: k, value: v, if_absent: false}, []))\n")
USERS = {"collections": {"users": {"items": [
    {"key": 1, "value": {"name": "a"}}, {"key": 2, "value": {"name": "b"}}]}}}
STORED = '[some({name: "a"}), some({name: "b"})]'
WITH_C = '[some({name: "a"}), some({name: "b"}), some({name: "c"})]'


def _env(seed):
    """A fresh fixture environment for one case."""
    from hosts.python.exec_datastore_fixture import fixture_env

    return fixture_env(seed)


def _run(seed, source, env=None):
    """Run PEER plus `source`, rendering the last value."""
    return format_debug(run_source(PEER + source, env if env is not None else _env(seed)))


def _counts(tail):
    """Report status, then `tail`, then commits, rollbacks and the committed items."""
    return ("c = st()\n"
            f"[o.status, {tail}, c.commits, c.rollbacks, after()]")


def test_transaction_is_reported():
    """x-10: the fixture now declares transaction."""
    assert _run(USERS, "lifecycle_scope([p], (s) -> datastore_capabilities(handle(s, quote(db)))) |> result_of").startswith(
        "some({provider: fixture, read: true, key_lookup: true, tabular_read: true, submit: true, "
        "atomic_submit: true, transaction: true,")


@pytest.mark.parametrize("args", ['"tx", quote(db)', 'quote(tx), "db"', "quote(tx), 3"])
def test_construction_checks_symbols(args):
    """x-1: two non-empty symbols, else misuse when the peer is created."""
    with pytest.raises(Exception, match="datastore-misuse: datastore_transaction_peer"):
        _run(USERS, f"datastore_transaction_peer({args})")


def test_construction_does_not_look_up():
    """x-1: an unknown name is accepted until enter."""
    assert _run(USERS, "q = datastore_transaction_peer(quote(tx2), quote(nope))\nq.name") == "tx2"


def test_work_returning_normally_commits():
    """T2, x-6: one begin, one submit, one commit; the write is durable."""
    out = _run(USERS, 'o = lifecycle_scope([p, tx], (s) -> datastore_submit(handle(s, quote(tx)), put(3, {name: "c"})))\n'
               + _counts("o.result, c.provider_calls"))
    assert out == f"[ok, some(some({{applied: 1}})), 4, 1, 0, {WITH_C}]"


def test_work_raising_rolls_back():
    """T2, §16: rollbacks = 1 and the write is discarded."""
    out = _run(USERS, 'o = lifecycle_scope([p, tx], (s) -> { datastore_submit(handle(s, quote(tx)), put(3, {name: "c"}))\n'
               " 1 / 0 })\nf = o.primary_failure\n" + _counts("f.phase, c.provider_calls"))
    assert out == f"[error, work, 4, 0, 1, {STORED}]"


def test_work_returning_err_commits():
    """T4, §16: a returned err is data, so the transaction commits."""
    out = _run(USERS, 'o = lifecycle_scope([p, tx], (s) -> { datastore_submit(handle(s, quote(tx)), put(3, {name: "c"}))\n'
               ' err("mine", 1) })\n' + _counts("o.result"))
    assert out == f'[ok, some(err("mine", 1)), 1, 0, {WITH_C}]'


def test_fail_commit_is_the_primary_failure():
    """T3, x-7, x-8, §16: the exact record; nothing applied; no rollback after a failed commit."""
    seed = dict(USERS, fail_commit=True)
    out = _run(seed, 'o = lifecycle_scope([p, tx], (s) -> datastore_submit(handle(s, quote(tx)), put(3, {name: "c"})))\n'
               "f = o.primary_failure\n" + _counts("peer_name(f), brief(f)"))
    assert out == f'[error, tx, [exit, "datastore-commit-failed", {{}}], 1, 0, {STORED}]'


def test_fail_rollback_is_a_cleanup_failure():
    """T3a, x-7, §16: the work failure stays primary; the rollback failure is cleanup."""
    seed = dict(USERS, fail_rollback=True)
    out = _run(seed, 'o = lifecycle_scope([p, tx], (s) -> { datastore_submit(handle(s, quote(tx)), put(3, {name: "c"}))\n'
               " 1 / 0 })\nf = o.primary_failure\n"
               "cs = map((x) -> [peer_name(x), brief(x)], o.cleanup_failures)\n" + _counts("f.phase, cs"))
    assert out == f'[error, work, [[tx, [exit, "datastore-rollback-failed", {{}}]]], 0, 1, {STORED}]'


def test_a_peer_after_the_transaction_that_fails_rolls_back():
    """T4, §16: it exits first, so the status is error when the transaction exits."""
    out = _run(USERS, 'o = lifecycle_scope([p, tx, test_peer(quote(late), err("late", {}))], '
               '(s) -> datastore_submit(handle(s, quote(tx)), put(3, {name: "c"})))\n'
               "f = o.primary_failure\n" + _counts("peer_name(f), f.reason"))
    assert out == f'[error, late, "late", 0, 1, {STORED}]'


def test_a_peer_before_the_transaction_that_fails_leaves_the_commit():
    """T4, §16: it exits after the commit, which stays durable."""
    out = _run(USERS, 'o = lifecycle_scope([p, test_peer(quote(early), err("early", {})), tx], '
               '(s) -> datastore_submit(handle(s, quote(tx)), put(3, {name: "c"})))\n'
               "f = o.primary_failure\n" + _counts("peer_name(f), f.reason"))
    assert out == f'[error, early, "early", 1, 0, {WITH_C}]'


def test_fail_exit_after_a_commit_is_primary():
    """§16: the DataStore peer's own exit failure is primary when the commit succeeded."""
    seed = dict(USERS, fail_exit=True)
    out = _run(seed, 'o = lifecycle_scope([p, tx], (s) -> datastore_submit(handle(s, quote(tx)), put(3, {name: "c"})))\n'
               "f = o.primary_failure\nc = st()\n[o.status, peer_name(f), f.phase, c.commits, c.rollbacks]")
    assert out == "[error, db, exit, 1, 0]"


def test_fail_exit_after_a_failed_commit_is_cleanup():
    """§16: the commit failure is primary, the DataStore exit failure cleanup."""
    seed = dict(USERS, fail_exit=True, fail_commit=True)
    out = _run(seed, "o = lifecycle_scope([p, tx], (s) -> 1)\nf = o.primary_failure\n"
               "[o.status, peer_name(f), f.reason, map((x) -> peer_name(x), o.cleanup_failures)]")
    assert out == '[error, tx, "datastore-commit-failed", [db]]'


def test_nesting_through_a_transactional_datastore():
    """T5, §16: exact record, no provider call, work not run."""
    out = _run(USERS, "ran = ref(false)\n"
               "o = lifecycle_scope([p, tx], (s) -> {\n before = calls()\n"
               " i = lifecycle_child(s, [datastore_transaction_peer(quote(tx2), quote(tx))], (c) -> ref_set(ran, true))\n"
               " f = i.primary_failure\n [i.status, peer_name(f), brief(f), calls() - before, ref_get(ran)]\n})\n"
               "o.result")
    assert out == 'some([error, tx2, [enter, "datastore-misuse", {cause: nested_transaction}], 0, false])'


def test_nesting_through_the_same_plain_datastore():
    """x-3: an open transaction on db makes a second one nested, whatever name it uses."""
    out = _run(USERS, "o = lifecycle_scope([p, tx], (s) -> {\n"
               " i = lifecycle_child(s, [datastore_transaction_peer(quote(tx2), quote(db))], (c) -> 1)\n"
               " brief(i.primary_failure)\n})\no.result")
    assert out == 'some([enter, "datastore-misuse", {cause: nested_transaction}])'


def test_transactions_one_after_another():
    """x-3: sequential transactions on one DataStore are fine."""
    out = _run(USERS, "o = lifecycle_scope([p], (s) -> {\n"
               ' a = lifecycle_child(s, [tx], (c) -> datastore_submit(handle(c, quote(tx)), put(3, {name: "c"})))\n'
               ' b = lifecycle_child(s, [tx], (c) -> datastore_submit(handle(c, quote(tx)), put(4, {name: "d"})))\n'
               " [a.status, b.status]\n})\n" + _counts("o.result"))
    assert out == ('[ok, some([ok, ok]), 2, 0, [some({name: "a"}), some({name: "b"}), some({name: "c"}), '
                   'some({name: "d"})]]')


def test_a_transaction_in_a_child_finds_the_parent_datastore():
    """x-2: lookup climbs to ancestors (T1, a descendant)."""
    out = _run(USERS, "o = lifecycle_scope([p], (s) -> lifecycle_child(s, [tx], (c) -> 1) |> status_of)\n" + _counts("o.result"))
    assert out == f"[ok, some(ok), 1, 0, {STORED}]"


def test_attached_before_its_datastore_finds_nothing():
    """x-2, T1: the DataStore peer isn't entered yet; no provider call."""
    out = _run(USERS, "o = lifecycle_scope([tx, p], (s) -> 1)\nf = o.primary_failure\n"
               "[o.status, peer_name(f), brief(f), calls()]")
    assert out == '[error, tx, [enter, "datastore-misuse", {cause: no_datastore}], 0]'


def test_a_name_that_is_not_a_datastore():
    """x-2: something else under the name is no_datastore too."""
    out = _run(USERS, "o = lifecycle_scope([test_peer(quote(other), some(1)), datastore_transaction_peer(quote(tx), quote(other))], "
               "(s) -> 1)\nbrief(o.primary_failure)")
    assert out == '[enter, "datastore-misuse", {cause: no_datastore}]'


def _plain_env(**callbacks):
    """The fixture env plus a key-less peer, `plain_peer`, with or without transactions."""
    from genia import datastore

    env = _env(USERS)
    caps = datastore.record(read=True, transaction="begin" in callbacks, dialects=[datastore.symbol("fixture")])
    binding = datastore.Binding("plain", (), lambda credentials: object(), lambda session: None,
                                capabilities=caps, **callbacks)
    from genia.values import GeniaConfigProvider, make_none

    peer = datastore.datastore_peer(datastore.symbol("db"), binding, GeniaConfigProvider(()), make_none("nil"))
    env.set_host("plain_peer", peer, visibility="entry-only")
    return env


def test_no_transaction_capability_is_unsupported():
    """x-2: the capability is checked at enter, after lookup and nesting."""
    env = _plain_env()
    out = _run(None, "o = lifecycle_scope([plain_peer, tx], "
               "(s) -> 1)\nbrief(o.primary_failure)", env)
    assert out == '[enter, "datastore-unsupported", {capability: transaction}]'


def test_a_failed_begin_is_unavailable():
    """x-6: begin failure; no commit or rollback is attempted."""
    from genia import datastore

    calls = []

    def begin(session):
        """Fail as the provider."""
        raise datastore.ProviderFailure("datastore-unavailable", datastore.record())

    env = _plain_env(begin=begin, commit=lambda t: calls.append("commit"), rollback=lambda t: calls.append("rollback"))
    out = _run(None, "o = lifecycle_scope([plain_peer, tx], "
               "(s) -> 1)\nbrief(o.primary_failure)", env)
    assert out == '[enter, "datastore-unavailable", {stage: begin}]'
    assert calls == []


def test_the_outer_datastore_raises_misuse_while_a_transaction_is_open():
    """x-4: and the work failure rolls the transaction back."""
    out = _run(USERS, 'o = lifecycle_scope([p, tx], (s) -> { datastore_submit(handle(s, quote(tx)), put(3, {name: "c"}))\n'
               ' datastore_get(handle(s, quote(db)), {collection: "users", key: 1}) })\nf = o.primary_failure\n'
               + _counts('f.phase, contains(f.reason, "datastore-misuse: datastore_get")'))
    assert out == f"[error, work, true, 0, 1, {STORED}]"


@pytest.mark.parametrize("operation", [
    'datastore_capabilities(d)', 'datastore_read(d, scan_req("users")) |> collect',
    'datastore_read_sheet(d, scan_req("users"))', 'datastore_submit(d, put(3, {name: "c"}))'])
def test_every_outer_operation_raises_misuse(operation):
    """x-4: every operation on the outer DataStore."""
    out = _run(USERS, "o = lifecycle_scope([p, tx], (s) -> {\n d = handle(s, quote(db))\n " + operation + "\n})\n"
               'contains(reason_of(o), "datastore-misuse: datastore_")')
    assert out == "true"


def test_an_outer_flow_opened_before_the_transaction_raises_misuse():
    """x-4: the Flow's next pull inside the transaction raises."""
    out = _run(USERS, "o = lifecycle_scope([p], (s) -> {\n r = datastore_read(handle(s, quote(db)), scan_req(\"users\"))\n"
               " i = lifecycle_child(s, [tx], (c) -> collect(r))\n"
               ' contains(reason_of(i), "datastore-misuse: datastore_read")\n})\no.result')
    assert out == "some(true)"


def test_the_outer_datastore_works_again_after_the_transaction():
    """x-4, x-5: after the transaction peer's exit, the outer DataStore sees the commit."""
    out = _run(USERS, "o = lifecycle_scope([p], (s) -> {\n"
               ' lifecycle_child(s, [tx], (c) -> datastore_submit(handle(c, quote(tx)), put(3, {name: "c"})))\n'
               ' items_of(handle(s, quote(db)), "users")\n})\no.result')
    assert out == f"some({WITH_C})"


def test_read_your_writes():
    """x-5: reads, get and Sheet reads through the transaction see its own writes."""
    seed = {"collections": {"users": {"columns": ["name"], "items": [{"key": 1, "value": {"name": "a"}}]}}}
    out = _run(seed, "o = lifecycle_scope([p, tx], (s) -> {\n t = handle(s, quote(tx))\n"
               ' datastore_submit(t, put(3, {name: "c"}))\n'
               ' [items_of(t, "users"), datastore_get(t, {collection: "users", key: 3}), '
               'rows(unwrap_or(nil, datastore_read_sheet(t, scan_req("users"))))]\n})\no.result')
    assert out == ('some([[some({name: "a"}), some({name: "c"})], some({name: "c"}), '
                   '[[["name", "a"]], [["name", "c"]]]])')


def test_the_transactional_datastore_reports_the_same_capabilities():
    """x-5."""
    out = _run(USERS, "o = lifecycle_scope([p], (s) -> {\n a = datastore_capabilities(handle(s, quote(db)))\n"
               " b = lifecycle_child(s, [tx], (c) -> datastore_capabilities(handle(c, quote(tx)))) |> result_of\n"
               " some(a) == b\n})\no.result")
    assert out == "some(true)"


def test_the_transactional_datastore_expires_at_exit():
    """T7: an escaped transactional DataStore raises expiry."""
    out = _run(USERS, "o = lifecycle_scope([p], (s) -> {\n t = lifecycle_child(s, [tx], (c) -> handle(c, quote(tx))) |> result_of\n"
               ' datastore_get(unwrap_or(nil, t), {collection: "users", key: 1})\n})\n'
               'contains(reason_of(o), "datastore-expired: datastore_get")')
    assert out == "true"


@pytest.mark.parametrize("fail_close", [False, True])
def test_an_open_read_is_finalized_at_exit(fail_close):
    """x-9, T7, e-1: a partly pulled read is closed once at exit, before the commit; a close failure is reported."""
    env = _env({"collections": {"users": {"generate": 5}}})
    held = {}
    events = []
    binding = env.get("datastore_fixture_binding")
    read, commit = binding.read, binding.commit

    def read_traced(session, request):
        """Expose cursor close order even when closing raises."""
        cursor = read(session, request)
        close = cursor.close

        def close_traced():
            """Simulate a close fault after recording finalization."""
            events.append("close")
            close()
            if fail_close:
                raise RuntimeError("fixture close failure")

        cursor.close = close_traced
        return cursor

    def commit_traced(session):
        """Record when the provider receives commit."""
        events.append("commit")
        return commit(session)

    binding.read, binding.commit = read_traced, commit_traced

    def keep(flow):
        """Pull one item and keep the rest of the iteration for later."""
        items = iter(flow.consume())
        held["first"], held["rest"] = next(items), items
        return 0

    env.set_host("keep_one", keep, visibility="entry-only")
    out = _run(None, "o = lifecycle_scope([p, tx], (s) -> keep_one(datastore_read(handle(s, quote(tx)), scan_req(\"users\"))))\n"
               "c = st()\n[o.status, c.finalizations, c.commits]", env)
    assert out == ("[error, 1, 1]" if fail_close else "[ok, 1, 1]")  # e-1: a close failure is reported
    assert events == ["close", "commit"]
    with pytest.raises(TypeError, match="datastore-expired: datastore_read"):
        next(held["rest"])


def test_an_ignored_read_failure_commits():
    """§16 (E32-7): with fail_after: 1, ignoring the err and returning normally commits."""
    out = _run(dict(USERS, fail_after=1),
               'o = lifecycle_scope([p, tx], (s) -> { datastore_read(handle(s, quote(tx)), scan_req("users")) |> collect\n'
               ' "done" })\nc = st()\n[o.status, o.result, c.commits, c.rollbacks]')
    assert out == '[ok, some("done"), 1, 0]'


@pytest.mark.parametrize("target", ["tx", "p"])
def test_sibling_cannot_end_transaction_or_release_outer(target):
    """A later sibling cannot force a commit or release the session before rollback."""
    out = _run(USERS, f"finish = {target}.exit\n"
               "late = {name: quote(late), enter: (s) -> some(1), exit: (s, r) -> finish(s, {status: quote(ok)})}\n"
               'o = lifecycle_scope([p, tx, late], (s) -> { datastore_submit(handle(s, quote(tx)), put(3, {name: "c"}))\n'
               " 1 / 0 })\n" + _counts("o.phase, map(peer_name, o.cleanup_failures)"))
    assert out == f'[error, work, [late], 0, 1, {STORED}]'


def test_local_read_error_on_outer_cannot_be_pulled_during_transaction():
    """x-4 applies even when R1a already recorded a local dialect failure."""
    out = _run(USERS, 'o = lifecycle_scope([p], (s) -> {\n'
               ' req = unwrap_or(nil, datastore_request(quote(other), "query", []))\n'
               ' r = datastore_read(handle(s, quote(db)), req)\n'
               ' i = lifecycle_child(s, [tx], (c) -> collect(r))\n'
               ' [i.status, i.phase, i.primary_failure]\n})\no.result')
    assert 'datastore-misuse: datastore_read' in out


def test_local_read_error_expires_with_transaction():
    """R4 and T7 also cover the single error item held by a transaction read."""
    env = _env(USERS)
    run_source(PEER + 'req = unwrap_or(nil, datastore_request(quote(other), "query", []))\n'
               'o = lifecycle_scope([p, tx], (s) -> datastore_read(handle(s, quote(tx)), req))\n'
               'escaped = unwrap_or(nil, o.result)', env)
    with pytest.raises(TypeError, match="datastore-expired: datastore_read"):
        run_source("escaped |> collect", env)


def test_ignored_sheet_error_commits():
    """§16 tabular reads: verify the actual fail_after error as well as the normal return."""
    seed = {"collections": {"users": {"columns": ["n"], "generate": 2}}, "fail_after": 1}
    out = _run(seed, 'o = lifecycle_scope([p, tx], (s) -> {\n'
               ' failure = datastore_read_sheet(handle(s, quote(tx)), scan_req("users"))\n'
               ' [failure, "done"] })\nc = st()\n[o.status, o.result, c.commits, c.rollbacks]')
    assert out == '[ok, some([err("datastore-unavailable", {stage: read}), "done"]), 1, 0]'


@pytest.mark.parametrize("require", [False, True])
def test_failed_child_only_rolls_back_when_propagated(require):
    """T4: a returned failed child report is data until lifecycle_require raises."""
    child = "lifecycle_child(s, [], (c) -> 1 / 0)"
    work = f"lifecycle_require({child})" if require else child
    out = _run(USERS, f"o = lifecycle_scope([p, tx], (s) -> {work})\n"
               "c = st()\n[o.status, c.commits, c.rollbacks]")
    assert out == ("[error, 0, 1]" if require else "[ok, 1, 0]")


def test_second_transaction_in_same_scope_unwinds_first():
    """x-3: the second enter fails and the first transaction rolls back."""
    out = _run(USERS, 'tx2 = datastore_transaction_peer(quote(second), quote(db))\n'
               'o = lifecycle_scope([p, tx, tx2], (s) -> 1)\n'
               'c = st()\n[brief(o.primary_failure), c.commits, c.rollbacks]')
    assert out == '[[enter, "datastore-misuse", {cause: nested_transaction}], 0, 1]'


TWO = ("q = datastore_peer(quote(db2), datastore_fixture_binding, datastore_fixture_config, "
       "some(datastore_fixture_authority))\n"
       "tx2 = datastore_transaction_peer(quote(tx2), quote(db2))\n"
       "get_of(d, k) = datastore_get(d, {collection: \"users\", key: k})\n"
       "put_if_absent(k, v) = unwrap_or(nil, datastore_request(quote(fixture), "
       "{op: quote(put), collection: \"users\", key: k, value: v, if_absent: true}, []))\n")
EMPTY = {"collections": {"users": {"items": []}}}


def _two(inner, tail="[a.status, b_status, get_of(handle(s, quote(db)), 3), get_of(handle(s, quote(db)), 4)]"):
    """An outer transaction on db, with `inner` run through db2 while it is open."""
    return _run(EMPTY, TWO + "o = lifecycle_scope([p, q], (s) -> {\n"
                " a = lifecycle_child(s, [tx], (c) -> {\n"
                '  datastore_submit(handle(c, quote(tx)), put(3, {name: "from-tx"}))\n'
                f"  {inner}\n }})\n b_status = unwrap_or(nil, a.result)\n {tail}\n}})\no.result")


def test_a_commit_keeps_another_sessions_committed_transaction():
    """x-8 fixture: a commit applies only its own changes, never an older snapshot (PR #1425 review P2)."""
    out = _two('b = lifecycle_child(c, [tx2], (d) -> datastore_submit(handle(d, quote(tx2)), put(4, {name: "from-tx2"})))\n'
               "  b.status")
    assert out == 'some([ok, ok, some({name: "from-tx"}), some({name: "from-tx2"})])'


def test_a_commit_keeps_another_sessions_plain_submit():
    """x-8 fixture: a submit through a second handle while a transaction is open survives the commit."""
    out = _two('r = datastore_submit(handle(c, quote(db2)), put(4, {name: "plain"}))\n  r')
    assert out == 'some([ok, some({applied: 1}), some({name: "from-tx"}), some({name: "plain"})])'


def test_the_later_commit_wins_on_the_same_key():
    """x-8 fixture: the outer commit replays its own put of key 3 over the inner one."""
    out = _two('b = lifecycle_child(c, [tx2], (d) -> datastore_submit(handle(d, quote(tx2)), put(3, {name: "from-tx2"})))\n'
               "  b.status", "[a.status, get_of(handle(s, quote(db)), 3)]")
    assert out == 'some([ok, some({name: "from-tx"})])'


def test_an_if_absent_collision_found_at_commit_fails_the_commit():
    """x-8 fixture: a key another session created meanwhile makes the commit fail, applying nothing."""
    out = _run(EMPTY, TWO + "o = lifecycle_scope([p, q], (s) -> {\n"
               " a = lifecycle_child(s, [tx], (c) -> {\n"
               '  datastore_submit(handle(c, quote(tx)), put_if_absent(4, {name: "from-tx"}))\n'
               '  datastore_submit(handle(c, quote(tx)), put(5, {name: "also-tx"}))\n'
               '  datastore_submit(handle(c, quote(db2)), put(4, {name: "plain"}))\n'
               " })\n f = a.primary_failure\n"
               " c = st()\n"
               " [a.status, peer_name(f), brief(f), get_of(handle(s, quote(db)), 4), get_of(handle(s, quote(db)), 5), "
               "c.commits, c.rollbacks]\n})\no.result")
    assert out == ('some([error, tx, [exit, "datastore-commit-failed", {}], some({name: "plain"}), '
                   'none("datastore-absent"), 1, 0])')


def test_deleting_a_key_another_session_removed_still_commits():
    """x-8 fixture: the replayed delete is a no-op, and the other session's writes survive."""
    seed = {"collections": {"users": {"items": [{"key": 1, "value": {"name": "a"}}]}}}
    out = _run(seed, TWO + "del(k) = unwrap_or(nil, datastore_request(quote(fixture), "
               "{op: quote(delete), collection: \"users\", key: k}, []))\n"
               "o = lifecycle_scope([p, q], (s) -> {\n"
               " a = lifecycle_child(s, [tx], (c) -> {\n"
               "  datastore_submit(handle(c, quote(tx)), del(1))\n"
               "  datastore_submit(handle(c, quote(db2)), del(1))\n"
               '  datastore_submit(handle(c, quote(db2)), put(4, {name: "plain"}))\n'
               " })\n [a.status, get_of(handle(s, quote(db)), 1), get_of(handle(s, quote(db)), 4)]\n})\no.result")
    assert out == 'some([ok, none("datastore-absent"), some({name: "plain"})])'
