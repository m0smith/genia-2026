"""R33 slice S2 RED: CLI options, usage errors, the reporter and JSON framing (issue #1279).

Contract: docs/design/r33-structured-diagnostics-contract.md §4.6, §7 and §8.
Design: docs/design/r33-structured-diagnostics-design.md §5.2, §5.3, §6 and §10 items 9-10.

These run the CLI as a subprocess and compare raw bytes, which a shared case cannot do
(design §8.3). Runtime errors are checked field by field, not as whole lines, because slices S3
and S4 add spans and specific codes to the same records; usage errors never carry a span, so
their lines are compared exactly.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
USAGE = b"usage: genia [-h] [-V] [-c COMMAND | -p PIPE] [--debug-stdio]\n"
SCHEMA = "genia.diagnostic.v1"
RECORD_ORDER = ["schema", "code", "severity", "message", "params", "span", "help", "related",
                "related_truncated"]
LIMIT_HELP = "(expected an integer from 0 to 256)"


def _run(args: list, *, stdin: bytes | None = None, env_extra: dict | None = None,
         cwd: Path | None = None) -> subprocess.CompletedProcess:
    """Run the Genia CLI with `args` (str or bytes) and capture raw bytes."""
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(REPO_ROOT / "src"), *([env["PYTHONPATH"]] if env.get("PYTHONPATH") else [])])
    env.pop("PYTHONIOENCODING", None)
    env["PYTHONUTF8"] = "1"  # a fixed child locale; a test may still set PYTHONIOENCODING
    env.update(env_extra or {})
    argv = [sys.executable, "-c", "from genia.interpreter import _main; raise SystemExit(_main())",
            *args]
    return subprocess.run(argv, input=stdin if stdin is not None else b"",
                          capture_output=True, env=env, cwd=str(cwd or REPO_ROOT), timeout=60)


def _usage_line(message: str) -> bytes:
    """The exact JSON line for a `genia.cli.usage` error with `message`."""
    record = {"schema": SCHEMA, "code": "genia.cli.usage", "severity": "error",
              "message": message, "params": {}}
    return (json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


def _human_usage(message: str, *, prog: str = "genia", usage: bytes = USAGE) -> bytes:
    """argparse's own usage-error bytes for `message`."""
    return usage + f"{prog}: error: {message}\n".encode()


def _only_json_record(stderr: bytes) -> dict:
    """Parse stderr as exactly one diagnostic line and check its framing and member order."""
    assert stderr.endswith(b"\n")
    lines = stderr.split(b"\n")[:-1]
    assert len(lines) == 1, stderr
    record = json.loads(lines[0].decode("utf-8"))
    assert list(record) == [key for key in RECORD_ORDER if key in record]
    assert record["schema"] == SCHEMA and record["severity"] == "error"
    return record


@pytest.fixture
def program(tmp_path: Path) -> Path:
    """A valid program file for modes that need a path."""
    path = tmp_path / "ok.genia"
    path.write_text("1\n", encoding="utf-8")
    return path


# --- The reporter and the two formats -------------------------------------------------------


def test_default_human_output_is_unchanged():
    result = _run(["-c", "1 / 0"])
    assert (result.returncode, result.stdout, result.stderr) == (
        1, b"", b"Error: exact division by zero\n")


def test_explicit_human_output_is_unchanged():
    result = _run(["-c", "1 / 0", "--error-format=human"])
    assert (result.returncode, result.stderr) == (1, b"Error: exact division by zero\n")


def test_json_mode_reports_one_unclassified_record():
    result = _run(["-c", "1 / 0", "--error-format=json"])
    assert (result.returncode, result.stdout) == (1, b"")
    record = _only_json_record(result.stderr)
    assert record["code"] == "genia.eval.unclassified"
    assert record["message"] == "exact division by zero"
    assert record["params"] == {}


def test_json_mode_in_file_mode(program: Path):
    program.write_text("x = 1\n1 / 0\n", encoding="utf-8")
    result = _run([str(program), "--error-format=json"])
    assert result.returncode == 1
    assert _only_json_record(result.stderr)["message"] == "exact division by zero"


def test_json_mode_in_pipe_mode():
    result = _run(["-p", "collect", "--error-format=json"], stdin=b"x\n")
    assert (result.returncode, result.stdout) == (1, b"")
    record = _only_json_record(result.stderr)
    assert record["message"].startswith("Pipe mode stage must produce a flow; received list.")


def test_json_mode_keeps_stdout_and_exit_code():
    result = _run(["-c", "print(1)\n1 / 0", "--error-format=json"])
    assert (result.returncode, result.stdout) == (1, b"1\n")


def test_json_mode_success_writes_nothing_to_stderr():
    result = _run(["-c", "1", "--error-format=json"])
    assert (result.returncode, result.stdout, result.stderr) == (0, b"1\n", b"")


def test_related_limit_zero_is_accepted_in_json_mode():
    # Truncating a real cause entry is S3's pipeline producer test.
    result = _run(["-c", "1 / 0", "--error-format=json", "--diagnostic-related-limit=0"])
    assert result.returncode == 1
    record = _only_json_record(result.stderr)
    assert (record["code"], record["message"]) == (
        "genia.eval.unclassified", "exact division by zero")
    assert "related" not in record and "related_truncated" not in record


# --- R8: last wins, space form, `--` ---------------------------------------------------------


@pytest.mark.parametrize("options, json_mode", [
    (["--error-format=json", "--error-format=human"], False),
    (["--error-format=human", "--error-format=json"], True),
    (["--error-format=bad", "--error-format=json"], True),
    (["--error-format", "json"], True),
    (["--error-format", "json", "--error-format", "human"], False),
])
def test_last_error_format_wins_in_either_form(options, json_mode):
    result = _run(["-c", "1 / 0", *options])
    assert result.returncode == 1
    if json_mode:
        assert _only_json_record(result.stderr)["message"] == "exact division by zero"
    else:
        assert result.stderr == b"Error: exact division by zero\n"


def test_options_before_the_command_are_recognised():
    result = _run(["--error-format=json", "-c", "1 / 0"])
    assert _only_json_record(result.stderr)["code"] == "genia.eval.unclassified"


def test_options_after_double_dash_are_program_data():
    result = _run(["-c", "argv()", "--", "--error-format=json",
                   "--diagnostic-related-limit=x"])
    assert (result.returncode, result.stderr) == (0, b"")
    assert result.stdout == b'["--error-format=json", "--diagnostic-related-limit=x"]\n'


def test_last_related_limit_wins():
    result = _run(["-c", "argv()", "--diagnostic-related-limit=x", "--diagnostic-related-limit=3"])
    assert (result.returncode, result.stdout, result.stderr) == (0, b"[]\n", b"")


@pytest.mark.parametrize("options", [
    ["--error-format=human"],
    ["--error-format", "human"],
    ["--error-format=json"],
    ["--error-format=bad", "--error-format=human"],
    ["--diagnostic-related-limit=3"],
    ["--diagnostic-related-limit", "0"],
    ["--error-format=json", "--diagnostic-related-limit=256", "a"],
])
def test_valid_options_are_consumed_not_passed_to_the_program(options):
    result = _run(["-c", "argv()", *options])
    expected = b'["a"]\n' if options[-1] == "a" else b"[]\n"
    assert (result.returncode, result.stdout, result.stderr) == (0, expected, b"")


# --- Usage errors in either format (C§4.6) ----------------------------------------------------


def test_human_usage_error_is_byte_identical():
    result = _run(["-c"])
    assert (result.returncode, result.stdout) == (2, b"")
    assert result.stderr == _human_usage("argument -c/--command: expected one argument")


def test_json_usage_error_for_a_missing_argument():
    result = _run(["--error-format=json", "-c"])
    assert (result.returncode, result.stdout) == (2, b"")
    assert result.stderr == _usage_line("error: argument -c/--command: expected one argument")


def test_json_usage_error_for_mutually_exclusive_modes():
    result = _run(["--error-format=json", "-c", "1", "-p", "2"])
    assert result.returncode == 2
    assert result.stderr == _usage_line(
        "error: argument -p/--pipe: not allowed with argument -c/--command")


def test_usage_error_before_the_option_is_accepted_stays_human():
    # `-c` fails before the parser accepts the later option (R8: "what the parser accepted").
    result = _run(["-c", "--error-format=json"])
    assert result.returncode == 2
    assert result.stderr == _human_usage("argument -c/--command: expected one argument")


def test_mode_selection_usage_error_follows_the_selected_format():
    result = _run(["--error-format=json", "--debug-stdio"])
    assert result.returncode == 2
    assert result.stderr == _usage_line("error: --debug-stdio requires a program path")


def test_invalid_error_format_is_a_human_usage_error():
    result = _run(["-c", "1", "--error-format=bad"])
    assert result.returncode == 2
    assert result.stderr == _human_usage(
        "argument --error-format: invalid choice: 'bad' (choose from human, json)")


def test_invalid_error_format_after_json_is_still_human():
    result = _run(["--error-format=json", "-c", "1", "--error-format=JSON"])
    assert result.returncode == 2
    assert result.stderr == _human_usage(
        "argument --error-format: invalid choice: 'JSON' (choose from human, json)")


@pytest.mark.parametrize("value", ["+5", "1_0", " 5", "5 ", "-1", "257", "", "abc", "1.0",
                                   "٣", "5\n"])
def test_invalid_related_limit_is_a_usage_error_in_the_selected_format(value):
    message = f"argument --diagnostic-related-limit: invalid value: '{value}' {LIMIT_HELP}"
    human = _run(["-c", "1", f"--diagnostic-related-limit={value}"])
    assert (human.returncode, human.stderr) == (2, _human_usage(message))
    as_json = _run(["-c", "1", "--error-format=json", f"--diagnostic-related-limit={value}"])
    assert (as_json.returncode, as_json.stderr) == (2, _usage_line(f"error: {message}"))


@pytest.mark.parametrize("value", ["0", "16", "256", "007"])
def test_valid_related_limits_are_accepted(value):
    result = _run(["-c", "argv()", "--diagnostic-related-limit", value])
    assert (result.returncode, result.stdout, result.stderr) == (0, b"[]\n", b"")


def test_invalid_format_is_checked_before_the_related_limit():
    result = _run(["-c", "1", "--error-format=bad", "--diagnostic-related-limit=+5"])
    assert result.stderr == _human_usage(
        "argument --error-format: invalid choice: 'bad' (choose from human, json)")


def test_invalid_format_is_checked_before_the_mode():
    result = _run(["--error-format=bad", "--debug-stdio"])
    assert result.returncode == 2
    assert result.stderr == _human_usage(
        "argument --error-format: invalid choice: 'bad' (choose from human, json)")


def test_abbreviation_d_is_now_ambiguous():
    # DF4 (decided): `--d` used to mean `--debug-stdio`.
    result = _run(["--d"])
    assert result.returncode == 2
    assert b"ambiguous option: --d" in result.stderr


# --- P4: excluded modes -----------------------------------------------------------------------


@pytest.mark.parametrize("option", ["--error-format=json", "--error-format=human",
                                    "--diagnostic-related-limit=3"])
def test_options_with_the_repl_are_a_usage_error(option):
    name = option.split("=")[0]
    result = _run([option])
    assert (result.returncode, result.stdout) == (2, b"")
    message = f"{name} cannot be used with the REPL"
    if option == "--error-format=json":
        assert result.stderr == _usage_line(f"error: {message}")
    else:
        assert result.stderr == _human_usage(message)


def test_with_both_options_the_repl_error_names_error_format():
    result = _run(["--diagnostic-related-limit=3", "--error-format=json"])
    assert result.returncode == 2
    assert result.stderr == _usage_line("error: --error-format cannot be used with the REPL")


@pytest.mark.parametrize("mode", ["--test", "--debug-stdio"])
def test_options_with_test_and_debug_modes_are_a_usage_error(mode, program: Path):
    as_json = _run([mode, str(program), "--error-format=json"])
    assert (as_json.returncode, as_json.stdout) == (2, b"")
    assert as_json.stderr == _usage_line(f"error: --error-format cannot be used with {mode}")
    human = _run([mode, str(program), "--diagnostic-related-limit=3"])
    assert (human.returncode, human.stdout) == (2, b"")
    assert human.stderr == _human_usage(f"--diagnostic-related-limit cannot be used with {mode}")


@pytest.mark.parametrize("subcommand", ["test", "serve"])
@pytest.mark.parametrize("argument", ["--error-format=json", "--error-format",
                                      "--diagnostic-related-limit=3",
                                      "--diagnostic-related-limit"])
def test_subcommands_reject_the_options_in_human_form(subcommand, argument):
    result = _run([subcommand, argument])
    assert (result.returncode, result.stdout) == (2, b"")
    name = argument.split("=")[0]
    assert result.stderr == _human_usage(
        f"{name} cannot be used with genia {subcommand}", prog=f"genia {subcommand}",
        usage=f"usage: genia {subcommand} [-h] file\n".encode())


def test_subcommand_still_treats_a_similar_name_as_a_file():
    result = _run(["test", "--error-formatting.genia"])
    assert result.returncode == 1
    assert result.stderr == (
        b"Error: [Errno 2] No such file or directory: '--error-formatting.genia'\n")


# --- Encoding (C§7.2, design §5.2) ------------------------------------------------------------


def test_lone_surrogate_in_a_usage_message_is_escaped_in_json():
    result = _run([b"--error-format=json", b"-\xff"])
    assert result.returncode == 2
    assert b"\\udcff" in result.stderr
    record = _only_json_record(result.stderr)
    assert record["message"] == (
        "error: expected a source file path when not using -c/--command or -p/--pipe; "
        "got option-like argument '-\udcff'")


def test_path_repr_is_ascii_in_a_runtime_record(tmp_path: Path):
    # The host's own text quotes the path with repr, so the surrogate arrives as the six
    # characters `\udcff` (inherited text, R11) and JSON escapes the backslash. The raw
    # surrogate case is the next test.
    result = _run([b"\xff.genia", b"--error-format=json"], cwd=tmp_path)
    assert result.returncode == 1
    assert b"'\\\\udcff.genia'" in result.stderr
    record = _only_json_record(result.stderr)
    assert record["message"] == "[Errno 2] No such file or directory: '\\udcff.genia'"


def test_lone_surrogate_in_a_runtime_message_is_escaped_in_json(tmp_path: Path):
    # zip_entries puts the path into its message as raw text, so U+DCFF reaches the record.
    result = _run([b"-c", b'zip_entries("\xff.genia")', b"--error-format=json"], cwd=tmp_path)
    assert result.returncode == 1
    assert b"file: \\udcff.genia" in result.stderr
    record = _only_json_record(result.stderr)
    assert record["message"] == "zip_entries could not read zip file: \udcff.genia"


def test_json_lines_are_utf8_whatever_the_stderr_encoding(tmp_path: Path):
    result = _run(["日本.genia", "--error-format=json"], cwd=tmp_path,
                  env_extra={"PYTHONIOENCODING": "latin-1"})
    assert result.returncode == 1
    record = _only_json_record(result.stderr)
    assert record["message"] == "[Errno 2] No such file or directory: '日本.genia'"
    assert "日本".encode("utf-8") in result.stderr


def test_human_output_keeps_the_locale_encoding(tmp_path: Path):
    result = _run(["日本.genia"], cwd=tmp_path, env_extra={"PYTHONIOENCODING": "latin-1"})
    assert result.stderr == (
        b"Error: [Errno 2] No such file or directory: '\\u65e5\\u672c.genia'\n")


@pytest.mark.parametrize("options", [[], ["--error-format=json"]])
def test_program_write_of_a_lone_surrogate_still_exits_zero(options):
    result = _run(["-c", 'write(stderr, "\\udcff")\n0', *options])
    assert result.returncode == 0


# --- Framing: R9's four byte cases (C§7.2) --------------------------------------------------


@pytest.mark.parametrize("prefix_source, prefix", [
    ("", b""),
    ('write(stderr, "warn")\n', b"warn\n"),
    ('write(stderr, "warn")\nwrite(stderr, "")\n', b"warn\n"),
    ('write(stderr, "warn\\n")\n', b"warn\n"),
])
def test_json_line_starts_at_a_line_start(prefix_source, prefix):
    result = _run(["-c", prefix_source + "1 / 0", "--error-format=json"])
    assert result.returncode == 1
    assert result.stderr.startswith(prefix)
    assert _only_json_record(result.stderr[len(prefix):])["message"] == "exact division by zero"


def test_framing_newline_and_line_are_utf8_after_a_utf16_program_write():
    result = _run(["-c", 'write(stderr, "warn")\n1 / 0', "--error-format=json"],
                  env_extra={"PYTHONIOENCODING": "utf-16-le"})
    program_bytes = "warn".encode("utf-16-le")
    assert result.stderr.startswith(program_bytes + b"\n{")
    rest = result.stderr[len(program_bytes) + 1:]
    assert _only_json_record(rest)["message"] == "exact division by zero"


def test_human_mode_adds_no_framing_newline():
    result = _run(["-c", 'write(stderr, "warn")\n1 / 0'])
    assert result.stderr == b"warnError: exact division by zero\n"


# --- The sink and write_json_line (design §5.2, §5.3) -----------------------------------------


def _sink(stream):
    """A runtime-style stderr sink over `stream`."""
    from genia.values import GeniaOutputSink
    return GeniaOutputSink("stderr", stream=stream, swallow_broken_pipe=True)


def test_sink_tracks_whether_the_last_non_empty_write_ended_a_line():
    sink = _sink(io.StringIO())
    assert sink.at_line_start is True
    sink.write_text("warn")
    assert sink.at_line_start is False
    sink.write_text("")
    assert sink.at_line_start is False
    sink.write_text("ed\n")
    assert sink.at_line_start is True


def test_sink_diagnostic_line_adds_the_framing_newline_once():
    stream = io.StringIO()
    sink = _sink(stream)
    sink.write_text("warn")
    sink.write_diagnostic_line('{"a":1}')
    sink.write_diagnostic_line('{"b":2}')
    assert stream.getvalue() == 'warn\n{"a":1}\n{"b":2}\n'
    assert sink.at_line_start is True


def test_write_json_line_encodes_utf8_on_the_byte_buffer():
    from genia.diagnostics import write_json_line
    raw = io.BytesIO()
    stream = io.TextIOWrapper(raw, encoding="latin-1", write_through=False)
    stream.write("warn")
    write_json_line(stream, '{"m":"日本"}', at_line_start=False)
    assert raw.getvalue() == b"warn\n" + '{"m":"日本"}\n'.encode("utf-8")


def test_write_json_line_on_a_text_only_stream_writes_text():
    from genia.diagnostics import write_json_line
    stream = io.StringIO()
    write_json_line(stream, '{"m":"x"}', at_line_start=True)
    assert stream.getvalue() == '{"m":"x"}\n'


# --- GREEN review regressions (Codex) ---------------------------------------------------------


def test_a_very_long_out_of_range_limit_is_a_usage_error():
    value = "1" + "0" * 4300  # past CPython's int() digit limit
    result = _run(["-c", "argv()", "--error-format=json", f"--diagnostic-related-limit={value}"])
    assert result.returncode == 2
    assert result.stderr == _usage_line(
        f"error: argument --diagnostic-related-limit: invalid value: '{value}' {LIMIT_HELP}")


def test_a_long_zero_padded_limit_is_accepted():
    result = _run(["-c", "argv()", "--diagnostic-related-limit=" + "0" * 4301 + "1"])
    assert (result.returncode, result.stdout, result.stderr) == (0, b"[]\n", b"")


class _UnrenderableInPipe(RuntimeError):
    """An exception whose message cannot be rendered (contract §10, A7)."""

    def __str__(self):
        """Fail to render."""
        raise RuntimeError("boom")


@pytest.mark.parametrize("error_format", ["human", "json"])
def test_pipe_mode_reports_an_unrenderable_error_under_a7(monkeypatch, capsys, error_format):
    import genia.interpreter as interpreter

    def fail(*args, **kwargs):
        """Raise the unrenderable error from the pipe program."""
        raise _UnrenderableInPipe()

    monkeypatch.setattr(interpreter, "run_source", fail)
    mode = interpreter.ExecutionMode(kind="pipe", source="map(f)", error_format=error_format)
    assert interpreter._run_execution_mode(mode) == 1
    err = capsys.readouterr().err
    if error_format == "human":
        assert err == "Error: boom\n"
    else:
        assert _only_json_record(err.encode())["message"] == "boom"


class _RendersOnceThenRecovers(RuntimeError):
    """Fails on its first render and succeeds afterwards, counting renders."""

    calls = 0

    def __str__(self):
        """Fail the first time, then return different text."""
        type(self).calls += 1
        if type(self).calls == 1:
            raise RuntimeError("first render failed")
        return "second render succeeded"


@pytest.mark.parametrize("error_format", ["human", "json"])
def test_pipe_mode_renders_the_error_once_and_keeps_the_first_failure(
        monkeypatch, capsys, error_format):
    import genia.interpreter as interpreter

    def fail(*args, **kwargs):
        """Raise the error from the pipe program."""
        raise _RendersOnceThenRecovers()

    _RendersOnceThenRecovers.calls = 0
    monkeypatch.setattr(interpreter, "run_source", fail)
    mode = interpreter.ExecutionMode(kind="pipe", source="map(f)", error_format=error_format)
    assert interpreter._run_execution_mode(mode) == 1
    err = capsys.readouterr().err
    if error_format == "human":
        assert err == "Error: first render failed\n"
    else:
        assert _only_json_record(err.encode())["message"] == "first render failed"
    assert _RendersOnceThenRecovers.calls == 1
