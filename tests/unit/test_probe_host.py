"""Tests for tools.spec_runner.probe_host (genia-openclaw-team#31)."""
from __future__ import annotations

from pathlib import Path
import sys

from tools.spec_runner import probe_host

REPO = Path(__file__).resolve().parents[2]
PYTHON_HOST = f"{sys.executable} -m hosts.python.protocol_adapter"
PASSING = REPO / "spec" / "eval" / "c3-config-env-value.yaml"


def _case(tmp_path: Path, source: str) -> Path:
    """Write a one-line eval case requiring a capability, expecting stdout "1"."""
    path = tmp_path / "probe-case.yaml"
    path.write_text(
        "name: probe-case\ncategory: eval\ndescription: probe\n"
        "requires: [configuration_environment_snapshot]\n"
        f"input:\n  source: '{source}'\n"
        "expected:\n  stdout: \"1\\n\"\n  stderr: \"\"\n  exit_code: 0\n",
        encoding="utf-8",
    )
    return path


def test_a_required_capability_is_treated_as_declared(capsys) -> None:
    assert probe_host.main(["--host", PYTHON_HOST, str(PASSING)]) == 0
    out = capsys.readouterr().out
    assert "PASS" in out and "Summary: 1 of 1 pass on the host" in out


def test_a_wrong_result_fails_and_exits_1(tmp_path: Path, capsys) -> None:
    assert probe_host.main(["--host", PYTHON_HOST, str(_case(tmp_path, "2"))]) == 1
    assert "FAIL" in capsys.readouterr().out


def test_an_invalid_case_is_reported_and_the_rest_still_run(tmp_path: Path, capsys) -> None:
    assert probe_host.main(["--host", PYTHON_HOST, str(tmp_path / "missing.yaml"), str(PASSING)]) == 1
    out = capsys.readouterr().out
    assert "LOAD_ERROR" in out and "PASS" in out and "Summary: 1 of 2 pass on the host" in out


def test_an_unsupported_case_exits_1(tmp_path: Path, capsys) -> None:
    case = tmp_path / "probe-unsupported.yaml"
    case.write_text(
        "name: probe-unsupported\ncategory: eval\ndescription: probe\n"
        "input:\n  source: '1'\n"
        "expected:\n  stdout: \"1\\n\"\n  stderr: \"\"\n  exit_code: 0\n",
        encoding="utf-8",
    )
    adapter = tmp_path / "unsupported_adapter.py"
    adapter.write_text(
        "import json, sys\n"
        "request = json.loads(sys.stdin.read())\n"
        "print(json.dumps({'protocol_version': '1', 'case_id': request['case_id'],"
        " 'operation': request['operation'], 'status': 'unsupported', 'result': None,"
        " 'unsupported_reason': 'construct not implemented'}))\n",
        encoding="utf-8",
    )
    always_unsupported = f"{sys.executable} {adapter}"
    assert probe_host.main(["--host", always_unsupported, str(case)]) == 1
    assert "UNSUPPORTED" in capsys.readouterr().out


def test_a_case_without_requires_runs_normally(tmp_path: Path, capsys) -> None:
    case = tmp_path / "probe-plain.yaml"
    case.write_text(
        "name: probe-plain\ncategory: eval\ndescription: probe\n"
        "input:\n  source: '1'\n"
        "expected:\n  stdout: \"1\\n\"\n  stderr: \"\"\n  exit_code: 0\n",
        encoding="utf-8",
    )
    assert probe_host.main(["--host", PYTHON_HOST, str(case)]) == 0


def test_a_malformed_host_command_is_a_usage_error(capsys) -> None:
    assert probe_host.main(["--host", "'unterminated", str(PASSING)]) == 2
    assert "probe_host: --host" in capsys.readouterr().err
