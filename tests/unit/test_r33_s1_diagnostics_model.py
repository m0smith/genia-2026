"""R33 slice S1 RED (#1278): the diagnostic record model in `genia.diagnostics`.

Covers design §2 (record, registry, tag, build), §5.1/§5.2/§5.4 (both renderers and the
related limit) and §7 (failure behaviour) of
docs/design/r33-structured-diagnostics-design.md, against the accepted contract
docs/design/r33-structured-diagnostics-contract.md (C§3, C§4, C§6, C§7.2, C§8, C§10).

S1 has no user-visible change: nothing here goes through the CLI. Producers (S3, S4),
the CLI options and reporter (S2) are out of scope. Every test imports the module
lazily so that each one fails on its own until S1's GREEN lands.
"""

from __future__ import annotations

import importlib
import json

import pytest

from genia.lexer import SourceSpan

pytestmark = pytest.mark.unit

SCHEMA = "genia.diagnostic.v1"


def D():
    """Import `genia.diagnostics` lazily so each test fails on its own before S1."""
    return importlib.import_module("genia.diagnostics")


def _units_command(text: str):
    """A table holding `text` as the `<command>` unit."""
    units = D().SourceUnits()
    lexed = units.register_text("<command>", text, display="<command>", user=True)
    assert lexed == text
    return units


def _span(filename: str, start: int, end: int) -> SourceSpan:
    """A parser span with only translated positions set."""
    # Parser line/column values are irrelevant to conversion (design §3.3): only the
    # translated positions are used.
    return SourceSpan(filename, 1, 1, 1, 1, start_pos=start, end_pos=end)


# --- §2.2 registry -------------------------------------------------------------------

C4_CODES = {
    "genia.parse.syntax": ["expected", "found", "incomplete"],
    "genia.name.undefined": ["name"],
    "genia.match.no_case": ["function", "arity", "arguments", "expected_arity", "at_least"],
    "genia.match.no_function": ["function", "arity", "available"],
    "genia.pipeline.stage_failed": ["stage", "mode", "stage_text", "received"],
    "genia.cli.usage": [],
    "genia.eval.unclassified": [],
    "genia.load.unclassified": [],
    "genia.parse.unclassified": [],
    "genia.argument.invalid": ["function", "expected", "received"],
}


def test_registry_lists_exactly_the_c4_codes_with_params_in_contract_order():
    registry = D().REGISTRY
    assert set(registry) == set(C4_CODES)
    for code, names in C4_CODES.items():
        assert [entry[0] for entry in registry[code]] == names, code


VALID_RECORDS = [
    ("genia.parse.syntax", {"expected": ['")"', "identifier"], "found": '"x"', "incomplete": False},
     [("expected", ['")"', "identifier"]), ("found", '"x"'), ("incomplete", False)]),
    ("genia.parse.syntax", {"incomplete": True}, [("incomplete", True)]),
    ("genia.name.undefined", {"name": "nope"}, [("name", "nope")]),
    ("genia.match.no_case", {"function": "f", "arity": 1, "arguments": "[2]"},
     [("function", "f"), ("arity", 1), ("arguments", "[2]")]),
    ("genia.match.no_case", {"arity": 1, "arguments": "[2]"}, [("arity", 1), ("arguments", "[2]")]),
    ("genia.match.no_case", {"arity": 0, "expected_arity": 1, "at_least": True},
     [("arity", 0), ("expected_arity", 1), ("at_least", True)]),
    ("genia.match.no_function", {"function": "f", "arity": 2, "available": ["f/1", "f/3+"]},
     [("function", "f"), ("arity", 2), ("available", ["f/1", "f/3+"])]),
    ("genia.pipeline.stage_failed",
     {"stage": 3, "mode": "Explicit bridge", "stage_text": "run", "received": "some(cell)"},
     [("stage", 3), ("mode", "Explicit bridge"), ("stage_text", "run"), ("received", "some(cell)")]),
    ("genia.cli.usage", {}, []),
    ("genia.eval.unclassified", {}, []),
    ("genia.load.unclassified", {}, []),
    ("genia.parse.unclassified", {}, []),
    ("genia.argument.invalid", {"function": "abs", "expected": "number", "received": "string"},
     [("function", "abs"), ("expected", "number"), ("received", "string")]),
]


@pytest.mark.parametrize(("code", "params", "stored"), VALID_RECORDS)
def test_make_accepts_a_valid_record_for_every_code(code, params, stored):
    # A phase whose fallback code differs from `code`, so a wrongly rejected record shows.
    phase = "parse" if code == "genia.load.unclassified" else "load"
    diag = D().make(code, "the message", params, phase=phase)
    assert diag.code == code
    assert [(name, list(value) if isinstance(value, (list, tuple)) else value)
            for name, value in diag.params] == stored
    # 0 == False in Python, so compare the kinds too: a bool must stay a bool.
    assert [isinstance(value, bool) for _, value in diag.params] == [
        isinstance(value, bool) for _, value in stored
    ]


# --- §2.2 validation and §7 fallback ---------------------------------------------------


def test_make_valid_record_keeps_code_and_params_in_registry_order():
    diag = D().make(
        "genia.match.no_case",
        "No matching case for function f/1 with arguments [2]",
        {"arguments": "[2]", "arity": 1, "function": "f"},
    )
    assert diag.code == "genia.match.no_case"
    assert diag.severity == "error"
    assert [name for name, _ in diag.params] == ["function", "arity", "arguments"]


@pytest.mark.parametrize(
    ("code", "params"),
    [
        ("genia.no.such_code", {}),
        ("genia.name.undefined", {}),  # missing an always param
        ("genia.name.undefined", {"name": 5}),  # wrong type
        ("genia.name.undefined", {"name": "x", "extra": "y"}),  # unlisted param
        ("genia.match.no_case", {"arity": True}),  # bool is not an int
        ("genia.match.no_function", {"function": "f", "arity": 1, "available": ["f/1", 2]}),
        ("genia.parse.syntax", {"incomplete": "no"}),
    ],
)
def test_make_invalid_falls_back_to_phase_unclassified_with_message_kept(code, params):
    diag = D().make(code, "the message", params, phase="eval")
    assert diag.code == "genia.eval.unclassified"
    assert diag.message == "the message"
    assert diag.params == ()


def test_make_leaves_out_a_param_with_no_value():
    # C§3: a param with no value is left out; C§10.3: never null.
    diag = D().make("genia.match.no_case", "No matching case for arguments [2]",
                    {"function": None, "arity": 1, "arguments": "[2]"})
    assert diag.code == "genia.match.no_case"
    assert diag.params == (("arity", 1), ("arguments", "[2]"))
    assert "null" not in D().render_json(diag)


def test_make_falls_back_when_an_always_param_has_no_value():
    diag = D().make("genia.name.undefined", "Undefined name: x", {"name": None})
    assert (diag.code, diag.params) == ("genia.eval.unclassified", ())


@pytest.mark.parametrize("phase", ["parse", "load", "eval"])
def test_make_fallback_uses_the_given_phase(phase):
    diag = D().make("genia.no.such_code", "m", {}, phase=phase)
    assert diag.code == f"genia.{phase}.unclassified"


# --- §2.3 tag and build ----------------------------------------------------------------


def test_tag_returns_the_same_exception_and_never_changes_its_text():
    exc = NameError("Undefined name: nope")
    tagged = D().tag(exc, "genia.name.undefined", name="nope")
    assert tagged is exc
    assert str(exc) == "Undefined name: nope"


def test_build_uses_the_seed_and_str_exc():
    units = _units_command("nope")
    exc = D().tag(NameError("Undefined name: nope"), "genia.name.undefined", name="nope")
    diag = D().build(exc, units=units, related_limit=16)
    assert diag.code == "genia.name.undefined"
    assert diag.message == "Undefined name: nope"
    assert diag.params == (("name", "nope"),)
    assert diag.span is None  # no span was noted


def test_build_without_seed_is_unclassified_with_no_params_and_eval_by_default():
    diag = D().build(ValueError("boom"), units=D().SourceUnits(), related_limit=16)
    assert (diag.code, diag.message, diag.params) == ("genia.eval.unclassified", "boom", ())


@pytest.mark.parametrize("phase", ["parse", "load", "eval"])
def test_build_without_seed_uses_the_exception_phase(phase):
    exc = OSError("[Errno 2] No such file or directory: 'missing.genia'")
    exc.__genia_phase__ = phase
    diag = D().build(exc, units=D().SourceUnits(), related_limit=16)
    assert diag.code == f"genia.{phase}.unclassified"


def test_build_with_invalid_seed_falls_back_and_keeps_the_message():
    exc = D().tag(NameError("Undefined name: x"), "genia.name.undefined", name=5)
    diag = D().build(exc, units=D().SourceUnits(), related_limit=16)
    assert (diag.code, diag.message, diag.params) == ("genia.eval.unclassified", "Undefined name: x", ())


def test_build_never_reads_prose_to_choose_a_code():
    exc = RuntimeError("Undefined name: nope")  # looks like a name error, but is untagged
    diag = D().build(exc, units=D().SourceUnits(), related_limit=16)
    assert diag.code == "genia.eval.unclassified"


class _RefusesAttributes(Exception):
    """An exception that refuses every attribute write."""

    def __setattr__(self, name, value):
        """Refuse the write."""
        raise AttributeError(name)


def test_exception_refusing_attributes_is_reported_unclassified_without_span():
    units = _units_command("nope")
    exc = _RefusesAttributes("locked")
    assert D().tag(exc, "genia.name.undefined", name="nope") is exc
    D().note_span(exc, _span("<command>", 0, 4), units)  # must not raise
    diag = D().build(exc, units=units, related_limit=16)
    assert (diag.code, diag.message, diag.span) == ("genia.eval.unclassified", "locked", None)


def test_build_is_deterministic():
    units = _units_command("nope")
    exc = D().tag(NameError("Undefined name: nope"), "genia.name.undefined", name="nope")
    D().note_span(exc, _span("<command>", 0, 4), units)
    first = D().build(exc, units=units, related_limit=16)
    second = D().build(exc, units=units, related_limit=16)
    assert first == second
    assert D().render_json(first) == D().render_json(second)


# --- §5.2 JSON projection --------------------------------------------------------------


def test_json_unicode_walkthrough_byte_for_byte():
    """Design §9 'Undefined name with Unicode before it'."""
    from genia.lexer import lex
    from genia.parser import Parser

    original = 'msg = "café"\nprintln(msg, nope)\n'
    units = D().SourceUnits()
    lexed = units.register_file("/abs/uni.genia", original, display="uni.genia", user=True)
    program = Parser(lex(lexed), source=lexed, filename="/abs/uni.genia").parse_program()
    nope = program[1].expr.args[1]
    exc = D().tag(NameError("Undefined name: nope"), "genia.name.undefined", name="nope")
    D().note_span(exc, nope.span, units)
    line = D().render_json(D().build(exc, units=units, related_limit=16))
    assert line == (
        '{"schema":"genia.diagnostic.v1","code":"genia.name.undefined","severity":"error",'
        '"message":"Undefined name: nope","params":{"name":"nope"},'
        '"span":{"file":"uni.genia","line":2,"column":14,"end_line":2,"end_column":18,'
        '"start_offset":26,"end_offset":30}}'
    )


def test_json_unclassified_writes_empty_params_and_no_span():
    """Design §9 'Unknown host exception'."""
    exc = FileNotFoundError(2, "No such file or directory")
    exc.__genia_phase__ = "load"
    message = str(exc)
    line = D().render_json(D().build(exc, units=D().SourceUnits(), related_limit=16))
    assert line == json.dumps(
        {"schema": SCHEMA, "code": "genia.load.unclassified", "severity": "error",
         "message": message, "params": {}},
        ensure_ascii=False, separators=(",", ":"),
    )


def test_json_pipeline_cause_walkthrough_byte_for_byte():
    """Design §9 'Pipeline with a cause', built from the exception chain."""
    source = "[1, 2] |> map((x) -> x + nope)"
    units = _units_command(source)
    message = (
        "pipeline stage 1 failed in Value mode at map((x) -> ...) [<command>:1]: "
        "stage received list; Undefined name: nope"
    )
    inner = D().tag(NameError("Undefined name: nope"), "genia.name.undefined", name="nope")
    D().note_span(inner, _span("<command>", 25, 29), units)
    outer = D().tag(
        NameError(message), "genia.pipeline.stage_failed",
        stage=1, mode="Value", stage_text="map((x) -> ...)", received="list",
    )
    outer.__cause__ = inner
    D().note_span(outer, _span("<command>", 10, 30), units)
    line = D().render_json(D().build(outer, units=units, related_limit=16))
    assert line == (
        '{"schema":"genia.diagnostic.v1","code":"genia.pipeline.stage_failed",'
        '"severity":"error","message":"' + message + '",'
        '"params":{"stage":1,"mode":"Value","stage_text":"map((x) -> ...)","received":"list"},'
        '"span":{"file":"<command>","line":1,"column":11,"end_line":1,"end_column":31,'
        '"start_offset":10,"end_offset":30},'
        '"related":[{"relation":"cause","of":0,"code":"genia.name.undefined",'
        '"message":"Undefined name: nope","params":{"name":"nope"},'
        '"span":{"file":"<command>","line":1,"column":26,"end_line":1,"end_column":30,'
        '"start_offset":25,"end_offset":29}}]}'
    )


def test_unclassified_cause_entry_has_empty_params_and_no_span():
    """Design §9 'Absent location' (DF1): the wrapper is not user source."""
    outer = D().tag(
        TypeError("pipeline stage 3 failed in Value mode at _pipe_run [<pipe>:1]: "
                  "stage received list; run expected a flow, received list"),
        "genia.pipeline.stage_failed", stage=3, mode="Value", stage_text="run", received="list",
    )
    outer.__cause__ = TypeError("run expected a flow, received list")
    line = D().render_json(D().build(outer, units=D().SourceUnits(), related_limit=16))
    record = json.loads(line)
    assert record["related"] == [{
        "relation": "cause", "of": 0, "code": "genia.eval.unclassified",
        "message": "run expected a flow, received list", "params": {},
    }]
    assert "span" not in record
    assert list(record["related"][0]) == ["relation", "of", "code", "message", "params"]


def test_only_stage_failed_produces_related_entries():
    exc = D().tag(NameError("Undefined name: x"), "genia.name.undefined", name="x")
    exc.__cause__ = ValueError("earlier")
    record = json.loads(D().render_json(D().build(exc, units=D().SourceUnits(), related_limit=16)))
    assert "related" not in record and "related_truncated" not in record


def test_related_limit_zero_drops_the_cause_and_counts_it():
    outer = D().tag(TypeError("pipeline stage 1 failed"), "genia.pipeline.stage_failed",
                    stage=1, mode="Value", stage_text="f", received="int")
    outer.__cause__ = ValueError("inner")
    diag = D().build(outer, units=D().SourceUnits(), related_limit=0)
    assert diag.related == () and diag.related_truncated == 1
    line = D().render_json(diag)
    assert line.endswith(',"related_truncated":1}')
    assert '"related":' not in line


def test_json_member_order_and_help():
    diag = D().make(
        "genia.pipeline.stage_failed", "pipeline stage 1 failed",
        {"stage": 1, "mode": "Value", "stage_text": "f", "received": "int"},
        help=("Pipe mode passes a Flow through each stage, not one item at a time.",),
    )
    record = json.loads(D().render_json(diag))
    assert list(record) == ["schema", "code", "severity", "message", "params", "help"]
    assert record["schema"] == SCHEMA
    assert record["help"] == ["Pipe mode passes a Flow through each stage, not one item at a time."]


def test_json_bool_param_is_true_not_one():
    diag = D().make("genia.match.no_case", "lambda expected at least 1 args, got 0",
                    {"arity": 0, "expected_arity": 1, "at_least": True})
    assert '"params":{"arity":0,"expected_arity":1,"at_least":true}' in D().render_json(diag)


def test_json_list_param_keeps_order_and_spelling():
    diag = D().make("genia.match.no_function", "No matching function: f/2. Available: f/1, f/3+",
                    {"function": "f", "arity": 2, "available": ["f/1", "f/3+"]})
    assert '"available":["f/1","f/3+"]' in D().render_json(diag)


def test_json_is_compact_utf8_and_never_null():
    diag = D().make("genia.name.undefined", "Undefined name: café", {"name": "café"})
    assert D().render_json(diag) == (
        '{"schema":"genia.diagnostic.v1","code":"genia.name.undefined","severity":"error",'
        '"message":"Undefined name: café","params":{"name":"café"}}'
    )


def test_json_escapes_a_lone_surrogate_so_the_line_encodes():
    path = "bad\udcffname.genia"
    diag = D().make("genia.load.unclassified", f"[Errno 2] No such file or directory: '{path}'", {})
    line = D().render_json(diag)
    assert "\\udcff" in line
    line.encode("utf-8")  # must not raise
    assert json.loads(line)["message"].endswith("bad\udcffname.genia'")


# --- §5.1 human rendering --------------------------------------------------------------


@pytest.mark.parametrize(
    ("code", "params"),
    [
        ("genia.parse.syntax", {"found": "end of input", "incomplete": True}),
        ("genia.name.undefined", {"name": "nope"}),
        ("genia.match.no_case", {"function": "f", "arity": 1, "arguments": "[2]"}),
        ("genia.match.no_function", {"function": "f", "arity": 2, "available": ["f/1"]}),
        ("genia.pipeline.stage_failed",
         {"stage": 1, "mode": "Value", "stage_text": "f", "received": "int"}),
    ],
)
def test_human_location_line_for_c4_2_to_c4_5_codes(code, params):
    units = _units_command("ab\tnope")
    span = D().convert(_span("<command>", 3, 7), units)
    diag = D().make(code, "the message", params, span=span)
    assert D().render_human(diag) == ["Error: the message", "  --> <command>:1:4"]


@pytest.mark.parametrize("code", ["genia.eval.unclassified", "genia.load.unclassified",
                                  "genia.parse.unclassified"])
def test_human_unclassified_never_prints_a_location_line(code):
    units = _units_command("nope")
    span = D().convert(_span("<command>", 0, 4), units)
    diag = D().make(code, "boom", {}, span=span)
    assert D().render_human(diag) == ["Error: boom"]
    # C§6: the known span still appears in JSON.
    assert D().render_json(diag) == (
        '{"schema":"genia.diagnostic.v1","code":"' + code + '","severity":"error",'
        '"message":"boom","params":{},"span":{"file":"<command>","line":1,"column":1,'
        '"end_line":1,"end_column":5,"start_offset":0,"end_offset":4}}'
    )


def test_human_without_span_has_no_location_line():
    diag = D().make("genia.name.undefined", "Undefined name: nope", {"name": "nope"})
    assert D().render_human(diag) == ["Error: Undefined name: nope"]


def test_human_help_lines_follow_the_location_line_and_related_is_never_printed():
    units = _units_command("[1] |> f")
    outer = D().tag(TypeError("pipeline stage 1 failed"), "genia.pipeline.stage_failed",
                    stage=1, mode="Value", stage_text="f", received="list")
    outer.__cause__ = ValueError("inner failure text")
    D().note_span(outer, _span("<command>", 7, 8), units)
    built = D().build(outer, units=units, related_limit=16)
    diag = D().make(built.code, built.message, dict(built.params), span=built.span,
                    help=("first guidance", "second guidance"), related=built.related)
    lines = D().render_human(diag)
    assert lines == ["Error: pipeline stage 1 failed", "  --> <command>:1:8",
                     "first guidance", "second guidance"]
    assert all("inner failure text" not in text for text in lines)


# --- §7 A7: a message that cannot be rendered while reporting -------------------------


class _Unrenderable(RuntimeError):
    """An exception whose message cannot be rendered, counting the attempts."""

    calls = 0

    def __str__(self):
        """Count the call and fail to render."""
        type(self).calls += 1
        raise RuntimeError("boom")


def test_a7_report_time_rendering_failure_keeps_every_other_field():
    units = _units_command("f(2)")
    _Unrenderable.calls = 0
    exc = D().tag(_Unrenderable(), "genia.match.no_case", function="f", arity=1, arguments="[2]")
    D().note_span(exc, _span("<command>", 0, 4), units)
    diag = D().build(exc, units=units, related_limit=16)
    assert diag.code == "genia.match.no_case"
    assert diag.message == "boom"
    assert diag.params == (("function", "f"), ("arity", 1), ("arguments", "[2]"))
    assert diag.span is not None
    assert D().render_human(diag) == ["Error: boom", "  --> <command>:1:1"]
    record = json.loads(D().render_json(diag))
    assert record["message"] == "boom"
    assert record["params"] == {"function": "f", "arity": 1, "arguments": "[2]"}
    assert record["span"]["start_offset"] == 0 and record["span"]["end_offset"] == 4
    assert _Unrenderable.calls == 1  # computed once in build, never again by a renderer


def test_make_rejects_a_tuple_where_a_list_of_strings_is_required():
    # Design §2.2/§5.2: list[str] params are given as lists; another type falls back.
    diag = D().make("genia.match.no_function", "m",
                    {"function": "f", "arity": 2, "available": ("f/1",)})
    assert diag.code == "genia.eval.unclassified"


def test_note_phase_sets_the_phase_only_when_absent():
    exc = OSError("cannot read")
    assert D().note_phase(exc, "load") is exc
    D().note_phase(exc, "eval")  # an outer boundary does not override the inner one
    assert D().build(exc, units=D().SourceUnits(), related_limit=16).code == (
        "genia.load.unclassified")


def test_note_phase_survives_an_exception_refusing_attributes():
    exc = _RefusesAttributes("locked")
    assert D().note_phase(exc, "load") is exc
    assert D().build(exc, units=D().SourceUnits(), related_limit=16).code == (
        "genia.eval.unclassified")
