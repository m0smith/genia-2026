"""e-1: a read that fails to close when its owner's exit begins is reported (contract R4, x-9, §14; issue #1393 E32-12).

No Genia program can leave a read partly pulled at exit (`take` and `collect` finalize it), so
these tests keep one open with an entry-only host function, as the x-9 tests do.
"""

import pytest

from genia import run_source
from genia.utf8 import format_debug

PEER = ("p = datastore_peer(quote(db), datastore_fixture_binding, datastore_fixture_config, "
        "some(datastore_fixture_authority))\n"
        "tx = datastore_transaction_peer(quote(tx), quote(db))\n"
        "st() = datastore_fixture_stats(datastore_fixture_binding)\n"
        "scan_req(c) = unwrap_or(nil, datastore_request(quote(fixture), {op: quote(scan), collection: c}, []))\n"
        "handle(s, n) = unwrap_or(nil, lifecycle_context(s, n))\n"
        "brief(f) = [unwrap_or(nil, f.peer), f.phase, f.reason, f.context]\n"
        "put(k, v) = unwrap_or(nil, datastore_request(quote(fixture), "
        "{op: quote(put), collection: \"users\", key: k, value: v, if_absent: false}, []))\n")
FIVE = {"collections": {"users": {"generate": 5}}}
FINALIZE = '"datastore-other", {stage: finalize}'


def _run(seed, work, tail, peers="[p]"):
    """Run `work` with `keep_one` available, which pulls one item and leaves the read open."""
    from hosts.python.exec_datastore_fixture import fixture_env

    env = fixture_env(seed)
    held = {}

    def keep_one(flow):
        """Pull one item and keep the rest of the iteration, so the read is open at exit."""
        items = iter(flow.consume())
        held["first"], held["rest"] = next(items), items
        return 0

    env.set_host("keep_one", keep_one, visibility="entry-only")
    source = PEER + f"o = lifecycle_scope({peers}, (s) -> {{\n{work}\n}})\nc = st()\n{tail}"
    return format_debug(run_source(source, env))


def test_fail_close_is_an_accepted_seed_directive():
    """§14 lists `fail_close: true` (e-1)."""
    from tools.spec_runner.loader import validate_datastore_seed

    validate_datastore_seed({"fail_close": True})
    with pytest.raises(ValueError, match="datastore_seed"):
        validate_datastore_seed({"fail_close": "yes"})


def test_a_datastore_exit_reports_a_close_failure():
    """e-1: the DataStore peer's exit releases the session, then returns the finalize err."""
    out = _run(dict(FIVE, fail_close=True), 'keep_one(datastore_read(handle(s, quote(db)), scan_req("users")))',
               "[o.status, brief(o.primary_failure), c.finalizations]")
    assert out == f"[error, [db, exit, {FINALIZE}], 1]"


def test_a_transaction_exit_still_commits_then_reports_a_close_failure():
    """e-1, T2, T4: the commit decided from the summary still happens and stays durable."""
    out = _run(dict(FIVE, fail_close=True),
               'datastore_submit(handle(s, quote(tx)), put(9, "z"))\n'
               ' keep_one(datastore_read(handle(s, quote(tx)), scan_req("users")))',
               "[o.status, brief(o.primary_failure), c.commits, c.rollbacks]", peers="[p, tx]")
    assert out == f"[error, [tx, exit, {FINALIZE}], 1, 0]"


@pytest.mark.parametrize("fault, peers, handle, expected", [
    ("fail_exit", "[p]", "db", '[db, exit, "datastore-other", {stage: exit}]'),
    ("fail_commit", "[p, tx]", "tx", '[tx, exit, "datastore-commit-failed", {}]'),
])
def test_an_exit_with_its_own_failure_returns_that_failure(fault, peers, handle, expected):
    """e-1: when release or commit also fails, the exit returns its own err."""
    out = _run(dict(FIVE, fail_close=True, **{fault: True}),
               f'keep_one(datastore_read(handle(s, quote({handle})), scan_req("users")))',
               "[o.status, brief(o.primary_failure)]", peers=peers)
    assert out == f"[error, {expected}]"


@pytest.mark.parametrize("work", [
    'datastore_read(handle(s, quote(db)), scan_req("users")) |> collect',
    'datastore_read(handle(s, quote(db)), scan_req("users")) |> take(1) |> collect',
])
def test_fail_close_only_affects_a_close_at_exit(work):
    """A read finished or stopped inside work closes normally, even with `fail_close` (guard)."""
    out = _run(dict(FIVE, fail_close=True), work, "[o.status, c.finalizations]")
    assert out == "[ok, 1]"


def test_without_fail_close_an_open_read_closes_cleanly_at_exit():
    """x-9 baseline: no fault, no failure record (guard)."""
    out = _run(FIVE, 'keep_one(datastore_read(handle(s, quote(db)), scan_req("users")))',
               "[o.status, c.finalizations]")
    assert out == "[ok, 1]"
