"""A failing tail-position pipeline stage reports the same text as a non-tail one (#1404)."""

import tracemalloc

import pytest

from genia import make_global_env, run_source
from genia.errors import GeniaQuietBrokenPipe
from genia.values import GeniaConfigProvider, GeniaSymbol

PRELUDE = "d(x) = x / 0\nid(x) = x\n"
STAGES = ["5 |> d", "5 |> id |> d", '5 |> split(",")', "[1, 0] |> map(d)", "5 |> absent_xyz", "some(5) |> d"]
SECRET = "SYNTHETIC-FIXTURE-1404"


def _message(source, env=None):
    """Return the text of the error the program raises."""
    with pytest.raises(Exception) as failure:
        run_source(PRELUDE + source, env or make_global_env([]))
    return str(failure.value)


@pytest.mark.parametrize("stage", STAGES)
def test_tail_and_non_tail_positions_report_the_same_text(stage):
    """Position must not change the diagnostic."""
    tail = _message(f"f() = {stage}\nf()")
    assert tail.startswith("pipeline stage ")
    assert tail == _message(f"f() = [{stage}]\nf()")


def test_the_stage_text_reaches_a_lifecycle_failure():
    """A recorded failure carries the text as it reaches the scope's callback."""
    source = "f() = 5 |> d\no = lifecycle_scope([], (s) -> f())\np = o.primary_failure\np.reason"
    assert run_source(PRELUDE + source, make_global_env([])).startswith("pipeline stage 1 failed in Value mode at d ")


def test_a_stage_that_finished_is_not_blamed_for_a_later_failure():
    """Only a stage still running when the failure happens is reported."""
    assert _message("g() = { 5 |> id\n  1 / 0 }\ng()") == "exact division by zero"


def test_the_original_exception_type_and_cause_survive():
    """Wrapping keeps the class and chains the original."""
    with pytest.raises(TypeError) as failure:
        run_source('f() = 5 |> split(",")\nf()', make_global_env([]))
    assert str(failure.value.__cause__) == "split expected a string, received int"


def test_a_preserved_error_stays_as_it_is():
    """An error marked to keep its own text gains no stage text in tail position either."""
    tail = _message('f() = 5 |> select(["a"])\nf()')
    assert tail == _message('f() = [5 |> select(["a"])]\nf()') and tail.startswith("select expected")


def test_a_tail_stage_under_a_lifted_stage_is_the_one_reported():
    """A lifted stage runs its callee to the end, so the stage inside it is innermost."""
    assert " at d [" in _message("g(y) = y |> d\nf() = some(1) |> g\nf()")


def test_a_quiet_broken_pipe_escapes_unchanged():
    """The closed-output signal is not a failure, so it is never reworded."""
    signal = GeniaQuietBrokenPipe()

    def closed(value):
        """Raise the signal as a closed output would."""
        raise signal

    env = make_global_env([])
    env.set_host("closed_output", closed, visibility="entry-only")
    with pytest.raises(GeniaQuietBrokenPipe) as failure:
        run_source("f() = 5 |> closed_output\nf()", env)
    assert failure.value is signal


def test_a_protected_stage_input_is_not_revealed():
    """The stage text describes a protected input without its payload."""
    env = make_global_env([])
    env.set_host("CARRIER", GeniaConfigProvider(({"K": SECRET},)).protect(SECRET, GeniaSymbol("api")), visibility="entry-only")
    message = _message('f() = CARRIER |> split(",")\nf()', env)
    assert "stage received protected" in message and SECRET not in message


def test_a_deep_tail_pipeline_uses_constant_memory():
    """Remembering one stage must not retain one per iteration."""
    def peak(count):
        """Return peak traced bytes for a tail loop of `count` iterations."""
        env = make_global_env([])
        run_source('loop(0) = "done"\nloop(n) = (n - 1) |> loop\nloop(10)', env)
        tracemalloc.start()
        try:
            assert run_source(f"loop({count})", env) == "done"
            return tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()

    assert peak(20000) < peak(2000) + 200_000
