"""keep_some raises on err and keeps each failure's location (R32 contract R6, D3; #1393 E32-3)."""

import pytest

from genia import make_global_env, run_source
from genia.utf8 import format_debug

F = 'f(x) = "b" -> err("boom", {n: 1}) | x -> some(x)\n'


def _error(source):
    """Return the text of the error a program raises."""
    with pytest.raises(Exception) as raised:
        run_source(source, make_global_env([]))
    return str(raised.value)


@pytest.mark.parametrize("stage, message", [
    ("(x) -> 1 / 0", "pipeline stage 2 failed in Explicit bridge mode at collect [<memory>:2]: "
                     "stage received flow; exact division by zero"),
    ("(x) -> 7", "pipeline stage 2 failed in Explicit bridge mode at collect [<memory>:2]: "
                 "stage received flow; keep_some expected stage(item) to return some(...) or none(...), received int"),
])
def test_a_failing_stage_keeps_its_location_and_names_keep_some(stage, message):
    """A stage that raises or returns a non-Option is reported at its pipeline stage."""
    assert _error(f'bad = {stage}\nlines(["a"]) |> keep_some(bad) |> collect') == message


def test_keep_some_else_still_names_itself():
    """The dead-letter helper's own message is unchanged."""
    assert "keep_some_else expected stage(item)" in _error(
        'lines(["a"]) |> keep_some_else((x) -> 7, (d) -> 0) |> collect')


def test_a_failed_flow_fails_lifecycle_work():
    """Inside a scope, the raise fails work, so the scope reports an error."""
    result = run_source(F + 'o = lifecycle_scope([], (s) -> lines(["a", "b"]) |> map(f) |> keep_some |> collect)\n'
                        'p = o.primary_failure\n[o.status, p.phase, p.reason]', make_global_env([]))
    status, phase, reason = result
    assert (format_debug(status), format_debug(phase)) == ("error", "work")
    assert reason.endswith("keep_some expected items to be some(...) or none(...), received err")


def test_a_stage_that_is_not_a_function_names_keep_some():
    """Argument errors from the stage form report the public name."""
    assert "keep_some" in _error('lines(["a"]) |> keep_some(7) |> collect')
    assert "keep_some_else" not in _error('lines(["a"]) |> keep_some(7) |> collect')


def test_a_failing_stage_fails_lifecycle_work():
    """The stage form's raise also fails `work`."""
    result = run_source(F + 'o = lifecycle_scope([], (s) -> lines(["a", "b"]) |> keep_some(f) |> collect)\n'
                        'p = o.primary_failure\n[o.status, p.phase, p.reason]', make_global_env([]))
    status, phase, reason = result
    assert (format_debug(status), format_debug(phase)) == ("error", "work")
    assert reason.endswith("keep_some expected stage(item) to return some(...) or none(...), received err")
