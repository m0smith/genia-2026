"""A failed Cell or Process caches portable error text, never a native exception class name.

R25 contract sections 5 and 6 (docs/design/r25-stateful-runtime-concurrency-contract.md),
as amended on 2026-12-26: the cached text is the R33 message for the same error, copied
verbatim (its code when empty), with no class name or other detail added by the host.
Found by genia-cpp #85, where the two hosts disagreed.
"""

import threading
import time

import pytest

from genia import diagnostics, make_global_env, run_source

WAIT_S = 10


def _wait_until(predicate):
    """Poll `predicate` until it is true or `WAIT_S` passes; return its last value."""
    deadline = time.monotonic() + WAIT_S
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


def _env_raising(make_error):
    """A root environment whose `boom()` raises `make_error()`."""
    env = make_global_env([])

    def boom():
        """Raise the exception the test chose."""
        raise make_error()

    env.set_host("boom", boom, visibility="entry-only")
    return env


def _env_with_silent_failure():
    """A root environment whose `boom()` raises an exception that has no message."""
    return _env_raising(ValueError)


def _process_text(env):
    """Fail a Process with `boom()` and return its cached error text."""
    run_source("p = spawn((msg) -> boom())\nsend(p, 1)", env)
    assert _wait_until(lambda: run_source("process_failed?(p)", env) is True)
    return run_source("unwrap_or(\"none\", process_error(p))", env)


def _cell_text(env):
    """Fail a Cell with `boom()` and return its cached error text."""
    run_source("c = cell(0)\ncell_send(c, (_) -> boom())", env)
    assert _wait_until(lambda: run_source("cell_failed?(c)", env) is True)
    return run_source("unwrap_or(\"none\", cell_error(c))", env)


def _tagged_empty():
    """An empty-message exception carrying a classified R33 code."""
    return diagnostics.tag(ValueError(), "genia.name.undefined", name="ghost")


def test_an_empty_message_with_a_classified_code_caches_that_code():
    """The fallback is the error's own code, not a fixed `genia.eval.unclassified`."""
    assert _process_text(_env_raising(_tagged_empty)) == "genia.name.undefined"
    assert _cell_text(_env_raising(_tagged_empty)) == "genia.name.undefined"


def test_a_host_message_is_kept_exactly_as_at_top_level():
    """Maintainer decision 2026-12-26: the cached text is the message R33 prints for
    the same error at top level. A host function's own message is kept, not hidden."""
    def make_error():
        """A host error whose own message must survive."""
        return ValueError("backend failed")

    expected = diagnostics.build(make_error(), units=diagnostics.SourceUnits()).message
    assert expected == "backend failed"
    assert _process_text(_env_raising(make_error)) == expected
    assert _cell_text(_env_raising(make_error)) == expected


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


def test_every_cell_rejection_carries_the_cached_text():
    """`cell_send`, `cell_get` and `cell_state` on a failed Cell all name the cause."""
    env = make_global_env([])
    run_source("c = cell(0)\ncell_send(c, (_) -> 1 / 0)", env)
    assert _wait_until(lambda: run_source("cell_failed?(c)", env) is True)
    for call in ("cell_send(c, (x) -> x)", "cell_get(c)", "cell_state(c)"):
        try:
            run_source(call, env)
        except RuntimeError as error:
            assert str(error) == "Cell has failed: exact division by zero", call
        else:
            raise AssertionError(f"{call} on a failed cell must raise")


class _Unprintable(Exception):
    """An exception whose text cannot be rendered."""

    def __init__(self, inner=None):
        """Optionally chain to an `inner` exception that `__str__` raises."""
        super().__init__()
        self.inner = inner

    def __str__(self):
        """Raise instead of rendering: `inner` if given, else another `_Unprintable`."""
        raise self.inner if self.inner is not None else _Unprintable(RuntimeError("never"))


def test_a_failing_rendering_uses_the_failure_message():
    """A7: when `str(exc)` raises, the cached text is the failure's message."""
    def make_error():
        """Rendering this error raises a plain RuntimeError."""
        return _Unprintable(RuntimeError("could not render"))

    assert _process_text(_env_raising(make_error)) == "could not render"
    assert _cell_text(_env_raising(make_error)) == "could not render"


def test_a_failure_that_cannot_render_twice_still_completes_the_transition():
    """If the failure's own text raises too, the worker still fails and caches the code."""
    env = _env_raising(_Unprintable)
    assert _process_text(env) == "genia.eval.unclassified"
    assert run_source("process_alive?(p)", env) is False
    env = _env_raising(_Unprintable)
    assert _cell_text(env) == "genia.eval.unclassified"
    assert run_source("cell_status(c)", env) == "failed"


def test_a_whitespace_message_is_copied_verbatim():
    """Verbatim means no stripping: only an empty message falls back to the code."""
    def make_error():
        """A host error whose message is only spaces."""
        return ValueError("  ")

    assert _process_text(_env_raising(make_error)) == "  "
    assert _cell_text(_env_raising(make_error)) == "  "


def test_rendering_that_restarts_the_cell_does_not_fail_the_new_generation():
    """Codex review of e9bc92d0: the text is rendered before the generation check, so an
    error whose __str__ restarts the Cell leaves the restarted Cell ready with no error."""
    env = make_global_env([])
    holder = {}

    class _Restarting(Exception):
        """An error whose rendering restarts the Cell it failed."""

        def __str__(self):
            """Restart the Cell, then render normally."""
            holder["cell"].restart(42)
            return "restarted while rendering"

    def boom():
        """Raise the restarting error."""
        raise _Restarting()

    env.set_host("boom", boom, visibility="entry-only")
    holder["cell"] = run_source("c = cell(0)\nc", env)
    run_source("cell_send(c, (_) -> boom())", env)
    assert _wait_until(lambda: run_source("cell_get(c)", env) == 42)
    time.sleep(0.05)
    assert run_source("cell_status(c)", env) == "ready"
    assert run_source("is_none?(cell_error(c))", env) is True


def test_a_stale_failure_is_discarded_without_rendering():
    """Codex review of 823c7226: a failure from a generation that was already restarted is
    dropped before its text is rendered, so its __str__ cannot touch the new generation."""
    env = make_global_env([])
    holder = {}
    started, release = threading.Event(), threading.Event()

    class _Restarting(Exception):
        """An error whose rendering would restart the Cell."""

        def __str__(self):
            """Restart the Cell to 99; must never run for a stale failure."""
            holder["cell"].restart(99)
            return "rendered"

    def boom():
        """Wait until the Cell has been restarted, then raise."""
        started.set()
        release.wait(WAIT_S)
        raise _Restarting()

    env.set_host("boom", boom, visibility="entry-only")
    holder["cell"] = run_source("c = cell(0)\nc", env)
    run_source("cell_send(c, (_) -> boom())", env)
    assert started.wait(WAIT_S)
    holder["cell"].restart(42)
    release.set()
    assert _wait_until(lambda: not holder["cell"]._in_flight)
    assert run_source("cell_get(c)", env) == 42
    assert run_source("cell_status(c)", env) == "ready"


def test_the_cached_text_is_an_exact_str():
    """Codex review of 823c7226: a str subclass returned by __str__ is copied to a plain
    str, so formatting the cached text later cannot run host code under the lock."""
    calls = []

    class _Sneaky(str):
        """A str whose formatting would call back into host code."""

        def __format__(self, spec):
            """Record that formatting ran host code."""
            calls.append(spec)
            return str.__format__(self, spec)

    class _SneakyError(Exception):
        """An error whose text is a `_Sneaky` str."""

        def __str__(self):
            """Return the str subclass."""
            return _Sneaky("sneaky failure")

    env = _env_raising(_SneakyError)
    assert _cell_text(env) == "sneaky failure"
    text = diagnostics.failure_text(_SneakyError())
    assert type(text) is str
    with pytest.raises(RuntimeError) as raised:
        run_source("cell_get(c)", env)
    assert str(raised.value) == "Cell has failed: sneaky failure"
    assert calls == []
