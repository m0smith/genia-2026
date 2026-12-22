"""Check Python exception diagnostics; shared specs also pin CLI output."""

import pytest

from genia import make_global_env, run_source


@pytest.mark.parametrize(
    ("stage", "label", "callee"),
    [
        (
            "keep_some({a: some(1)})",
            "keep_some({a: some(1)})",
            "keep_some",
        ),
        (
            "keep_some_else({a: 1}, (x) -> x)",
            "keep_some_else({a: 1}, (x) -> ...)",
            "keep_some_else",
        ),
        (
            "each({a: 1})",
            "each({a: 1})",
            "each",
        ),
    ],
)
def test_map_literal_does_not_mask_pipeline_stage_error(stage, label, callee):
    """Report the failing stage and original misuse, not a renderer crash."""
    source = f'lines(["a"]) |> {stage} |> collect'

    with pytest.raises(TypeError) as failure:
        run_source(source, make_global_env([]), filename="<command>")

    assert str(failure.value) == (
        f"pipeline stage 1 failed in Flow mode at {label} "
        "[<command>:1]: stage received flow; "
        f"{callee} expected a function, received map"
    )
