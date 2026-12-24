"""Guard the R31 CPP-7 consumer integration: genia-cpp pin and Sheet gap register.

These are CI/process and documentation checks, not portable-behavior evidence.
The shared Sheet specs and the host-parity gate remain the behavioral oracle;
these tests only keep the pinned C++ revision consistent across the workflows
that select it and keep the known-gap register in step with the pinned host's
declared Sheet capabilities.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from tests.r33_s3_locations import requires_before_s3

ROOT = Path(__file__).resolve().parents[2]
SPEC_ROOT = ROOT / "spec"
CPP_REF = re.compile(
    r"repository: m0smith/genia-cpp\n\s+ref: ([0-9a-f]{40})\b"
)


def _cpp_ref(workflow: str) -> str:
    """Return the one genia-cpp checkout SHA a workflow selects.

    Fails the calling test unless exactly one ``repository: m0smith/genia-cpp``
    checkout with a full 40-hex ``ref`` appears in the named workflow file.
    Reads the file only; no side effects.
    """
    text = (ROOT / ".github" / "workflows" / workflow).read_text(encoding="utf-8")
    refs = CPP_REF.findall(text)
    assert len(refs) == 1, (workflow, refs)
    return refs[0]


def _gaps() -> dict[str, dict]:
    """Return the checked-in known-host-gap entries keyed by capability.

    Reads ``spec/known_host_gaps.json`` only; malformed JSON raises the
    ``json`` decoding error to the calling test.
    """
    raw = json.loads((SPEC_ROOT / "known_host_gaps.json").read_text(encoding="utf-8"))
    return {entry["capability"]: entry for entry in raw["gaps"]}


def test_workflows_and_matrix_select_one_cpp_revision():
    """host-parity and the Docker environment build the same documented genia-cpp SHA."""
    parity = _cpp_ref("host-parity.yml")
    docker = _cpp_ref("docker-dev-environment.yml")
    assert parity == docker
    matrix = (ROOT / "docs/host-interop/HOST_CAPABILITY_MATRIX.md").read_text(encoding="utf-8")
    section = matrix.split("### C++ integration source revision", 1)[1].split("\n####", 1)[0]
    assert f"`{parity}`" in section


def test_cpp_pin_supports_both_sheet_capabilities():
    """Keep both Sheet gaps removed and the pinned host status visible in the matrix."""
    assert {"sheet_values", "sheet_relational"}.isdisjoint(_gaps())
    matrix = (ROOT / "docs/host-interop/HOST_CAPABILITY_MATRIX.md").read_text(encoding="utf-8")
    for capability in ("sheet_values", "sheet_relational"):
        row, = [
            line for line in matrix.splitlines()
            if line.startswith("| ") and f"/ `{capability}` |" in line
        ]
        assert row.split("|")[7].strip() == "Implemented (Experimental)"


def test_original_sheet_cases_keep_their_capability_gate():
    """The 46 original Sheet cases still require sheet_values and nothing relational."""
    import sys

    sys.path.insert(0, str(ROOT))
    from tools.spec_runner.loader import discover_specs

    specs, invalid = discover_specs()
    assert not invalid
    original = [
        spec for spec in specs
        if "sheet_values" in spec.requires and "sheet_relational" not in spec.requires
    ]
    assert len(original) == 46
    # R33 S3 (#1279) adds `diagnostic_locations` to cases whose stderr gains a location line.
    assert {requires_before_s3(spec.name, spec.requires) for spec in original} == {
        ("sheet_values",),
        ("flow_phase_1", "sheet_values"),
    }
    manifest = json.loads((SPEC_ROOT / "manifest.json").read_text(encoding="utf-8"))
    assert {"sheet_values", "sheet_relational"} <= set(manifest["optional_capabilities"])
