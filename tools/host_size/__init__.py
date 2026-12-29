"""Report-only host size measurement for the smallest host principle (issue #1471).

Measures three areas straight from git refs, without a checkout:

- ``python``: the Python host, every ``*.py`` file under ``src/genia/`` (genia-2026);
- ``prelude``: the shared prelude, ``src/genia/std/prelude/*.genia`` (genia-2026);
- ``cpp``: the C++ host, every C++ source or header under ``src/`` (genia-cpp), plus its lines
  per passing shared case when the ref carries an ``evidence.json`` with ``counts.pass``.

Lines are counted like ``wc -l`` (newline characters). Each measurement records the full
commit, the file and line totals, and per-area totals: the first path component under the
host's root, so ``builtins.py`` or the ``interp`` package.

``report`` compares a PR's base and head measurements with the committed baseline
(``docs/architecture/host-size-baseline.json``) and the PR body. It follows the maintainer's
rules in ``docs/architecture/smallest-host.md`` and genia-openclaw-team's DESIGN-TEAM.md §4:

- a Python or C++ host that grows needs a ``Host growth: <reason>`` line in the PR body;
- the Python baseline is a ceiling, so passing it warns even with a reason;
- C++ may grow past its baseline with a reason; its lines per passing case is context only;
- prelude growth is informational;
- the report never blocks. Only tool errors fail (exit status 2).
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

SCRIPT_VERSION = 1

# host -> (root, glob patterns relative to the root)
HOSTS: dict[str, tuple[str, tuple[str, ...]]] = {
    "python": ("src/genia", ("*.py",)),
    "prelude": ("src/genia/std/prelude", ("*.genia",)),
    "cpp": ("src", ("*.cpp", "*.cc", "*.hpp", "*.h")),
}
# Hosts whose growth needs a stated reason. The prelude is shared Genia code: growing it is
# how behaviour leaves the hosts, so its growth is reported but needs no reason.
NATIVE_HOSTS = ("python", "cpp")
# Hosts whose baseline is a ceiling (maintainer decision 2026-12-28).
CEILING_HOSTS = ("python",)
# Matches inside the root only; the prelude pattern is not recursive.
RECURSIVE = {"python": True, "prelude": False, "cpp": True}

REASON_RE = re.compile(r"^\s*Host growth:[ \t]*(\S.*?)\s*$", re.IGNORECASE | re.MULTILINE)


class HostSizeError(Exception):
    """A measurement or report could not be made: a bad ref, host or input file."""


def _git(repo: Path, *args: str, data: bytes | None = None) -> bytes:
    try:
        return subprocess.run(
            ["git", "-C", str(repo), *args], input=data, check=True, capture_output=True
        ).stdout
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.decode("utf-8", "replace").strip()
        raise HostSizeError(f"git {' '.join(args[:2])} failed in {repo}: {detail}") from exc
    except FileNotFoundError as exc:
        raise HostSizeError("git is not installed") from exc


def _matches(host: str, rel: PurePosixPath) -> bool:
    _, patterns = HOSTS[host]
    if not RECURSIVE[host] and len(rel.parts) != 1:
        return False
    return any(fnmatch.fnmatchcase(rel.name, p) for p in patterns)


def _blobs(repo: Path, commit: str, paths: list[str]) -> dict[str, bytes]:
    """Read each path's blob at the commit in one `git cat-file --batch` call."""
    if not paths:
        return {}
    out = _git(repo, "cat-file", "--batch",
               data="".join(f"{commit}:{p}\n" for p in paths).encode())
    blobs: dict[str, bytes] = {}
    pos = 0
    for path in paths:
        header_end = out.index(b"\n", pos)
        header = out[pos:header_end].split()
        if len(header) != 3:
            raise HostSizeError(f"cannot read {path} at {commit}: {out[pos:header_end]!r}")
        size = int(header[2])
        blobs[path] = out[header_end + 1:header_end + 1 + size]
        pos = header_end + 1 + size + 1
    return blobs


def measure(repo: Path | str, ref: str, host: str) -> dict:
    """Measure one host at a git ref of `repo`. Raises HostSizeError on a bad host or ref."""
    if host not in HOSTS:
        raise HostSizeError(f"unknown host {host!r}; expected one of {', '.join(HOSTS)}")
    repo = Path(repo)
    commit = _git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").decode().strip()
    if not commit:
        raise HostSizeError(f"unknown ref {ref!r} in {repo}")
    root, _ = HOSTS[host]
    listed = _git(repo, "ls-tree", "-r", "--name-only", "-z", commit, "--", root).decode()
    paths = sorted(
        p for p in listed.split("\0")
        if p and _matches(host, PurePosixPath(p).relative_to(root))
    )
    areas: dict[str, int] = {}
    total = 0
    for path, blob in _blobs(repo, commit, paths).items():
        lines = blob.count(b"\n")
        area = PurePosixPath(path).relative_to(root).parts[0]
        areas[area] = areas.get(area, 0) + lines
        total += lines
    result: dict = {"host": host, "commit": commit, "files": len(paths), "lines": total,
                    "areas": dict(sorted(areas.items()))}
    if host == "cpp":
        try:
            evidence = json.loads(_git(repo, "show", f"{commit}:evidence.json"))
            passing = int(evidence["counts"]["pass"])
        except (HostSizeError, KeyError, TypeError, ValueError):
            passing = 0
        if passing > 0:
            result["passing_cases"] = passing
            result["lines_per_passing_case"] = round(total / passing, 1)
    return result


@dataclass
class Report:
    markdown: str
    warnings: list[str] = field(default_factory=list)


def _by_host(measurements: list[dict]) -> dict[str, dict]:
    return {m["host"]: m for m in measurements}


def _signed(n: int) -> str:
    return f"+{n}" if n > 0 else str(n)


def report(base: list[dict], head: list[dict], baseline: list[dict], pr_body: str = "") -> Report:
    """Compare base and head measurements with the baseline and the PR body's reason line."""
    base_h, head_h, line_h = _by_host(base), _by_host(head), _by_host(baseline)
    reason_match = REASON_RE.search(pr_body or "")
    reason = reason_match.group(1) if reason_match else ""
    warnings: list[str] = []
    rows: list[str] = []
    details: list[str] = []
    for host in HOSTS:
        if host not in head_h:
            continue
        h = head_h[host]
        b = base_h.get(host, h)
        ref = line_h.get(host)
        delta = h["lines"] - b["lines"]
        vs_baseline = f"{_signed(h['lines'] - ref['lines'])}" if ref else "n/a"
        rows.append(f"| {host} | {b['lines']:,} | {h['lines']:,} | {_signed(delta)} | {vs_baseline} |")
        if delta > 0 and host in NATIVE_HOSTS and not reason:
            warnings.append(
                f"The {host} host grew by {delta} lines and the PR body has no "
                "'Host growth: <reason>' line (docs/architecture/smallest-host.md)."
            )
        if ref and host in CEILING_HOSTS and h["lines"] > ref["lines"]:
            warnings.append(
                f"The {host} host is {h['lines'] - ref['lines']} lines above its baseline "
                f"ceiling ({ref['lines']:,} at {ref['commit'][:12]})."
            )
        changed = sorted(
            (area, h["areas"].get(area, 0) - b["areas"].get(area, 0))
            for area in set(h["areas"]) | set(b["areas"])
        )
        changed = [(a, d) for a, d in changed if d]
        if changed:
            details.append(f"- **{host}:** " + ", ".join(f"`{a}` {_signed(d)}" for a, d in changed))
    lines = [
        "## Host size (report only)",
        "",
        "| Host | Base | Head | Change | Head vs baseline |",
        "|---|---:|---:|---:|---:|",
        *rows,
        "",
    ]
    if details:
        lines += ["**Changed areas:**", *details, ""]
    cpp = head_h.get("cpp")
    if cpp and "lines_per_passing_case" in cpp:
        lines += [
            f"C++ lines per passing shared case: {cpp['lines_per_passing_case']} "
            f"({cpp['lines']:,} / {cpp['passing_cases']}). Context only, not a budget.",
            "",
        ]
    lines += [f"**Host growth reason:** {reason}" if reason else "**Host growth reason:** none given", ""]
    if warnings:
        lines += ["**Warnings:**", *[f"- {w}" for w in warnings], ""]
    lines.append("Prelude growth is informational. See docs/architecture/smallest-host.md.")
    return Report("\n".join(lines) + "\n", warnings)


def _load(path: str) -> list[dict]:
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        return list(doc["measurements"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise HostSizeError(f"cannot read measurements from {path}: {exc}") from exc


def _write(path: str | None, text: str) -> None:
    if path:
        Path(path).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tools.host_size", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    m = sub.add_parser("measure", help="measure hosts at a git ref")
    m.add_argument("--repo", required=True, help="git repository to read")
    m.add_argument("--ref", default="HEAD", help="commit or ref to measure (default HEAD)")
    m.add_argument("--host", action="append", required=True, choices=list(HOSTS),
                   help="host to measure; repeat for several")
    m.add_argument("--out", help="write JSON here instead of stdout")
    m.add_argument("--merge", help="add these measurements to an existing measurements file")
    r = sub.add_parser("report", help="report base-to-head growth against the baseline")
    r.add_argument("--base", required=True)
    r.add_argument("--head", required=True)
    r.add_argument("--baseline", required=True)
    r.add_argument("--pr-body-file", help="file holding the PR body (for the reason line)")
    r.add_argument("--out", help="write markdown here instead of stdout")
    r.add_argument("--annotations", action="store_true",
                   help="also print GitHub Actions ::warning:: lines to stderr")
    args = parser.parse_args(argv)
    try:
        if args.command == "measure":
            found = _load(args.merge) if args.merge else []
            found += [measure(args.repo, args.ref, h) for h in args.host]
            _write(args.out, json.dumps({"script_version": SCRIPT_VERSION, "measurements": found},
                                        indent=2) + "\n")
        else:
            body = Path(args.pr_body_file).read_text(encoding="utf-8") if args.pr_body_file else ""
            result = report(_load(args.base), _load(args.head), _load(args.baseline), body)
            _write(args.out, result.markdown)
            if args.annotations:
                for w in result.warnings:
                    print(f"::warning title=Host size::{w}", file=sys.stderr)
    except (HostSizeError, OSError) as exc:
        print(f"host_size: {exc}", file=sys.stderr)
        return 2
    return 0
