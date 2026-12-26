"""R33 slice S3 RED: runtime producers, spans and the location line (issue #1279).

Contract: docs/design/r33-structured-diagnostics-contract.md §4.3-§4.5, §4.8, §5, §5.1 and §9.
Design: docs/design/r33-structured-diagnostics-design.md §3.4, §4.2, §4.3, §7, §9 and §10
items 3 and 5-8.

These run the CLI as a subprocess, as S2's tests do, because the reporter, the source-unit table
and the `-->` line exist only on the CLI path (design §8.3). The shared cases under `spec/` pin the
human bytes of the existing exact-stderr cases; these pin the JSON records, the spans and the
cases a shared case cannot express (a patched base directory, a patched library loader, raw
files with CRLF or a lone `\\r`).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "genia.diagnostic.v1"
RECORD_ORDER = ["schema", "code", "severity", "message", "params", "span", "help", "related",
                "related_truncated"]
CLI_MAIN = "from genia.interpreter import _main; raise SystemExit(_main())"


def _run(args: list, *, stdin: bytes | None = None, cwd: Path | None = None,
         bootstrap: str = CLI_MAIN) -> subprocess.CompletedProcess:
    """Run the Genia CLI with `args` and capture raw bytes; `bootstrap` may patch the host first."""
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(REPO_ROOT / "src"), *([env["PYTHONPATH"]] if env.get("PYTHONPATH") else [])])
    env.pop("PYTHONIOENCODING", None)
    env["PYTHONUTF8"] = "1"
    argv = [sys.executable, "-c", bootstrap, *args]
    return subprocess.run(argv, input=stdin if stdin is not None else b"",
                          capture_output=True, env=env, cwd=str(cwd or REPO_ROOT), timeout=60)


def _record(args: list, **kwargs) -> dict:
    """Run in JSON mode, check exit 1 and the framing, and return the one record."""
    completed = _run([*args, "--error-format=json"], **kwargs)
    assert completed.returncode == 1, completed
    stderr = completed.stderr
    assert stderr.endswith(b"\n")
    lines = stderr.split(b"\n")[:-1]
    assert len(lines) == 1, stderr
    record = json.loads(lines[0].decode("utf-8"))
    assert list(record) == [key for key in RECORD_ORDER if key in record]
    assert record["schema"] == SCHEMA and record["severity"] == "error"
    return record


def _human(args: list, **kwargs) -> bytes:
    """Run in the default human format, check exit 1, and return stderr."""
    completed = _run(args, **kwargs)
    assert completed.returncode == 1, completed
    return completed.stderr


def _span(file: str, line: int, column: int, end_line: int, end_column: int, start: int,
          end: int) -> dict:
    """A JSON span object, members in contract order."""
    return {"file": file, "line": line, "column": column, "end_line": end_line,
            "end_column": end_column, "start_offset": start, "end_offset": end}


def _command_span(source: str, needle: str, *, occurrence: int = 1) -> dict:
    """The `<command>` span of the `occurrence`-th `needle` in a single-line or multi-line source.

    Derived from the text itself, so a test's expected span is checked against the source rather
    than copied from an implementation's output.
    """
    start = -1
    for _ in range(occurrence):
        start = source.index(needle, start + 1)
    end = start + len(needle)
    line = source.count("\n", 0, start) + 1
    column = start - (source.rfind("\n", 0, start) + 1) + 1
    end_line = source.count("\n", 0, end) + 1
    end_column = end - (source.rfind("\n", 0, end) + 1) + 1
    return _span("<command>", line, column, end_line, end_column, start, end)


# --- genia.name.undefined (C§4.3) ------------------------------------------------------------


def test_undefined_name_record_has_the_name_and_the_reference_span():
    source = "println(nope)"
    record = _record(["-c", source])
    assert record["code"] == "genia.name.undefined"
    assert record["message"] == "Undefined name: nope"
    assert record["params"] == {"name": "nope"}
    assert record["span"] == _command_span(source, "nope")


def test_called_undefined_name_reports_the_name_reference_not_the_call():
    """`missing(1)`: the span is `missing`, not `missing(1)` (design §4.2)."""
    source = "missing(1)"
    record = _record(["-c", source])
    assert record["code"] == "genia.name.undefined"
    assert record["span"] == _command_span(source, "missing")
    assert _human(["-c", source]) == b"Error: Undefined name: missing\n  --> <command>:1:1\n"


def test_undefined_name_in_a_guard_reports_the_guard_reference():
    source = "f(x) ? undefined_guard(x) = 2\nf(0)"
    record = _record(["-c", source])
    assert record["code"] == "genia.name.undefined"
    assert record["params"] == {"name": "undefined_guard"}
    assert record["span"] == _command_span(source, "undefined_guard")


# --- genia.match.no_case and genia.match.no_function (C§4.4) ---------------------------------


def test_pattern_miss_is_no_case_with_the_call_span():
    source = "f(1) = 1\nf(2)"
    record = _record(["-c", source])
    assert record["code"] == "genia.match.no_case"
    assert record["message"] == "No matching case for function f/1 with arguments [2]"
    assert record["params"] == {"function": "f", "arity": 1, "arguments": "[2]"}
    assert record["span"] == _command_span(source, "f(2)")


def test_arity_miss_is_no_function_with_available_and_the_call_span():
    source = "f(1) = 1\nf(1, 2)"
    record = _record(["-c", source])
    assert record["code"] == "genia.match.no_function"
    assert record["message"] == "No matching function: f/2. Available: f/1"
    assert record["params"] == {"function": "f", "arity": 2, "available": ["f/1"]}
    assert record["span"] == _command_span(source, "f(1, 2)")


def test_available_follows_the_message_order_not_declaration_order():
    source = "f(x, y, z) = 3\nf(x) = 1\nf(1, 2)"
    record = _record(["-c", source])
    assert record["message"] == "No matching function: f/2. Available: f/1, f/3"
    assert record["params"]["available"] == ["f/1", "f/3"]


def test_anonymous_pattern_lambda_miss_is_no_case_without_function():
    """R12: any anonymous miss is `no_case`; the call span includes the callee's parentheses."""
    source = "(([a, b]) -> a + b)([1])"
    record = _record(["-c", source])
    assert record["code"] == "genia.match.no_case"
    assert record["message"] == "No matching case for arguments [[1]]"
    assert record["params"] == {"arity": 1, "arguments": "[[1]]"}
    assert record["span"] == _command_span(source, source)
    assert _human(["-c", source]) == (
        b"Error: No matching case for arguments [[1]]\n  --> <command>:1:1\n")


@pytest.mark.parametrize(("source", "message", "params"), [
    ("((x) -> x)(1, 2)", "lambda expected 1 args, got 2",
     {"arity": 2, "expected_arity": 1, "at_least": False}),
    ("((x, ..rest) -> x)()", "lambda expected at least 1 args, got 0",
     {"arity": 0, "expected_arity": 1, "at_least": True}),
])
def test_plain_lambda_arity_miss_is_no_case_with_expected_arity(source, message, params):
    """R14: both plain-lambda messages, with no `arguments` and no `function`."""
    record = _record(["-c", source])
    assert record["code"] == "genia.match.no_case"
    assert record["message"] == message
    assert record["params"] == params
    assert record["span"] == _command_span(source, source)


def test_lambda_arity_miss_inside_a_host_function_reports_the_user_call():
    """C§5.1: the lambda is called by the host `map2`, so the span is the user-source call."""
    source = "map2((x) -> x, [1], [2])"
    record = _record(["-c", source])
    assert record["code"] == "genia.match.no_case"
    assert record["span"] == _command_span(source, source)


UNRENDERABLE = "p(x, 0) = x\np(x, n) = p(x * x, n - 1)\nf(0) = 1\nf(p(10, 14))"
# The A7 fallback depends on the host's integer-rendering limit, a host detail (R22), so these
# tests set Python's default limit themselves rather than inherit the environment's.
DIGIT_LIMIT = "import sys\nsys.set_int_max_str_digits(4300)\n" + CLI_MAIN


def test_unrenderable_arguments_keep_no_case_with_the_limit_message():
    """A7 and DF6: the rendering failure's message, every param but `arguments`, the call span."""
    assert _human(["-c", UNRENDERABLE], bootstrap=DIGIT_LIMIT) == (
        b"Error: numeric-resource-limit\n  --> <command>:4:1\n")
    record = _record(["-c", UNRENDERABLE], bootstrap=DIGIT_LIMIT)
    assert record["code"] == "genia.match.no_case"
    assert record["message"] == "numeric-resource-limit"
    assert record["params"] == {"function": "f", "arity": 1}
    assert record["span"] == _command_span(UNRENDERABLE, "f(p(10, 14))")


def test_unrenderable_arguments_beside_a_protected_value_reveal_neither():
    """#1283 audit (A7 with C§9): an argument list holding a protected value and an unrenderable
    number reports only the limit message, `function` and `arity`; the payload never appears."""
    source = PROTECTED.rsplit("f(1) = 0", 1)[0] + "p(x, 0) = x\np(x, n) = p(x * x, n - 1)\nf(0) = 1\nf([token, p(10, 14)])"
    completed = _run(["-c", source, "--error-format=json"], bootstrap=DIGIT_LIMIT)
    assert b"S3_PAYLOAD_SENTINEL" not in completed.stdout + completed.stderr
    record = _record(["-c", source], bootstrap=DIGIT_LIMIT)
    assert record["code"] == "genia.match.no_case"
    assert record["message"] == "numeric-resource-limit"
    assert record["params"] == {"function": "f", "arity": 1}
    assert record["span"] == _command_span(source, "f([token, p(10, 14)])")


def test_unrenderable_arguments_in_an_open_function_keep_its_class_and_cause():
    """Design §1: `OpenFunctionNoMatchingCaseError`, with the limit error as `__cause__`."""
    from genia import diagnostics
    from genia.callable import OpenFunctionNoMatchingCaseError
    from genia.numeric_runtime import NumericResourceLimitError
    from genia.interpreter import make_program_env, run_source

    previous = sys.get_int_max_str_digits()
    sys.set_int_max_str_digits(4300)  # the host limit A7 depends on, not the environment's
    try:
        env = make_program_env(cli_args=[])
        value = run_source("p(x, 0) = x\np(x, n) = p(x * x, n - 1)\np(10, 14)", env,
                           filename="<command>")
        error = OpenFunctionNoMatchingCaseError(("main", "f"), 1, (value,))
        assert isinstance(error.__cause__, NumericResourceLimitError)
        assert str(error) == "numeric-resource-limit"
        diag = diagnostics.build(error, units=diagnostics.SourceUnits())
    finally:
        sys.set_int_max_str_digits(previous)
    assert diag.code == "genia.match.no_case"
    assert dict(diag.params) == {"function": "f", "arity": 1}


def test_unrenderable_arguments_in_an_open_function_through_the_cli():
    source = "open f(0) = 0\np(x, 0) = x\np(x, n) = p(x * x, n - 1)\nf(p(10, 14))"
    record = _record(["-c", source], bootstrap=DIGIT_LIMIT)
    assert record["code"] == "genia.match.no_case"
    assert record["message"] == "numeric-resource-limit"
    assert record["params"] == {"function": "f", "arity": 1}
    assert record["span"] == _command_span(source, "f(p(10, 14))")


def test_report_time_stub_keeps_a_seeded_arguments_param():
    """Design §7: a tagged stub whose `str` raises keeps every param, `arguments` included."""
    from genia import diagnostics

    class Stub(RuntimeError):
        """An error whose message cannot be rendered."""

        def __str__(self) -> str:
            """Fail the way an unrenderable message would."""
            raise RuntimeError("boom")

    units = diagnostics.SourceUnits()
    units.register_text("<command>", "f(2)", display="<command>", user=True)
    error = diagnostics.tag(Stub(), "genia.match.no_case", function="f", arity=1,
                            arguments="[2]")
    from genia.lexer import SourceSpan

    diagnostics.note_span(error, SourceSpan("<command>", 1, 1, 1, 4, 0, 3), units)
    diag = diagnostics.build(error, units=units)
    assert diag.message == "boom"
    assert dict(diag.params) == {"function": "f", "arity": 1, "arguments": "[2]"}
    assert diagnostics.render_human(diag) == ["Error: boom", "  --> <command>:1:1"]


# --- Protected values (C§9, design §10 item 6) ----------------------------------------------

PROTECTED = (
    'provider = config_provider([{kind: quote(values), values: {S3_KEY_SENTINEL: '
    '"S3_PAYLOAD_SENTINEL"}}]) |> unwrap_or(none)\n'
    'token = secret_get(provider, "S3_KEY_SENTINEL", quote(fixture_use)) |> unwrap_or(none)\n'
    "f(1) = 0\n"
    "f([token])"
)


def test_protected_value_nested_in_arguments_never_appears():
    human = _human(["-c", PROTECTED])
    assert human == (b"Error: No matching case for function f/1 with arguments [[<protected>]]\n"
                     b"  --> <command>:4:1\n")
    completed = _run(["-c", PROTECTED, "--error-format=json"])
    assert b"S3_PAYLOAD_SENTINEL" not in completed.stderr + completed.stdout
    record = _record(["-c", PROTECTED])
    assert record["params"] == {"function": "f", "arity": 1, "arguments": "[[<protected>]]"}
    assert record["span"] == _command_span(PROTECTED, "f([token])")


# --- genia.pipeline.stage_failed (C§4.5) -----------------------------------------------------


def test_pipeline_failure_has_stage_params_the_stage_span_and_the_cause():
    source = "[1, 2] |> map((x) -> x + nope)"
    assert _human(["-c", source]) == (
        b"Error: pipeline stage 1 failed in Value mode at map((x) -> ...) [<command>:1]: "
        b"stage received list; Undefined name: nope\n  --> <command>:1:11\n")
    record = _record(["-c", source])
    assert record["code"] == "genia.pipeline.stage_failed"
    assert record["params"] == {"stage": 1, "mode": "Value", "stage_text": "map((x) -> ...)",
                                "received": "list"}
    assert record["span"] == _command_span(source, "map((x) -> x + nope)")
    assert record["related"] == [{
        "relation": "cause", "of": 0, "code": "genia.name.undefined",
        "message": "Undefined name: nope", "params": {"name": "nope"},
        "span": _command_span(source, "nope"),
    }]


def test_pipeline_explicit_bridge_mode_param():
    source = ('f(x) = "b" -> err("boom", {n: 1}) | x -> some(x)\n'
              'lines(["a", "b", "c"]) |> map(f) |> keep_some |> collect')
    record = _record(["-c", source])
    assert record["code"] == "genia.pipeline.stage_failed"
    assert record["params"]["mode"] == "Explicit bridge"
    assert record["params"]["stage"] == 3
    assert record["params"]["stage_text"] == "collect"
    assert record["span"] == _command_span(source, "collect")


def test_tail_stage_failure_reports_the_stage_where_the_deferred_call_was_written():
    """C§5.1 row 3: a deferred tail call fails after its stage returned."""
    source = "d(x) = x / 0\ng(y) = y |> d\nf() = 1 |> g\nf()\n"
    record = _record(["-c", source])
    assert record["code"] == "genia.pipeline.stage_failed"
    assert record["params"]["stage_text"] == "d"
    assert record["span"] == _command_span(source, "d", occurrence=2)


def test_deferred_call_failure_reports_the_call_where_it_was_written():
    """C§5.1 row 3 for a plain tail call: `f(x)` on line 2, not the caller `g(2)` on line 3."""
    source = "f(0) = 1\ng(x) = f(x)\ng(2)"
    record = _record(["-c", source])
    assert record["code"] == "genia.match.no_case"
    assert record["params"] == {"function": "f", "arity": 1, "arguments": "[2]"}
    assert record["span"] == _command_span(source, "f(x)")


def test_preserved_error_from_a_fused_callback_is_not_wrapped():
    """Design §4.3: an error carrying `_genia_preserve_pipeline_error` keeps its own code."""
    source = "evolve(0, inc) |> map((x) -> nope) |> take(1) |> collect"
    record = _record(["-c", source])
    assert record["code"] == "genia.name.undefined"
    assert record["message"] == "Undefined name: nope"
    assert record["params"] == {"name": "nope"}
    assert record["span"] == _command_span(source, "nope")
    assert "related" not in record
    assert _human(["-c", source]) == b"Error: Undefined name: nope\n  --> <command>:1:30\n"


def test_inner_pipeline_failure_is_not_wrapped_again():
    """A nested stage failure keeps the inner wrapper's record and span (design §4.3)."""
    source = "g(x) = x |> nope\n[1] |> g"
    record = _record(["-c", source])
    assert record["code"] == "genia.pipeline.stage_failed"
    assert record["params"] == {"stage": 1, "mode": "Value", "stage_text": "nope",
                                "received": "list"}
    assert record["span"] == _command_span(source, "nope")
    assert len(record["related"]) == 1


def test_related_limit_zero_drops_the_cause_and_marks_truncation():
    source = "[1, 2] |> map((x) -> x + nope)"
    record = _record(["-c", source, "--diagnostic-related-limit=0"])
    assert record["code"] == "genia.pipeline.stage_failed"
    assert "related" not in record
    assert record["related_truncated"] == 1  # C§3: how many entries the limit dropped


def test_padded_shell_stage_span_covers_the_whole_stage():
    source = '"a" |> $(  false  )'
    record = _record(["-c", source])
    assert record["code"] == "genia.pipeline.stage_failed"
    assert record["params"]["stage_text"] == "$(false)"
    assert record["span"] == _command_span(source, "$(  false  )")


@pytest.mark.parametrize(("source", "host_name", "received"), [
    ("cell(1) |> nope", "GeniaCell", "cell"),
    ("sheet([]) |> nope", "GeniaSheet", "sheet"),
])
def test_received_uses_the_genia_name_while_the_message_keeps_todays_text(
        source, host_name, received):
    """DF5: the message is byte-identical; only the param uses the Genia name."""
    record = _record(["-c", source])
    assert f"stage received {host_name}; Undefined name: nope" in record["message"]
    assert record["params"]["received"] == received


def test_received_names_an_option_recursively():
    record = _record(["-c", "some(cell(1)) |> nope"])
    assert "pipeline value was some(GeniaCell) (auto-unwrapped)" in record["message"]
    assert record["params"]["received"] == "some(cell)"


# --- Pipe mode (design §4.3, §9) -------------------------------------------------------------


def test_pipe_failure_in_the_user_text_indexes_the_typed_text():
    """P6: offsets index the `-p` text, not the wrapper around it."""
    record = _record(["-p", "map(nope)"], stdin=b"x\n")
    assert record["code"] == "genia.pipeline.stage_failed"
    assert record["params"]["stage"] == 2
    assert record["span"] == _span("<pipe>", 1, 1, 1, 10, 0, 9)
    assert record["related"][0]["span"] == _span("<pipe>", 1, 5, 1, 9, 4, 8)


def test_pipe_wrapper_failure_record_is_byte_for_byte():
    """§9 "Absent location" (DF1): no span, `stage_text` run, guidance on the same line."""
    completed = _run(["-p", "collect", "--error-format=json"], stdin=b"x\n")
    assert completed.returncode == 1
    assert completed.stderr == (
        b'{"schema":"genia.diagnostic.v1","code":"genia.pipeline.stage_failed","severity":"error",'
        b'"message":"Pipe mode stage must produce a flow; received list. Use -c/--command when you '
        b'want a final value such as `collect |> sum` or `collect |> count`.","params":{"stage":3,'
        b'"mode":"Value","stage_text":"run","received":"list"},"related":[{"relation":"cause",'
        b'"of":0,"code":"genia.eval.unclassified","message":"run expected a flow, received list",'
        b'"params":{}}]}\n')


def test_pipe_guidance_on_later_lines_becomes_help():
    completed = _run(["-p", "parse_int"], stdin=b"x\n")
    assert completed.returncode == 1
    assert completed.stderr == (
        b"Error: pipeline stage 2 failed in Flow mode at parse_int [<pipe>:1]: stage received "
        b"flow; parse_int expected a string, received flow\n"
        b"  --> <pipe>:1:1\n"
        b"Pipe mode passes a Flow through each stage, not one item at a time.\n"
        b"Did you mean: map(parse_int) or keep_some(parse_int)\n")
    record = _record(["-p", "parse_int"], stdin=b"x\n")
    assert record["message"] == (
        "pipeline stage 2 failed in Flow mode at parse_int [<pipe>:1]: stage received flow; "
        "parse_int expected a string, received flow")
    assert record["help"] == [
        "Pipe mode passes a Flow through each stage, not one item at a time.",
        "Did you mean: map(parse_int) or keep_some(parse_int)",
    ]
    assert record["span"] == _span("<pipe>", 1, 1, 1, 10, 0, 9)


@pytest.mark.parametrize(("text", "message", "span"), [
    ("stdin |> map(trim)", "Do not use stdin in pipe mode; stdin is provided automatically",
     _span("<pipe>", 1, 1, 1, 6, 0, 5)),
    ("map(trim) |> run", "Do not use run in pipe mode; run is implicit in pipe mode",
     _span("<pipe>", 1, 14, 1, 17, 13, 16)),
    ("x = 1", "Pipe mode expression must be a single stage expression, not a full program",
     _span("<pipe>", 1, 1, 1, 6, 0, 5)),
    ("a\nb", "Pipe mode expression must be a single stage expression, not a full program",
     _span("<pipe>", 2, 1, 2, 2, 2, 3)),
    ("", "Pipe mode expression must be a single stage expression, not a full program", None),
])
def test_pipe_wrong_shape_is_parse_unclassified_with_its_span(text, message, span):
    """R5: the shape errors are parse-phase; the span is the offending node, none for `''`."""
    record = _record(["-p", text], stdin=b"x\n")
    assert record["code"] == "genia.parse.unclassified"
    assert record["message"] == message
    if span is None:
        assert "span" not in record
    else:
        assert record["span"] == span
    # Unclassified codes print no location line (design §6.1), so human output is unchanged.
    assert _human(["-p", text], stdin=b"x\n") == f"Error: {message}\n".encode()


# --- Phases (design §2.4) --------------------------------------------------------------------


def test_import_failure_is_load_phase_with_the_import_statement_span():
    source = "import nosuch"
    record = _record(["-c", source])
    assert record["code"] == "genia.load.unclassified"
    assert record["message"] == "Module not found: nosuch"
    assert record["span"] == _command_span(source, source)


def test_unreadable_program_file_is_load_phase_without_a_span(tmp_path: Path):
    """§9 "Unknown host exception": byte for byte."""
    completed = _run(["missing.genia", "--error-format=json"], cwd=tmp_path)
    assert completed.returncode == 1
    assert completed.stderr == (
        b'{"schema":"genia.diagnostic.v1","code":"genia.load.unclassified","severity":"error",'
        b"\"message\":\"[Errno 2] No such file or directory: 'missing.genia'\",\"params\":{}}\n")


def test_a_runtime_error_in_user_code_is_eval_phase_with_the_expression_span():
    source = "x = 1\n1 / 0"
    record = _record(["-c", source])
    assert record["code"] == "genia.eval.unclassified"
    assert record["span"] == _command_span(source, "1 / 0")
    # Unclassified: no location line in human output.
    assert _human(["-c", source]) == b"Error: exact division by zero\n"


def test_a_host_function_failure_reports_the_user_call():
    """C§5.1 row 2: the library fails; the span is the user-source call that led there.

    The error itself stays unclassified with today's message (C§4.7-§4.8).
    """
    source = "map(inc, 5)"
    record = _record(["-c", source])
    assert record["code"] == "genia.eval.unclassified"
    assert record["message"] == "map expected a Seq-compatible value (list or Flow); received int."
    assert record["params"] == {}
    assert record["span"] == _command_span(source, source)


def test_a_library_file_failing_to_load_reports_the_user_reference():
    """C§5.1 row 5: the packaged loader is patched to fail for every library file it reads."""
    bootstrap = (
        "import genia.interpreter as i\n"
        "def broken(path):\n"
        "    raise RuntimeError('library load failed')\n"
        "i._load_source_from_path = broken\n"
        + CLI_MAIN
    )
    source = "sum([1])"  # `sum` is autoloaded from a prelude file on first use
    record = _record(["-c", source], bootstrap=bootstrap)
    assert record["code"] == "genia.load.unclassified"
    assert record["message"] == "library load failed"
    assert record["span"] == _command_span(source, "sum")


def test_a_library_scan_failure_triggered_by_an_assignment_reports_that_statement():
    """An assignment checks the prelude's declared names, which reads library files."""
    bootstrap = (
        "import genia.interpreter as i\n"
        "def broken(path):\n"
        "    raise RuntimeError('library load failed')\n"
        "i._load_source_from_path = broken\n"
        + CLI_MAIN
    )
    source = "x = 1"
    record = _record(["-c", source], bootstrap=bootstrap)
    assert record["code"] == "genia.load.unclassified"
    assert record["span"] == _command_span(source, source)


# --- Spans: files and units (C§5, design §10 item 3) -----------------------------------------


def test_entry_file_span_names_the_path_as_given_and_counts_code_points(tmp_path: Path):
    """§9 walkthrough: `é` counts once, so `nope` starts at offset 26."""
    (tmp_path / "uni.genia").write_text('msg = "café"\nprintln(msg, nope)\n', encoding="utf-8")
    assert _human(["uni.genia"], cwd=tmp_path) == (
        b"Error: Undefined name: nope\n  --> uni.genia:2:14\n")
    completed = _run(["uni.genia", "--error-format=json"], cwd=tmp_path)
    assert completed.stderr == (
        '{"schema":"genia.diagnostic.v1","code":"genia.name.undefined","severity":"error",'
        '"message":"Undefined name: nope","params":{"name":"nope"},"span":{"file":"uni.genia",'
        '"line":2,"column":14,"end_line":2,"end_column":18,"start_offset":26,"end_offset":30}}\n'
    ).encode("utf-8")


def test_module_next_to_the_importer_is_named_from_the_importer_directory(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "main.genia").write_text("import util\nutil.f(1)\n", encoding="utf-8")
    (tmp_path / "src" / "util.genia").write_text("f(x) = x + nope\n", encoding="utf-8")
    record = _record(["src/main.genia"], cwd=tmp_path)
    assert record["code"] == "genia.name.undefined"
    assert record["span"] == _span("src/util.genia", 1, 12, 1, 16, 11, 15)
    assert _human(["src/main.genia"], cwd=tmp_path) == (
        b"Error: Undefined name: nope\n  --> src/util.genia:1:12\n")


@pytest.mark.skipif(os.name == "nt", reason="a backslash is a path separator on Windows")
def test_module_beside_an_importer_keeps_a_literal_backslash_in_its_directory(tmp_path: Path):
    """#1283 audit: on POSIX a backslash is part of a directory name, so the module's `file`
    keeps it (contract §5: the importer's directory plus the module name)."""
    folder = tmp_path / "data\\set"
    folder.mkdir()
    (folder / "main.genia").write_text("import util\nutil.f(1)\n", encoding="utf-8")
    (folder / "util.genia").write_text("f(x) = x + nope\n", encoding="utf-8")
    record = _record(["data\\set/main.genia"], cwd=tmp_path)
    assert record["code"] == "genia.name.undefined"
    assert record["span"] == _span("data\\set/util.genia", 1, 12, 1, 16, 11, 15)


def test_module_in_the_base_directory_is_named_relative_to_it(tmp_path: Path):
    base = tmp_path / "base"
    base.mkdir()
    (base / "basemod.genia").write_text("f(x) = x + nope\n", encoding="utf-8")
    work = tmp_path / "work"
    work.mkdir()
    bootstrap = (
        "import sys, pathlib\n"
        "import genia.interpreter as i\n"
        "i.BASE_DIR = pathlib.Path(sys.argv.pop(1))\n"
        + CLI_MAIN
    )
    record = _record([str(base), "-c", "import basemod\nbasemod.f(1)"], cwd=work,
                     bootstrap=bootstrap)
    assert record["code"] == "genia.name.undefined"
    assert record["span"] == _span("basemod.genia", 1, 12, 1, 16, 11, 15)


def test_tab_is_one_column():
    source = "x = 1\n\tnope"
    record = _record(["-c", source])
    assert record["span"] == _span("<command>", 2, 2, 2, 6, 7, 11)


def test_crlf_file_offsets_count_the_carriage_return(tmp_path: Path):
    """C§5: `\\r\\n` ends a line; the `\\r` is not a column but counts toward offsets."""
    (tmp_path / "crlf.genia").write_bytes(b"x = 1\r\nnope\r\n")
    record = _record(["crlf.genia"], cwd=tmp_path)
    assert record["span"] == _span("crlf.genia", 2, 1, 2, 5, 7, 11)


def test_lone_carriage_return_does_not_end_a_line(tmp_path: Path):
    """C§5: a lone `\\r` is not a line end, so `nope` stays on line 1."""
    (tmp_path / "cr.genia").write_bytes(b"x = 1\rnope\n")
    record = _record(["cr.genia"], cwd=tmp_path)
    assert record["span"] == _span("cr.genia", 1, 7, 1, 11, 6, 10)


# --- GREEN review of #1451 (Codex, OpenClaw) -------------------------------------------------


def test_note_span_never_replaces_the_error_when_existing_metadata_is_malformed():
    """An exception class carrying a non-span `__genia_span__` must not break annotation."""
    from genia import diagnostics
    from genia.lexer import SourceSpan

    class Fault(Exception):
        """A host error whose class happens to define the span attribute."""

        __genia_span__ = "host metadata"

    units = diagnostics.SourceUnits()
    units.register_text("<command>", "boom()", display="<command>", user=True)
    error = Fault("original")
    diagnostics.note_span(error, SourceSpan("<command>", 1, 1, 1, 6, 0, 6), units)
    assert str(error) == "original"
    diag = diagnostics.build(error, units=units)
    assert diag.message == "original"


def test_note_span_ignores_a_span_that_is_not_a_source_span():
    from genia import diagnostics

    units = diagnostics.SourceUnits()
    units.register_text("<command>", "x", display="<command>", user=True)
    error = RuntimeError("original")
    diagnostics.note_span(error, "not a span", units)  # type: ignore[arg-type]
    assert diagnostics.build(error, units=units).message == "original"


def test_genia_type_name_is_total():
    """`received` is computed on the failure path, so it must never raise (falls back)."""
    from genia import diagnostics

    class Hostile:
        """A foreign object whose class lookup raises."""

        @property
        def __class__(self):  # noqa: D401 - deliberately hostile
            """Raise on any class inspection."""
            raise RuntimeError("no class for you")

    assert diagnostics.genia_type_name(Hostile()) == "value"


def test_tail_call_into_a_library_function_reports_the_user_call():
    """#1283 audit: `upper` is prelude code whose own tail calls carry library spans. The
    user-source tail call `upper(x)` must still win over the outer `f(1)` (C§5.1, innermost)."""
    source = "f(x) = upper(x)\nf(1)"
    record = _record(["-c", source])
    assert record["code"] == "genia.eval.unclassified"
    assert record["span"] == _command_span(source, "upper(x)")


def test_cli_invoked_main_tail_failure_keeps_the_user_span(tmp_path: Path):
    """#1283 audit: `main/1` is invoked by the CLI with no call node, so only the tail call's
    own span can locate the failure; a library tail span must not replace it (C§5.1 row 2)."""
    (tmp_path / "app.genia").write_text("main(args) = upper(1)\n", encoding="utf-8")
    record = _record(["app.genia"], cwd=tmp_path)
    assert record["code"] == "genia.eval.unclassified"
    assert record["span"] == _span("app.genia", 1, 14, 1, 22, 13, 21)


def test_pipeline_tail_stage_cause_points_at_the_stage_not_the_outer_call():
    """C§5.1 row 3: `g(x) = x |> f` called from `h(x) = g(x)`; both spans are the `f` stage."""
    source = "f(0) = 1\ng(x) = x |> f\nh(x) = g(x)\nh(2)"
    record = _record(["-c", source])
    stage = _command_span(source, "f", occurrence=2)
    assert record["code"] == "genia.pipeline.stage_failed"
    assert record["span"] == stage
    assert record["related"][0]["code"] == "genia.match.no_case"
    assert record["related"][0]["span"] == stage


def test_preserved_host_stage_error_reports_the_stage_span():
    """A preserved error (not wrapped) still gets the innermost user-source span: the stage."""
    source = 'import python.json as j\n"!" |> j.loads'
    record = _record(["-c", source])
    assert record["message"].startswith("python.json/loads invalid JSON:")
    assert record["span"] == _command_span(source, "j.loads")


def test_extend_with_an_undefined_alias_reports_the_alias():
    source = "extend missing.get(x) = x"
    record = _record(["-c", source])
    assert record["code"] == "genia.name.undefined"
    assert record["params"] == {"name": "missing"}
    assert record["span"] == _command_span(source, "missing")


def test_use_with_an_undefined_contribution_alias_reports_that_alias(tmp_path: Path):
    (tmp_path / "base.genia").write_text("open f(0) = 1\n", encoding="utf-8")
    (tmp_path / "main.genia").write_text(
        "import base\nuse f from base with missing\nf(0)\n", encoding="utf-8")
    record = _record(["main.genia"], cwd=tmp_path)
    assert record["code"] == "genia.name.undefined"
    assert record["params"] == {"name": "missing"}
    assert record["span"] == _span("main.genia", 2, 22, 2, 29, 33, 40)


def test_explicit_pipe_run_keeps_its_spelling_in_stage_text():
    """Only the `-p` wrapper's own `_pipe_run` is shown as `run` (DF1)."""
    record = _record(["-c", "1 |> _pipe_run"])
    assert "at _pipe_run [" in record["message"]
    assert record["params"]["stage_text"] == "_pipe_run"


def test_entry_symlink_loop_is_a_load_failure_without_a_span(tmp_path: Path):
    loop = tmp_path / "loop.genia"
    try:
        loop.symlink_to(loop)
    except OSError:
        pytest.skip("symlinks unavailable")
    record = _record(["loop.genia"], cwd=tmp_path)
    assert record["code"] == "genia.load.unclassified"
    assert "span" not in record


def test_recursion_error_while_rendering_arguments_is_not_converted(monkeypatch):
    """Design §1: only a rendering failure such as the numeric limit becomes A7's message."""
    import genia.evaluator as evaluator
    from genia.callable import _no_case_error

    def overflow(args):
        """Fail the way an unbounded recursion would."""
        raise RecursionError("maximum recursion depth exceeded")

    monkeypatch.setattr(evaluator, "_format_args_for_diagnostic", overflow)
    with pytest.raises(RecursionError):
        _no_case_error(lambda rendered: rendered, function="f", args=(1,))


def test_grouped_callee_stage_message_is_unchanged():
    """The wider call span must not change the stage text or line in today's message."""
    source = "[1] |> (nope)(1)"
    record = _record(["-c", source])
    assert record["message"].startswith("pipeline stage 1 failed in Value mode at ")
    assert "[<command>:1]" in record["message"]


def test_alias_locations_stay_out_of_structural_keys_and_equality():
    """The R20 alias locations are metadata: keys and equality ignore them (Codex 5)."""
    from genia.lexer import lex
    from genia.lowering import lower_program
    from genia.parser import Parser
    from genia.structural_key import structural_key

    def lowered(source):
        """The lowered IR for `source`."""
        return lower_program(Parser(lex(source), source=source).parse_program())

    import dataclasses

    nodes = lowered("use f from base with ext\nextend base.f(0) = 1")
    assert nodes[0].target_span is not None and nodes[0].contribution_spans
    assert nodes[1].target_span is not None
    for node in nodes:
        cleared = dataclasses.replace(node, target_span=None)
        if hasattr(node, "contribution_spans"):
            cleared = dataclasses.replace(cleared, contribution_spans=())
        assert cleared == node
        assert structural_key(cleared, {}) == structural_key(node, {})


def test_a_losing_module_attempt_registers_no_source_unit(tmp_path: Path, monkeypatch):
    """Only the reserved load attempt registers its unit (Codex 7).

    The other attempt wins while this one is reading the file: it registers its own text and
    publishes the module. This attempt must then return the winner's module and leave the
    winner's unit in place.
    """
    from genia import diagnostics
    from genia.interpreter import make_global_env

    module = tmp_path / "m.genia"
    module.write_text("x = 1\n", encoding="utf-8")
    key = str(module.resolve())
    env = make_global_env()
    root = env.root()
    winner = object()
    real_read = diagnostics.read_source

    def read_while_another_attempt_wins(path):
        """Read the file, then let a concurrent attempt register and publish first."""
        text = real_read(path)
        root.source_units().register_file(key, "winner = 2\n", display="m.genia", user=True)
        root.loaded_modules["m"] = winner
        return text

    monkeypatch.setattr(diagnostics, "read_source", read_while_another_attempt_wins)
    assert env.load_module("m", str(tmp_path / "main.genia")) is winner
    assert root.source_units().get(key).original == "winner = 2\n"


def test_a_failed_load_keeps_its_location_after_a_retry_replaces_the_unit(tmp_path: Path):
    """A failure's span converts against the text it was raised from (Codex re-review 1)."""
    from genia import diagnostics
    from genia.interpreter import make_global_env

    module = tmp_path / "m.genia"
    module.write_text("a = 1\nb = 2\nc(missing)\n", encoding="utf-8")
    env = make_global_env()
    root = env.root()
    with pytest.raises(Exception) as caught:
        env.load_module("m", str(tmp_path / "main.genia"))
    module.write_text("x = 1\n", encoding="utf-8")
    env.load_module("m", str(tmp_path / "main.genia"))
    diag = diagnostics.build(caught.value, units=root.source_units())
    assert diag.span is not None
    assert (diag.span.line, diag.span.column) == (3, 3)


def test_embedded_explicit_pipe_run_keeps_its_spelling():
    """Only the generated `-p` suffix is shown as `run`, also when no unit is registered."""
    from genia import diagnostics
    from genia.interpreter import make_global_env, run_source

    env = make_global_env()
    with pytest.raises(Exception) as caught:
        run_source("1 |> _pipe_run", env)
    diag = diagnostics.build(caught.value, units=env.source_units())
    assert dict(diag.params)["stage_text"] == "_pipe_run"


def test_a_kept_failure_does_not_pin_a_replaced_source_unit(tmp_path: Path, monkeypatch):
    """The location survives a retry, but the old text is not kept alive (Codex re-review 2).

    A failed import's unit leaves the table with it (#1415 rebase review), so the test catches
    the unit as it is added.
    """
    import gc
    import weakref

    from genia import diagnostics
    from genia.interpreter import make_global_env

    module = tmp_path / "m.genia"
    module.write_text("a = 1\nb = 2\nc(missing)\n", encoding="utf-8")
    key = str(module.resolve())
    env = make_global_env()
    root = env.root()
    added = []
    original_add = diagnostics.SourceUnits.add

    def recording_add(self, unit_key, unit):
        """Record each unit as it is added, then add it."""
        added.append((unit_key, weakref.ref(unit)))
        original_add(self, unit_key, unit)

    monkeypatch.setattr(diagnostics.SourceUnits, "add", recording_add)
    try:
        env.load_module("m", str(tmp_path / "main.genia"))
    except Exception as exc:  # noqa: BLE001
        kept = exc.with_traceback(None)
    old_unit = next(ref for unit_key, ref in added if unit_key == key)
    assert root.source_units().get(key) is None
    module.write_text("x = 1\n", encoding="utf-8")
    env.load_module("m", str(tmp_path / "main.genia"))
    gc.collect()
    assert old_unit() is None
    diag = diagnostics.build(kept, units=root.source_units())
    assert (diag.span.line, diag.span.column) == (3, 3)
