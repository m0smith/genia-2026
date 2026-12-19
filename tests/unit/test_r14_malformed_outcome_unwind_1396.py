"""R14 unwinds entered peers before raising on a malformed enter/exit outcome (#1396)."""

import pytest

from genia import make_global_env, run_source
from genia.utf8 import format_debug

PRELUDE = """log = ref([])
note(x) = ref_update(log, (xs) -> [..xs, x])
peer(n, enter_result, exit_result) = {
  name: n,
  enter: (s) -> { note([n, "enter"])
    enter_result() },
  exit: (s, r) -> { note([n, "exit", r.status, r.phase, r.peer])
    exit_result() }
}
good(n) = peer(n, () -> some(1), () -> some(nil))
"""
NO_PEER = 'none("lifecycle-no-peer")'
ENTERED = '[a, "enter"], [b, "enter"]'
MALFORMED = {"plain": "42", "none": 'none("x")', "err-context": 'err("e", 7)'}


def _log(peers, work="(t) -> 1", run="lifecycle_scope(peers, work)"):
    """Run an inner scope inside an outer one, so a raise is absorbed, and return status and log."""
    source = f"""{PRELUDE}peers = {peers}
work = {work}
outer = lifecycle_scope([], (s) -> {run})
[outer.status, outer.phase, ref_get(log)]"""
    return format_debug(run_source(source, make_global_env([])))


@pytest.mark.parametrize("value", MALFORMED.values(), ids=MALFORMED)
@pytest.mark.parametrize(
    "run", ["lifecycle_scope(peers, work)", "lifecycle_child(s, peers, work)"], ids=["root", "child"])
def test_malformed_enter_unwinds_entered_peers_then_raises(value, run):
    """Earlier peers exit once, told that this peer failed entering; the raise still escapes."""
    peers = f"[good(quote(a)), peer(quote(b), () -> {value}, () -> some(nil)), good(quote(c))]"
    assert _log(peers, run=run) == (
        f"[error, work, [{ENTERED}, [a, \"exit\", error, enter, some(b)]]]")


@pytest.mark.parametrize("value", MALFORMED.values(), ids=MALFORMED)
def test_malformed_exit_finishes_the_unwind_then_raises(value):
    """A malformed exit never skips another entered peer's exit."""
    peers = f"[good(quote(a)), peer(quote(b), () -> some(2), () -> {value})]"
    assert _log(peers) == (
        f"[error, work, [{ENTERED}, [b, \"exit\", ok, work, {NO_PEER}], "
        "[a, \"exit\", error, exit, some(b)]]]")


def test_malformed_exit_keeps_an_earlier_primary_summary():
    """Later exits still see the work failure as primary."""
    peers = "[good(quote(a)), peer(quote(b), () -> some(2), () -> 42)]"
    assert _log(peers, "(t) -> 1 / 0") == (
        f"[error, work, [{ENTERED}, [b, \"exit\", error, work, {NO_PEER}], "
        f"[a, \"exit\", error, work, {NO_PEER}]]]")


def test_first_malformed_outcome_is_the_one_raised():
    """Failures during the unwind never replace the first malformed outcome."""
    for later_exit in ("42", 'err("late", {})', "1 / 0"):
        source = f"""{PRELUDE}lifecycle_scope([peer(quote(a), () -> some(1), () -> {later_exit}),
  peer(quote(b), () -> 42, () -> some(nil))], (t) -> 1)"""
        with pytest.raises(TypeError, match="lifecycle enter for peer 'b'"):
            run_source(source, make_global_env([]))


def test_repeat_element_unwinds_then_raises():
    """The element scope that misbehaves is unwound; no later element is entered."""
    peers = "[good(quote(a)), peer(quote(b), () -> 42, () -> some(nil))]"
    run = "collect(lifecycle_repeat(peers, [1, 2], work))"
    assert _log(peers, run=run) == (
        f"[error, work, [{ENTERED}, [a, \"exit\", error, enter, some(b)]]]")


@pytest.mark.parametrize("phase", ["enter", "exit"])
def test_malformed_message_names_no_host_type(phase):
    """Programs can read the raised text through reason, so it stays host-neutral."""
    results = ("42", "some(nil)") if phase == "enter" else ("some(1)", "42")
    source = f"{PRELUDE}lifecycle_scope([peer(quote(b), () -> {results[0]}, () -> {results[1]})], (t) -> 1)"
    with pytest.raises(TypeError) as failure:
        run_source(source, make_global_env([]))
    assert str(failure.value) == f"lifecycle {phase} for peer 'b' must return some(...) or err(...)"


def test_datastore_session_is_released_after_a_later_malformed_enter():
    """The R32 leak: the session is released and its handle expired when a later peer misbehaves."""
    from genia.datastore import Binding, capabilities, datastore_peer, record
    from genia.lifecycle_runtime import run_lifecycle_scope
    from genia.values import GeniaConfigProvider, GeniaOptionSome, make_none, symbol

    acquired, released, handles = [], [], []
    binding = Binding("fixture", (), lambda keys: acquired.append(1) or object(), released.append)
    store = datastore_peer(symbol("db"), binding, GeniaConfigProvider(()), make_none("nil"))

    def enter_bad(scope):
        """Capture the live handle, then return a malformed outcome."""
        handles.append(scope.context["db"])
        capabilities(handles[0])
        return 42

    bad = record(name=symbol("bad"), enter=enter_bad, exit=lambda s, r: GeniaOptionSome("nil"))
    with pytest.raises(TypeError, match="lifecycle enter for peer 'bad'"):
        run_lifecycle_scope([store, bad], lambda s: 1, lambda fn, args: fn(*args))
    assert acquired == [1] and len(released) == 1
    with pytest.raises(TypeError, match="datastore-expired"):
        capabilities(handles[0])
