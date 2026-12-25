"""Tokenize source with longest-match operators; strings and comments remain opaque."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# Single source of truth for symbol/operator policy:
# - These characters are always token delimiters/operators in Genia.
# - Clojure-style symbol punctuation that we allow in names is listed below.
# - `name?` and `name!` are ordinary identifiers (no special lexer semantics).
# - `/` is reserved for division and is not allowed inside identifier names.
ALWAYS_OPERATOR_DELIMITERS = frozenset({"+", "*", "/", "%", "=", "<", ">", "|", "&", ",", ";", ":", "@", "(", ")", "{", "}", "[", "]"})
ALLOWED_SYMBOL_PUNCTUATION = frozenset({"_", "?", "!", ".", "$", "-"})
IDENT_START_RE = re.compile(r"[A-Za-z_$]")
IDENT_BODY_RE = re.compile(r"[A-Za-z0-9]")

TOKEN_SPEC = [
    ("NUMBER", r"\d+(?:\.\d+)?"),
    ("STRING", r'"([^"\\]|\\.)*"|\'([^\'\\]|\\.)*\''),
    ("ARROW", r"->"),
    ("EQEQ", r"=="),
    ("NE", r"!="),
    ("LE", r"<="),
    ("GE", r">="),
    ("AND", r"&&"),
    ("OR", r"\|\|"),
    ("PIPE_FWD", r"\|>"),
    ("AT_CHECK", r"@\?"),
    ("AT_ASSERT", r"@!"),
    ("IMMUTABLE_ASSIGN", r"=:"),
    ("ASSIGN", r"="),
    ("LT", r"<"),
    ("GT", r">"),
    ("PLUS", r"\+"),
    ("MINUS", r"-"),
    ("STAR", r"\*"),
    ("SLASH", r"/"),
    ("PERCENT", r"%"),
    ("BANG", r"!"),
    ("QMARK", r"\?"),
    ("PIPE", r"\|"),
    ("AMP", r"&"),
    ("LPAREN", r"\("),
    ("RPAREN", r"\)"),
    ("LBRACE", r"\{"),
    ("RBRACE", r"\}"),
    ("LBRACK", r"\["),
    ("RBRACK", r"\]"),
    ("DOTDOT", r"\.\."),
    ("COMMA", r","),
    ("COLON", r":"),
    ("SEMI", r";"),
    ("AT", r"@"),
    ("COMMENT", r"#[^\n]*"),
    ("NEWLINE", r"\n"),
    ("SKIP", r"[ \t\r]+"),
]
NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
_INTEGER_PART_RE = re.compile(r"\d+")
_FRACTION_PART_RE = re.compile(r"\.\d+")
_EXPONENT_PART_RE = re.compile(r"[eE][+-]?\d+")
STRING_RE = re.compile(r'"([^"\\]|\\.)*"|\'([^\'\\]|\\.)*\'')
PUNCTUATION_TOKENS = [
    ("ARROW", "->"),
    ("EQEQ", "=="),
    ("NE", "!="),
    ("LE", "<="),
    ("GE", ">="),
    ("AND", "&&"),
    ("OR", "||"),
    ("PIPE_FWD", "|>"),
    ("AT_CHECK", "@?"),
    ("AT_ASSERT", "@!"),
    ("DOTDOT", ".."),
    ("IMMUTABLE_ASSIGN", "=:"),
    ("ASSIGN", "="),
    ("LT", "<"),
    ("GT", ">"),
    ("PLUS", "+"),
    ("MINUS", "-"),
    ("STAR", "*"),
    ("SLASH", "/"),
    ("PERCENT", "%"),
    ("BANG", "!"),
    ("QMARK", "?"),
    ("PIPE", "|"),
    ("AMP", "&"),
    ("LPAREN", "("),
    ("RPAREN", ")"),
    ("LBRACE", "{"),
    ("RBRACE", "}"),
    ("LBRACK", "["),
    ("RBRACK", "]"),
    ("COMMA", ","),
    ("COLON", ":"),
    ("SEMI", ";"),
    ("AT", "@"),
]
def _is_identifier_start(ch: str) -> bool:
    if ch == "$":
        return True
    return bool(IDENT_START_RE.fullmatch(ch))


def _is_identifier_part(ch: str) -> bool:
    if IDENT_BODY_RE.fullmatch(ch):
        return True
    if ch in ALWAYS_OPERATOR_DELIMITERS:
        return False
    return ch in ALLOWED_SYMBOL_PUNCTUATION


@dataclass
class Token:
    """One lexed token: its kind, raw source text and code-point start position."""

    kind: str
    text: str
    pos: int
    # R33 (design §3.3): a shell stage's text is stripped, so it records its true source
    # end here; -1 means pos + len(text). Excluded from equality and repr so existing token
    # comparisons are unchanged.
    source_end: int = field(default=-1, compare=False, repr=False)
    # R33 (C§4.2): the token as written when `text` differs, such as `$(  ls  )` for a shell
    # stage whose text is `ls`; "" means `text`. Excluded from equality and repr.
    spelling: str = field(default="", compare=False, repr=False)

    @property
    def end(self) -> int:
        """The exclusive end of the token's source extent, as a code-point index."""
        return self.source_end if self.source_end >= 0 else self.pos + len(self.text)


@dataclass(frozen=True)
class SourceSpan:
    """A parser span: 1-based line/column with an inclusive end, plus translated positions."""

    filename: str
    line: int
    column: int
    end_line: int
    end_column: int
    # R33 (design §3.3): translated code-point positions, end exclusive; -1 when unknown.
    # Excluded from equality and repr so existing span comparisons are unchanged.
    start_pos: int = field(default=-1, compare=False, repr=False)
    end_pos: int = field(default=-1, compare=False, repr=False)



# --- R33 parse errors (design §4.1) ----------------------------------------------------------

_KIND_NAMES = {
    "IDENT": "identifier",
    "NUMBER": "number",
    "STRING": "string",
    "GLOB": "glob pattern",
    "SHELL_STAGE": "shell stage",
    "NEWLINE": "end of line",
    "EOF": "end of input",
}
_FIXED_TEXT = dict(PUNCTUATION_TOKENS)
END_OF_INPUT = "end of input"


def quote_text(text: str) -> str:
    """`text` as a Genia debug string: double-quoted with R19 escaping (C§4.2)."""
    from .utf8 import _escape_for_debug

    return '"' + _escape_for_debug(text) + '"'


def render_kind(kind: str) -> str:
    """An `expected` item for a token kind: fixed text quoted, or a closed-list kind name."""
    if kind in _FIXED_TEXT:
        return quote_text(_FIXED_TEXT[kind])
    return _KIND_NAMES.get(kind, kind.lower())


def render_found(tok: Token) -> str:
    """A `found` token: its source text quoted, or `end of input` (C§4.2)."""
    if tok.kind == "EOF":
        return END_OF_INPUT
    return quote_text(tok.spelling or tok.text)


class GeniaSyntaxError(SyntaxError):
    """A Genia syntax error: `genia.parse.syntax` with its params and source positions.

    It stays a `SyntaxError`, so every existing catch still works. `start` and `end` are
    translated code-point positions in the source being parsed (end exclusive; -1 when the
    site has no position); whoever knows the file name turns them into a span.
    `legacy_offset` is the position the pre-R33 message embedded as ` at N` (DF3), used only
    by the MCP readers; it is None where the old message had none.
    """

    def __init__(
        self,
        message: str,
        *,
        expected: tuple[str, ...] = (),
        found: str | None = None,
        incomplete: bool = False,
        start: int = -1,
        end: int = -1,
        legacy_offset: int | None = None,
    ) -> None:
        """Build the error and seed its diagnostic (design §4.1, seeding)."""
        super().__init__(message)
        self.expected = tuple(expected)
        self.found = found
        self.incomplete = incomplete
        self.start = start
        self.end = end
        self.legacy_offset = legacy_offset
        from . import diagnostics

        params: dict = {"incomplete": incomplete}
        if self.expected:
            params["expected"] = list(self.expected)
        if found is not None:
            params["found"] = found
        diagnostics.tag(self, "genia.parse.syntax", **params)

    def __str__(self) -> str:
        """The message alone, never Python's SyntaxError location decoration."""
        return self.msg if isinstance(self.msg, str) else super().__str__()


def span_in(filename: str, source: str, start: int, end: int) -> SourceSpan:
    """A SourceSpan for translated positions `start`..`end` (exclusive) of `source`."""
    def line_col(pos: int) -> tuple[int, int]:
        """The 1-based line and column of code-point offset `pos` in `source`."""
        line_start = source.rfind("\n", 0, pos) + 1
        return source.count("\n", 0, pos) + 1, pos - line_start + 1

    line, column = line_col(start)
    end_line, end_column = line_col(max(end - 1, start))
    return SourceSpan(filename, line, column, end_line, end_column, start_pos=start, end_pos=end)


def found_message(expected: tuple[str, ...], found: str) -> str:
    """The C§4.2 template built from the fields alone."""
    if not expected:
        return f"Unexpected {found}"
    if len(expected) == 1:
        return f"Expected {expected[0]}, found {found}"
    return f"Expected one of {', '.join(expected)}, found {found}"


def _token_extent(tok: Token) -> tuple[int, int]:
    """A token's positions; `EOF` is zero-width where it sits (the end of input)."""
    if tok.kind == "EOF":
        return tok.pos, tok.pos
    return tok.pos, tok.end


def syntax_expected(tok: Token, items: tuple[str, ...], *, legacy_offset: int | None) -> GeniaSyntaxError:
    """A check named what it wanted (§4.1.2 `expected`)."""
    found = render_found(tok)
    start, end = _token_extent(tok)
    return GeniaSyntaxError(
        found_message(items, found), expected=items, found=found,
        incomplete=tok.kind == "EOF", start=start, end=end, legacy_offset=legacy_offset,
    )


def syntax_unexpected(tok: Token, *, legacy_offset: int | None) -> GeniaSyntaxError:
    """No specific expectation (§4.1.2 `unexpected`)."""
    return syntax_expected(tok, (), legacy_offset=legacy_offset)


def syntax_unclosed(
    opener: Token, end_of_input: int, expected: tuple[str, ...] = (), *, legacy_offset: int | None
) -> GeniaSyntaxError:
    """An open construct at end of input (R3): from the opener to the end of input."""
    return GeniaSyntaxError(
        f"Unclosed {quote_text(opener.text)}", expected=expected, incomplete=True,
        start=opener.pos, end=end_of_input, legacy_offset=legacy_offset,
    )


def syntax_unterminated(
    what: str, start: int, end_of_input: int, *, legacy_offset: int | None
) -> GeniaSyntaxError:
    """An unterminated string, glob or shell stage (R3): from its start to the end of input."""
    return GeniaSyntaxError(
        f"Unterminated {what}", incomplete=True, start=start, end=end_of_input,
        legacy_offset=legacy_offset,
    )


def syntax_invalid(
    message: str, start: int = -1, end: int = -1, *, incomplete: bool = False,
    legacy_offset: int | None = None,
) -> GeniaSyntaxError:
    """Every other rejection: the message says in words what is wrong (§4.1.2 `invalid`)."""
    return GeniaSyntaxError(
        message, incomplete=incomplete, start=start, end=end, legacy_offset=legacy_offset,
    )


def lex(source: str) -> list[Token]:
    """Split `source` into tokens ending with `EOF`; raise `SyntaxError` on a lexical error."""
    tokens: list[Token] = []
    pos = 0
    length = len(source)

    while pos < length:
        ch = source[pos]

        if ch in " \t\r":
            pos += 1
            continue
        if ch == "\n":
            tokens.append(Token("NEWLINE", ch, pos))
            pos += 1
            continue
        if ch == "#":
            while pos < length and source[pos] != "\n":
                pos += 1
            continue

        if ch.isdigit():
            start = pos
            int_match = _INTEGER_PART_RE.match(source, pos)
            pos = int_match.end()
            frac_match = _FRACTION_PART_RE.match(source, pos)
            if frac_match is not None:
                pos = frac_match.end()
            if pos < length and source[pos] in "eE":
                exp_match = _EXPONENT_PART_RE.match(source, pos)
                if exp_match is None:
                    # Lexer.py:159 (Appendix A): incomplete exactly when nothing but an
                    # optional sign follows the `e`.
                    rest = pos + 1
                    if rest < length and source[rest] in "+-":
                        rest += 1
                    raise syntax_invalid(
                        "Malformed exponent in numeric literal", start, rest,
                        incomplete=rest >= length, legacy_offset=pos,
                    )
                pos = exp_match.end()
            text = source[start:pos]
            tokens.append(Token("NUMBER", text, start))
            continue

        if source.startswith('glob"', pos):
            literal_start = pos + 4
            i = literal_start + 1
            while i < length:
                if source[i] == "\\":
                    i += 2
                    continue
                if source[i] == '"':
                    text = source[pos:i + 1]
                    tokens.append(Token("GLOB", text, pos))
                    pos = i + 1
                    break
                i += 1
            else:
                raise syntax_unterminated("glob pattern", pos, length, legacy_offset=pos)
            continue

        if ch in "\"'":
            if source.startswith(ch * 3, pos):
                delim = ch * 3
                i = pos + 3
                while i < length:
                    if source.startswith(delim, i):
                        text = source[pos:i + 3]
                        tokens.append(Token("STRING", text, pos))
                        pos = i + 3
                        break
                    if source[i] == "\\":
                        i += 2
                        continue
                    i += 1
                else:
                    raise syntax_unterminated("triple-quoted string", pos, length, legacy_offset=pos)
            else:
                string_match = STRING_RE.match(source, pos)
                if string_match is None:
                    raise syntax_unterminated("string", pos, length, legacy_offset=pos)
                text = string_match.group()
                tokens.append(Token("STRING", text, pos))
                pos += len(text)
            continue

        if ch == "$" and pos + 1 < length and source[pos + 1] == "(":
            cmd_start = pos + 2
            depth = 1
            i = cmd_start
            while i < length and depth > 0:
                c = source[i]
                if c == "$" and i + 1 < length and source[i + 1] == "(":
                    raise syntax_invalid("nested shell stages are not supported", i, i + 2, legacy_offset=i)
                if c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                if depth > 0:
                    i += 1
            if depth != 0:
                raise syntax_unterminated("shell stage $(...)", pos, length, legacy_offset=pos)
            command = source[cmd_start:i].strip()
            if not command:
                raise syntax_invalid("shell stage: empty command", pos, i + 1, legacy_offset=pos)
            tokens.append(Token("SHELL_STAGE", command, pos, source_end=i + 1,
                                spelling=source[pos:i + 1]))
            pos = i + 1
            continue

        if _is_identifier_start(ch):
            ident_start = pos
            pos += 1
            while pos < length and _is_identifier_part(source[pos]):
                if source[pos] == "-" and pos + 1 < length and source[pos + 1] == ">":
                    break
                pos += 1
            tokens.append(Token("IDENT", source[ident_start:pos], ident_start))
            continue

        matched_punctuation = False
        for kind, text in PUNCTUATION_TOKENS:
            if source.startswith(text, pos):
                tokens.append(Token(kind, text, pos))
                pos += len(text)
                matched_punctuation = True
                break
        if matched_punctuation:
            continue
        raise syntax_invalid(
            f"Unexpected character {quote_text(source[pos])}", pos, pos + 1, legacy_offset=pos)

    tokens.append(Token("EOF", "", len(source)))
    return tokens


def parse_string_literal(text: str) -> str:
    """Decode a string token's text (plain or triple-quoted) to its value; a seeded syntax error if malformed."""
    if text.startswith('"""') and text.endswith('"""') and len(text) >= 6:
        quote = '"'
        content = text[3:-3]
    elif text.startswith("'''") and text.endswith("'''") and len(text) >= 6:
        quote = "'"
        content = text[3:-3]
    elif len(text) >= 2 and text[0] in "\"'" and text[-1] == text[0]:
        quote = text[0]
        content = text[1:-1]
    else:
        raise syntax_invalid(f"Invalid string literal: {quote_text(text)}")
    out: list[str] = []
    i = 0
    while i < len(content):
        ch = content[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue

        i += 1
        if i >= len(content):
            raise syntax_invalid("Trailing backslash in string literal")
        esc = content[i]
        i += 1

        if esc == "n":
            out.append("\n")
        elif esc == "r":
            out.append("\r")
        elif esc == "t":
            out.append("\t")
        elif esc == "\\":
            out.append("\\")
        elif esc == "\"":
            out.append("\"")
        elif esc == "'":
            out.append("'")
        elif esc == "u":
            if i + 4 > len(content):
                raise syntax_invalid("Invalid \\u escape in string literal")
            hex_part = content[i:i + 4]
            if not re.fullmatch(r"[0-9A-Fa-f]{4}", hex_part):
                raise syntax_invalid("Invalid \\u escape in string literal")
            out.append(chr(int(hex_part, 16)))
            i += 4
        elif esc == quote:
            out.append(quote)
        else:
            raise syntax_invalid(f"Unsupported escape sequence: \\{esc}")
    return "".join(out)


def parse_glob_literal(text: str) -> str:
    """Decode a `glob"..."` token's text to its pattern; a seeded syntax error if malformed."""
    if not (text.startswith('glob"') and text.endswith('"') and len(text) >= 6):
        raise syntax_invalid(f"Invalid glob literal: {quote_text(text)}")
    content = text[5:-1]
    out: list[str] = []
    i = 0
    while i < len(content):
        ch = content[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        i += 1
        if i >= len(content):
            raise syntax_invalid("Invalid glob literal: trailing backslash")
        esc = content[i]
        i += 1
        if esc in {"*", "?", "[", "]", "\\"}:
            out.append("\\" + esc)
            continue
        raise syntax_invalid(f"Invalid glob literal escape: \\{esc}")
    return "".join(out)
