"""Tests for tools.host_size, the report-only host size measurement (issue #1471).

The tool measures the Python host, the shared prelude and the C++ host straight from git refs,
compares a PR's base and head against the committed baseline, and reports growth. It never
blocks: the only failures are tool errors. These tests build small throwaway repositories.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from tools import host_size


def _git(repo: Path, *args: str) -> str:
    """Run git in `repo` and return its stripped stdout; raise if git fails."""
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def _repo(tmp_path: Path, name: str, files: dict[str, str]) -> Path:
    """Create a git repository `name` under tmp_path with one commit holding `files`."""
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test")
    _commit(repo, files, "initial")
    return repo


def _commit(repo: Path, files: dict[str, str], message: str) -> str:
    """Write `files` (path -> text) into `repo`, commit them all, and return the new SHA."""
    for rel, text in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture
def genia_repo(tmp_path: Path) -> Path:
    """A small genia-2026-shaped repository: Python host files, a prelude, and non-host files."""
    return _repo(
        tmp_path,
        "genia-2026",
        {
            "src/genia/builtins.py": "a = 1\nb = 2\nc = 3\n",
            "src/genia/interp/core.py": "x = 1\ny = 2\n",
            "src/genia/interp/util.py": "z = 1\n",
            "src/genia/std/prelude/__init__.py": "",
            "src/genia/std/prelude/list.genia": "map(f, xs) = xs\nfilter(p, xs) = xs\n",
            "src/genia/std/prelude/text.genia": "trim(s) = s\n",
            "src/genia/data.json": "{}\n",
            "tests/unit/test_x.py": "assert True\n" * 50,
        },
    )


@pytest.fixture
def cpp_repo(tmp_path: Path) -> Path:
    """A small genia-cpp-shaped repository with sources, tests and an evidence.json (4 passing)."""
    return _repo(
        tmp_path,
        "genia-cpp",
        {
            "src/evaluator.cpp": "int a;\nint b;\nint c;\nint d;\n",
            "src/evaluator.hpp": "#pragma once\nint f();\n",
            "src/no_trailing_newline.hpp": "int g();",
            "tests/test.cpp": "int t;\n" * 40,
            "evidence.json": json.dumps({"counts": {"pass": 4, "fail": 0, "unsupported": 9}}),
        },
    )


# --- measurement ------------------------------------------------------------------------------


def test_python_host_counts_every_py_file_under_src_genia(genia_repo: Path) -> None:
    m = host_size.measure(genia_repo, "HEAD", "python")
    assert m["host"] == "python"
    assert m["files"] == 4
    assert m["lines"] == 6
    assert m["areas"] == {"builtins.py": 3, "interp": 3, "std": 0}


def test_prelude_counts_only_genia_files(genia_repo: Path) -> None:
    m = host_size.measure(genia_repo, "HEAD", "prelude")
    assert (m["files"], m["lines"]) == (2, 3)
    assert m["areas"] == {"list.genia": 2, "text.genia": 1}


def test_lines_are_counted_like_wc_l(cpp_repo: Path) -> None:
    # wc -l counts newline characters, so a last line without one is not counted.
    m = host_size.measure(cpp_repo, "HEAD", "cpp")
    assert m["areas"]["no_trailing_newline.hpp"] == 0
    assert m["lines"] == 6
    assert m["files"] == 3


def test_cpp_reports_lines_per_passing_case_from_evidence(cpp_repo: Path) -> None:
    m = host_size.measure(cpp_repo, "HEAD", "cpp")
    assert m["passing_cases"] == 4
    assert m["lines_per_passing_case"] == pytest.approx(1.5)


def test_cpp_without_evidence_has_no_ratio(tmp_path: Path) -> None:
    repo = _repo(tmp_path, "bare-cpp", {"src/a.cpp": "x\n"})
    m = host_size.measure(repo, "HEAD", "cpp")
    assert "passing_cases" not in m and "lines_per_passing_case" not in m


def test_measure_reads_the_ref_not_the_working_tree(genia_repo: Path) -> None:
    first = _git(genia_repo, "rev-parse", "HEAD")
    _commit(genia_repo, {"src/genia/builtins.py": "a = 1\n" * 10}, "grow")
    (genia_repo / "src/genia/builtins.py").write_text("uncommitted\n" * 99, encoding="utf-8")
    assert host_size.measure(genia_repo, first, "python")["areas"]["builtins.py"] == 3
    assert host_size.measure(genia_repo, "HEAD", "python")["areas"]["builtins.py"] == 10


def test_measurement_records_the_full_commit(genia_repo: Path) -> None:
    m = host_size.measure(genia_repo, "HEAD", "python")
    assert m["commit"] == _git(genia_repo, "rev-parse", "HEAD")


def test_unknown_host_and_bad_ref_are_errors(genia_repo: Path) -> None:
    with pytest.raises(host_size.HostSizeError):
        host_size.measure(genia_repo, "HEAD", "rust")
    with pytest.raises(host_size.HostSizeError):
        host_size.measure(genia_repo, "no-such-ref", "python")


# --- report -----------------------------------------------------------------------------------


def _m(host: str, lines: int, areas: dict[str, int] | None = None, **extra: object) -> dict:
    """Build a measurement dict for `host` with `lines` total (one area by default)."""
    return {"host": host, "commit": "c" * 40, "files": 1, "lines": lines,
            "areas": areas or {"a": lines}, **extra}


def _report(base: list[dict], head: list[dict], baseline: list[dict], body: str = ""):
    """Call host_size.report with the given measurements and PR body."""
    return host_size.report(base, head, baseline, body)


def test_no_growth_has_no_warnings() -> None:
    r = _report([_m("python", 10)], [_m("python", 10)], [_m("python", 10)])
    assert r.warnings == []
    assert "python" in r.markdown


def test_host_growth_without_a_reason_line_warns() -> None:
    r = _report([_m("python", 10)], [_m("python", 12)], [_m("python", 20)])
    assert any("Host growth:" in w for w in r.warnings)


def test_host_growth_with_a_reason_line_is_reported_without_a_warning() -> None:
    body = "Summary.\n\nHost growth: outside world, file handles for #1234\n"
    r = _report([_m("cpp", 10)], [_m("cpp", 15)], [_m("cpp", 10)], body)
    assert r.warnings == []
    assert "outside world, file handles for #1234" in r.markdown
    assert "+5" in r.markdown


def test_an_empty_reason_line_does_not_count() -> None:
    r = _report([_m("cpp", 10)], [_m("cpp", 15)], [_m("cpp", 10)], "Host growth:   \n")
    assert any("Host growth:" in w for w in r.warnings)


def test_python_above_the_baseline_ceiling_warns_even_with_a_reason() -> None:
    body = "Host growth: host edge, CLI exit status\n"
    r = _report([_m("python", 10)], [_m("python", 21)], [_m("python", 20)], body)
    assert any("ceiling" in w for w in r.warnings)


def test_cpp_above_its_baseline_is_not_a_ceiling_warning() -> None:
    body = "Host growth: language core, records for C3\n"
    r = _report([_m("cpp", 10)], [_m("cpp", 30)], [_m("cpp", 20)], body)
    assert not any("ceiling" in w for w in r.warnings)


def test_prelude_growth_is_informational() -> None:
    r = _report([_m("prelude", 10)], [_m("prelude", 40)], [_m("prelude", 10)])
    assert r.warnings == []
    assert "prelude" in r.markdown


def test_shrinking_needs_no_reason() -> None:
    r = _report([_m("python", 10)], [_m("python", 8)], [_m("python", 10)])
    assert r.warnings == []
    assert "-2" in r.markdown


def test_the_report_lists_the_areas_that_changed() -> None:
    base = [_m("python", 10, {"builtins.py": 6, "interp": 4})]
    head = [_m("python", 13, {"builtins.py": 9, "interp": 4})]
    r = _report(base, head, base, "Host growth: measured performance, see #9\n")
    assert "builtins.py" in r.markdown
    assert "+3" in r.markdown


def test_cpp_ratio_is_shown_as_context() -> None:
    head = [_m("cpp", 300, passing_cases=10, lines_per_passing_case=30.0)]
    r = _report(head, head, head)
    assert "30.0" in r.markdown and "context" in r.markdown.lower()


# --- command line -----------------------------------------------------------------------------


def test_cli_measure_and_report_round_trip(genia_repo: Path, tmp_path: Path) -> None:
    base_sha = _git(genia_repo, "rev-parse", "HEAD")
    _commit(genia_repo, {"src/genia/builtins.py": "a = 1\n" * 5}, "grow")
    base = tmp_path / "base.json"
    head = tmp_path / "head.json"
    for ref, out in ((base_sha, base), ("HEAD", head)):
        rc = host_size.main(["measure", "--repo", str(genia_repo), "--ref", ref,
                             "--host", "python", "--host", "prelude", "--out", str(out)])
        assert rc == 0
    doc = json.loads(head.read_text(encoding="utf-8"))
    assert doc["script_version"] == host_size.SCRIPT_VERSION
    assert [m["host"] for m in doc["measurements"]] == ["python", "prelude"]
    body = tmp_path / "body.md"
    body.write_text("no reason here\n", encoding="utf-8")
    md = tmp_path / "report.md"
    rc = host_size.main(["report", "--base", str(base), "--head", str(head),
                         "--baseline", str(base), "--pr-body-file", str(body),
                         "--out", str(md)])
    assert rc == 0  # report-only: growth without a reason warns, never fails
    assert "+2" in md.read_text(encoding="utf-8")


def test_cli_tool_error_exits_2(genia_repo: Path, tmp_path: Path) -> None:
    rc = host_size.main(["measure", "--repo", str(genia_repo), "--ref", "no-such-ref",
                         "--host", "python", "--out", str(tmp_path / "x.json")])
    assert rc == 2


# --- the committed baseline -------------------------------------------------------------------


def test_the_committed_baseline_is_well_formed() -> None:
    path = Path(__file__).resolve().parents[2] / "docs/architecture/host-size-baseline.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    assert doc["script_version"] == host_size.SCRIPT_VERSION
    hosts = {m["host"]: m for m in doc["measurements"]}
    assert set(hosts) == {"python", "prelude", "cpp"}
    for m in hosts.values():
        assert len(m["commit"]) == 40 and m["lines"] > 0 and m["files"] > 0
        assert sum(m["areas"].values()) == m["lines"]
    assert hosts["cpp"]["passing_cases"] > 0
