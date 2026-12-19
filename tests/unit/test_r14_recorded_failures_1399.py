"""Lifecycle scopes record every failure, with its message as the reason (#1399)."""

import pytest

from genia import make_global_env, run_source
from genia.lifecycle_runtime import run_lifecycle_scope
from genia.datastore import record
from genia.utf8 import format_debug
from genia.values import GeniaConfigProvider, GeniaOptionSome, GeniaSymbol, symbol

SECRET = "SYNTHETIC-FIXTURE-1399"


class Unreadable(Exception):
    """A host fault whose message cannot be read."""

    def __str__(self):
        """Fail, as a broken host exception can."""
        raise RuntimeError("no message")


class Carrier(Exception):
    """A host exception that carries its own reason and context."""

    reason = "carried"
    context = {"carried": True}


def _raiser(error):
    """Return a callback that raises `error` whatever it receives."""
    def run(*_):
        """Raise the prepared error."""
        raise error
    return run


def _host_scope(phase, error):
    """Fail one phase of peer b between good peers a and c; return the result and the exit order."""
    exits = []

    def peer(name, enter=None, leave=None):
        """Build a peer that records its exit before any failure."""
        def finish(scope, summary):
            """Record the exit, then run the requested failure."""
            exits.append(name)
            return leave(scope, summary) if leave else GeniaOptionSome("nil")
        return record(name=symbol(name), enter=enter or (lambda scope: GeniaOptionSome(1)), exit=finish)

    bad = peer("b", **({"enter": _raiser(error)} if phase == "enter" else
                       {"leave": _raiser(error)} if phase == "exit" else {}))
    work = _raiser(error) if phase == "work" else lambda scope: 1
    return run_lifecycle_scope([peer("a"), bad, peer("c")], work, lambda fn, args: fn(*args)), exits


@pytest.mark.parametrize("phase", ["enter", "work", "exit"])
@pytest.mark.parametrize("error, reason", [
    (Unreadable(), "lifecycle-failure"), (ValueError(""), "lifecycle-failure"),
    (ValueError("  kept\n"), "  kept\n"), (Carrier("the message"), "the message"),
], ids=["unreadable", "empty", "whitespace", "carrier"])
def test_every_phase_records_the_message_and_finishes_the_unwind(phase, error, reason):
    """The reason is the message, or a fixed identifier; the context is always empty."""
    result, exits = _host_scope(phase, error)
    failure = result.get("primary_failure")
    assert (failure.get("reason"), format_debug(failure.get("context"))) == (reason, "{}")
    assert format_debug(failure.get("phase")) == phase
    assert exits == (["a"] if phase == "enter" else ["c", "b", "a"])


@pytest.mark.parametrize("enter, leave", [("CARRIER", "some(nil)"), ("some(1)", "CARRIER"),
                                          ('err("e", CARRIER)', "some(nil)"), ('err(CARRIER, 7)', "some(nil)")])
def test_a_protected_malformed_outcome_never_appears(enter, leave):
    """Neither the returned value nor a malformed err's parts are recorded."""
    env = make_global_env([])
    env.set_host("CARRIER", GeniaConfigProvider(({"K": SECRET},)).protect(SECRET, GeniaSymbol("api")),
                 visibility="entry-only")
    source = f"lifecycle_scope([{{name: quote(b), enter: (s) -> {enter}, exit: (s, r) -> {leave}}}], (t) -> 1)"
    shown = format_debug(run_source(source, env))
    assert "lifecycle-malformed-outcome" in shown
    assert SECRET not in shown and "protected" not in shown


def test_a_protected_argument_stays_protected_in_a_recorded_raise():
    """An unmatched call names its arguments, but a protected one only by its marker."""
    env = make_global_env([])
    env.set_host("CARRIER", GeniaConfigProvider(({"K": SECRET},)).protect(SECRET, GeniaSymbol("api")),
                 visibility="entry-only")
    shown = format_debug(run_source("g(1) = 1\nlifecycle_scope([], (s) -> g(CARRIER))", env))
    assert "<protected>" in shown and SECRET not in shown


def test_an_unpulled_flow_belongs_to_its_consumer():
    """Only a raise during the callback is recorded."""
    env = make_global_env([])
    lazy = run_source("lifecycle_scope([], (s) -> lines([\"x\"]) |> map((v) -> 1 / 0))", env)
    pulled = run_source("lifecycle_scope([], (s) -> lines([\"x\"]) |> map((v) -> 1 / 0) |> collect)", env)
    assert [format_debug(r.get("status")) for r in (lazy, pulled)] == ["ok", "error"]


def test_misuse_before_entry_still_raises():
    """Invalid peers are refused before anything enters."""
    with pytest.raises(TypeError, match="expected a list of lifecycle definitions"):
        run_source("lifecycle_scope(1, (s) -> 1)", make_global_env([]))
