"""Python-host exception normalization requires host-only fault fixtures (#1414)."""

import pytest

from genia import make_global_env, run_source


class UnreadableAttributes(Exception):
    """Keep a readable message but make the preservation marker unreadable."""

    def __getattr__(self, name):
        """Raise for the marker the pipeline reads; stay ordinary otherwise so pytest can report."""
        if name == "_genia_preserve_pipeline_error":
            raise RuntimeError("attr " + name)
        raise AttributeError(name)


class UnreadableClass(Exception):
    """Allow the marker read but reject the other exception attribute read."""

    _genia_preserve_pipeline_error = False

    def __getattribute__(self, name):
        """Reject __class__ access without breaking message formatting."""
        if name == "__class__":
            raise RuntimeError("attr " + name)
        return super().__getattribute__(name)


@pytest.mark.parametrize("error_type", [UnreadableAttributes, UnreadableClass])
@pytest.mark.parametrize("recorded", [False, True], ids=["raised", "lifecycle"])
@pytest.mark.parametrize("deferred", [False, True], ids=["immediate", "tail"])
def test_pipeline_keeps_host_message_and_stage(error_type, recorded, deferred):
    """Both error paths retain stage text, message, and the original cause."""
    original = error_type("real message")

    def boom(value):
        """Raise the prepared host exception."""
        raise original

    env = make_global_env([])
    env.set_host("boom", boom, visibility="entry-only")
    if deferred:
        prefix = "stage(x) = boom(x)\nf() = 1 |> stage\n"
        work = "f()"
        stage, line = "stage", 2
    else:
        prefix = ""
        work = "[1 |> boom]"
        stage, line = "boom", 1

    source = prefix + (
        f"lifecycle_scope([], (s) -> {work})" if recorded else work
    )
    expected = (
        f"pipeline stage 1 failed in Value mode at {stage} "
        f"[issue1414.genia:{line}]: stage received int; real message"
    )

    # Reduce every outcome to plain values here: pytest's own failure report
    # would read the hostile exception's attributes and abort the session.
    try:
        result = run_source(source, env, filename="issue1414.genia")
    except Exception as exc:  # noqa: BLE001 - classify any escape as plain data
        outcome = ("raised", type(exc) is error_type, str(exc), exc.__cause__ is original)
        del exc
    else:
        outcome = ("returned", str(result.get("primary_failure").get("reason")) if recorded else None)

    if recorded:
        assert outcome == ("returned", expected)
    else:
        assert outcome == ("raised", True, expected, True)
