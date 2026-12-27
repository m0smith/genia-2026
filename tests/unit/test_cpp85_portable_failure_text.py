"""A failed Cell or Process caches portable error text, never a native exception class name.

R25 contract sections 5 and 6 (docs/design/r25-stateful-runtime-concurrency-contract.md):
the cached text "must not expose a native exception class", and "No raw host exception
detail may cross the boundary". Found by genia-cpp #85, where the two hosts disagreed.
"""

import time

from genia import make_global_env, run_source

WAIT_S = 10


def _wait_until(predicate):
    """Poll `predicate` until it is true or `WAIT_S` passes; return its last value."""
    deadline = time.monotonic() + WAIT_S
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


def _env_with_silent_failure():
    """A root environment whose `boom()` raises an exception that has no message."""
    env = make_global_env([])

    def boom():
        """Raise a host exception whose text is empty."""
        raise ValueError()

    env.set_host("boom", boom, visibility="entry-only")
    return env


def test_a_process_whose_error_has_no_message_caches_its_diagnostic_code():
    """With no message to show, the cached text is the R33 code, not `ValueError`."""
    env = _env_with_silent_failure()
    run_source("p = spawn((msg) -> boom())\nsend(p, 1)", env)
    assert _wait_until(lambda: run_source("process_failed?(p)", env) is True)
    text = run_source("unwrap_or(\"none\", process_error(p))", env)
    assert text == "genia.eval.unclassified"


def test_a_cell_whose_error_has_no_message_caches_its_diagnostic_code():
    """The same rule for a Cell update."""
    env = _env_with_silent_failure()
    run_source("c = cell(0)\ncell_send(c, (_) -> boom())", env)
    assert _wait_until(lambda: run_source("cell_failed?(c)", env) is True)
    text = run_source("unwrap_or(\"none\", cell_error(c))", env)
    assert text == "genia.eval.unclassified"


def test_the_send_error_after_failure_names_no_exception_class():
    """`send` to a failed Process repeats the portable text, not `ZeroDivisionError: ...`."""
    env = make_global_env([])
    run_source("p = spawn((msg) -> 1 / 0)\nsend(p, 1)", env)
    assert _wait_until(lambda: run_source("process_failed?(p)", env) is True)
    try:
        run_source("send(p, 2)", env)
    except RuntimeError as error:
        assert str(error) == "Process has failed: exact division by zero"
    else:
        raise AssertionError("send to a failed process must raise")
