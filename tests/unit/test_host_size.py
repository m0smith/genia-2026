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


def _report(base: list[dict], head: list[dict], baseline: list[dict], body: str = "",
            guarded: list[str] | None = None):
    """Call host_size.report with the given measurements, PR body and guarded changes."""
    return host_size.report(base, head, baseline, body, guarded or [])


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


# --- review follow-ups (OpenClaw review of #1472) ---------------------------------------------


def test_odd_blobs_in_the_middle_of_the_batch_parse(tmp_path: Path) -> None:
    repo = _repo(tmp_path, "odd", {
        "src/a.cpp": "x\n",
        "src/b_empty.cpp": "",
        "src/c_binary.cpp": "\x00\x01\n\x02",
        "src/d_no_newline.cpp": "y",
        "src/e.cpp": "z\nz\n",
    })
    m = host_size.measure(repo, "HEAD", "cpp")
    assert m["areas"] == {"a.cpp": 1, "b_empty.cpp": 0, "c_binary.cpp": 1,
                          "d_no_newline.cpp": 0, "e.cpp": 2}
    assert (m["files"], m["lines"]) == (5, 4)


def test_prelude_counts_genia_files_in_subdirectories(genia_repo: Path) -> None:
    _commit(genia_repo, {"src/genia/std/prelude/extra/more.genia": "a(x) = x\n"}, "nested")
    m = host_size.measure(genia_repo, "HEAD", "prelude")
    assert (m["files"], m["lines"]) == (3, 4)
    assert m["areas"]["extra"] == 1


def test_cpp_counts_nested_paths_and_every_cpp_extension(tmp_path: Path) -> None:
    repo = _repo(tmp_path, "exts", {
        "src/core/a.cc": "1\n", "src/core/b.h": "1\n", "src/c.cxx": "1\n", "src/d.hh": "1\n",
        "src/e.ipp": "1\n", "src/f.inl": "1\n", "src/g.hxx": "1\n", "src/notes.md": "1\n",
    })
    m = host_size.measure(repo, "HEAD", "cpp")
    assert m["files"] == 7
    assert m["areas"]["core"] == 2


def test_malformed_evidence_gives_no_ratio(tmp_path: Path) -> None:
    for i, text in enumerate(["not json", "{}", '{"counts": {"pass": "x"}}', '{"counts": {"pass": 0}}']):
        repo = _repo(tmp_path, f"ev{i}", {"src/a.cpp": "x\n", "evidence.json": text})
        assert "lines_per_passing_case" not in host_size.measure(repo, "HEAD", "cpp")


def test_merge_base_ignores_commits_that_landed_on_the_target_later(genia_repo: Path) -> None:
    _git(genia_repo, "branch", "-M", "main")
    _git(genia_repo, "checkout", "-q", "-b", "pr")
    _commit(genia_repo, {"src/genia/pr.py": "p\n" * 5}, "pr grows 5")
    _git(genia_repo, "checkout", "-q", "main")
    _commit(genia_repo, {"src/genia/landed.py": "m\n" * 200}, "main grows 200")
    base = host_size.measure(genia_repo, host_size.merge_base(genia_repo, "main", "pr"), "python")
    head = host_size.measure(genia_repo, "pr", "python")
    assert head["lines"] - base["lines"] == 5
    naive = host_size.measure(genia_repo, "main", "python")
    assert head["lines"] - naive["lines"] == -195  # what comparing with the target's tip gives


def test_cli_merge_base_with(genia_repo: Path, tmp_path: Path) -> None:
    first = _git(genia_repo, "rev-parse", "HEAD")
    _commit(genia_repo, {"src/genia/x.py": "x\n"}, "later")
    out = tmp_path / "mb.json"
    assert host_size.main(["measure", "--repo", str(genia_repo), "--ref", "HEAD",
                           "--merge-base-with", first, "--host", "python", "--out", str(out)]) == 0
    assert json.loads(out.read_text())["measurements"][0]["commit"] == first


def test_python_exactly_at_its_ceiling_does_not_warn() -> None:
    body = "Host growth: host edge, CLI exit status\n"
    r = _report([_m("python", 10)], [_m("python", 20)], [_m("python", 20)], body)
    assert r.warnings == []


def test_already_above_the_ceiling_at_base_and_not_growing_is_a_note() -> None:
    r = _report([_m("python", 30)], [_m("python", 28)], [_m("python", 20)])
    assert r.warnings == []
    assert "already above" in r.markdown


def test_already_above_the_ceiling_and_growing_still_warns() -> None:
    body = "Host growth: outside world, sockets for #7\n"
    r = _report([_m("python", 30)], [_m("python", 31)], [_m("python", 20)], body)
    assert any("ceiling" in w for w in r.warnings)


def test_a_reason_inside_a_code_fence_still_counts() -> None:
    # Pinned behaviour: the check is a plain line match. The report shows the reason it found.
    body = "```\nHost growth: language core, records\n```\n"
    r = _report([_m("cpp", 10)], [_m("cpp", 15)], [_m("cpp", 10)], body)
    assert r.warnings == [] and "language core, records" in r.markdown


def test_quoted_and_list_reason_lines_do_not_count() -> None:
    for body in ("> Host growth: host edge\n", "- Host growth: host edge\n"):
        r = _report([_m("cpp", 10)], [_m("cpp", 15)], [_m("cpp", 10)], body)
        assert any("Host growth:" in w for w in r.warnings)


def test_the_reason_is_html_escaped_in_the_report() -> None:
    body = "Host growth: host edge <img src=x onerror=alert(1)>\n"
    r = _report([_m("cpp", 10)], [_m("cpp", 15)], [_m("cpp", 10)], body)
    assert "<img" not in r.markdown and "&lt;img" in r.markdown


def test_changes_to_the_baseline_or_tool_are_flagged() -> None:
    r = _report([_m("python", 10)], [_m("python", 10)], [_m("python", 10)], "",
                ["docs/architecture/host-size-baseline.json"])
    assert any("host-size-baseline.json" in w for w in r.warnings)


def test_the_report_always_ends_with_the_closing_line() -> None:
    for host in ("python", "cpp", "prelude"):
        r = _report([_m(host, 1)], [_m(host, 1)], [_m(host, 1)])
        assert r.markdown.rstrip("\n").endswith(host_size.CLOSING_LINE)
    assert "Prelude growth" not in _report([_m("cpp", 1)], [_m("cpp", 1)], [_m("cpp", 1)]).markdown


def _measurements_file(path: Path, *ms: dict) -> Path:
    """Write measurements `ms` to `path` in the `measure` output format and return the path."""
    path.write_text(json.dumps({"script_version": host_size.SCRIPT_VERSION,
                                "measurements": list(ms)}), encoding="utf-8")
    return path


def test_cli_annotations_format(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    base = _measurements_file(tmp_path / "b.json", _m("python", 10))
    head = _measurements_file(tmp_path / "h.json", _m("python", 12))
    rc = host_size.main(["report", "--base", str(base), "--head", str(head), "--baseline",
                         str(base), "--out", str(tmp_path / "r.md"), "--annotations"])
    assert rc == 0
    err = capsys.readouterr().err.splitlines()
    assert err and all(line.startswith("::warning title=Host size::") for line in err)


def test_cli_merge_adds_to_an_existing_file(genia_repo: Path, tmp_path: Path) -> None:
    first = tmp_path / "first.json"
    both = tmp_path / "both.json"
    assert host_size.main(["measure", "--repo", str(genia_repo), "--host", "python",
                           "--out", str(first)]) == 0
    assert host_size.main(["measure", "--repo", str(genia_repo), "--host", "prelude",
                           "--merge", str(first), "--out", str(both)]) == 0
    hosts = [m["host"] for m in json.loads(both.read_text())["measurements"]]
    assert hosts == ["python", "prelude"]


def test_cli_bad_report_input_exits_2(tmp_path: Path) -> None:
    good = _measurements_file(tmp_path / "g.json", _m("python", 1))
    bad = tmp_path / "bad.json"
    for text in ("not json", '{"measurements": [{"host": "python"}]}', "{}"):
        bad.write_text(text, encoding="utf-8")
        assert host_size.main(["report", "--base", str(bad), "--head", str(good),
                               "--baseline", str(good), "--out", str(tmp_path / "r.md")]) == 2


def test_cli_a_pr_body_that_is_not_utf8_still_reports(tmp_path: Path) -> None:
    m = _measurements_file(tmp_path / "m.json", _m("python", 1))
    body = tmp_path / "body.md"
    body.write_bytes(b"Host growth: host edge \xff\n")
    assert host_size.main(["report", "--base", str(m), "--head", str(m), "--baseline", str(m),
                           "--pr-body-file", str(body), "--out", str(tmp_path / "r.md")]) == 0


# --- second review follow-ups -----------------------------------------------------------------


@pytest.mark.parametrize("text", ["none", "None.", "n/a", "NA", "-", "none; CI only"])
def test_a_reason_line_that_says_none_is_no_reason_when_a_host_grows(text: str) -> None:
    r = _report([_m("cpp", 10)], [_m("cpp", 15)], [_m("cpp", 10)], f"Host growth: {text}\n")
    assert any("Host growth:" in w for w in r.warnings)


def test_a_reason_that_merely_starts_with_none_letters_counts() -> None:
    r = _report([_m("cpp", 10)], [_m("cpp", 15)], [_m("cpp", 10)], "Host growth: nonempty lists, #5\n")
    assert r.warnings == []


def test_merge_base_of_diverged_branches(genia_repo: Path) -> None:
    root = _git(genia_repo, "rev-parse", "HEAD")
    _git(genia_repo, "checkout", "-q", "-b", "left")
    left = _commit(genia_repo, {"src/genia/l.py": "l\n"}, "left")
    _git(genia_repo, "checkout", "-q", "-b", "right", root)
    right = _commit(genia_repo, {"src/genia/r.py": "r\n"}, "right")
    assert host_size.merge_base(genia_repo, left, right) == root


def test_unrelated_histories_have_no_merge_base(genia_repo: Path) -> None:
    _git(genia_repo, "checkout", "-q", "--orphan", "other")
    other = _commit(genia_repo, {"x.txt": "x\n"}, "unrelated")
    with pytest.raises(host_size.HostSizeError, match="no common ancestor"):
        host_size.merge_base(genia_repo, "main" if _git(genia_repo, "branch", "--list", "main") else "master", other)


def test_area_names_and_guarded_paths_are_escaped() -> None:
    base = [_m("python", 1, {"<b>.py": 1})]
    head = [_m("python", 1, {"<b>.py": 2})]
    r = _report(base, head, base, "Host growth: host edge\n", ["tools/<x>.py"])
    assert "<b>" not in r.markdown and "<x>" not in r.markdown
