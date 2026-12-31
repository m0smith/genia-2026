"""Check the agent's changes against the brief before they are pushed.

Run from a trusted checkout of ``main`` on the tree the agent's patches were
applied to. It reads the tree-to-tree diff (``git diff --raw -z --no-renames``),
not the patch headers, so renames, symlinks and mode changes are all seen.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from tools.executor.brief import BriefError, check_pattern

ALLOWED_MODES = {"000000", "100644", "100755"}
NEVER = {"codeowners", ".gitmodules"}


@dataclass(frozen=True)
class Change:
    """One changed path from ``git diff --raw``."""

    old_mode: str
    new_mode: str
    status: str
    path: str


def parse_raw(raw: bytes) -> list[Change]:
    """Parse ``git diff --raw -z --no-renames`` output."""
    fields = raw.split(b"\0")
    out: list[Change] = []
    i = 0
    while i < len(fields) and fields[i]:
        meta = fields[i].decode("ascii").lstrip(":").split()
        path = fields[i + 1].decode("utf-8", "surrogateescape")
        out.append(Change(meta[0], meta[1], meta[4], path))
        i += 2
    return out


def matches(path: str, pattern: str) -> bool:
    """Match a path against a glob where ``*`` stays in one segment and ``**`` spans any."""
    def walk(ps: list[str], qs: list[str]) -> bool:
        if not qs:
            return not ps
        if qs[0] == "**":
            return any(walk(ps[k:], qs[1:]) for k in range(len(ps) + 1))
        return bool(ps) and fnmatch.fnmatchcase(ps[0], qs[0]) and walk(ps[1:], qs[1:])
    return walk(path.split("/"), pattern.split("/"))


def problems(changes: list[Change], patterns: list[str]) -> list[str]:
    """Return every reason the changes may not be pushed; empty means allowed."""
    for p in patterns:
        check_pattern(p)
    out = []
    if not changes:
        out.append("the agent changed nothing")
    for c in changes:
        parts = c.path.split("/")
        if parts[0].lower() == ".github" or any(s.lower() == ".git" for s in parts):
            out.append(f"{c.path}: .github and .git are never changed by the executor")
        elif parts[-1].lower() in NEVER:
            out.append(f"{c.path}: CODEOWNERS and .gitmodules are never changed by the executor")
        elif not any(matches(c.path, p) for p in patterns):
            out.append(f"{c.path}: not in the brief's files")
        if c.old_mode not in ALLOWED_MODES or c.new_mode not in ALLOWED_MODES:
            out.append(f"{c.path}: mode {c.old_mode} -> {c.new_mode} (symlinks and submodules are refused)")
    return out


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point; returns the exit status."""
    ap = argparse.ArgumentParser(prog="python -m tools.executor.paths")
    ap.add_argument("--repo", required=True, help="the work tree the patches were applied to")
    ap.add_argument("--brief", required=True, help="brief.json written by the gate")
    a = ap.parse_args(argv)
    brief = json.loads(Path(a.brief).read_text(encoding="utf-8"))
    raw = subprocess.run(
        ["git", "-C", a.repo, "diff", "--raw", "-z", "--no-renames", "--no-abbrev", brief["base"], "HEAD"],
        check=True, capture_output=True,
    ).stdout
    changes = parse_raw(raw)
    try:
        found = problems(changes, brief["files"])
    except BriefError as e:
        found = [str(e)]
    for f in found:
        print(f"executor paths: refused: {f}", file=sys.stderr)
    if found:
        return 1
    for c in changes:
        print(f"{c.status} {c.path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
