"""A map literal argument renders in the pipeline stage label (#1421).

Host test: it also pins Python exception types. The portable wording is pinned by
spec/error/error-pipeline-stage-map-literal-argument.yaml.
"""

import pytest

from genia import make_global_env, run_source


@pytest.mark.parametrize(
    ("stage", "label"),
    [
        ("nope({a: 1})", "nope({a: 1})"),
        ("nope({})", "nope({})"),
        ('nope({"a": "x", "b c": some(1)})', 'nope({a: "x", "b c": some(1)})'),
        ("nope({a: {b: [1, {c: 2}]}})", "nope({a: {b: [1, {c: 2}]}})"),
    ],
)
def test_the_stage_label_renders_a_map_literal_argument(stage, label):
    """Identifier keys are bare and other keys quoted, as map values render."""
    with pytest.raises(NameError) as failure:
        run_source(f"5 |> {stage}", make_global_env([]))
    assert str(failure.value) == (
        f"pipeline stage 1 failed in Value mode at {label} [<memory>:1]: "
        "stage received int; Undefined name: nope"
    )


@pytest.mark.parametrize(
    ("name", "literal"),
    [("keep_some", "{a: some(1)}"), ("each", "{a: 1}")],
)
def test_a_failing_flow_stage_with_a_map_literal_reports_the_stage_error(name, literal):
    """The usual stage error is reported instead of an internal one."""
    with pytest.raises(TypeError) as failure:
        run_source(f'lines(["a"]) |> {name}({literal}) |> collect', make_global_env([]))
    assert str(failure.value) == (
        f"pipeline stage 1 failed in Flow mode at {name}({literal}) [<memory>:1]: "
        f"stage received flow; {name} expected a function, received map"
    )
