"""R33 Phase 7 (#1282): the diagnostics cheatsheet's CLI transcripts execute as shown.

Each case runs this checkout's CLI as a subprocess, pins stdout, stderr and the exit code, and
asserts that the cheatsheet shows the documented text, so the page cannot drift from the
implementation.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CHEATSHEET = ROOT / "docs/cheatsheet/diagnostics.md"
CLI_MAIN = "from genia.interpreter import _main; raise SystemExit(_main())"  # the `genia` script
APP = "x = 1\ny = 2\ng(1)\n"
APP_JSON = (
    '{"schema":"genia.diagnostic.v1","code":"genia.name.undefined","severity":"error",'
    '"message":"Undefined name: g","params":{"name":"g"},"span":{"file":"app.genia","line":3,'
    '"column":1,"end_line":3,"end_column":2,"start_offset":12,"end_offset":13}}'
)
PIPE_STDERR = (
    "Error: pipeline stage 3 failed in Flow mode at sum [<pipe>:1]: stage received flow; "
    "sum expected a list, received flow\n"
    "  --> <pipe>:1:19\n"
    "Pipe mode passes a Flow, not a materialized list.\n"
    "Did you mean: collect |> sum\n"
    "Or use -c/--command for the full pipeline.\n"
)


def _genia(args: list[str], cwd: Path, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    """Run this checkout's `genia` CLI entry point in `cwd` and capture its text output."""
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(ROOT / "src"), *([env["PYTHONPATH"]] if env.get("PYTHONPATH") else [])])
    env.pop("PYTHONIOENCODING", None)
    env["PYTHONUTF8"] = "1"
    return subprocess.run(
        [sys.executable, "-c", CLI_MAIN, *args], cwd=cwd, input=stdin, env=env,
        text=True, capture_output=True, check=False, encoding="utf-8", timeout=60,
    )


def _guide() -> str:
    """The cheatsheet text, read fresh for each assertion."""
    return CHEATSHEET.read_text(encoding="utf-8")


def test_guide_shows_the_fixture_it_runs() -> None:
    assert "$ printf 'x = 1\\ny = 2\\ng(1)\\n' > app.genia" in _guide()


@pytest.mark.parametrize(
    ("args", "stdout", "stderr", "exit_code", "shown"),
    [
        (["app.genia"], "", "Error: Undefined name: g\n  --> app.genia:3:1\n", 1,
         "Error: Undefined name: g\n  --> app.genia:3:1"),
        (["app.genia", "--error-format=json"], "", APP_JSON + "\n", 1, APP_JSON),
        (["-c", "print argv()", "--", "--error-format=json"], '["--error-format=json"]\n', "", 0,
         "`genia -c 'print argv()' -- --error-format=json`\n  prints `[\"--error-format=json\"]`"),
        (["-c", 'err("bad")'], 'err("bad")\n', "", 0, "prints `err(\"bad\")` and exits 0"),
    ],
)
def test_cheatsheet_transcript_matches_the_cli(tmp_path: Path, args, stdout, stderr, exit_code, shown) -> None:
    (tmp_path / "app.genia").write_text(APP, encoding="utf-8")
    result = _genia(args, tmp_path)
    assert (result.stdout, result.stderr, result.returncode) == (stdout, stderr, exit_code)
    assert shown in _guide()


def test_unclassified_multiline_message_keeps_its_lines_and_no_location(tmp_path: Path) -> None:
    result = _genia(["-c", '_syntax_error("first\\nsecond")'], tmp_path)
    assert (result.stdout, result.stderr, result.returncode) == ("", "Error: first\nsecond\n", 1)
    assert "the message may span several lines" in _guide()
    assert "gets no `-->` line" in _guide()


def test_pipe_guidance_help_lines_follow_the_location_line(tmp_path: Path) -> None:
    result = _genia(["-p", "map(parse_int) |> sum"], tmp_path, stdin="a\n")
    assert (result.stdout, result.stderr, result.returncode) == ("", PIPE_STDERR, 1)
    assert "printed after the `-->` line (for example `-p 'map(parse_int) |> sum'`" in _guide()
    assert "suggests `collect |> sum`" in _guide()
