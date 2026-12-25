"""R33 Phase 7 (#1282): the diagnostics cheatsheet's CLI transcripts execute as shown.

Each case runs the real CLI as a subprocess and asserts both that the output matches and that the
cheatsheet shows exactly that output, so the page cannot drift from the implementation.
"""
from __future__ import annotations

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


def _genia(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", CLI_MAIN, *args],
        cwd=cwd, text=True, capture_output=True, check=False, encoding="utf-8",
    )


@pytest.mark.parametrize(
    ("args", "stream", "expected", "exit_code"),
    [
        (["app.genia"], "stderr", "Error: Undefined name: g\n  --> app.genia:3:1\n", 1),
        (["app.genia", "--error-format=json"], "stderr", APP_JSON + "\n", 1),
        (["-c", "print argv()", "--", "--error-format=json"], "stdout", '["--error-format=json"]\n', 0),
        (["-c", 'err("bad")'], "stdout", 'err("bad")\n', 0),
    ],
)
def test_cheatsheet_transcript_matches_the_cli(tmp_path: Path, args, stream, expected, exit_code) -> None:
    (tmp_path / "app.genia").write_text(APP, encoding="utf-8")
    result = _genia(args, tmp_path)
    assert getattr(result, stream) == expected
    assert result.returncode == exit_code
    assert expected.rstrip("\n") in CHEATSHEET.read_text(encoding="utf-8")


def test_unclassified_multiline_message_keeps_its_lines_and_no_location(tmp_path: Path) -> None:
    result = _genia(["-c", '_syntax_error("first\\nsecond")'], tmp_path)
    assert result.stderr == "Error: first\nsecond\n"
    assert result.returncode == 1


def test_pipe_guidance_help_lines_follow_the_location_line(tmp_path: Path) -> None:
    result = subprocess.run(
        [sys.executable, "-c", CLI_MAIN, "-p", "map(parse_int) |> sum"], cwd=tmp_path, input="a\n",
        text=True, capture_output=True, check=False, encoding="utf-8",
    )
    assert "\n  --> <pipe>:1:19\nPipe mode passes a Flow, not a materialized list.\nDid you mean: collect |> sum\n" in result.stderr
    assert result.returncode == 1
    assert "`collect |> sum`" in CHEATSHEET.read_text(encoding="utf-8")
