"""Run R31 shared relational specifications and pin their capability accounting."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from tools.spec_runner.comparator import compare_spec
from tools.spec_runner.executor import execute_spec
from tools.spec_runner.loader import load_spec

SPEC_ROOT = Path(__file__).resolve().parents[2] / "spec"
CASES = sorted(SPEC_ROOT.glob("*/r31-*.yaml"))


@pytest.mark.parametrize("path", CASES, ids=lambda path: path.stem)
def test_r31_shared_case(path):
    spec = load_spec(path)
    assert spec.requires == ("sheet_values", "sheet_relational")
    actual = execute_spec(spec)
    mismatches = compare_spec(spec, actual)
    assert not mismatches, (actual, mismatches)


def test_relational_gap_accounts_for_every_spec():
    gaps = json.loads((SPEC_ROOT / "known_host_gaps.json").read_text())["gaps"]
    gap, = [item for item in gaps if item["capability"] == "sheet_relational"]
    assert gap["affected_host"] == "cpp"
    assert sorted(gap["affected_tests"]) == sorted(path.stem for path in CASES)


def test_relational_report_example_matches_shared_spec():
    """Keep the tutorial program and Python file-mode output tied to the shared oracle."""
    root = SPEC_ROOT.parent
    spec = load_spec(SPEC_ROOT / "eval/r31-relational-validated-report.yaml")
    example = root / "examples/r31_relational_validated_report.genia"
    _, _, program = example.read_text(encoding="utf-8").split('"""', 2)
    assert program.lstrip("\n") == spec.source

    actual = subprocess.run(
        [sys.executable, "-c", "from genia.interpreter import _main; _main()", str(example)],
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )
    assert actual.stdout == spec.expected_stdout
    assert actual.stderr == spec.expected_stderr
