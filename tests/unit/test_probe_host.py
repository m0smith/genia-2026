"""Tests for tools.spec_runner.probe_host (genia-openclaw-team#31)."""
from __future__ import annotations

from pathlib import Path
import sys

from tools.spec_runner import probe_host

REPO = Path(__file__).resolve().parents[2]
PYTHON_HOST = f"{sys.executable} -m hosts.python.protocol_adapter"
PASSING = REPO / "spec" / "eval" / "c3-config-env-value.yaml"


def _case(tmp_path: Path, source: str) -> Path:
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


def test_a_bad_path_is_a_usage_error(tmp_path: Path, capsys) -> None:
    assert probe_host.main(["--host", PYTHON_HOST, str(tmp_path / "missing.yaml")]) == 2
    assert "probe_host:" in capsys.readouterr().err
