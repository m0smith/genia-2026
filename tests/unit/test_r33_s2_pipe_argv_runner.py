"""R33 slice S2 RED: pipe-mode cases carry trailing argv through the spec runner (issue #1279).

Design: docs/design/r33-structured-diagnostics-design.md §8.3. Four places drop or reject pipe
argv today: the loader, the shared request builder, the Python CLI adapter and the Python protocol
adapter. Existing pipe cases have empty argv and are unchanged.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from hosts.python.exec_cli import exec_cli
from hosts.python.protocol_adapter import _spec_for_operation, handle
from tools.spec_runner.host_executor import _cli_argv, build_host_request
from tools.spec_runner.loader import load_spec

PIPE_CASE = """id: pipe-argv
name: pipe-argv
category: cli
description: "pipe argv"
input:
  source: "each((line) -> print(argv()))"
  file: null
  command: "each((line) -> print(argv()))"
  stdin: "x\\n"
  argv: ["a", "b"]
  debug_stdio: false
expected:
  stdout: "[a, b]"
  stderr: ""
  exit_code: 0
"""


def _pipe_spec(tmp_path: Path):
    """Load the pipe-mode case with trailing argv."""
    path = tmp_path / "pipe-argv.yaml"
    path.write_text(PIPE_CASE, encoding="utf-8")
    return load_spec(path)


def _cli_request(argv: list[str], stdin: str) -> dict:
    """Send one CLI request through the Python protocol adapter and return its result."""
    raw = handle({"operation": "cli", "case_id": "r33-s2", "input": {"argv": argv, "stdin": stdin}})
    return json.loads(raw)["result"]


def test_loader_accepts_pipe_mode_argv(tmp_path: Path):
    assert list(_pipe_spec(tmp_path).argv) == ["a", "b"]


def test_shared_request_builder_appends_pipe_argv(tmp_path: Path):
    spec = _pipe_spec(tmp_path)
    assert _cli_argv(spec) == ["-p", spec.command, "a", "b"]
    assert build_host_request(spec)["input"]["argv"] == ["-p", spec.command, "a", "b"]


def test_python_cli_adapter_passes_pipe_argv():
    spec = SimpleNamespace(file=None, command="each((line) -> print(argv()))", test=None,
                           stdin="x\n", debug_stdio=False, argv=["a", "b"], fixtures=())
    result = exec_cli(spec)
    assert (result["exit_code"], result["stdout"], result["stderr"]) == (0, "[a, b]\n", "")


def test_protocol_adapter_keeps_pipe_argv():
    spec = _spec_for_operation("cli", {"argv": ["-p", "collect", "--error-format=json"],
                                       "stdin": "x\n"})
    assert (spec.command, list(spec.argv), spec.stdin) == (
        "collect", ["--error-format=json"], "x\n")


def test_protocol_round_trip_pins_pipe_mode_json():
    result = _cli_request(["-p", "collect", "--error-format=json"], "x\n")
    assert result["exit_code"] == 1
    record = json.loads(result["stderr"].strip())
    assert (record["schema"], record["severity"]) == ("genia.diagnostic.v1", "error")
    # The requested stage ran; S3 may move the guidance into `help`, so only the prefix.
    assert record["message"].startswith("Pipe mode stage must produce a flow; received list.")


def test_pipe_mode_without_argv_is_unchanged(tmp_path: Path):
    path = tmp_path / "plain" / "pipe-argv.yaml"
    path.parent.mkdir()
    path.write_text(PIPE_CASE.replace('["a", "b"]', "[]"), encoding="utf-8")
    spec = load_spec(path)
    assert _cli_argv(spec) == ["-p", spec.command]


def test_fixture_backed_cases_reject_argv_instead_of_dropping_it():
    import pytest

    for command, stdin in (("each((x) -> print(argv()))", "x\n"), ("argv()", "")):
        spec = SimpleNamespace(file=None, command=command, test=None, stdin=stdin,
                               debug_stdio=False, argv=["a"], fixtures=("r11_model",))
        with pytest.raises(ValueError, match="argv"):
            exec_cli(spec)
