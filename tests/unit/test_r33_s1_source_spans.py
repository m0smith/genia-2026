"""R33 slice S1 RED (#1278): source units, newline mapping and span conversion.

Covers design §3.2 (source-unit table and reading), §3.3 (converting a parser span and the
parser's new position fields) and §3.4's `note_span` rule of
docs/design/r33-structured-diagnostics-design.md, against contract C§5 and C§5.1.

Every test imports `genia.diagnostics` lazily so that each one fails on its own until S1's
GREEN lands. The parser-field tests fail until `SourceSpan` and `Token` gain their fields.
"""

from __future__ import annotations

import importlib

import pytest

from genia.lexer import SourceSpan, Token, lex
from genia.parser import Parser

pytestmark = pytest.mark.unit

PIPE_PREFIX = "stdin |> lines |> "


def D():
    """Import `genia.diagnostics` lazily so each test fails on its own before S1."""
    return importlib.import_module("genia.diagnostics")


def _span(filename: str, start: int, end: int) -> SourceSpan:
    """A parser span with only translated positions set."""
    return SourceSpan(filename, 1, 1, 1, 1, start_pos=start, end_pos=end)


def _command(text: str):
    """A table holding `text` as the `<command>` unit."""
    units = D().SourceUnits()
    units.register_text("<command>", text, display="<command>", user=True)
    return units


def _expect(units, filename, start, end, *, file, line, column, end_line, end_column,
            start_offset, end_offset):
    """Assert that converting the span gives exactly the given C§5 span."""
    assert D().convert(_span(filename, start, end), units) == D().DiagnosticSpan(
        file=file, line=line, column=column, end_line=end_line, end_column=end_column,
        start_offset=start_offset, end_offset=end_offset,
    )


# --- §3.3 parser position fields --------------------------------------------------------


def test_source_span_positions_default_to_unknown():
    span = SourceSpan("f", 1, 1, 1, 1)
    assert (span.start_pos, span.end_pos) == (-1, -1)


def test_token_end_defaults_to_pos_plus_text_length():
    assert Token("IDENT", "abc", 4).end == 7


def test_shell_stage_token_end_is_its_true_source_extent():
    source = "x |> $(  ls  -l )"
    stage = [tok for tok in lex(source) if tok.kind == "SHELL_STAGE"][0]
    assert (stage.text, stage.pos, stage.end) == ("ls  -l", 5, len(source))


def test_span_for_tokens_fills_translated_positions_with_exclusive_end():
    source = "x = nope"
    parser = Parser(lex(source), source=source, filename="t")
    nope = [tok for tok in parser.tokens if tok.text == "nope"][0]
    span = parser.span_for_tokens(nope, nope)
    assert (span.start_pos, span.end_pos) == (4, 8)
    # Existing fields are unchanged: 1-based with an inclusive end (P1, §3.3).
    assert (span.line, span.column, span.end_line, span.end_column) == (1, 5, 1, 8)


def test_span_for_tokens_on_end_of_input_is_zero_width_at_the_end():
    source = "x = 1 +"
    parser = Parser(lex(source), source=source, filename="t")
    eof = parser.tokens[-1]
    span = parser.span_for_tokens(eof, eof)
    assert (span.start_pos, span.end_pos) == (7, 7)


def test_span_for_tokens_uses_shell_stage_true_extent():
    source = "x |> $(  ls  -l )"
    parser = Parser(lex(source), source=source, filename="t")
    stage = [tok for tok in parser.tokens if tok.kind == "SHELL_STAGE"][0]
    span = parser.span_for_tokens(stage, stage)
    assert (span.start_pos, span.end_pos) == (5, len(source))


def test_merge_spans_keeps_start_and_end_positions():
    parser = Parser(lex("a b"), source="a b", filename="t")
    first = parser.span_for_tokens(parser.tokens[0], parser.tokens[0])
    second = parser.span_for_tokens(parser.tokens[1], parser.tokens[1])
    merged = parser.merge_spans(first, second)
    assert (merged.start_pos, merged.end_pos) == (0, 3)


def test_parsed_nodes_carry_positions():
    source = "println(msg, nope)"
    program = Parser(lex(source), source=source, filename="t").parse_program()
    call = program[0].expr
    assert (call.args[1].span.start_pos, call.args[1].span.end_pos) == (13, 17)
    assert (call.span.start_pos, call.span.end_pos) == (0, 18)


# --- §3.2 source-unit table and reading -------------------------------------------------


def test_read_source_keeps_original_newlines(tmp_path):
    path = tmp_path / "crlf.genia"
    path.write_bytes(b"a\r\nb\rc\n")
    assert D().read_source(path) == "a\r\nb\rc\n"


def test_register_file_returns_the_text_python_lexes_today(tmp_path):
    path = tmp_path / "mixed.genia"
    path.write_bytes("x = \"é\"\r\ny = 2\rz = 3\n".encode("utf-8"))
    original = D().read_source(path)
    with open(path, encoding="utf-8") as handle:
        today = handle.read()  # universal-newline mode, as every read site uses now
    units = D().SourceUnits()
    lexed = units.register_file(str(path), original, display="mixed.genia", user=True)
    assert lexed == today


def test_register_file_records_collapsed_crlf_positions():
    units = D().SourceUnits()
    lexed = units.register_file("k", "a\r\nb\r\nc\rd", display="k", user=True)
    unit = units.get("k")
    assert lexed == "a\nb\nc\nd"
    assert list(unit.collapsed) == [1, 3]
    assert (unit.display, unit.user, unit.original) == ("k", True, "a\r\nb\r\nc\rd")


def test_register_text_does_not_translate_newlines():
    units = D().SourceUnits()
    assert units.register_text("<command>", "x\r\ny", display="<command>", user=True) == "x\r\ny"
    assert list(units.get("<command>").collapsed) == []


def test_register_overwrites_the_same_key_and_tables_are_independent():
    first, second = D().SourceUnits(), D().SourceUnits()
    first.register_text("<pipe>", "abc", display="<pipe>", user=True)
    first.register_text("<pipe>", "collect", display="<pipe>", user=True, shift=len(PIPE_PREFIX))
    assert first.get("<pipe>").shift == len(PIPE_PREFIX)
    assert first.get("<pipe>").original == "collect"
    assert first.get("<pipe>").user_range == (len(PIPE_PREFIX), len(PIPE_PREFIX) + 7)
    assert second.get("<pipe>") is None


# --- §3.3 conversion under C§5 ----------------------------------------------------------


def test_convert_ascii_with_exclusive_end():
    _expect(_command("x = nope"), "<command>", 4, 8, file="<command>", line=1, column=5,
            end_line=1, end_column=9, start_offset=4, end_offset=8)


def test_convert_counts_code_points_for_supplementary_characters():
    # "😀" is one code point (two UTF-16 units, four UTF-8 bytes).
    _expect(_command('"😀" nope'), "<command>", 4, 8, file="<command>", line=1, column=5,
            end_line=1, end_column=9, start_offset=4, end_offset=8)


def test_convert_counts_each_code_point_of_a_combining_sequence():
    _expect(_command('"e\u0301" nope'), "<command>", 5, 9, file="<command>", line=1, column=6,
            end_line=1, end_column=10, start_offset=5, end_offset=9)


def test_convert_counts_a_tab_as_one_column():
    _expect(_command("\tnope"), "<command>", 1, 5, file="<command>", line=1, column=2,
            end_line=1, end_column=6, start_offset=1, end_offset=5)


def test_convert_crlf_file_maps_back_to_original_offsets():
    units = D().SourceUnits()
    lexed = units.register_file("/abs/crlf.genia", "x = 1\r\nprintln(nope)\r\n",
                                display="crlf.genia", user=True)
    start = lexed.index("nope")
    _expect(units, "/abs/crlf.genia", start, start + 4, file="crlf.genia", line=2, column=9,
            end_line=2, end_column=13, start_offset=15, end_offset=19)


def test_convert_span_over_a_collapsed_crlf_covers_both_characters_and_crosses_a_line():
    # The translated "\n" at position 1 maps back to the original "\r" (bisect_left, §3.3);
    # bisect_right would give offset 2.
    units = D().SourceUnits()
    lexed = units.register_file("/abs/ab.genia", "a\r\nb", display="ab.genia", user=True)
    assert lexed == "a\nb"
    _expect(units, "/abs/ab.genia", 1, 2, file="ab.genia", line=1, column=2, end_line=2,
            end_column=1, start_offset=1, end_offset=3)


def test_convert_span_across_lines_in_a_crlf_file():
    units = D().SourceUnits()
    lexed = units.register_file("/abs/abcd.genia", "ab\r\ncd", display="abcd.genia", user=True)
    assert lexed == "ab\ncd"
    # From "b" (translated 1) to just after "c" (translated 4).
    _expect(units, "/abs/abcd.genia", 1, 4, file="abcd.genia", line=1, column=2, end_line=2,
            end_column=2, start_offset=1, end_offset=5)


def test_convert_crlf_in_command_text_ends_a_line():
    # -c text is not translated, but C§5 still counts \r\n as one line end.
    _expect(_command("x\r\nnope"), "<command>", 3, 7, file="<command>", line=2, column=1,
            end_line=2, end_column=5, start_offset=3, end_offset=7)
    _expect(_command("x\r\nnope"), "<command>", 0, 7, file="<command>", line=1, column=1,
            end_line=2, end_column=5, start_offset=0, end_offset=7)


def test_convert_lone_cr_in_a_file_does_not_end_a_line():
    units = D().SourceUnits()
    lexed = units.register_file("/abs/cr.genia", "x = 1\rprintln(nope)", display="cr.genia",
                                user=True)
    start = lexed.index("nope")
    _expect(units, "/abs/cr.genia", start, start + 4, file="cr.genia", line=1, column=15,
            end_line=1, end_column=19, start_offset=14, end_offset=18)


def test_convert_lone_cr_in_command_text_does_not_end_a_line():
    _expect(_command("x\ry"), "<command>", 2, 3, file="<command>", line=1, column=3,
            end_line=1, end_column=4, start_offset=2, end_offset=3)


def test_convert_zero_width_at_end_of_input():
    _expect(_command("x = 1 +"), "<command>", 7, 7, file="<command>", line=1, column=8,
            end_line=1, end_column=8, start_offset=7, end_offset=7)


def test_convert_zero_width_after_a_final_crlf():
    units = D().SourceUnits()
    units.register_file("/abs/end.genia", "x\r\n", display="end.genia", user=True)
    _expect(units, "/abs/end.genia", 2, 2, file="end.genia", line=2, column=1, end_line=2,
            end_column=1, start_offset=3, end_offset=3)


def test_convert_pipe_positions_index_the_user_text():
    units = D().SourceUnits()
    units.register_text("<pipe>", "collect", display="<pipe>", user=True,
                        shift=len(PIPE_PREFIX))
    start = len(PIPE_PREFIX)
    _expect(units, "<pipe>", start, start + 7, file="<pipe>", line=1, column=1, end_line=1,
            end_column=8, start_offset=0, end_offset=7)


def test_convert_pipe_validation_lex_has_no_shift():
    units = D().SourceUnits()
    units.register_text("<pipe>", "collect", display="<pipe>", user=True)
    _expect(units, "<pipe>", 0, 7, file="<pipe>", line=1, column=1, end_line=1, end_column=8,
            start_offset=0, end_offset=7)


def test_convert_pipe_zero_width_at_the_end_of_the_user_text_is_user_source():
    units = D().SourceUnits()
    units.register_text("<pipe>", "collect", display="<pipe>", user=True,
                        shift=len(PIPE_PREFIX))
    end = len(PIPE_PREFIX) + 7
    _expect(units, "<pipe>", end, end, file="<pipe>", line=1, column=8, end_line=1,
            end_column=8, start_offset=7, end_offset=7)


@pytest.mark.parametrize(("start", "end"), [(9, 14), (16, 20), (25, 28)])
def test_convert_pipe_wrapper_positions_have_no_span(start, end):
    # "lines", a span straddling the user text, and part of " |> _pipe_run".
    units = D().SourceUnits()
    units.register_text("<pipe>", "collect", display="<pipe>", user=True,
                        shift=len(PIPE_PREFIX))
    assert D().convert(_span("<pipe>", start, end), units) is None


def test_convert_returns_none_without_a_unit_for_library_units_or_unknown_positions():
    units = _command("nope")
    units.register_file("/pkg/flow.genia", "flow = 1\n",
                        display="<genia>/std/prelude/flow.genia", user=False)
    assert D().convert(_span("<other>", 0, 4), units) is None
    assert D().convert(_span("/pkg/flow.genia", 0, 4), units) is None
    assert D().convert(SourceSpan("<command>", 1, 1, 1, 4), units) is None  # positions -1
    assert D().convert(_span("<command>", 0, 99), units) is None  # out of range
    assert D().convert(None, units) is None


# --- §3.4 note_span ---------------------------------------------------------------------


def _library_and_user():
    """A table with a user `<command>` unit and a library file unit."""
    units = _command("f(1)")
    units.register_file("/pkg/lib.genia", "g(x) = x\n", display="<genia>/lib.genia", user=False)
    return units


def test_note_span_sets_a_user_source_span_when_absent():
    units = _library_and_user()
    exc = RuntimeError("x")
    span = _span("<command>", 0, 4)
    D().note_span(exc, span, units)
    assert exc.__genia_span__ == span


def test_note_span_never_sets_a_library_span():
    units = _library_and_user()
    exc = RuntimeError("x")
    D().note_span(exc, _span("/pkg/lib.genia", 0, 4), units)
    assert getattr(exc, "__genia_span__", None) is None


def test_note_span_ignores_a_missing_span():
    exc = RuntimeError("x")
    D().note_span(exc, None, _library_and_user())
    assert getattr(exc, "__genia_span__", None) is None


def test_note_span_keeps_the_innermost_user_span():
    units = _library_and_user()
    exc = RuntimeError("x")
    inner, outer = _span("<command>", 2, 3), _span("<command>", 0, 4)
    D().note_span(exc, inner, units)
    D().note_span(exc, outer, units)
    assert exc.__genia_span__ == inner


def test_note_span_replaces_a_library_span_with_the_first_user_span():
    units = _library_and_user()
    exc = SyntaxError("library parse error")
    exc.__genia_span__ = _span("/pkg/lib.genia", 0, 1)  # set by the parser (§3.4)
    user = _span("<command>", 0, 4)
    D().note_span(exc, user, units)
    assert exc.__genia_span__ == user


def test_note_span_treats_pipe_wrapper_positions_as_not_user_source():
    units = D().SourceUnits()
    units.register_text("<pipe>", "collect", display="<pipe>", user=True,
                        shift=len(PIPE_PREFIX))
    exc = RuntimeError("x")
    D().note_span(exc, _span("<pipe>", 9, 14), units)  # the wrapper's "lines"
    assert getattr(exc, "__genia_span__", None) is None


# --- S1 GREEN review regressions (#1448) -------------------------------------------------


def test_convert_newline_token_of_a_crlf_in_command_text():
    # The lexer skips "\r" and emits NEWLINE for "\n" at [2, 3). The "\r" is not a column
    # (C§5), and a position on the "\n" of a "\r\n" maps to its "\r", as it does for a
    # file, so the line end covers the whole "\r\n" from column 2.
    source = "a\r\nb"
    newline = [tok for tok in lex(source) if tok.kind == "NEWLINE"][0]
    assert (newline.pos, newline.end) == (2, 3)
    _expect(_command(source), "<command>", 2, 3, file="<command>", line=1, column=2,
            end_line=2, end_column=1, start_offset=1, end_offset=3)


def test_same_crlf_text_gives_the_same_span_from_a_file_and_from_command_text():
    source = "x =\r\n"
    command = _command(source)
    command_newline = [tok for tok in lex(source) if tok.kind == "NEWLINE"][0]
    units = D().SourceUnits()
    lexed = units.register_file("/abs/x.genia", source, display="<command>", user=True)
    file_newline = [tok for tok in lex(lexed) if tok.kind == "NEWLINE"][0]
    from_command = D().convert(
        _span("<command>", command_newline.pos, command_newline.end), command)
    from_file = D().convert(_span("/abs/x.genia", file_newline.pos, file_newline.end), units)
    assert from_command == from_file
    assert (from_file.start_offset, from_file.end_offset, from_file.column) == (3, 5, 4)


def test_note_span_with_unknown_positions_does_not_block_a_known_span():
    units = _command("f(1)")
    exc = RuntimeError("x")
    D().note_span(exc, SourceSpan("<command>", 1, 3, 1, 3), units)  # positions -1
    known = _span("<command>", 0, 4)
    D().note_span(exc, known, units)
    assert exc.__genia_span__ == known
    assert D().build(exc, units=units, related_limit=16).span is not None
