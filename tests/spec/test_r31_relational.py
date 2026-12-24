"""Run R31 shared relational specifications and pin their capability accounting."""

import subprocess
import sys
from pathlib import Path

import pytest

from tools.spec_runner.comparator import compare_spec
from tools.spec_runner.executor import execute_spec
from tools.spec_runner.loader import discover_specs, load_spec
from tests.r33_s3_locations import requires_before_s3

SPEC_ROOT = Path(__file__).resolve().parents[2] / "spec"
CASES = sorted(SPEC_ROOT.glob("*/r31-*.yaml"))


@pytest.mark.parametrize("path", CASES, ids=lambda path: path.stem)
def test_r31_shared_case(path):
    spec = load_spec(path)
    # R33 S3 (#1279) adds `diagnostic_locations` to cases whose stderr gains a location line.
    assert requires_before_s3(spec.name, spec.requires) == ("sheet_values", "sheet_relational")
    actual = execute_spec(spec)
    mismatches = compare_spec(spec, actual)
    assert not mismatches, (actual, mismatches)


F6_PROTECTED_KEY_CASES = {
    "r31-inner-join-protected-key-cell",
    "r31-inner-join-protected-key-precedence",
    "r31-inner-join-protected-key-cell-order",
    "r31-inner-join-protected-non-key-cell",
}


def test_every_relational_spec_keeps_both_sheet_requirements():
    """Keep the complete R31 suite behind both existing Sheet capabilities.

    The 40 CPP-7 cases plus the four R31 F6 protected-key cases deferred to
    R32 `config_protected`, which need C++ protected values (E32-CP).
    """
    specs, invalid = discover_specs()
    assert not invalid
    relational = [spec for spec in specs if "sheet_relational" in spec.requires]
    assert {spec.path.stem for spec in relational} >= F6_PROTECTED_KEY_CASES
    assert len([spec for spec in relational if spec.path.stem not in F6_PROTECTED_KEY_CASES]) == 40
    assert {spec.path.resolve() for spec in relational} == set(CASES)
    # R33 S3 (#1279) tags the cases whose stderr gains the location line.
    assert {requires_before_s3(spec.name, spec.requires)
            for spec in relational} == {("sheet_values", "sheet_relational")}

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
