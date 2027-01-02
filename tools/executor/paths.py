"""Check the agent's changes against the brief before they are pushed.

Run from a trusted checkout of ``main`` on the tree the agent's patches were
applied to. It reads tree-to-tree diffs (``git diff --raw -z --no-renames``), not the patch
headers, so renames, symlinks and mode changes are all seen. Every commit is checked
against its parent, so a commit can't add and a later one remove a refused file. Every
commit must also have the executor's author identity, so a patch can't claim to be the
maintainer's work. The documentation baseline may only lose entries.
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
EXECUTOR_AUTHOR = "genia-executor <genia-executor@users.noreply.github.com>"
# The documentation debt list. The executor may remove entries (it documented a
# legacy function) but never add or change one, which would hide new debt.
DOC_BASELINE = "tools/code-documentation-baseline.json"
NEVER = {"codeowners", ".gitmodules"}
# The checks CI and this workflow trust. A brief can't put them in scope: an agent that
# could edit them could weaken the checks its own change is judged by.
TRUSTED_PREFIXES = ("tools/executor/", "tools/code_documentation.py")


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
        """Match path segments ``ps`` against pattern segments ``qs``."""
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
        elif c.path.startswith(TRUSTED_PREFIXES):
            out.append(f"{c.path}: the executor's and documentation checker's own code is never changed by the executor")
        elif not any(matches(c.path, p) for p in patterns):
            out.append(f"{c.path}: not in the brief's files")
        if c.old_mode not in ALLOWED_MODES or c.new_mode not in ALLOWED_MODES:
            out.append(f"{c.path}: mode {c.old_mode} -> {c.new_mode} (symlinks and submodules are refused)")
    return out


def _git(repo: str, *args: str) -> bytes:
    """Run a read-only git command in ``repo`` and return its stdout."""
    return subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True).stdout


def baseline_problems(before: bytes | None, after: bytes | None) -> list[str]:
    """Return reasons a documentation baseline change isn't a pure removal of entries."""
    if before is None or after is None:
        return [f"{DOC_BASELINE}: may not be added or deleted by the executor"]
    try:
        old = json.loads(before)
        new = json.loads(after)
        old_gaps, new_gaps = old["gaps"], new["gaps"]
        if not isinstance(old, dict) or not isinstance(old_gaps, dict) or not isinstance(new_gaps, dict):
            raise TypeError("gaps must be an object")
        if after.startswith(b"\xef\xbb\xbf"):
            raise ValueError("starts with a byte-order mark")
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        return [f"{DOC_BASELINE}: not a readable baseline ({e})"]
    found = [f"{DOC_BASELINE}: adds or changes {key}" for key, value in new_gaps.items()
             if old_gaps.get(key) != value]
    if {k: v for k, v in new.items() if k != "gaps"} != {k: v for k, v in old.items() if k != "gaps"}:
        found.append(f"{DOC_BASELINE}: changes fields other than gaps")
    return found


def _show(repo: str, rev: str, path: str) -> bytes | None:
    """Return a file's bytes at a revision, or None if it doesn't exist there."""
    r = subprocess.run(["git", "-C", repo, "show", f"{rev}:{path}"], capture_output=True)
    return r.stdout if r.returncode == 0 else None


def _diff(repo: str, a: str, b: str) -> list[Change]:
    """Return the changes between two commits."""
    return parse_raw(_git(repo, "diff", "--raw", "-z", "--no-renames", "--no-abbrev", a, b))


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point; returns the exit status."""
    ap = argparse.ArgumentParser(prog="python -m tools.executor.paths")
    ap.add_argument("--repo", required=True, help="the work tree the patches were applied to")
    ap.add_argument("--brief", required=True, help="brief.json written by the gate")
    a = ap.parse_args(argv)
    brief = json.loads(Path(a.brief).read_text(encoding="utf-8"))
    base = brief["base"]
    commits = _git(a.repo, "rev-list", "--reverse", "--first-parent", f"{base}..HEAD").decode().split()
    merges = _git(a.repo, "rev-list", "--merges", f"{base}..HEAD").decode().split()
    changes = _diff(a.repo, base, "HEAD")
    found = []
    try:
        found += problems(changes, brief["files"])
        parent = base
        for c in commits:
            for f in problems(_diff(a.repo, parent, c), brief["files"]):
                if f != "the agent changed nothing":
                    found.append(f"commit {c[:12]}: {f}")
            author = _git(a.repo, "log", "-1", "--format=%an <%ae>", c).decode().strip()
            if author != EXECUTOR_AUTHOR:
                found.append(f"commit {c[:12]}: author {author!r} is not {EXECUTOR_AUTHOR!r}")
            parent = c
    except BriefError as e:
        found.append(str(e))
    if merges:
        found.append(f"merge commits are refused: {', '.join(m[:12] for m in merges)}")
    parent = base
    for c in commits:
        if any(x.path == DOC_BASELINE for x in _diff(a.repo, parent, c)):
            for f in baseline_problems(_show(a.repo, parent, DOC_BASELINE), _show(a.repo, c, DOC_BASELINE)):
                found.append(f"commit {c[:12]}: {f}")
        parent = c
    for f in found:
        print(f"executor paths: refused: {f}", file=sys.stderr)
    if found:
        return 1
    for c in changes:
        print(f"{c.status} {c.path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
