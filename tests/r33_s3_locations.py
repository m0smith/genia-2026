"""The shared cases R33 slice S3 tagged with `diagnostic_locations` (issue #1279).

Requirement inventories written before S3 compare `requires` without that tag, but only for
these cases: the C++ gap entry lists them, so tagging any other case still fails those tests.
"""

from __future__ import annotations

import json
from pathlib import Path

_GAPS = Path(__file__).resolve().parents[1] / "spec" / "known_host_gaps.json"


def s3_location_cases() -> frozenset[str]:
    """Names of the cases listed under the `diagnostic_locations` C++ gap."""
    gaps = json.loads(_GAPS.read_text(encoding="utf-8"))["gaps"]
    return frozenset(
        name for gap in gaps if gap["capability"] == "diagnostic_locations"
        for name in gap["affected_tests"]
    )


def requires_before_s3(name: str, requires) -> tuple[str, ...]:
    """`requires` without S3's tag when `name` is an S3 case; unchanged otherwise."""
    if name not in s3_location_cases():
        return tuple(requires)
    return tuple(item for item in requires if item != "diagnostic_locations")
