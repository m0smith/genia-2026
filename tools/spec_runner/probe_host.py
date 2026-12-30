"""
Probe shared cases on a host before its capability is declared (genia-openclaw-team#31).

The normal runner skips a case whose ``requires`` the host doesn't declare, so cases written
for a host milestone are never run on that host until the milestone's last step. Then an
unrelated gap shows up late. In C3, 12 of 37 new cases used ``map_some``, a C5 library
function, and the milestone quietly depended on C5.

This tool runs the given case files on an external adapter as if each case's required
capabilities were declared ``supported``, and reports every case as pass, fail or
unsupported. Run it on the target host while the cases are written, before their contract is
merged, and again once the host's milestone basics land. Failures caused by the milestone's own
feature are expected. For every other case that doesn't pass (unsupported, fail, protocol
error or crash), read its detail line: it may depend on a construct outside the milestone.

Limit: until the host can apply a case's fixture, every case using that fixture is unsupported
for that reason alone, which hides construct gaps. Probe again as soon as the fixture works: on
the C3 cases before their rewrite, with genia-cpp #111's fixture in place, it reports 25 of 37.

    python -m tools.spec_runner.probe_host --host <adapter command> spec/eval/c3-config-*.yaml

Exit status: 0 when every case passes, 1 when any doesn't (an invalid case file is reported
as LOAD_ERROR and counts as not passing), 2 on a usage error. It adds
no protocol: it reuses the loader and ``execute_spec_via_host``.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import shlex
import sys

from .host_executor import execute_spec_via_host
from .loader import load_spec


def probe(paths: list[Path], host_command: list[str], *, timeout: float) -> list[tuple[str, str, str]]:
    """Return (case name, result kind, detail) for each case file, in the order given."""
    results = []
    for path in paths:
        try:
            spec = load_spec(path)
        except Exception as error:  # an invalid case is reported, never counted as a pass
            results.append((str(path), "load_error", str(error)))
            continue
        declared = {capability: "supported" for capability in spec.requires}
        result = execute_spec_via_host(spec, host_command, timeout=timeout, host_capabilities=declared)
        detail = result.reason or "; ".join(str(f) for f in result.failures or ())
        results.append((spec.name, result.kind, detail))
    return results


def main(argv: list[str] | None = None) -> int:
    """Probe the given case files on --host and print one line per case plus a summary."""
    parser = argparse.ArgumentParser(description="Run cases on a host as if their capabilities were declared")
    parser.add_argument("--host", required=True, help="adapter command, for example build/genia-adapter")
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("cases", nargs="+", type=Path, help="case YAML files")
    args = parser.parse_args(argv)
    try:
        host_command = shlex.split(args.host)
    except ValueError as error:
        print(f"probe_host: --host: {error}", file=sys.stderr)
        return 2
    results = probe(args.cases, host_command, timeout=args.timeout)
    for name, kind, detail in results:
        print(f"{kind.upper():<12} {name}" + (f"  {detail[:300]}" if detail else ""))
    passed = sum(kind == "pass" for _, kind, _ in results)
    print(f"Summary: {passed} of {len(results)} pass on the host")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
