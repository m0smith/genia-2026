"""R33 slice S4 RED: parse producers (issue #1279).

Contract: docs/design/r33-structured-diagnostics-contract.md §4.2 (`genia.parse.syntax`), §5
and §14. Design: docs/design/r33-structured-diagnostics-design.md §4.1, §8.1, §10 item 4 and
Appendix A.

The site table runs each Appendix A probe in process through `run_source` with the CLI's
`<command>` unit and builds the JSON record, so code, message, params and span are pinned for
every reachable site. Each span row also states the text it points at, which the test checks
against the source, so a span is read from the source rather than copied from an
implementation. The shared cases under `spec/parse` and `spec/error` pin the same messages
through the shared runner. Unreachable sites are called directly.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
CLI_MAIN = "from genia.interpreter import _main; raise SystemExit(_main())"
CODE = "genia.parse.syntax"


def _record_in_process(source: str) -> dict:
    """The JSON record for `source` run as `-c` text: `<command>` unit, then `run_source`."""
    from genia import diagnostics
    from genia.interpreter import make_global_env, run_source

    env = make_global_env()
    env.source_units().register_text("<command>", source, display="<command>", user=True)
    with pytest.raises(Exception) as caught:
        run_source(source, env, filename="<command>")
    diag = diagnostics.build(caught.value, units=env.source_units())
    return json.loads(diagnostics.render_json(diag))


def _run(args: list, *, cwd: Path | None = None, bootstrap: str = CLI_MAIN,
         stdin: bytes = b"") -> subprocess.CompletedProcess:
    """Run the Genia CLI with `args`, capturing raw bytes; `bootstrap` may patch the host."""
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(REPO_ROOT / "src"), *([env["PYTHONPATH"]] if env.get("PYTHONPATH") else [])])
    env.pop("PYTHONIOENCODING", None)
    env["PYTHONUTF8"] = "1"
    return subprocess.run([sys.executable, "-c", bootstrap, *args], input=stdin,
                          capture_output=True, env=env, cwd=str(cwd or REPO_ROOT), timeout=60)


# --- Every reachable Appendix A site (design §10 item 4) ----------------------------------------
# (site, source, message, params, (start_offset, end_offset, pointed-at text))
# Site numbers are the design's (main aa6197fa). Variants: `unclosed` (R3), `eof` (end of input).

SITES = [
    ('parser.py:159 expected', 'f(1 x)',
     'Expected ")", found "x"',
     {'expected': ['")"'], 'found': '"x"', 'incomplete': False}, (4, 5, 'x')),
    ('parser.py:159 unclosed', 'f(1',
     'Unclosed "("',
     {'expected': ['")"'], 'incomplete': True}, (1, 3, '(1')),
    ('parser.py:159 eat-assign', 'pattern P(x) 5',
     'Expected "=", found "5"',
     {'expected': ['"="'], 'found': '"5"', 'incomplete': False}, (13, 14, '5')),
    ('parser.py:159 eof', 'pattern P(x)',
     'Expected "=", found end of input',
     {'expected': ['"="'], 'found': 'end of input', 'incomplete': True}, (12, 12, '')),
    ('parser.py:185', 'pattern P(nil) = 1',
     'Named pattern cannot use reserved literal "nil" as a parameter',
     {'incomplete': False}, (10, 13, 'nil')),
    ('parser.py:187', 'pattern P(_) = 1',
     'Named pattern cannot use "_" as a parameter name',
     {'incomplete': False}, (10, 11, '_')),
    ('parser.py:340', '((..a, b) -> 1)',
     'Lambda rest parameter must be final',
     {'incomplete': False}, (2, 5, '..a')),
    ('parser.py:375', '@doc "x"\n5',
     'Prefix annotations must be followed by a top-level function definition or simple-name assignment',
     {'incomplete': False}, (9, 10, '5')),
    ('parser.py:395', 'Format "x"',
     'Format constructor requires call syntax: Format("...")',
     {'incomplete': False}, (0, 6, 'Format')),
    ('parser.py:397', '1 = 2',
     'Assignment target must be a simple name',
     {'incomplete': False}, (0, 1, '1')),
    ('parser.py:798', 'a.b =: 1',
     'Assignment target must be a simple name',
     {'incomplete': False}, (0, 3, 'a.b')),
    ('parser.py:903', 'f() = { 1 = 2 }',
     'Assignment target must be a simple name',
     {'incomplete': False}, (8, 9, '1')),
    ('parser.py:1371', 'quote(1 = 2)',
     'Assignment target must be a simple name',
     {'incomplete': False}, (6, 7, '1')),
    ('parser.py:406', 'import 5',
     'Expected identifier, found "5"',
     {'expected': ['identifier'], 'found': '"5"', 'incomplete': False}, (7, 8, '5')),
    ('parser.py:417', 'import x as 5',
     'Expected identifier, found "5"',
     {'expected': ['identifier'], 'found': '"5"', 'incomplete': False}, (12, 13, '5')),
    ('parser.py:471', 'f(..nil) = 1',
     'Function definition cannot use reserved parameter "nil"',
     {'incomplete': False}, (4, 7, 'nil')),
    ('parser.py:474', 'a.b(x) =: x',
     'Function declaration target must be a simple name',
     {'incomplete': False}, (0, 3, 'a.b')),
    ('parser.py:478', 'f(0) -> 1',
     'pattern/guard function headers cannot use ->',
     {'incomplete': False}, (5, 7, '->')),
    ('parser.py:499', 'f(0) = (x) -> x',
     'pattern/guard function header cannot have a grouped case body',
     {'incomplete': False}, (7, 8, '(')),
    ('parser.py:499b', 'f(0) = 0 -> 1',
     'pattern/guard function header cannot have a grouped case body',
     {'incomplete': False}, (7, 8, '0')),
    ('parser.py:499c', 'f(0) { 0 -> 1 }',
     'pattern/guard function header cannot have a grouped case body',
     {'incomplete': False}, (5, 6, '{')),
    ('parser.py:521', 'f(x) = 1\nf(x) =: 2',
     'mixed-function-declaration-operators',
     {'incomplete': False}, (14, 16, '=:')),
    ('parser.py:539', 'pattern 5',
     'Expected identifier, found "5"',
     {'expected': ['identifier'], 'found': '"5"', 'incomplete': False}, (8, 9, '5')),
    ('parser.py:547', 'pattern P() = 1',
     'named pattern P expects exactly one parameter',
     {'incomplete': False}, (9, 11, '()')),
    ('parser.py:552', 'pattern P(a, b) = 1',
     'named pattern P expects exactly one parameter',
     {'incomplete': False}, (9, 15, '(a, b)')),
    # The count check fires at the comma, before input runs out, so this is `invalid`, not an
    # R3 open construct; with no closer the list's span runs to the end of input.
    ('parser.py:552u', 'pattern P(a, b',
     'named pattern P expects exactly one parameter',
     {'incomplete': False}, (9, 14, '(a, b')),
    ('parser.py:676', 'open f(x) ? x > 0 = x ? 0 -> 1',
     'open clause with a grouped case body cannot also have a header guard',
     {'incomplete': False}, (12, 17, 'x > 0')),
    ('parser.py:680', 'open f(0) = x ? 0 -> 1',
     'open clause with a grouped case body requires plain identifier parameters (dispatch belongs in the case arms)',
     {'incomplete': False}, (6, 9, '(0)')),
    ('parser.py:686', 'open f(x) = y ? 0 -> x',
     'open-function-header-capture: "x" is a header name of "f" and is not bound in this clause',
     {'incomplete': False}, (21, 22, 'x')),
    ('parser.py:707', 'open f(x) = 1\nopen f(x) = 2',
     'open-function-redeclaration: "f" is already declared open in this module',
     {'incomplete': False}, (19, 20, 'f')),
    ('parser.py:722', 'extend a.b.c(x) = 1',
     'extend target must be spelled alias.name',
     {'incomplete': False}, (7, 12, 'a.b.c')),
    ('parser.py:739', 'use f from 5',
     'Expected identifier, found "5"',
     {'expected': ['identifier'], 'found': '"5"', 'incomplete': False}, (11, 12, '5')),
    ('parser.py:744', 'use f from base 5',
     'Expected "with", found "5"',
     {'expected': ['"with"'], 'found': '"5"', 'incomplete': False}, (16, 17, '5')),
    ('parser.py:752', 'use f from base with 5',
     'Expected identifier, found "5"',
     {'expected': ['identifier'], 'found': '"5"', 'incomplete': False}, (21, 22, '5')),
    ('parser.py:768', '@5\nx = 1',
     'Expected identifier, found "5"',
     {'expected': ['identifier'], 'found': '"5"', 'incomplete': False}, (1, 2, '5')),
    ('parser.py:772', '@doc )\nx = 1',
     'Annotation @doc expected a value expression',
     {'incomplete': False}, (5, 6, ')')),
    ('parser.py:784', '@doc "x" 5\nx = 1',
     'Expected end of line, found "5"',
     {'expected': ['end of line'], 'found': '"5"', 'incomplete': False}, (9, 10, '5')),
    ('parser.py:895', 'f(x) { 0 -> 1\n2 }',
     'Case expression must be final in a block',
     {'incomplete': False}, (7, 13, '0 -> 1')),
    ('parser.py:1033', 'f(some(a, b, c)) = 1',
     'some(...) pattern expects at most 2 inner patterns',
     {'incomplete': False}, (11, 12, ',')),
    ('parser.py:1040', 'f(err()) = 1',
     'err(...) pattern expects 1 or 2 inner patterns',
     {'incomplete': False}, (6, 7, ')')),
    ('parser.py:1051', 'f(err(a, b, c)) = 1',
     'err(...) pattern expects at most 2 inner patterns',
     {'incomplete': False}, (10, 11, ',')),
    ('parser.py:1060', 'f(P()) = 1',
     'named pattern P expects exactly one pattern argument',
     {'incomplete': False}, (3, 5, '()')),
    ('parser.py:1064', 'f(P(a, b)) = 1',
     'named pattern P expects exactly one pattern argument',
     {'incomplete': False}, (3, 9, '(a, b)')),
    ('parser.py:1064n', 'f(P(a, (b))) = 1',  # the matching `)`, not the first one
     'named pattern P expects exactly one pattern argument',
     {'incomplete': False}, (3, 11, '(a, (b))')),
    ('parser.py:1077', 'f(xs) = [..rest, x] -> x',
     '..rest must be the final item in a list pattern',
     {'incomplete': False}, (9, 15, '..rest')),
    ('parser.py:1089', 'f(+) = 1',
     'Unexpected "+"',
     {'found': '"+"', 'incomplete': False}, (2, 3, '+')),
    ('parser.py:1112', 'f(none([])) = 1',
     'none(...) reason pattern expects a literal, symbol label, or _',
     {'incomplete': False}, (7, 8, '[')),
    ('parser.py:1118', 'f(none()) = 1',
     'none(...) pattern expects 1 or 2 inner patterns',
     {'incomplete': False}, (7, 8, ')')),
    ('parser.py:1129', 'f(none(a, b, c)) = 1',
     'none(...) pattern expects at most 2 inner patterns',
     {'incomplete': False}, (11, 12, ',')),
    ('parser.py:1137', 'none()',
     'none(...) expects 1 or 2 arguments',
     {'incomplete': False}, (5, 6, ')')),
    ('parser.py:1148', 'none(1, 2, 3)',
     'none(...) expects at most 2 arguments',
     {'incomplete': False}, (9, 10, ',')),
    ('parser.py:1243 token', ')',
     'Unexpected ")"',
     {'found': '")"', 'incomplete': False}, (0, 1, ')')),
    ('parser.py:1243 eof', 'x = 1 +',
     'Unexpected end of input',
     {'found': 'end of input', 'incomplete': True}, (7, 7, '')),
    ('parser.py:1243 unclosed', '(1 +',
     'Unclosed "("',
     {'incomplete': True}, (0, 4, '(1 +')),
    ('parser.py:1257 eof', 'person.',
     'Expected identifier, found end of input',
     {'expected': ['identifier'], 'found': 'end of input', 'incomplete': True}, (7, 7, '')),
    ('parser.py:1257 token', 'person. x',
     'Expected identifier, found "x"',
     {'expected': ['identifier'], 'found': '"x"', 'incomplete': False}, (8, 9, 'x')),
    ('parser.py:1344', 'f({"a"}) = 1',
     'Map pattern shorthand is only allowed for identifier keys',
     {'incomplete': False}, (3, 6, '"a"')),
    ('parser.py:1350', 'f({5: x}) = 1',
     'Unexpected "5"',
     {'found': '"5"', 'incomplete': False}, (3, 4, '5')),
    ('parser.py:1379', 'quote()',
     'quote(...) expects exactly one argument',
     {'incomplete': False}, (0, 7, 'quote()')),
    ('parser.py:1383', 'quote(1, 2)',
     'quote(...) expects exactly one argument',
     {'incomplete': False}, (0, 11, 'quote(1, 2)')),
    ('parser.py:1383n', 'quote(1, (2, 3))',
     'quote(...) expects exactly one argument',
     {'incomplete': False}, (0, 16, 'quote(1, (2, 3))')),
    ('parser.py:1410', 'delay()',
     'delay(...) expects exactly one argument',
     {'incomplete': False}, (0, 7, 'delay()')),
    ('parser.py:1412', 'delay(..xs)',
     'delay(...) does not accept spread arguments',
     {'incomplete': False}, (6, 10, '..xs')),
    ('parser.py:1416', 'unquote()',
     'unquote(...) expects exactly one argument',
     {'incomplete': False}, (0, 9, 'unquote()')),
    ('parser.py:1418', 'unquote(..xs)',
     'unquote(...) does not accept spread arguments',
     {'incomplete': False}, (8, 12, '..xs')),
    ('parser.py:1422', 'unquote_splicing()',
     'unquote_splicing(...) expects exactly one argument',
     {'incomplete': False}, (0, 18, 'unquote_splicing()')),
    ('parser.py:1424', 'unquote_splicing(..xs)',
     'unquote_splicing(...) does not accept spread arguments',
     {'incomplete': False}, (17, 21, '..xs')),
    ('lexer.py:159', '1e',
     'Malformed exponent in numeric literal',
     {'incomplete': True}, (0, 2, '1e')),
    ('lexer.py:159 sign', '1e+',
     'Malformed exponent in numeric literal',
     {'incomplete': True}, (0, 3, '1e+')),
    ('lexer.py:159 other', '1ex',
     'Malformed exponent in numeric literal',
     {'incomplete': False}, (0, 2, '1e')),
    ('lexer.py:179', 'glob"abc',
     'Unterminated glob pattern',
     {'incomplete': True}, (0, 8, 'glob"abc')),
    ('lexer.py:197', '"""abc',
     'Unterminated triple-quoted string',
     {'incomplete': True}, (0, 6, '"""abc')),
    ('lexer.py:201', '"abc',
     'Unterminated string',
     {'incomplete': True}, (0, 4, '"abc')),
    ('lexer.py:201 single', "'abc",
     'Unterminated string',
     {'incomplete': True}, (0, 4, "'abc")),
    ('lexer.py:214', '$(a $(b))',
     'nested shell stages are not supported',
     {'incomplete': False}, (4, 6, '$(')),
    ('lexer.py:222', '$(ls',
     'Unterminated shell stage $(...)',
     {'incomplete': True}, (0, 4, '$(ls')),
    ('lexer.py:225', '$( )',
     'shell stage: empty command',
     {'incomplete': False}, (0, 4, '$( )')),
    ('lexer.py:249', 'x = é',
     'Unexpected character "é"',
     {'incomplete': False}, (4, 5, 'é')),
    ('lexer.py:296', '"\\u12"',
     'Invalid \\u escape in string literal',
     {'incomplete': False}, (0, 6, '"\\u12"')),
    ('lexer.py:299', '"\\uzzzz"',
     'Invalid \\u escape in string literal',
     {'incomplete': False}, (0, 8, '"\\uzzzz"')),
    ('lexer.py:305', '"\\q"',
     'Unsupported escape sequence: \\q',
     {'incomplete': False}, (0, 4, '"\\q"')),
    ('lexer.py:329', 'f(glob"\\q") = 1',
     'Invalid glob literal escape: \\q',
     {'incomplete': False}, (2, 10, 'glob"\\q"')),
    ('lowering.py:283', 'open f(x) = 1\n@doc "d"\nf(0) = 2',
     'annotations on open interface "f" belong on its `open` declaration, not on a repeated clause',
     {'incomplete': False}, (14, 22, '@doc "d"')),
    ('lowering.py:289', '@foo 1\nopen f(x) = 1',
     '@foo is not supported on the open declaration of "f"; supported: @doc, @meta',
     {'incomplete': False}, (0, 6, '@foo 1')),
    ('lowering.py:295', '@doc "a"\n@doc "b"\nopen f(x) = 1',
     'duplicate @doc annotation on open interface "f"',
     {'incomplete': False}, (9, 17, '@doc "b"')),
    ('lowering.py:307', '@doc "a"\nextend base.f(x) = 1',
     'Prefix annotations are not supported on extend/use declarations: interface metadata belongs on the open declaration',
     {'incomplete': False}, (0, 8, '@doc "a"')),
    ('pattern_match.py:62', 'f(glob"[") = 1',
     'Invalid glob pattern: unterminated character class',
     {'incomplete': False}, (2, 9, 'glob"["')),
    ('pattern_match.py:79', 'f(glob"[]") = 1',
     'Invalid glob pattern: empty character class',
     {'incomplete': False}, (2, 10, 'glob"[]"')),
    ('pattern_match.py:105', 'f(glob"[b-a]") = 1',
     'Invalid glob pattern: descending character range',
     {'incomplete': False}, (2, 13, 'glob"[b-a]"')),
    ('pattern_match.py:115', 'f(glob"[a-") = 1',
     'Invalid glob pattern: unterminated character class',
     {'incomplete': False}, (2, 11, 'glob"[a-"')),
    ('evaluator.py:1461', 'x = $(ls)',
     'shell stage $(...) is only valid as a pipeline stage',
     {'incomplete': False}, (4, 9, '$(ls)')),
]


@pytest.mark.parametrize("site,source,message,params,span", SITES, ids=[row[0] for row in SITES])
def test_every_reachable_site_reports_its_record(site, source, message, params, span):
    start, end, text = span
    assert source[start:end] == text  # the expected span, read from the source
    record = _record_in_process(source)
    assert record["code"] == CODE
    assert record["message"] == message
    assert record["params"] == params
    assert (record["span"]["start_offset"], record["span"]["end_offset"]) == (start, end)
    assert record["span"]["file"] == "<command>"
    # C§4.2: no character offset and no host repr in any parse message the host produces.
    produced = record["message"]
    assert not re.search(r" at \d+$", produced)
    assert "RPAREN" not in produced and "(EOF)" not in produced and "''" not in produced


def test_found_and_incomplete_follow_the_contract_on_every_row():
    """C§4.2: `found` only with a token or end of input; incomplete never with a token found."""
    for site, _source, message, params, _span in SITES:
        assert type(params["incomplete"]) is bool, site
        if params["incomplete"]:
            assert params.get("found", "end of input") == "end of input", site
        if "found" in params:
            items = params.get("expected", [])
            if not items:
                assert message == f"Unexpected {params['found']}", site
            elif len(items) == 1:
                assert message == f"Expected {items[0]}, found {params['found']}", site
            else:
                assert message == f"Expected one of {', '.join(items)}, found {params['found']}", site


# --- Open constructs (R3) and kind names (R7) --------------------------------------------------


@pytest.mark.parametrize("source,message,start", [
    ("f(1", 'Unclosed "("', 1),
    ("(1 +", 'Unclosed "("', 0),
    ("[1, 2", 'Unclosed "["', 0),
    ("f([1", 'Unclosed "["', 2),   # the innermost unmatched opener
    ("x = {", 'Unclosed "{"', 4),
    ('"abc', "Unterminated string", 0),
    ('x = """abc', "Unterminated triple-quoted string", 4),
    ('f(glob"abc', "Unterminated glob pattern", 2),
    ("$(ls", "Unterminated shell stage $(...)", 0),
])
def test_open_constructs_span_from_the_opener_to_the_end(source, message, start):
    record = _record_in_process(source)
    assert record["message"] == message
    assert record["params"]["incomplete"] is True
    assert "found" not in record["params"]
    assert (record["span"]["start_offset"], record["span"]["end_offset"]) == (start, len(source))


def test_an_expression_that_stops_is_not_an_open_construct():
    record = _record_in_process("x = 1 +")
    assert record["message"] == "Unexpected end of input"
    assert record["params"] == {"found": "end of input", "incomplete": True}
    assert (record["span"]["start_offset"], record["span"]["end_offset"]) == (7, 7)


def test_kind_names_render_per_the_closed_list():
    from genia.lexer import render_found, render_kind, Token

    assert {kind: render_kind(kind) for kind in
            ("IDENT", "NUMBER", "STRING", "GLOB", "SHELL_STAGE", "NEWLINE", "EOF")} == {
        "IDENT": "identifier", "NUMBER": "number", "STRING": "string", "GLOB": "glob pattern",
        "SHELL_STAGE": "shell stage", "NEWLINE": "end of line", "EOF": "end of input"}
    assert render_kind("RPAREN") == '")"' and render_kind("ARROW") == '"->"'
    assert render_found(Token("NUMBER", "5", 0)) == '"5"'
    assert render_found(Token("STRING", '"a\\b"', 0)) == '"\\"a\\\\b\\""'
    assert render_found(Token("EOF", "", 3)) == "end of input"


# --- Unreachable sites (Appendix A "U"): called directly ---------------------------------------


def _assert_invalid(exc: BaseException, message: str) -> None:
    """Check `exc` is a seeded Genia syntax error with `message` and no expected or found."""
    from genia import diagnostics
    from genia.lexer import GeniaSyntaxError

    assert isinstance(exc, GeniaSyntaxError) and isinstance(exc, SyntaxError)
    assert str(exc) == message
    diag = diagnostics.build(exc, units=diagnostics.SourceUnits())
    assert diag.code == CODE
    assert dict(diag.params) == {"incomplete": False}


@pytest.mark.parametrize("call,message", [
    (("lexer", "parse_string_literal", "abc"), 'Invalid string literal: "abc"'),        # 266
    (("lexer", "parse_string_literal", '"a\\"'), "Trailing backslash in string literal"),  # 278
    (("lexer", "parse_glob_literal", "abc"), 'Invalid glob literal: "abc"'),             # 311
    (("lexer", "parse_glob_literal", 'glob"a\\"'), "Invalid glob literal: trailing backslash"),  # 323
    (("pattern_match", "compile_glob_pattern", "a\\"), "Invalid glob pattern: trailing backslash"),  # 37
    (("pattern_match", "compile_glob_pattern", "[a\\"),
     "Invalid glob pattern: trailing backslash in character class"),                     # 84
    (("pattern_match", "compile_glob_pattern", "[a-\\"),
     "Invalid glob pattern: trailing backslash in range"),                               # 98
    (("numeric_source", "classify_numeric_literal", "abc"), 'Malformed numeric literal: "abc"'),  # 118
])
def test_unreachable_guards_raise_seeded_syntax_errors(call, message):
    """The literal decoders and the glob compiler see only text the lexer already accepted, and
    every backslash in a glob literal arrives escaped, so no Genia program reaches these."""
    import importlib

    module, function, argument = call
    fn = getattr(importlib.import_module(f"genia.{module}"), function)
    with pytest.raises(SyntaxError) as caught:
        fn(argument)
    _assert_invalid(caught.value, message)


def test_function_header_parameter_guards_are_unreachable_but_seeded():
    """parser.py:293-307: only `try_parse_function_header` reaches them, and nothing calls it.

    The guards live in `parse_parameter_list`, called here on the text after the `(`. Its
    "can only have one rest parameter" guard (293) cannot fire even so: after a rest parameter
    the loop either rejects a comma (302) or ends.
    """
    from genia.lexer import lex
    from genia.parser import Parser

    cases = [  # (text after the `(`, message, params, (start, end) of the offending token)
        ("..5)", 'Expected identifier, found "5"',
         {"expected": ["identifier"], "found": '"5"', "incomplete": False}, (2, 3)),
        ("..a, b)", "Function definition rest parameter must be final", {"incomplete": False},
         (3, 4)),
        ("5)", 'Expected one of identifier, "..", found "5"',
         {"expected": ["identifier", '".."'], "found": '"5"', "incomplete": False}, (0, 1)),
    ]
    from genia import diagnostics

    for source, message, params, (start, end) in cases:
        parser = Parser(lex(source), source=source, filename="<memory>")
        with pytest.raises(SyntaxError) as caught:
            parser.parse_parameter_list(context="Function definition")
        assert str(caught.value) == message, source
        assert (caught.value.start, caught.value.end) == (start, end), source
        record = json.loads(diagnostics.render_json(
            diagnostics.build(caught.value, units=diagnostics.SourceUnits())))
        assert (record["code"], record["params"]) == (CODE, params), source


def test_map_key_guard_is_unreachable_from_source_but_seeded():
    """parser.py:1300: `parse_brace_expr` catches any map-literal error and re-parses the braces
    as a block, so the block's error is the one reported (`{(: 1}` gives site 1243's
    `Unexpected ":"`). The guard is called directly here."""
    from genia import diagnostics
    from genia.lexer import lex
    from genia.parser import Parser

    source = "{(: 1}"
    parser = Parser(lex(source), source=source, filename="<memory>")
    parser.i = 1  # at the `(` where a key is expected
    with pytest.raises(SyntaxError) as caught:
        parser.parse_map_literal_key()
    error = caught.value
    assert str(error) == 'Unexpected "("'
    assert (error.start, error.end, error.legacy_offset) == (1, 2, 1)
    record = json.loads(diagnostics.render_json(
        diagnostics.build(error, units=diagnostics.SourceUnits())))
    assert (record["code"], record["params"]) == (CODE, {"found": '"("', "incomplete": False})
    assert _record_in_process(source)["message"] == 'Unexpected ":"'  # the fallback's error


def test_lambda_double_rest_guard_is_shadowed_by_the_final_position_check():
    """parser.py:328 (Appendix A says R): the comma after the first rest reaches 340 first."""
    record = _record_in_process("g = (..a, ..b) -> 1")
    assert record["message"] == "Lambda rest parameter must be final"


# --- The exception class (design §4.1) -------------------------------------------------------


def test_genia_syntax_error_is_a_syntax_error_with_fields():
    from genia.lexer import GeniaSyntaxError, lex

    with pytest.raises(GeniaSyntaxError) as caught:
        lex('x = "abc')
    error = caught.value
    assert isinstance(error, SyntaxError)
    assert str(error) == "Unterminated string"
    assert (error.expected, error.found, error.incomplete) == ((), None, True)
    assert (error.start, error.end, error.legacy_offset) == (4, 8, 4)


def test_a_plain_syntax_error_raised_by_a_host_is_unclassified():
    """Seeding (§4.1): no code is ever inferred from the class name."""
    from genia import diagnostics

    diag = diagnostics.build(SyntaxError("host"), units=diagnostics.SourceUnits())
    assert diag.code == "genia.eval.unclassified"


def test_lowering_errors_are_parse_phase():
    from genia.interpreter import make_global_env, run_source

    with pytest.raises(SyntaxError) as caught:
        run_source('@doc "a"\n@doc "b"\nopen f(x) = 1', make_global_env())
    assert getattr(caught.value, "__genia_phase__", None) == "parse"


# --- CLI, REPL and library files ---------------------------------------------------------------


def test_human_output_has_the_location_line():
    completed = _run(["-c", "f(1"])
    assert completed.returncode == 1
    assert completed.stderr == b'Error: Unclosed "("\n  --> <command>:1:2\n'


def test_zero_width_span_at_end_of_input_in_json():
    completed = _run(["-c", "x = 1 +", "--error-format=json"])
    record = json.loads(completed.stderr)
    assert record["span"] == {"file": "<command>", "line": 1, "column": 8, "end_line": 1,
                              "end_column": 8, "start_offset": 7, "end_offset": 7}


def test_a_parse_error_in_an_entry_file_names_the_file(tmp_path: Path):
    (tmp_path / "bad.genia").write_text("x = 1\nimport 5\n", encoding="utf-8")
    completed = _run(["bad.genia"], cwd=tmp_path)
    assert completed.stderr == b'Error: Expected identifier, found "5"\n  --> bad.genia:2:8\n'


def test_a_parse_error_in_a_user_module_points_into_the_module(tmp_path: Path):
    (tmp_path / "m.genia").write_text("x = (\n", encoding="utf-8")
    (tmp_path / "main.genia").write_text("import m\n", encoding="utf-8")
    completed = _run(["main.genia"], cwd=tmp_path)
    assert completed.stderr == b'Error: Unclosed "("\n  --> m.genia:1:5\n'


def test_a_library_parse_error_reports_the_user_reference():
    """C§5.1: a library file is not user source, so the triggering reference is the span."""
    bootstrap = (
        "import genia.interpreter as i\n"
        "def broken(path):\n"
        "    return ('sum(xs) = (\\n', path)\n"
        "i._load_source_from_path = broken\n"
        + CLI_MAIN
    )
    completed = _run(["-c", "sum([1])", "--error-format=json"], bootstrap=bootstrap)
    record = json.loads(completed.stderr)
    assert record["code"] == CODE and record["message"] == 'Unclosed "("'
    assert (record["span"]["file"], record["span"]["start_offset"], record["span"]["end_offset"]) == (
        "<command>", 0, 3)


def test_repl_parse_messages_follow_the_contract():
    """§10 item 11: REPL output changes only in its parse messages; `f(1` keeps reading."""
    completed = _run([], stdin=b"import 5\nf(1\n)\n")
    assert b'Error: Expected identifier, found "5"' in completed.stderr + completed.stdout
    assert b"Undefined name: f" in completed.stderr + completed.stdout


# --- Parse protocol `diagnostic` (design §8.1) ---------------------------------------------------


def test_parse_adapter_adds_the_diagnostic_record():
    from hosts.python.parse_adapter import parse_and_normalize

    result = parse_and_normalize("import 5")
    assert result["kind"] == "error" and result["type"] == "SyntaxError"
    assert result["message"] == 'Expected identifier, found "5"'
    assert result["diagnostic"] == {
        "code": CODE, "severity": "error", "message": 'Expected identifier, found "5"',
        "params": {"expected": ["identifier"], "found": '"5"', "incomplete": False},
        "span": {"file": "<memory>", "line": 1, "column": 8, "end_line": 1, "end_column": 9,
                 "start_offset": 7, "end_offset": 8},
    }
    assert set(result) == {"kind", "type", "message", "diagnostic"}


def test_parse_adapter_without_a_seed_has_no_diagnostic(monkeypatch):
    import hosts.python.parse_adapter as adapter

    def boom(tokens, source="", filename="<memory>"):
        """Stand-in parser that raises an unseeded SyntaxError."""
        raise SyntaxError("host")

    monkeypatch.setattr(adapter, "Parser", boom)
    result = adapter.parse_and_normalize("x = 1")
    assert result == {"kind": "error", "type": "SyntaxError", "message": "host"}


def test_parse_or_raise_returns_the_ast_or_raises():
    from hosts.python.parse_adapter import parse_or_raise

    assert parse_or_raise("42", "<memory>") == {"kind": "Literal", "value": 42}
    with pytest.raises(SyntaxError):
        parse_or_raise("f(1", "<memory>")


def test_protocol_accepts_an_optional_diagnostic_on_parse_errors():
    from tools.spec_runner.protocol import _result_shape_ok

    base = {"kind": "error", "type": "SyntaxError", "message": "m"}
    good = {"code": CODE, "severity": "error", "message": "m", "params": {"incomplete": False}}
    assert _result_shape_ok("parse", base)
    assert _result_shape_ok("parse", {**base, "diagnostic": good})
    assert not _result_shape_ok("parse", {**base, "diagnostic": {**good, "schema": "x"}})
    assert not _result_shape_ok("parse", {**base, "diagnostic": "text"})
    assert not _result_shape_ok("parse", {**base, "other": 1})
    span = {"file": "<memory>", "line": 1, "column": 1, "end_line": 1, "end_column": 2,
            "start_offset": 0, "end_offset": 1}
    related = {"relation": "cause", "of": 0, "code": "genia.eval.unclassified", "message": "m",
               "params": {}}
    accepted = [
        {**good, "span": span},
        {**good, "help": ["advice"]},
        {**good, "related": [related, {**related, "of": 1, "span": span}], "related_truncated": 2},
        {**good, "params": {"expected": ["identifier"], "found": "x", "incomplete": True, "n": 3}},
    ]
    for diagnostic in accepted:
        assert _result_shape_ok("parse", {**base, "diagnostic": diagnostic}), diagnostic
    without_severity = {key: value for key, value in good.items() if key != "severity"}
    rejected = [
        without_severity,
        {**good, "code": "genia.parse"},                 # C§4.1: at least three segments
        {**good, "code": "Genia.Parse.Syntax"},
        {**good, "span": {**span, "start_offset": 4, "end_offset": 0}},   # reversed
        {**good, "span": {**span, "line": 2, "end_line": 1}},
        {**good, "span": {**span, "column": 3, "end_column": 2}},
        {**good, "related": [{**related, "relation": []}]},             # unhashable relation
        {**good, "related": [{**related, "code": "x"}]},
        {**good, "severity": "warning"},
        {**good, "span": None},                      # C§3: no field is ever null
        {**good, "span": {**span, "line": 0}},
        {**good, "span": {**span, "start_offset": -1}},
        {**good, "span": {key: value for key, value in span.items() if key != "file"}},
        {**good, "span": {**span, "extra": 1}},
        {**good, "params": {"found": None}},
        {**good, "params": {"expected": [["nested"]]}},
        {**good, "params": {"incomplete": 1.5}},
        {**good, "help": []},
        {**good, "help": "advice"},
        {**good, "related": []},
        {**good, "related": [{**related, "of": 1}]},   # `of` must point backward
        {**good, "related": [{**related, "relation": "sibling"}]},
        {**good, "related_truncated": 0},
        {**good, "related_truncated": True},
        {**good, "extra": 1},
    ]
    for diagnostic in rejected:
        assert not _result_shape_ok("parse", {**base, "diagnostic": diagnostic}), diagnostic
    zero_width = {**span, "end_column": 1, "end_offset": 0}
    assert _result_shape_ok("parse", {**base, "diagnostic": {**good, "span": zero_width}})


def test_a_malformed_diagnostic_is_a_protocol_error_not_a_crash():
    from tools.spec_runner.protocol import build_ok_response, validate_envelope

    for relation in ([], {}, None, 1):
        diagnostic = {"code": CODE, "severity": "error", "message": "m", "params": {},
                      "related": [{"relation": relation, "of": 0, "code": CODE, "message": "m",
                                   "params": {}}]}
        result = {"kind": "error", "type": "SyntaxError", "message": "m", "diagnostic": diagnostic}
        outcome = validate_envelope(json.dumps(build_ok_response("c", "parse", result)),
                                    expected_case_id="c", expected_operation="parse")
        assert outcome.kind == "protocol_error", relation


def test_loader_accepts_code_and_rejects_fields_without_it(tmp_path: Path):
    from tools.spec_runner.loader import load_spec

    def write(parse: str) -> Path:
        """Write a parse case whose `expected.parse` block is `parse`."""
        path = tmp_path / "case.yaml"
        path.write_text(
            "name: case\ncategory: parse\ninput:\n  source: f(1\nexpected:\n  parse:\n"
            "    kind: error\n" + parse, encoding="utf-8")
        return path

    spec = load_spec(write("    code: genia.parse.syntax\n    message: x\n    found: end of input\n"
                           "    expected: ['\")\"']\n    incomplete: true\n"))
    assert spec.expected_parse["code"] == CODE
    with pytest.raises(ValueError):
        load_spec(write("    message: x\n"))
    with pytest.raises(ValueError):
        load_spec(write("    type: SyntaxError\n    message: x\n    found: x\n"))
    with pytest.raises(ValueError):
        load_spec(write("    code: genia.parse.syntax\n    message: x\n    incomplete: 1\n"))


def test_comparator_checks_code_and_listed_fields():
    from tools.spec_runner.comparator import compare_spec
    from tools.spec_runner.executor import ActualResult
    from tools.spec_runner.loader import LoadedSpec

    expected = {"kind": "error", "code": CODE, "message": "Unclosed", "expected": ['")"'],
                "incomplete": True}
    spec = LoadedSpec(name="c", category="parse", source="f(1", stdin="", expected_stdout=None,
                      expected_stderr=None, expected_exit_code=None, expected_ir=None,
                      expected_parse=expected, path=REPO_ROOT / "c.yaml")
    diagnostic = {"code": CODE, "severity": "error", "message": 'Unclosed "("',
                  "params": {"expected": ['")"'], "incomplete": True}}
    ok = ActualResult(parse={"kind": "error", "type": "SyntaxError", "message": 'Unclosed "("',
                             "diagnostic": diagnostic})
    assert compare_spec(spec, ok) == []
    wrong = ActualResult(parse={**ok.parse, "diagnostic": {**diagnostic, "params": {
        "expected": ['")"'], "incomplete": 1}}})
    assert [f.field for f in compare_spec(spec, wrong)] == ["parse.incomplete"]
    missing = ActualResult(parse={"kind": "error", "type": "SyntaxError", "message": "Unclosed"})
    assert [f.field for f in compare_spec(spec, missing)] == ["parse.diagnostic"]
    # Design §8.1: each listed field is checked on its own; an unlisted `found` is not checked.
    # (Exact params for Python are pinned by the site table above.)
    extra = ActualResult(parse={**ok.parse, "diagnostic": {**diagnostic, "params": {
        "expected": ['")"'], "found": "end of input", "incomplete": True}}})
    assert compare_spec(spec, extra) == []
    # The record's message must equal the result's.
    drift = ActualResult(parse={**ok.parse, "diagnostic": {**diagnostic, "message": "other"}})
    assert [f.field for f in compare_spec(spec, drift)] == ["parse.diagnostic.message"]
    # A case that lists only `code` and `message` does not constrain the params.
    loose = LoadedSpec(name="c", category="parse", source="f(1", stdin="", expected_stdout=None,
                       expected_stderr=None, expected_exit_code=None, expected_ir=None,
                       expected_parse={"kind": "error", "code": CODE, "message": "Unclosed"},
                       path=REPO_ROOT / "c.yaml")
    assert compare_spec(loose, extra) == []


# --- MCP offsets are unchanged (DF3) -----------------------------------------------------------

_OFFSETS = json.loads((REPO_ROOT / "tests/data/r33_s4_mcp_offsets.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("probe", _OFFSETS["probes"], ids=range(len(_OFFSETS["probes"])))
def test_mcp_offsets_are_byte_identical(probe):
    """Recorded on main before S4: both readers return the same offset, including null."""
    from hosts.python import mcp_parse_capability, mcp_worker

    assert mcp_parse_capability.parse_source(probe["source"]) == probe["capability_reply"]
    reply = mcp_worker.execute_source(probe["source"], enforce_policy=False)
    assert reply == {"status": "parse_error", "offset": probe["worker_offset"]}


def _r28_invalid_matrix() -> list[str]:
    """The R28 MCP conformance `INVALID` sources, read from that test module's source text."""
    import ast

    tree = ast.parse((REPO_ROOT / "tests/unit/test_r28_mcp_conformance_surface.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == "INVALID":
            return ast.literal_eval(node.value)
    raise AssertionError("INVALID matrix not found")


def test_mcp_offset_probes_cover_the_design_list():
    """The baseline covers the design's four probes and every R28 INVALID source (#1283 audit):
    the R28 oracle reads today's `legacy_offset`, so only this baseline can catch a regression."""
    sources = {probe["source"] for probe in _OFFSETS["probes"]}
    assert {"f(1", "x = 1 +", '"abc', "import 5"} <= sources
    assert set(_r28_invalid_matrix()) <= sources


# --- spec/error and spec/parse agree (C§14) --------------------------------------------------


def _inline_cases(category: str):
    """Yield (file name, spec) for the cases in `category` whose source is inline text."""
    from tools.spec_runner.loader import load_spec

    for path in sorted((REPO_ROOT / "spec" / category).glob("*.yaml")):
        spec = load_spec(path)
        if spec.source and not spec.source.endswith(".genia") and not getattr(spec, "modules", None):
            yield path.name, spec


def test_error_cases_and_the_parser_agree_on_every_parse_message():
    """C§14: an exact-stderr case whose source fails to parse shows the parse message."""
    from hosts.python.parse_adapter import parse_and_normalize

    checked = 0
    for name, spec in _inline_cases("error"):
        parsed = parse_and_normalize(spec.source)
        if parsed["kind"] != "error":
            continue
        assert spec.expected_stderr.split("\n", 1)[0] == f"Error: {parsed['message']}", name
        checked += 1
    assert checked >= 3


def test_every_parse_failing_error_case_has_a_parse_twin_with_the_same_message():
    """C§14: the same source reports the same parse message in `spec/error` and `spec/parse`.

    Every inline `spec/error` case whose source fails to parse has a `spec/parse` case with the
    identical source, and the parse case's message is the error case's first stderr line.
    """
    from hosts.python.parse_adapter import parse_and_normalize

    parse_by_source = {}
    for name, spec in _inline_cases("parse"):
        if spec.expected_parse.get("kind") == "error":
            parse_by_source.setdefault(spec.source, []).append((name, spec))
    compared = []
    for name, spec in _inline_cases("error"):
        if parse_and_normalize(spec.source)["kind"] != "error":
            continue
        twins = parse_by_source.get(spec.source, [])
        assert twins, f"spec/error/{name} has no spec/parse case with the same source"
        first_line = spec.expected_stderr.split("\n", 1)[0]
        for twin_name, twin in twins:
            assert first_line == f"Error: {twin.expected_parse['message']}", (name, twin_name)
        compared.append(name)
    assert sorted(compared) == [
        "error-eval-assignment-target.yaml",
        "error-parse-bad-rest-pattern.yaml",
        "error-r20-open-grouped-header-capture.yaml",
        "model-b-closed-mixed-operators.yaml",
    ]


# --- GREEN review round 1 (Codex on 6f7d8089): failing first ------------------------------------


def _span_text(source: str) -> tuple[str, dict]:
    """The record for `source` and the text its span points at."""
    record = _record_in_process(source)
    span = record["span"]
    return source[span["start_offset"]:span["end_offset"]], record


def test_pipe_mode_parse_errors_keep_their_span():
    """`-p` validation parses before `run_source`, so it must attach the span too."""
    completed = _run(["-p", "f(1", "--error-format=json"])
    record = json.loads(completed.stderr)
    assert record["message"] == 'Unclosed "("'
    assert record["span"] == {"file": "<pipe>", "line": 1, "column": 2, "end_line": 1,
                              "end_column": 4, "start_offset": 1, "end_offset": 3}


def test_a_non_syntax_lowering_failure_keeps_its_eval_phase():
    """Only lowering's syntax errors are parse phase; a deep flat sum overflows in lowering and
    stays `genia.eval.unclassified`, as before S4."""
    from genia import diagnostics
    from genia.interpreter import make_global_env, run_source

    source = "1" + " + 1" * 1199
    with pytest.raises(RecursionError) as caught:
        run_source(source, make_global_env())
    assert getattr(caught.value, "__genia_phase__", None) != "parse"
    diag = diagnostics.build(caught.value, units=diagnostics.SourceUnits())
    assert diag.code == "genia.eval.unclassified"


@pytest.mark.parametrize("failure", [MemoryError, RecursionError, RuntimeError])
def test_a_failure_while_building_the_parse_record_is_not_swallowed(monkeypatch, failure):
    """Never lose an error: a failure projecting the record propagates (A7)."""
    import hosts.python.parse_adapter as adapter

    def broken(error, source, filename):
        """Stand-in projection that fails."""
        raise failure("projection failed")

    monkeypatch.setattr(adapter, "_diagnostic", broken)
    with pytest.raises(failure):
        adapter.parse_and_normalize("f(1")


def test_found_spells_a_shell_stage_as_written():
    """C§4.2: `found` is the token's source text, delimiters and padding included."""
    source = "import $(  ls  )"
    record = _record_in_process(source)
    assert record["message"] == 'Expected identifier, found "$(  ls  )"'
    assert record["params"]["found"] == '"$(  ls  )"'


def test_named_pattern_parameter_check_spans_the_list_and_reports_end_of_input():
    text, record = _span_text("pattern P(1, 2) = 0")
    assert text == "(1, 2)" and record["params"] == {"incomplete": False}
    text, record = _span_text("pattern P(")
    assert record["message"] == "named pattern P expects exactly one parameter"
    assert text == "(" and record["params"] == {"incomplete": True}


@pytest.mark.parametrize("source,operator", [
    ("f(x) =: 1\nf(x) -> 2", "->"),
    ("f(x) =: 1\nf(x) ? {a: 1} = 2", "="),
    ("f(x) = 1\nf(x) =: 2", "=:"),
])
def test_mixed_declarations_point_at_the_second_operator(source, operator):
    text, record = _span_text(source)
    assert record["message"] == "mixed-function-declaration-operators"
    assert text == operator
    assert record["span"]["line"] == 2


@pytest.mark.parametrize("source,message,text", [
    ("quote(1, 2]   )", "quote(...) expects exactly one argument", "quote(1, 2]   )"),
    ("delay(..(a))", "delay(...) does not accept spread arguments", "..(a)"),
    ("delay(..a\n)", "delay(...) does not accept spread arguments", "..a"),
    ("(delay)()", "delay(...) expects exactly one argument", "(delay)()"),
    ("(unquote)(1, 2)", "unquote(...) expects exactly one argument", "(unquote)(1, 2)"),
])
def test_call_and_spread_spans_cover_their_delimiters(source, message, text):
    """Appendix A: the whole call or spread argument; a mismatched closer does not end it."""
    produced, record = _span_text(source)
    assert record["message"] == message
    assert produced == text


def test_parse_capability_keeps_host_syntax_error_subclasses_internal(monkeypatch):
    """Design §4.1: only a Genia or plain `SyntaxError` is a `syntax_error` reply, as before."""
    from hosts.python import mcp_parse_capability as capability

    def indentation(source, filename):
        """Stand-in parser raising a host SyntaxError subclass."""
        raise IndentationError("host at 8")

    monkeypatch.setattr(capability, "parse_or_raise", indentation)
    assert json.loads(capability.parse_source("x")) == {"status": "internal_error"}

    def plain(source, filename):
        """Stand-in parser raising a plain SyntaxError."""
        raise SyntaxError("old message at 8")

    monkeypatch.setattr(capability, "parse_or_raise", plain)
    assert json.loads(capability.parse_source("x")) == {"status": "syntax_error", "offset": 8}


def _attributed_indentation_error():
    """A host SyntaxError subclass that happens to carry a `legacy_offset` attribute."""
    error = IndentationError("host at 8")
    error.legacy_offset = 91
    return error


def test_a_host_subclass_with_a_legacy_offset_attribute_is_still_a_host_error(monkeypatch):
    """GREEN review round 2: Genia syntax errors are recognised by type, not by attribute."""
    from hosts.python import mcp_parse_capability as capability
    import hosts.python.parse_adapter as adapter

    def raise_host(*args, **kwargs):
        """Stand-in parser raising the attributed host error."""
        raise _attributed_indentation_error()

    monkeypatch.setattr(capability, "parse_or_raise", raise_host)
    assert json.loads(capability.parse_source("x")) == {"status": "internal_error"}

    monkeypatch.setattr(adapter, "parse_or_raise", raise_host)
    result = adapter.parse_and_normalize("x")
    assert result == {"kind": "error", "type": "IndentationError", "message": "host at 8"}


def test_the_worker_reads_a_host_subclass_offset_from_its_message(monkeypatch):
    """The worker kept main's behaviour for SyntaxError subclasses: the ` at N` regex."""
    from hosts.python import mcp_worker

    class Raising:
        """Stand-in Parser whose parse fails with the attributed host error."""

        def __init__(self, *args, **kwargs):
            """Accept the real Parser's arguments."""

        def parse_program(self):
            """Raise the attributed host error."""
            raise _attributed_indentation_error()

    monkeypatch.setattr(mcp_worker, "Parser", Raising)
    reply = mcp_worker.execute_source("x", enforce_policy=False)
    assert reply == {"status": "parse_error", "offset": 8}
