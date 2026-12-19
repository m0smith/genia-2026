"""Focused tests for the R14 E14-1 lifecycle instance/scope core (issue #621).

Exercises the entry/work/unwind algorithm, the scope lifetime state machine,
and vertical (parent/child) composition locked by
docs/design/r14-composable-lifecycle-contract.md, against
``genia.lifecycle_runtime`` directly with a trivial injected invoker — the
same dependency-injection style already used by
``tests/unit/test_server_lifecycle.py``.
"""

from __future__ import annotations

import pytest

from genia.builtins import make_global_env
from genia.lifecycle_runtime import (
    lookup_lifecycle_context,
    run_lifecycle_child,
    run_lifecycle_element,
    run_lifecycle_scope,
)
from genia.values import (
    GeniaConfigProvider,
    GeniaMap,
    GeniaOptionErr,
    GeniaOptionNone,
    GeniaOptionSome,
    symbol,
)


def _invoke(fn, args):
    """Invoke a lifecycle callback with the runtime's positional argument list."""

    return fn(*args)


def _peer(name, enter, exit_):
    """Build the peer map shape consumed by the lifecycle runtime."""

    return GeniaMap().put("name", symbol(name)).put("enter", enter).put("exit", exit_)


def _ok_enter(value="ctx", calls=None, tag=None):
    """Return an enter callback that records optional order and succeeds."""

    def enter(handle):
        """Expose the configured context value for a peer entry."""

        if calls is not None:
            calls.append(f"{tag}.enter")
        return GeniaOptionSome(value)

    return enter


def _ok_exit(calls=None, tag=None):
    """Return an exit callback that records optional order and succeeds."""

    def exit_(handle, summary):
        """Record exit ordering and accept the supplied summary."""

        if calls is not None:
            calls.append(f"{tag}.exit")
        return GeniaOptionSome("nil")

    return exit_


def _err_enter(reason="enter-fail", calls=None, tag=None):
    """Return an enter callback that records optional order and fails."""

    def enter(handle):
        """Report the configured enter failure reason."""

        if calls is not None:
            calls.append(f"{tag}.enter")
        return GeniaOptionErr(reason, GeniaMap())

    return enter


def _err_exit(reason="exit-fail", calls=None, tag=None):
    """Return an exit callback that records optional order and fails."""

    def exit_(handle, summary):
        """Report the configured exit failure reason."""

        if calls is not None:
            calls.append(f"{tag}.exit")
        return GeniaOptionErr(reason, GeniaMap())

    return exit_


def _failure(result, key):
    """Read one field from a lifecycle result's primary failure map."""

    return result.get("primary_failure").get(key)


# --- success paths -----------------------------------------------------


def test_zero_peers_success_carries_work_result():
    result = run_lifecycle_scope([], lambda handle: 42, _invoke)

    assert result.get("status") == symbol("ok")
    assert result.get("state") == symbol("completed")
    assert result.get("scope") == symbol("root")
    assert result.get("phase") == symbol("exit")
    assert isinstance(result.get("peer"), GeniaOptionNone)
    assert result.get("result") == GeniaOptionSome(42)
    assert isinstance(result.get("primary_failure"), GeniaOptionNone)
    assert result.get("cleanup_failures") == []


def test_single_peer_enters_works_and_exits_in_order():
    calls: list[str] = []
    peers = [_peer("a", _ok_enter(calls=calls, tag="A"), _ok_exit(calls=calls, tag="A"))]

    def work(handle):
        """Record the work phase between entry and unwind."""

        calls.append("work")
        return "done"

    result = run_lifecycle_scope(peers, work, _invoke)

    assert calls == ["A.enter", "work", "A.exit"]
    assert result.get("status") == symbol("ok")
    assert result.get("result") == GeniaOptionSome("done")


def test_two_peers_reverse_unwind_order():
    calls: list[str] = []
    peers = [
        _peer("a", _ok_enter(calls=calls, tag="A"), _ok_exit(calls=calls, tag="A")),
        _peer("b", _ok_enter(calls=calls, tag="B"), _ok_exit(calls=calls, tag="B")),
    ]

    def work(handle):
        """Record the work phase after both peers enter."""

        calls.append("work")

    run_lifecycle_scope(peers, work, _invoke)

    assert calls == ["A.enter", "B.enter", "work", "B.exit", "A.exit"]


# --- enter failures ------------------------------------------------------


def test_enter_failure_on_first_peer_skips_unwind_entirely():
    calls: list[str] = []
    peers = [_peer("a", _err_enter("boom", calls=calls, tag="A"), _ok_exit(calls=calls, tag="A"))]

    result = run_lifecycle_scope(peers, lambda handle: pytest.fail("work must not run"), _invoke)

    assert calls == ["A.enter"]
    assert result.get("status") == symbol("error")
    assert result.get("state") == symbol("failed")
    assert result.get("phase") == symbol("enter")
    assert _failure(result, "peer") == GeniaOptionSome(symbol("a"))
    assert _failure(result, "reason") == "boom"
    assert result.get("cleanup_failures") == []
    assert result.get("result") == GeniaOptionNone("lifecycle-no-result")


def test_enter_failure_on_second_peer_unwinds_only_the_first():
    calls: list[str] = []
    peers = [
        _peer("a", _ok_enter(calls=calls, tag="A"), _ok_exit(calls=calls, tag="A")),
        _peer("b", _err_enter("nope", calls=calls, tag="B"), _ok_exit(calls=calls, tag="B")),
    ]

    result = run_lifecycle_scope(peers, lambda handle: pytest.fail("work must not run"), _invoke)

    assert calls == ["A.enter", "B.enter", "A.exit"]
    assert _failure(result, "peer") == GeniaOptionSome(symbol("b"))
    assert _failure(result, "reason") == "nope"
    assert result.get("cleanup_failures") == []


def test_enter_failure_cleanup_failure_is_appended_not_promoted():
    peers = [
        _peer("a", _ok_enter(), _err_exit("a-exit-broke")),
        _peer("b", _err_enter("b-enter-broke"), _ok_exit()),
    ]

    result = run_lifecycle_scope(peers, lambda handle: pytest.fail("work must not run"), _invoke)

    assert _failure(result, "peer") == GeniaOptionSome(symbol("b"))
    assert _failure(result, "reason") == "b-enter-broke"
    cleanup = result.get("cleanup_failures")
    assert len(cleanup) == 1
    assert cleanup[0].get("peer") == GeniaOptionSome(symbol("a"))
    assert cleanup[0].get("reason") == "a-exit-broke"


# --- work failures ---------------------------------------------------------


def test_work_raising_unwinds_all_entered_peers_and_is_primary():
    calls: list[str] = []
    peers = [_peer("a", _ok_enter(calls=calls, tag="A"), _ok_exit(calls=calls, tag="A"))]

    def work(handle):
        """Raise from work so the scope reports work as the primary failure."""

        raise RuntimeError("boom")

    result = run_lifecycle_scope(peers, work, _invoke)

    assert calls == ["A.enter", "A.exit"]
    assert result.get("status") == symbol("error")
    assert result.get("phase") == symbol("work")
    assert isinstance(_failure(result, "peer"), GeniaOptionNone)
    assert _failure(result, "reason") == "boom"
    assert result.get("result") == GeniaOptionNone("lifecycle-no-result")


# --- exit failures -----------------------------------------------------


def test_single_exit_failure_is_promoted_and_result_is_still_carried():
    peers = [_peer("a", _ok_enter(), _err_exit("a-broke"))]

    result = run_lifecycle_scope(peers, lambda handle: "value", _invoke)

    assert result.get("status") == symbol("error")
    assert result.get("phase") == symbol("exit")
    assert _failure(result, "peer") == GeniaOptionSome(symbol("a"))
    assert _failure(result, "reason") == "a-broke"
    # D1: work succeeded, so its return value is still carried even though
    # the scope's overall outcome is failed due to a later exit failure.
    assert result.get("result") == GeniaOptionSome("value")
    assert result.get("cleanup_failures") == []


def test_two_exit_failures_first_encountered_in_unwind_is_promoted():
    peers = [
        _peer("a", _ok_enter(), _err_exit("a-broke")),
        _peer("b", _ok_enter(), _err_exit("b-broke")),
    ]

    result = run_lifecycle_scope(peers, lambda handle: None, _invoke)

    # Reverse unwind order visits B first, so B's failure is promoted and
    # A's is a cleanup failure.
    assert _failure(result, "peer") == GeniaOptionSome(symbol("b"))
    assert _failure(result, "reason") == "b-broke"
    cleanup = result.get("cleanup_failures")
    assert len(cleanup) == 1
    assert cleanup[0].get("peer") == GeniaOptionSome(symbol("a"))
    assert cleanup[0].get("reason") == "a-broke"


def test_every_entered_peer_exit_runs_exactly_once_despite_earlier_exit_failure():
    calls: list[str] = []
    peers = [
        _peer("a", _ok_enter(calls=calls, tag="A"), _ok_exit(calls=calls, tag="A")),
        _peer("b", _ok_enter(calls=calls, tag="B"), _err_exit("boom", calls=calls, tag="B")),
    ]

    run_lifecycle_scope(peers, lambda handle: None, _invoke)

    assert calls == ["A.enter", "B.enter", "B.exit", "A.exit"]


# --- vertical composition (parent/child/grandchild) ------------------------


def test_child_creation_during_enter_phase_is_rejected_but_distinct_from_expired():
    attempts: dict[str, object] = {}

    def enter(handle):
        """Try illegal child creation while the parent is still entering."""

        try:
            run_lifecycle_child(handle, [], lambda h: None, _invoke)
        except RuntimeError as error:
            attempts["raised"] = True
            attempts["message"] = str(error)
        else:
            attempts["raised"] = False
        return GeniaOptionSome("v")

    peers = [_peer("a", enter, _ok_exit())]

    result = run_lifecycle_scope(peers, lambda handle: None, _invoke)

    # D3: a handle mid-"entering" is still alive (not scope-expired) but is
    # not "active", so lifecycle_child must still reject it, with a distinct
    # message from the scope-expired identifier.
    assert attempts["raised"] is True
    assert "lifecycle-scope-expired" not in attempts["message"]
    assert result.get("status") == symbol("ok")


def test_child_completes_and_returns_result_to_parent_without_raising():
    def work(handle):
        """Run a child scope and return its result map to the parent."""

        child_result = run_lifecycle_child(handle, [], lambda h: "child-value", _invoke)
        return child_result

    result = run_lifecycle_scope([], work, _invoke)

    child_result = result.get("result").value
    assert child_result.get("status") == symbol("ok")
    assert child_result.get("scope") == symbol("child")
    assert child_result.get("result") == GeniaOptionSome("child-value")


def test_child_failure_does_not_implicitly_fail_parent():
    def child_work(handle):
        """Fail inside the child scope without escaping to the parent."""

        raise RuntimeError("child broke")

    def work(handle):
        """Observe the child failure and complete the parent successfully."""

        child_result = run_lifecycle_child(handle, [], child_work, _invoke)
        assert child_result.get("status") == symbol("error")
        return "parent survived"

    result = run_lifecycle_scope([], work, _invoke)

    assert result.get("status") == symbol("ok")
    assert result.get("result") == GeniaOptionSome("parent survived")


def test_grandchild_nesting_two_levels_beyond_parent():
    def work(handle):
        """Run a child that in turn runs a grandchild scope."""

        def child_work(child_handle):
            """Return the grandchild's successful value to the parent work."""

            grandchild = run_lifecycle_child(child_handle, [], lambda gh: "leaf", _invoke)
            return grandchild.get("result").value

        child_result = run_lifecycle_child(handle, [], child_work, _invoke)
        return child_result.get("result").value

    result = run_lifecycle_scope([], work, _invoke)

    assert result.get("result") == GeniaOptionSome("leaf")


def test_context_read_through_from_child_to_parent():
    def enter(handle):
        """Expose parent context for child read-through."""

        return GeniaOptionSome("parent-value")

    peers = [_peer("cfg", enter, _ok_exit())]

    def work(handle):
        """Run a child scope that looks up the parent peer context."""

        def child_work(child_handle):
            """Read the parent scope context from the child handle."""

            return lookup_lifecycle_context(child_handle, symbol("cfg"))

        child_result = run_lifecycle_child(handle, [], child_work, _invoke)
        return child_result.get("result").value

    result = run_lifecycle_scope(peers, work, _invoke)

    assert result.get("result") == GeniaOptionSome(GeniaOptionSome("parent-value"))


def test_context_lookup_absent_name_returns_none():
    def work(handle):
        """Look up a missing context name during work."""

        return lookup_lifecycle_context(handle, symbol("missing"))

    result = run_lifecycle_scope([], work, _invoke)

    assert result.get("result") == GeniaOptionSome(GeniaOptionNone("lifecycle-context-absent"))


def test_context_not_visible_to_an_earlier_peer_only_to_later_ones_and_work():
    seen_by_a = {}

    def enter_a(handle):
        """Record that peer A cannot see peer B before B enters."""

        seen_by_a["b"] = lookup_lifecycle_context(handle, symbol("b"))
        return GeniaOptionSome("a-value")

    def enter_b(handle):
        """Expose peer B context after peer A has already entered."""

        return GeniaOptionSome("b-value")

    peers = [_peer("a", enter_a, _ok_exit()), _peer("b", enter_b, _ok_exit())]

    def work(handle):
        """Read peer B context after all peers have entered."""

        return lookup_lifecycle_context(handle, symbol("b"))

    result = run_lifecycle_scope(peers, work, _invoke)

    assert isinstance(seen_by_a["b"], GeniaOptionNone)
    assert result.get("result") == GeniaOptionSome(GeniaOptionSome("b-value"))


# --- non-shadowing / construction-time misuse -----------------------------


def test_duplicate_peer_name_in_one_list_is_rejected_before_any_enter():
    calls: list[str] = []
    peers = [
        _peer("x", _ok_enter(calls=calls, tag="X1"), _ok_exit()),
        _peer("x", _ok_enter(calls=calls, tag="X2"), _ok_exit()),
    ]

    with pytest.raises(TypeError):
        run_lifecycle_scope(peers, lambda handle: None, _invoke)
    assert calls == []


def test_child_peer_name_cannot_shadow_ancestor_context():
    peers = [_peer("x", _ok_enter(), _ok_exit())]

    def work(handle):
        """Attempt to attach a child peer that shadows ancestor context."""

        child_peers = [_peer("x", _ok_enter(), _ok_exit())]
        run_lifecycle_child(handle, child_peers, lambda h: None, _invoke)
        return "unreachable"

    # The shadowing TypeError is raised synchronously inside the parent's own
    # `work` callable, so — exactly like any other exception a work callable
    # raises — it is normalized into the *parent's own* work-phase primary
    # failure rather than escaping as a raw Python exception (matching "the
    # only way work causes a lifecycle failure is by raising").
    result = run_lifecycle_scope(peers, work, _invoke)

    assert result.get("status") == symbol("error")
    assert result.get("phase") == symbol("work")
    assert "shadows context" in _failure(result, "reason")


# --- misuse / malformed shapes ---------------------------------------------


def test_peer_missing_required_field_is_rejected():
    malformed = GeniaMap().put("name", symbol("x")).put("enter", _ok_enter())

    with pytest.raises(TypeError):
        run_lifecycle_scope([malformed], lambda handle: None, _invoke)


def test_enter_must_return_some_or_err():
    def bad_enter(handle):
        """Return a malformed non-Outcome enter value."""

        return "not-an-outcome"

    peers = [_peer("x", bad_enter, _ok_exit())]

    failure = run_lifecycle_scope(peers, lambda handle: None, _invoke).get("primary_failure")
    assert failure.get("reason") == "lifecycle-malformed-outcome"
    assert failure.get("context").get("cause") == symbol("not_outcome")


def test_exit_must_return_some_or_err():
    def bad_exit(handle, summary):
        """Return a malformed non-Outcome exit value."""

        return "not-an-outcome"

    peers = [_peer("x", _ok_enter(), bad_exit)]

    failure = run_lifecycle_scope(peers, lambda handle: None, _invoke).get("primary_failure")
    assert failure.get("reason") == "lifecycle-malformed-outcome"
    assert failure.get("context").get("cause") == symbol("not_outcome")


def test_err_context_must_be_a_map_when_present():
    def enter_bad_context(handle):
        """Return err context with the wrong runtime shape."""

        return GeniaOptionErr("boom", "not-a-map")

    peers = [_peer("x", enter_bad_context, _ok_exit())]

    failure = run_lifecycle_scope(peers, lambda handle: None, _invoke).get("primary_failure")
    assert failure.get("reason") == "lifecycle-malformed-outcome"
    assert failure.get("context").get("cause") == symbol("context_not_map")


# --- scope-expired handle misuse -------------------------------------------


def test_stale_handle_after_completion_raises_on_context_lookup():
    captured = {}

    def work(handle):
        """Capture a handle that will become stale after scope completion."""

        captured["handle"] = handle
        return "ok"

    run_lifecycle_scope([], work, _invoke)

    with pytest.raises(RuntimeError, match="lifecycle-scope-expired"):
        lookup_lifecycle_context(captured["handle"], symbol("anything"))


def test_stale_handle_after_completion_cannot_create_a_child():
    captured = {}

    def work(handle):
        """Capture a completed root handle for later child-creation misuse."""

        captured["handle"] = handle
        return "ok"

    run_lifecycle_scope([], work, _invoke)

    with pytest.raises(RuntimeError):
        run_lifecycle_child(captured["handle"], [], lambda h: None, _invoke)


# --- three-peer breadth (issue #692: E14-2 peer attachment) ----------------
#
# _run_scope's enter/work/unwind loops already iterate an arbitrary-length
# peer list generically (see src/genia/lifecycle_runtime.py); the two-peer
# tests above already prove the algorithm's shape. These tests prove the
# same contract-defined algorithm (docs/design/r14-composable-lifecycle-
# contract.md, "Horizontal composition" + "Partial-entry / failure matrix")
# holds at N=3, plus explicit peer-isolation and attachment-vs-ancestry
# proofs issue #692 calls for.


def test_three_peers_enter_order_and_reverse_unwind_order():
    calls: list[str] = []
    peers = [
        _peer("a", _ok_enter(calls=calls, tag="A"), _ok_exit(calls=calls, tag="A")),
        _peer("b", _ok_enter(calls=calls, tag="B"), _ok_exit(calls=calls, tag="B")),
        _peer("c", _ok_enter(calls=calls, tag="C"), _ok_exit(calls=calls, tag="C")),
    ]

    def work(handle):
        """Record work after all three peers enter."""

        calls.append("work")

    result = run_lifecycle_scope(peers, work, _invoke)

    assert calls == ["A.enter", "B.enter", "C.enter", "work", "C.exit", "B.exit", "A.exit"]
    assert result.get("status") == symbol("ok")
    assert result.get("cleanup_failures") == []


def test_three_peer_context_visible_only_to_later_peers_and_work():
    seen: dict[str, object] = {}

    def enter_a(handle):
        """Record peer A visibility before later peers enter."""

        seen["a_sees_b"] = lookup_lifecycle_context(handle, symbol("b"))
        seen["a_sees_c"] = lookup_lifecycle_context(handle, symbol("c"))
        return GeniaOptionSome("a-value")

    def enter_b(handle):
        """Record peer B visibility after A and before C."""

        seen["b_sees_a"] = lookup_lifecycle_context(handle, symbol("a"))
        seen["b_sees_c"] = lookup_lifecycle_context(handle, symbol("c"))
        return GeniaOptionSome("b-value")

    def enter_c(handle):
        """Record peer C visibility after both earlier peers."""

        seen["c_sees_a"] = lookup_lifecycle_context(handle, symbol("a"))
        seen["c_sees_b"] = lookup_lifecycle_context(handle, symbol("b"))
        return GeniaOptionSome("c-value")

    peers = [
        _peer("a", enter_a, _ok_exit()),
        _peer("b", enter_b, _ok_exit()),
        _peer("c", enter_c, _ok_exit()),
    ]

    result = run_lifecycle_scope(peers, lambda handle: "done", _invoke)

    # An earlier peer never sees a later peer's context (not yet entered).
    assert isinstance(seen["a_sees_b"], GeniaOptionNone)
    assert isinstance(seen["a_sees_c"], GeniaOptionNone)
    # A later peer sees every already-entered earlier peer's context.
    assert seen["b_sees_a"] == GeniaOptionSome("a-value")
    assert isinstance(seen["b_sees_c"], GeniaOptionNone)
    assert seen["c_sees_a"] == GeniaOptionSome("a-value")
    assert seen["c_sees_b"] == GeniaOptionSome("b-value")
    assert result.get("status") == symbol("ok")


def test_three_peers_entry_failure_at_first_skips_unwind_entirely():
    calls: list[str] = []
    peers = [
        _peer("a", _err_enter("a-boom", calls=calls, tag="A"), _ok_exit(calls=calls, tag="A")),
        _peer("b", _ok_enter(calls=calls, tag="B"), _ok_exit(calls=calls, tag="B")),
        _peer("c", _ok_enter(calls=calls, tag="C"), _ok_exit(calls=calls, tag="C")),
    ]

    result = run_lifecycle_scope(peers, lambda handle: pytest.fail("work must not run"), _invoke)

    assert calls == ["A.enter"]
    assert _failure(result, "peer") == GeniaOptionSome(symbol("a"))
    assert result.get("cleanup_failures") == []


def test_three_peers_entry_failure_at_middle_unwinds_only_entered_before_it():
    calls: list[str] = []
    peers = [
        _peer("a", _ok_enter(calls=calls, tag="A"), _ok_exit(calls=calls, tag="A")),
        _peer("b", _err_enter("b-boom", calls=calls, tag="B"), _ok_exit(calls=calls, tag="B")),
        _peer("c", _ok_enter(calls=calls, tag="C"), _ok_exit(calls=calls, tag="C")),
    ]

    result = run_lifecycle_scope(peers, lambda handle: pytest.fail("work must not run"), _invoke)

    assert calls == ["A.enter", "B.enter", "A.exit"]
    assert "C.enter" not in calls
    assert _failure(result, "peer") == GeniaOptionSome(symbol("b"))
    assert result.get("cleanup_failures") == []


def test_three_peers_entry_failure_at_last_unwinds_both_prior_in_reverse():
    calls: list[str] = []
    peers = [
        _peer("a", _ok_enter(calls=calls, tag="A"), _ok_exit(calls=calls, tag="A")),
        _peer("b", _ok_enter(calls=calls, tag="B"), _ok_exit(calls=calls, tag="B")),
        _peer("c", _err_enter("c-boom", calls=calls, tag="C"), _ok_exit(calls=calls, tag="C")),
    ]

    result = run_lifecycle_scope(peers, lambda handle: pytest.fail("work must not run"), _invoke)

    assert calls == ["A.enter", "B.enter", "C.enter", "B.exit", "A.exit"]
    assert _failure(result, "peer") == GeniaOptionSome(symbol("c"))
    assert result.get("cleanup_failures") == []


def test_three_peers_two_exit_failures_promoted_and_appended_in_reverse_call_order():
    peers = [
        _peer("a", _ok_enter(), _err_exit("a-broke")),
        _peer("b", _ok_enter(), _ok_exit()),
        _peer("c", _ok_enter(), _err_exit("c-broke")),
    ]

    result = run_lifecycle_scope(peers, lambda handle: None, _invoke)

    # Reverse unwind order is C, B, A. C fails first and is promoted; B
    # succeeds (no failure recorded, but its exit still ran); A fails second
    # and is appended — proving a non-failing peer sandwiched between two
    # failing peers does not disturb promotion/append ordering.
    assert _failure(result, "peer") == GeniaOptionSome(symbol("c"))
    assert _failure(result, "reason") == "c-broke"
    cleanup = result.get("cleanup_failures")
    assert len(cleanup) == 1
    assert cleanup[0].get("peer") == GeniaOptionSome(symbol("a"))
    assert cleanup[0].get("reason") == "a-broke"


def test_exit_primary_summary_never_carries_peer_context_for_any_peer():
    seen_summaries: list[tuple[str, list[str]]] = []

    def make_exit(tag):
        """Build an exit callback that records the primary-summary keys."""

        def exit_(handle, summary):
            """Capture summary keys without mutating the summary."""

            seen_summaries.append((tag, sorted(key for key, _value in summary.items())))
            return GeniaOptionSome("nil")

        return exit_

    peers = [
        _peer("a", _ok_enter(value="secret-a"), make_exit("A")),
        _peer("b", _ok_enter(value="secret-b"), make_exit("B")),
        _peer("c", _ok_enter(value="secret-c"), make_exit("C")),
    ]

    run_lifecycle_scope(peers, lambda handle: None, _invoke)

    assert [tag for tag, _keys in seen_summaries] == ["C", "B", "A"]
    for _tag, keys in seen_summaries:
        # Exactly {status, phase, peer} — never "context" or another peer's
        # exposed value under any key.
        assert keys == ["peer", "phase", "status"]


def test_peer_cannot_mutate_another_peers_exposed_context():
    def enter_a(handle):
        """Expose a persistent map as peer A's context."""

        return GeniaOptionSome(GeniaMap().put("count", 1))

    def enter_b(handle):
        """Derive a changed copy of peer A context without mutating A."""

        a_ctx = lookup_lifecycle_context(handle, symbol("a")).value
        # GeniaMap.put is persistent: it returns a new map and never mutates
        # the map already stored as peer "a"'s exposed context. B can derive
        # its own value from A's context but cannot write back into it.
        mutated = a_ctx.put("count", 999)
        return GeniaOptionSome(mutated)

    peers = [_peer("a", enter_a, _ok_exit()), _peer("b", enter_b, _ok_exit())]

    def work(handle):
        """Read peer A context after peer B has derived its own copy."""

        return lookup_lifecycle_context(handle, symbol("a")).value.get("count")

    result = run_lifecycle_scope(peers, work, _invoke)

    # A's own exposed context is untouched by B's derived "mutated" copy.
    assert result.get("result") == GeniaOptionSome(1)


def test_three_peer_child_attachment_order_independent_of_ancestor_depth():
    calls: list[str] = []

    parent_peers = [
        _peer("root_cfg", _ok_enter(calls=calls, tag="ROOT"), _ok_exit(calls=calls, tag="ROOT")),
    ]

    def work(handle):
        """Attach a three-peer child scope under a parent peer."""

        child_peers = [
            _peer("a", _ok_enter(calls=calls, tag="A"), _ok_exit(calls=calls, tag="A")),
            _peer("b", _ok_enter(calls=calls, tag="B"), _ok_exit(calls=calls, tag="B")),
            _peer("c", _ok_enter(calls=calls, tag="C"), _ok_exit(calls=calls, tag="C")),
        ]
        return run_lifecycle_child(handle, child_peers, lambda h: None, _invoke)

    result = run_lifecycle_scope(parent_peers, work, _invoke)

    # The child's own three-peer attachment/unwind order is exactly A,B,C /
    # C,B,A regardless of the one root ancestor peer surrounding it —
    # attachment order is a per-scope-operation property, not derived from
    # position in an ancestor chain.
    assert calls == [
        "ROOT.enter",
        "A.enter",
        "B.enter",
        "C.enter",
        "C.exit",
        "B.exit",
        "A.exit",
        "ROOT.exit",
    ]
    child_result = result.get("result").value
    assert child_result.get("scope") == symbol("child")
    assert child_result.get("status") == symbol("ok")


# --- element scopes (issue #693: E14-3 repeated element-scoped execution) --
#
# run_lifecycle_element(peers, element, index, work, invoke) runs one fresh
# "element" scope through the same unchanged entry/work/unwind algorithm
# exercised above, with the two reserved context names populated before any
# attached peer's own enter runs. These tests exercise it directly, with no
# Flow/List dispatch involved (that lives in genia.builtins and is covered
# by tests/unit/test_lifecycle_repeat.py); this file stays List/Flow-free,
# matching the peer-composition core's own scope.


def test_element_scope_is_tagged_element_and_carries_reserved_context():
    def work(handle):
        """Read the reserved element and index context entries."""

        elem = lookup_lifecycle_context(handle, symbol("element"))
        idx = lookup_lifecycle_context(handle, symbol("index"))
        return [elem, idx]

    result = run_lifecycle_element([], "row-A", 1, work, _invoke)

    assert result.get("scope") == symbol("element")
    assert result.get("status") == symbol("ok")
    elem, idx = result.get("result").value
    assert elem == GeniaOptionSome("row-A")
    assert idx == GeniaOptionSome(1)


def test_element_scope_reserved_context_visible_inside_a_peers_own_enter():
    seen = {}

    def enter(handle):
        """Read reserved element context during peer entry."""

        seen["element"] = lookup_lifecycle_context(handle, symbol("element"))
        seen["index"] = lookup_lifecycle_context(handle, symbol("index"))
        return GeniaOptionSome("ctx")

    peers = [_peer("diagnostics", enter, _ok_exit())]

    run_lifecycle_element(peers, "row-B", 3, lambda handle: None, _invoke)

    assert seen["element"] == GeniaOptionSome("row-B")
    assert seen["index"] == GeniaOptionSome(3)


def test_element_scope_peer_named_element_is_rejected_before_any_enter():
    calls: list[str] = []
    peers = [_peer("element", _ok_enter(calls=calls, tag="X"), _ok_exit(calls=calls, tag="X"))]

    with pytest.raises(TypeError):
        run_lifecycle_element(peers, "row", 1, lambda handle: None, _invoke)
    assert calls == []


def test_element_scope_peer_named_index_is_rejected_before_any_enter():
    calls: list[str] = []
    peers = [_peer("index", _ok_enter(calls=calls, tag="X"), _ok_exit(calls=calls, tag="X"))]

    with pytest.raises(TypeError):
        run_lifecycle_element(peers, "row", 1, lambda handle: None, _invoke)
    assert calls == []


def test_element_scope_two_peers_enter_and_reverse_unwind_order():
    calls: list[str] = []
    peers = [
        _peer("a", _ok_enter(calls=calls, tag="A"), _ok_exit(calls=calls, tag="A")),
        _peer("b", _ok_enter(calls=calls, tag="B"), _ok_exit(calls=calls, tag="B")),
    ]

    def work(handle):
        """Record element-scope work between entry and unwind."""

        calls.append("work")

    run_lifecycle_element(peers, "row", 1, work, _invoke)

    assert calls == ["A.enter", "B.enter", "work", "B.exit", "A.exit"]


def test_element_scope_has_no_parent_and_does_not_leak_across_independent_calls():
    def enter_first(handle):
        """Expose context only in the first independent element scope."""

        return GeniaOptionSome("only-in-first")

    first_peers = [_peer("only_first", enter_first, _ok_exit())]

    def work_second(handle):
        """Try to read first-scope context from a second element scope."""

        return lookup_lifecycle_context(handle, symbol("only_first"))

    run_lifecycle_element(first_peers, "row-1", 1, lambda handle: None, _invoke)
    second_result = run_lifecycle_element([], "row-2", 2, work_second, _invoke)

    assert second_result.get("result") == GeniaOptionSome(GeniaOptionNone("lifecycle-context-absent"))


def test_element_scope_work_failure_produces_element_scoped_result():
    def work(handle):
        """Raise from element work so the element result records the failure."""

        raise RuntimeError("row broke")

    result = run_lifecycle_element([], "row", 1, work, _invoke)

    assert result.get("scope") == symbol("element")
    assert result.get("status") == symbol("error")
    assert result.get("phase") == symbol("work")
    assert _failure(result, "reason") == "row broke"


def test_element_scope_stale_handle_after_completion_raises_on_context_lookup():
    captured = {}

    def work(handle):
        """Capture a completed element handle for stale-handle assertions."""

        captured["handle"] = handle
        return "ok"

    run_lifecycle_element([], "row", 1, work, _invoke)

    with pytest.raises(RuntimeError, match="lifecycle-scope-expired"):
        lookup_lifecycle_context(captured["handle"], symbol("element"))


def test_element_scope_supports_a_nested_lifecycle_child():
    def work(handle):
        """Run a child scope from inside an element scope."""

        child_result = run_lifecycle_child(handle, [], lambda h: "child-of-element", _invoke)
        return child_result.get("result").value

    result = run_lifecycle_element([], "row", 1, work, _invoke)

    assert result.get("result") == GeniaOptionSome("child-of-element")


# --- lifecycle_config binding (issue #694: E14-4 provider binding) ---------
#
# lifecycle_config(provider) is a pure factory in genia.builtins, not
# genia.lifecycle_runtime -- it produces an ordinary {name, enter, exit}
# peer map that flows through the unchanged _run_scope/_validate_peers
# machinery exercised above. These tests fetch the real builtin via
# make_global_env() and feed the peer it returns into
# run_lifecycle_scope/run_lifecycle_child/run_lifecycle_element directly,
# exercising both the real builtin and the real unchanged algorithm
# together with the file's existing trivial injected invoker.


def _lifecycle_config():
    """Return the real lifecycle_config builtin from a fresh global environment."""

    return make_global_env().get("lifecycle_config")


def _provider(snapshot=None):
    """Build a GeniaConfigProvider with a deterministic snapshot."""

    return GeniaConfigProvider((snapshot or {"KEY": "value"},))


def test_lifecycle_config_returns_a_closed_peer_map_named_config():
    peer = _lifecycle_config()(_provider())

    assert isinstance(peer, GeniaMap)
    assert peer.get("name") == symbol("config")
    assert callable(peer.get("enter"))
    assert callable(peer.get("exit"))


def test_lifecycle_config_rejects_non_provider_arguments():
    lifecycle_config = _lifecycle_config()
    for bad in (GeniaMap(), "not-a-provider", None, GeniaOptionSome(_provider())):
        with pytest.raises(TypeError):
            lifecycle_config(bad)


def test_lifecycle_config_exposes_the_exact_provider_object_via_context():
    provider = _provider()
    peer = _lifecycle_config()(provider)

    def work(handle):
        """Read the config provider bound by lifecycle_config."""

        return lookup_lifecycle_context(handle, symbol("config"))

    result = run_lifecycle_scope([peer], work, _invoke)

    exposed = result.get("result").value
    assert isinstance(exposed, GeniaOptionSome)
    assert exposed.value is provider


def test_lifecycle_config_visible_to_grandchild():
    provider = _provider()
    peer = _lifecycle_config()(provider)

    def work(handle):
        """Run nested child scopes that read the inherited config provider."""

        def child_work(child_handle):
            """Run a grandchild scope from the child handle."""

            def grandchild_work(gh):
                """Read config context from the grandchild handle."""

                return lookup_lifecycle_context(gh, symbol("config"))

            grandchild = run_lifecycle_child(child_handle, [], grandchild_work, _invoke)
            return grandchild.get("result").value

        child_result = run_lifecycle_child(handle, [], child_work, _invoke)
        return child_result.get("result").value

    result = run_lifecycle_scope([peer], work, _invoke)

    exposed = result.get("result").value
    assert exposed.value is provider


def test_lifecycle_config_second_attempt_in_same_list_is_rejected():
    provider = _provider()
    lifecycle_config = _lifecycle_config()
    peers = [lifecycle_config(provider), lifecycle_config(provider)]

    with pytest.raises(TypeError):
        run_lifecycle_scope(peers, lambda h: None, _invoke)


def test_lifecycle_config_second_attempt_in_child_scope_is_rejected():
    provider = _provider()
    lifecycle_config = _lifecycle_config()
    root_peer = lifecycle_config(provider)

    def work(handle):
        """Try to bind config again in a child scope."""

        child_peer = lifecycle_config(provider)
        run_lifecycle_child(handle, [child_peer], lambda h: None, _invoke)
        return "unreachable"

    result = run_lifecycle_scope([root_peer], work, _invoke)

    # As with any other exception a work callable raises (see the earlier
    # ancestor-shadowing test), this is normalized into the parent's own
    # work-phase primary failure rather than escaping raw.
    assert result.get("status") == symbol("error")
    assert result.get("phase") == symbol("work")
    assert "shadows context" in _failure(result, "reason")


def test_lifecycle_config_sibling_scope_trees_may_each_bind_their_own():
    provider_a = _provider({"A": "1"})
    provider_b = _provider({"B": "2"})
    lifecycle_config = _lifecycle_config()

    def work(handle):
        """Read whichever config provider the current sibling scope bound."""

        return lookup_lifecycle_context(handle, symbol("config"))

    result_a = run_lifecycle_scope([lifecycle_config(provider_a)], work, _invoke)
    result_b = run_lifecycle_scope([lifecycle_config(provider_b)], work, _invoke)

    assert result_a.get("result").value.value is provider_a
    assert result_b.get("result").value.value is provider_b


def test_lifecycle_config_works_inside_an_element_scope_with_no_ancestor_chain():
    provider = _provider()
    peer = _lifecycle_config()(provider)

    def work(handle):
        """Read config context from an isolated element scope."""

        return lookup_lifecycle_context(handle, symbol("config"))

    result = run_lifecycle_element([peer], "row", 1, work, _invoke)

    exposed = result.get("result").value
    assert exposed.value is provider


def test_lifecycle_config_missing_binding_returns_context_absent():
    result = run_lifecycle_scope(
        [], lambda h: lookup_lifecycle_context(h, symbol("config")), _invoke
    )

    assert result.get("result") == GeniaOptionSome(GeniaOptionNone("lifecycle-context-absent"))


def test_lifecycle_config_composes_with_at_least_two_other_peers():
    provider = _provider()
    calls: list[str] = []
    lifecycle_config = _lifecycle_config()
    peers = [
        lifecycle_config(provider),
        _peer("metrics", _ok_enter(calls=calls, tag="METRICS"), _ok_exit(calls=calls, tag="METRICS")),
        _peer("diagnostics", _ok_enter(calls=calls, tag="DIAG"), _ok_exit(calls=calls, tag="DIAG")),
    ]

    def work(handle):
        """Record work and read config after ordinary peers have entered."""

        calls.append("work")
        return lookup_lifecycle_context(handle, symbol("config"))

    result = run_lifecycle_scope(peers, work, _invoke)

    assert calls == ["METRICS.enter", "DIAG.enter", "work", "DIAG.exit", "METRICS.exit"]
    assert result.get("result").value.value is provider
