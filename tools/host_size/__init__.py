"""Report-only host size measurement for the smallest host principle (issue #1471).

Measures three areas straight from git refs, without a checkout:

- ``python``: the Python host, every ``*.py`` file under ``src/genia/`` (genia-2026);
- ``prelude``: the shared prelude, every ``*.genia`` file under ``src/genia/std/prelude/``
  (genia-2026);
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
- a PR that changes the baseline or this tool is flagged, since the job reads both;
- the report never blocks. Only tool errors fail (exit status 2).

The base of a PR is its merge-base with the target branch, so commits that landed on the
target after the branch point are not counted as the PR's change.
"""

from __future__ import annotations

import argparse
import fnmatch
import html
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

SCRIPT_VERSION = 1

# host -> (root, file name patterns). Every match anywhere under the root counts.
HOSTS: dict[str, tuple[str, tuple[str, ...]]] = {
    "python": ("src/genia", ("*.py",)),
    "prelude": ("src/genia/std/prelude", ("*.genia",)),
    "cpp": ("src", ("*.cpp", "*.cc", "*.cxx", "*.hpp", "*.hh", "*.hxx", "*.h", "*.ipp", "*.inl")),
}
# Hosts whose growth needs a stated reason. The prelude is shared Genia code: growing it is
# how behaviour leaves the hosts, so its growth is reported but needs no reason.
NATIVE_HOSTS = ("python", "cpp")
# Hosts whose baseline is a ceiling (maintainer decision 2026-12-28).
CEILING_HOSTS = ("python",)

REASON_RE = re.compile(r"^\s*Host growth:[ \t]*(\S.*?)\s*$", re.IGNORECASE | re.MULTILINE)
# A reason line that says there is no reason ("none", "n/a", "-") is not a reason.
NO_REASON_RE = re.compile(r"^(none|n/?a|-+)(\W|$)", re.IGNORECASE)
CLOSING_LINE = "Report only. See docs/architecture/smallest-host.md."


class HostSizeError(Exception):
    """A measurement or report could not be made: a bad ref, host or input file."""


def _git(repo: Path, *args: str, data: bytes | None = None) -> bytes:
    """Run git in `repo` and return stdout; raise HostSizeError if git fails or is missing."""
    try:
        return subprocess.run(
            ["git", "-C", str(repo), *args], input=data, check=True, capture_output=True
        ).stdout
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.decode("utf-8", "replace").strip()
        raise HostSizeError(f"git {' '.join(args[:2])} failed in {repo}: {detail}") from exc
    except FileNotFoundError as exc:
        raise HostSizeError("git is not installed") from exc


def _commit(repo: Path, ref: str) -> str:
    """Resolve `ref` to a full commit SHA in `repo`, or raise HostSizeError."""
    try:
        commit = _git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").decode().strip()
    except HostSizeError:
        commit = ""
    if not commit:
        raise HostSizeError(f"unknown ref {ref!r} in {repo}")
    return commit


def merge_base(repo: Path | str, a: str, b: str) -> str:
    """Return the full SHA of the best common ancestor of refs `a` and `b` in `repo`."""
    repo = Path(repo)
    ca, cb = _commit(repo, a), _commit(repo, b)
    try:
        return _git(repo, "merge-base", ca, cb).decode().strip()
    except HostSizeError as exc:
        raise HostSizeError(f"{a!r} and {b!r} have no common ancestor in {repo}") from exc


def _matches(host: str, path: str) -> bool:
    """Whether a path listed under the host's root is one of the host's files."""
    _, patterns = HOSTS[host]
    return any(fnmatch.fnmatchcase(PurePosixPath(path).name, p) for p in patterns)


def _blobs(repo: Path, commit: str, paths: list[str]) -> dict[str, bytes]:
    """Read each path's blob at the commit in one `git cat-file --batch` call."""
    if not paths:
        return {}
    out = _git(repo, "cat-file", "--batch",
               data="".join(f"{commit}:{p}\n" for p in paths).encode("utf-8", "surrogateescape"))
    blobs: dict[str, bytes] = {}
    pos = 0
    for path in paths:
        header_end = out.find(b"\n", pos)
        header = out[pos:header_end].split() if header_end >= 0 else []
        if len(header) != 3 or header[1] != b"blob" or not header[2].isdigit():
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
    commit = _commit(repo, ref)
    root, _ = HOSTS[host]
    listed = _git(repo, "ls-tree", "-r", "--name-only", "-z", commit, "--", root).decode(
        "utf-8", "surrogateescape")
    paths = sorted(p for p in listed.split("\0") if p and _matches(host, p))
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
    """A rendered report: the markdown for the job summary and the warnings to annotate."""

    markdown: str
    warnings: list[str] = field(default_factory=list)


def _by_host(measurements: list[dict]) -> dict[str, dict]:
    """Index a list of measurements by host name."""
    return {m["host"]: m for m in measurements}


def _signed(n: int) -> str:
    """Format a change with an explicit sign for growth: +3, 0, -2."""
    return f"+{n}" if n > 0 else str(n)


def report(base: list[dict], head: list[dict], baseline: list[dict], pr_body: str = "",
           guarded_changes: tuple[str, ...] | list[str] = ()) -> Report:
    """Compare base and head measurements with the baseline and the PR body's reason line.

    `guarded_changes` lists files the PR changes that the job itself depends on (the baseline
    and the tool); each is flagged, because the report cannot vouch for itself then.
    """
    base_h, head_h, line_h = _by_host(base), _by_host(head), _by_host(baseline)
    reason_match = REASON_RE.search(pr_body or "")
    reason = html.escape(reason_match.group(1)) if reason_match else ""
    stated = bool(reason) and not NO_REASON_RE.match(reason)
    warnings: list[str] = []
    notes: list[str] = []
    rows: list[str] = []
    details: list[str] = []
    for host in HOSTS:
        if host not in head_h:
            continue
        h = head_h[host]
        b = base_h.get(host, h)
        ref = line_h.get(host)
        delta = h["lines"] - b["lines"]
        vs_baseline = _signed(h["lines"] - ref["lines"]) if ref else "n/a"
        rows.append(f"| {host} | {b['lines']:,} | {h['lines']:,} | {_signed(delta)} | {vs_baseline} |")
        if delta > 0 and host in NATIVE_HOSTS and not stated:
            warnings.append(
                f"The {host} host grew by {delta} lines and the PR body has no "
                "'Host growth: <reason>' line (docs/architecture/smallest-host.md)."
            )
        if ref and host in CEILING_HOSTS and h["lines"] > ref["lines"]:
            over = h["lines"] - ref["lines"]
            ceiling = f"its baseline ceiling ({ref['lines']:,} at {ref['commit'][:12]})"
            if b["lines"] > ref["lines"] and delta <= 0:
                notes.append(f"The {host} host was already above {ceiling} at the base; "
                             "this PR does not grow it.")
            else:
                warnings.append(f"The {host} host is {over} lines above {ceiling}.")
        changed = sorted(
            (area, h["areas"].get(area, 0) - b["areas"].get(area, 0))
            for area in set(h["areas"]) | set(b["areas"])
        )
        changed = [(a, d) for a, d in changed if d]
        if changed:
            details.append(f"- **{host}:** " + ", ".join(
                f"`{html.escape(a)}` {_signed(d)}" for a, d in changed))
    for path in guarded_changes:
        warnings.append(f"This PR changes {html.escape(path)}, which the host size job itself reads; "
                        "check that change by hand.")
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
    if notes:
        lines += ["**Notes:**", *[f"- {n}" for n in notes], ""]
    if warnings:
        lines += ["**Warnings:**", *[f"- {w}" for w in warnings], ""]
    if "prelude" in head_h:
        lines += ["Prelude growth is informational: it is how behaviour leaves the hosts.", ""]
    lines.append(CLOSING_LINE)
    return Report("\n".join(lines) + "\n", warnings)


def _load(path: str) -> list[dict]:
    """Read the measurements list from a JSON file written by `measure`."""
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        found = list(doc["measurements"])
        for m in found:
            if not {"host", "commit", "lines", "areas"} <= set(m):
                raise KeyError("a measurement lacks host, commit, lines or areas")
        return found
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise HostSizeError(f"cannot read measurements from {path}: {exc}") from exc


def _write(path: str | None, text: str) -> None:
    """Write `text` to `path`, or to stdout when no path is given."""
    if path:
        Path(path).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point: `measure` or `report`. Returns 0, or 2 on a tool error."""
    parser = argparse.ArgumentParser(prog="python -m tools.host_size", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    m = sub.add_parser("measure", help="measure hosts at a git ref")
    m.add_argument("--repo", required=True, help="git repository to read")
    m.add_argument("--ref", default="HEAD", help="commit or ref to measure (default HEAD)")
    m.add_argument("--merge-base-with", metavar="REF",
                   help="measure the merge-base of --ref and REF instead of --ref (a PR's base)")
    m.add_argument("--host", action="append", required=True, choices=list(HOSTS),
                   help="host to measure; repeat for several")
    m.add_argument("--out", help="write JSON here instead of stdout")
    m.add_argument("--merge", help="add these measurements to an existing measurements file")
    r = sub.add_parser("report", help="report base-to-head growth against the baseline")
    r.add_argument("--base", required=True)
    r.add_argument("--head", required=True)
    r.add_argument("--baseline", required=True)
    r.add_argument("--pr-body-file", help="file holding the PR body (for the reason line)")
    r.add_argument("--guarded-change", action="append", default=[], metavar="PATH",
                   help="a file the PR changes that the job reads (baseline, tool); repeatable")
    r.add_argument("--out", help="write markdown here instead of stdout")
    r.add_argument("--annotations", action="store_true",
                   help="also print GitHub Actions ::warning:: lines to stderr")
    args = parser.parse_args(argv)
    try:
        if args.command == "measure":
            ref = merge_base(args.repo, args.ref, args.merge_base_with) if args.merge_base_with else args.ref
            found = _load(args.merge) if args.merge else []
            found += [measure(args.repo, ref, h) for h in args.host]
            _write(args.out, json.dumps({"script_version": SCRIPT_VERSION, "measurements": found},
                                        indent=2) + "\n")
        else:
            body = ""
            if args.pr_body_file:
                body = Path(args.pr_body_file).read_bytes().decode("utf-8", "replace")
            result = report(_load(args.base), _load(args.head), _load(args.baseline), body,
                            args.guarded_change)
            _write(args.out, result.markdown)
            if args.annotations:
                for w in result.warnings:
                    print(f"::warning title=Host size::{w}", file=sys.stderr)
    except (HostSizeError, OSError, ValueError) as exc:
        print(f"host_size: {exc}", file=sys.stderr)
        return 2
    return 0
