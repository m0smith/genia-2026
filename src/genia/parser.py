"""Recursive-descent parser: Genia tokens to the surface AST.

`Parser(tokens, source, filename).parse_program()` returns the program's AST
nodes. Failures raise `SyntaxError` with a message that names the offending
construct; there is no error recovery. The R20 open-function statements
(`open`, repeated clauses, `extend`, `use`) are recognized here as soft
keywords, and grouped open clauses are flattened here, including the contract
section 3.3 header-name capture check.
"""

from __future__ import annotations

import bisect
from typing import Any, Callable, Optional
from .numeric_source import classify_numeric_literal
from .open_header_capture import find_header_capture
from .ast_nodes import (
    AnnotatedNode,
    Annotation,
    Assign,
    Binary,
    Block,
    Boolean,
    Call,
    CaseClause,
    CaseExpr,
    Delay,
    ErrPattern,
    ExprStmt,
    ImmutableBind, ClosedFuncDef, PatternFuncDef,
    FuncDef,
    GlobPattern,
    ImportStmt,
    Lambda,
    ListLiteral,
    ListPattern,
    MapLiteral,
    MapPattern,
    NamedPatternDef,
    NamedPatternUse,
    Nil,
    Node,
    NoneOption,
    Number,
    OpenExtendDef,
    OpenFuncDef,
    OpenUseDef,
    QuasiQuote,
    Quote,
    RestPattern,
    ShellStage,
    SomePattern,
    Spread,
    String,
    TuplePattern,
    Unary,
    Unquote,
    UnquoteSplicing,
    Var,
    WildcardPattern,
)
from .lexer import (
    GeniaSyntaxError,
    SourceSpan,
    Token,
    _token_extent,
    parse_glob_literal,
    parse_string_literal,
    quote_text,
    render_kind,
    syntax_expected,
    syntax_invalid,
    syntax_unclosed,
    syntax_unexpected,
)

_OPENERS = {"LPAREN": "RPAREN", "LBRACK": "RBRACK", "LBRACE": "RBRACE"}
_CLOSERS = frozenset(_OPENERS.values())


def _unclosed_openers(tokens: list[Token]) -> list[Token]:
    """Openers whose closer never appears, outermost first (design §4.1.2, R3).

    One pass with a bracket stack: a closer pops its matching opener; a stray or mismatched
    closer is left for the parser to report.
    """
    stack: list[Token] = []
    for tok in tokens:
        if tok.kind in _OPENERS:
            stack.append(tok)
        elif tok.kind in _CLOSERS and stack and _OPENERS[stack[-1].kind] == tok.kind:
            stack.pop()
    return stack


def _parameter_span(pattern: Any, name: str) -> Any:
    """The span of the parameter named `name` in a header pattern; None when no item has that
    name, so the error carries no span rather than a slice of the wrong text."""
    for item in getattr(pattern, "items", ()):
        if getattr(item, "name", None) == name:
            return getattr(item, "span", None)
    return None

PRECEDENCE = {
    "PIPE_FWD": 5,
    "OR": 10,
    "AT_CHECK": 15,
    "AT_ASSERT": 15,
    "AND": 20,
    "AMP": 25,
    "EQEQ": 30,
    "NE": 30,
    "LT": 40,
    "LE": 40,
    "GT": 40,
    "GE": 40,
    "PLUS": 50,
    "MINUS": 50,
    "STAR": 60,
    "SLASH": 60,
    "PERCENT": 60,
}

RESERVED_LITERAL_IDENTIFIERS = frozenset({"true", "false", "nil", "none"})


def _number_node(tok, span) -> Number:
    """Build a Number AST node with R21 E21-1 source classification metadata.

    `value` preserves the existing evaluator-facing int/float construction
    (unchanged R21 evaluator/runtime boundary); the new source_kind/digits/
    coefficient/exponent fields carry the pure lexical classification from
    classify_numeric_literal for E21-2 to consume later.
    """
    source = classify_numeric_literal(tok.text)
    if source.kind == "integer":
        return Number(int(tok.text), span=span, source_kind="integer", digits=source.digits)
    return Number(
        float(tok.text),
        span=span,
        source_kind="decimal",
        coefficient=source.coefficient,
        exponent=source.exponent,
    )


class Parser:
    """Parses one source text's token list into surface AST nodes.

    Inputs: the lexer's tokens plus the source text and file name used for
    span and position reporting. Output: `parse_program()` returns the
    top-level nodes. Failure: raises `SyntaxError` on the first malformed
    construct. Single-use: it advances an internal cursor and tracks the
    names declared `open` in this module; it performs no evaluation or IO.
    """

    def __init__(self, tokens: list[Token], source: str = "", filename: str = "<memory>"):
        """Hold the token list, source and filename, and note openers that are never closed (R3)."""
        self.tokens = tokens
        self.source = source
        self.filename = filename
        self.i = 0
        # R20 open functions: names declared `open` earlier in this module's
        # top-level clause run, so a later bare pattern-headed clause with
        # the same name is recognized as a repeated clause rather than an
        # ordinary function header (openness is declared, never inferred).
        self._open_names: set[str] = set()
        self._line_starts = [0]
        for idx, ch in enumerate(source):
            if ch == "\n":
                self._line_starts.append(idx + 1)
        # R33 (design §4.1.2, R3): openers whose closer never appears, outermost first.
        self._unclosed = _unclosed_openers(tokens)
        # The operator token of each function declaration parsed, by node identity (Appendix A
        # 521: a mixed-operator error points at the second declaration's operator).
        # The node is kept with its token, so a reused id never matches another node.
        self._declaration_operators: dict[int, tuple[Any, Token]] = {}

    def _line_col(self, pos: int) -> tuple[int, int]:
        line_idx = bisect.bisect_right(self._line_starts, pos) - 1
        line_start = self._line_starts[line_idx]
        return line_idx + 1, pos - line_start + 1

    def span_for_tokens(self, start_tok: Token, end_tok: Token) -> SourceSpan:
        """Span from `start_tok` to `end_tok`: inclusive line/column, exclusive positions."""
        end_pos = end_tok.pos + max(len(end_tok.text) - 1, 0)
        line, col = self._line_col(start_tok.pos)
        end_line, end_col = self._line_col(end_pos)
        return SourceSpan(
            self.filename, line, col, end_line, end_col,
            start_pos=start_tok.pos, end_pos=end_tok.end,
        )

    def _span_for_text(self, start: int, length: int) -> SourceSpan:
        """Span of `length` characters from position `start`, e.g. part of one token."""
        line, col = self._line_col(start)
        end_line, end_col = self._line_col(start + max(length - 1, 0))
        return SourceSpan(self.filename, line, col, end_line, end_col,
                          start_pos=start, end_pos=start + length)

    def merge_spans(self, start: SourceSpan | None, end: SourceSpan | None) -> SourceSpan | None:
        """Span from the start of `start` to the end of `end`; either may be missing."""
        if start is None:
            return end
        if end is None:
            return start
        return SourceSpan(
            start.filename, start.line, start.column, end.end_line, end.end_column,
            start_pos=start.start_pos, end_pos=end.end_pos,
        )

    def peek(self, offset: int = 0) -> Token:
        return self.tokens[self.i + offset]

    # --- R33 syntax errors (design §4.1.2) ------------------------------------------------

    def _syntax_expected(self, tok: Token, items: tuple[str, ...], legacy: int | None) -> GeniaSyntaxError:
        """`expected`, or `unclosed` at end of input while an opener is still open (R3)."""
        if tok.kind == "EOF" and self._unclosed:
            return syntax_unclosed(self._unclosed[-1], tok.pos, items, legacy_offset=legacy)
        return syntax_expected(tok, items, legacy_offset=legacy)

    def _syntax_unexpected(self, tok: Token, legacy: int | None) -> GeniaSyntaxError:
        """`unexpected`, or `unclosed` at end of input while an opener is still open (R3)."""
        if tok.kind == "EOF" and self._unclosed:
            return syntax_unclosed(self._unclosed[-1], tok.pos, legacy_offset=legacy)
        return syntax_unexpected(tok, legacy_offset=legacy)

    def _syntax_at_token(
        self, message: str, tok: Token, end_tok: Token | None = None, legacy: int | None = None,
        *, inspected: Token | None = None,
    ) -> GeniaSyntaxError:
        """`invalid` spanning `tok` (through `end_tok`); incomplete when the token the check
        inspected (`inspected`, else `tok`) is `EOF`."""
        start, _ = _token_extent(tok)
        _, end = _token_extent(end_tok or tok)
        incomplete = (inspected or tok).kind == "EOF"
        return syntax_invalid(message, start, end, incomplete=incomplete, legacy_offset=legacy)

    def _through_closer(self, open_tok: Token) -> Token:
        """The token that closes `open_tok`, or the end-of-input token when none does.

        Appendix A spans a whole parameter list, argument list or call even when the error is
        found part way through it.
        """
        start = next(index for index, tok in enumerate(self.tokens) if tok is open_tok)
        stack: list[str] = []
        for tok in self.tokens[start:]:
            if tok.kind in _OPENERS:
                stack.append(tok.kind)
            elif tok.kind in _CLOSERS and stack and _OPENERS[stack[-1]] == tok.kind:
                # A mismatched closer, such as the `]` in `quote(1, 2] )`, does not end the list.
                stack.pop()
                if not stack:
                    return tok
        return self.tokens[-1]

    def _syntax_at_node(self, message: str, node: Any, legacy: int | None = None) -> GeniaSyntaxError:
        """`invalid` spanning a node (or a SourceSpan); no position when it has none."""
        span = node if isinstance(node, SourceSpan) else getattr(node, "span", None)
        if span is None:
            return syntax_invalid(message, legacy_offset=legacy)
        return syntax_invalid(message, span.start_pos, span.end_pos, legacy_offset=legacy)

    def _syntax_at_target(self, start: Token, target: Any) -> GeniaSyntaxError:
        """`Assignment target must be a simple name`, spanning the target as written: from its
        first token (a grouping parenthesis included) to the token before the `=`."""
        # The parser stands on the `=`, so the target ends with the token before it.
        return syntax_invalid("Assignment target must be a simple name", start.pos, self.peek(-1).end)

    def _declaration_operator(self, target: Any) -> Token:
        """The operator (`=`, `=:`, `->` or `{`) that introduced `target`'s body (Appendix A, 521)."""
        entry = self._declaration_operators.get(id(target))
        if entry is not None and entry[0] is target:
            return entry[1]
        return self.peek(-1)

    def _decode_literal(self, decode: Callable[[str], str], tok: Token) -> str:
        """Decode a string or glob token; a decoding error spans the literal (Appendix A)."""
        try:
            return decode(tok.text)
        except GeniaSyntaxError as exc:
            if exc.start < 0:
                exc.start, exc.end = tok.pos, tok.end
            raise

    def at(self, *kinds: str) -> bool:
        return self.peek().kind in kinds

    def eat(self, kind: str) -> Token:
        """Consume a token of `kind`, or raise `Expected ..., found ...`."""
        tok = self.peek()
        if tok.kind != kind:
            raise self._syntax_expected(tok, (render_kind(kind),), tok.pos)
        self.i += 1
        return tok

    def maybe(self, kind: str) -> Optional[Token]:
        if self.at(kind):
            return self.eat(kind)
        return None

    def next_non_newline_token(self) -> Token:
        j = self.i
        while self.tokens[j].kind == "NEWLINE":
            j += 1
        return self.tokens[j]

    def skip_separators(self) -> None:
        while self.at("NEWLINE", "SEMI"):
            self.i += 1

    def skip_newlines(self) -> None:
        while self.at("NEWLINE"):
            self.i += 1

    def validate_parameter_name(self, tok: Token, *, context: str, allow_wildcard: bool = False) -> str:
        """Return the parameter name in `tok`, rejecting reserved names (and `_` unless allowed)."""
        name = tok.text
        if name in RESERVED_LITERAL_IDENTIFIERS:
            raise self._syntax_at_token(
                f"{context} cannot use reserved literal {quote_text(name)} as a parameter", tok, legacy=tok.pos)
        if name == "_" and not allow_wildcard:
            raise self._syntax_at_token(f'{context} cannot use "_" as a parameter name', tok, legacy=tok.pos)
        return name

    def function_header_has_body_starter(self, start_index: int) -> bool:
        """Recognize balanced named headers followed by a declaration introducer or guard."""
        j = start_index + 1
        if j >= len(self.tokens) or self.tokens[j].kind != "LPAREN":
            return False
        depth = 0
        while j < len(self.tokens):
            kind = self.tokens[j].kind
            if kind == "LPAREN":
                depth += 1
            elif kind == "RPAREN":
                depth -= 1
                if depth == 0:
                    j += 1
                    while j < len(self.tokens) and self.tokens[j].kind == "NEWLINE":
                        j += 1
                    return j < len(self.tokens) and self.tokens[j].kind in {"ASSIGN", "IMMUTABLE_ASSIGN", "QMARK", "ARROW", "LBRACE"}
            elif kind == "EOF":
                return False
            j += 1
        return False

    def parenthesized_intro_has_arrow(self, start_index: int) -> bool:
        if start_index >= len(self.tokens) or self.tokens[start_index].kind != "LPAREN":
            return False
        j = start_index
        depth = 0
        while j < len(self.tokens):
            kind = self.tokens[j].kind
            if kind == "LPAREN":
                depth += 1
            elif kind == "RPAREN":
                depth -= 1
                if depth == 0:
                    j += 1
                    while j < len(self.tokens) and self.tokens[j].kind == "NEWLINE":
                        j += 1
                    return j < len(self.tokens) and self.tokens[j].kind == "ARROW"
            elif kind == "EOF":
                return False
            j += 1
        return False

    def parse_program(self) -> list[Node]:
        """Parse one submission, preserving order and merging only contiguous declaration groups."""
        out: list[Node] = []
        self.skip_separators()
        while not self.at("EOF"):
            node = self.parse_toplevel()
            if not self._merge_model_b_toplevel(out, node) and not self._merge_open_toplevel(out, node):
                out.append(node)
            self.skip_separators()
        return out

    def _merge_open_toplevel(self, out: list[Node], node: Node) -> bool:
        """R20: a contiguous run of top-level clauses for the same open
        interface (or the same extend target) merges into one AST node so
        grouped and repeated local clause syntax normalize identically
        (contract section 3.1). Merging only the immediately preceding
        top-level node enforces the contiguous-run scoping decision recorded
        in docs/design/r20-open-functions-syntax-ir-design.md section 4."""
        if not out:
            return False
        previous = out[-1]
        # An annotated declaration (`@doc ... open f(...)`) is an AnnotatedNode
        # wrapping the OpenFuncDef; repeated clauses merge into its target
        # (contract 7.2.1) so the run is still one interface.
        previous_open = previous.target if isinstance(previous, AnnotatedNode) else previous
        if (
            isinstance(node, OpenFuncDef)
            and isinstance(previous_open, OpenFuncDef)
            and previous_open.name == node.name
        ):
            previous_open.clauses.extend(node.clauses)
            previous_open.span = self.merge_spans(previous_open.span, node.span)
            if previous_open is not previous:
                previous.span = self.merge_spans(previous.span, node.span)
            return True
        if (
            isinstance(node, OpenExtendDef)
            and isinstance(previous, OpenExtendDef)
            and previous.target_module_alias == node.target_module_alias
            and previous.target_name == node.target_name
        ):
            previous.clauses.extend(node.clauses)
            previous.span = self.merge_spans(previous.span, node.span)
            return True
        return False

    def parse_parameter_list(
        self,
        *,
        context: str,
        allow_wildcard: bool = False,
    ) -> tuple[list[str], str | None]:
        """Parse a parenthesised parameter list's contents: plain names and one final rest name."""
        params: list[str] = []
        rest_param: str | None = None
        if self.at("RPAREN"):
            return params, rest_param
        while True:
            if self.at("DOTDOT"):
                dotdot = self.eat("DOTDOT")
                if rest_param is not None:
                    raise self._syntax_at_token(
                        f"{context} can only have one rest parameter", dotdot, legacy=dotdot.pos)
                if not self.at("IDENT"):
                    bad = self.peek()
                    raise self._syntax_expected(bad, ("identifier",), bad.pos)
                rest_tok = self.eat("IDENT")
                rest_param = self.validate_parameter_name(rest_tok, context=context, allow_wildcard=allow_wildcard)
                self.skip_newlines()
                if self.at("COMMA"):
                    comma = self.eat("COMMA")
                    raise self._syntax_at_token(f"{context} rest parameter must be final", comma, legacy=comma.pos)
                break

            if not self.at("IDENT"):
                bad = self.peek()
                raise self._syntax_expected(bad, ("identifier", '".."'), bad.pos)
            param_tok = self.eat("IDENT")
            params.append(self.validate_parameter_name(param_tok, context=context, allow_wildcard=allow_wildcard))
            if not self.maybe("COMMA"):
                break
            self.skip_newlines()
            if self.at("RPAREN"):
                break
            self.skip_newlines()
        return params, rest_param

    def parse_lambda_parameter_pattern(self) -> tuple[Node, list[str], str | None]:
        """Parse a lambda's parameters, returning the pattern, plain names and rest name."""
        items: list[Node] = []
        params: list[str] = []
        rest_param: str | None = None
        if self.at("RPAREN"):
            return TuplePattern(items), params, rest_param
        while True:
            item = self.parse_pattern_atom()
            if isinstance(item, RestPattern):
                if rest_param is not None:
                    raise self._syntax_at_node("Lambda can only have one rest parameter", item)
                rest_param = item.name
            items.append(item)
            if isinstance(item, Var):
                params.append(item.name)
            self.skip_newlines()
            if not self.maybe("COMMA"):
                break
            self.skip_newlines()
            if self.at("RPAREN"):
                break
            if rest_param is not None:
                raise self._syntax_at_node(
                    "Lambda rest parameter must be final",
                    next(it for it in items if isinstance(it, RestPattern)))
        return TuplePattern(items), params, rest_param

    def try_parse_function_header(self) -> tuple[str, list[str], str | None, Token] | None:
        if not (self.at("IDENT") and self.peek(1).kind == "LPAREN"):
            return None

        save = self.i
        try:
            name_token = self.eat("IDENT")
            name = name_token.text
            self.eat("LPAREN")
            self.skip_newlines()
            params, rest_param = self.parse_parameter_list(context="Function definition")
            self.eat("RPAREN")
            self.skip_newlines()

            if self.at("ASSIGN", "ARROW", "LBRACE"):
                return name, params, rest_param, name_token

            self.i = save
            return None
        except SyntaxError:
            self.i = save
            if self.function_header_has_body_starter(save):
                raise
            return None

    def parse_toplevel(self) -> Node:
        """Parse a declaration or expression; reject computed assignment targets."""
        if self.at("AT"):
            annotations = self.parse_prefix_annotations()
            target = self.try_parse_bindable_toplevel()
            if target is None:
                bad = self.peek()
                raise self._syntax_at_token(
                    "Prefix annotations must be followed by a top-level function definition "
                    "or simple-name assignment", bad, legacy=bad.pos
                )
            return AnnotatedNode(
                annotations,
                target,
                span=self.merge_spans(annotations[0].span, target.span),
            )

        import_stmt = self.try_parse_import_stmt()
        if import_stmt is not None:
            return import_stmt

        bindable = self.try_parse_bindable_toplevel()
        if bindable is not None:
            return bindable

        expr_start = self.peek()
        expr = self.parse_expr()
        if isinstance(expr, Var) and expr.name == "Format" and self.at("STRING"):
            raise self._syntax_at_node('Format constructor requires call syntax: Format("...")', expr)
        if self.at("ASSIGN", "IMMUTABLE_ASSIGN"):
            raise self._syntax_at_target(expr_start, expr)
        return ExprStmt(expr, span=expr.span)

    def try_parse_import_stmt(self) -> ImportStmt | None:
        """Parse an `import` statement, or return None when the next token does not start one."""
        if self.at("IDENT") and self.peek().text == "import":
            import_tok = self.eat("IDENT")
            self.skip_newlines()
            if not self.at("IDENT"):
                bad = self.peek()
                raise self._syntax_expected(bad, ("identifier",), bad.pos)
            module_tok = self.eat("IDENT")
            module_name = module_tok.text
            alias = module_name
            end_tok = module_tok
            self.skip_newlines()
            if self.at("IDENT") and self.peek().text == "as":
                self.eat("IDENT")
                self.skip_newlines()
                if not self.at("IDENT"):
                    bad = self.peek()
                    raise self._syntax_expected(bad, ("identifier",), bad.pos)
                end_tok = self.eat("IDENT")
                alias = end_tok.text
            return ImportStmt(module_name, alias, span=self.span_for_tokens(import_tok, end_tok))
        return None

    def try_parse_bindable_toplevel(self) -> Node | None:
        """Parse an annotatable top-level binding or named declaration, or return None."""
        named_pattern = self.try_parse_named_pattern_def()
        if named_pattern is not None:
            return named_pattern

        open_related = self.try_parse_open_related_toplevel()
        if open_related is not None:
            return open_related

        function = self._try_parse_model_b_function()
        if function is not None:
            return function

        assign = self.try_parse_name_assignment()
        if assign is not None:
            return assign
        return None

    def _try_parse_model_b_function(self) -> Node | None:
        """Parse an ordinary/closed header only after balanced-call lookahead.

        R20 supplies the pattern grammar. Legacy identifier headers keep their
        body/docstring representation; guarded or structural headers get a
        separate carrier and reject arrows and grouped-case bodies.
        """
        if not (self.at("IDENT") and self.peek(1).kind == "LPAREN"
                and self.function_header_has_body_starter(self.i)):
            return None
        name_tok = self.eat("IDENT")
        start = self.eat("LPAREN")
        self.skip_newlines()
        pattern, params, rest_param = self.parse_lambda_parameter_pattern()
        end = self.eat("RPAREN")
        pattern.span = self.span_for_tokens(start, end)
        self.skip_newlines()
        guard = None
        if self.maybe("QMARK"):
            self.skip_newlines()
            guard = self.parse_expr()
            self.skip_newlines()
        legacy = (guard is None and self._open_header_is_trivial(pattern)
                  and all(not isinstance(item, RestPattern) or item.name is not None
                          for item in pattern.items))
        if legacy:
            # Keep the existing reserved-name and wildcard restrictions.
            for name in params + ([rest_param] if rest_param is not None else []):
                if name in RESERVED_LITERAL_IDENTIFIERS or name == "_":
                    # Appendix A "T": the name token, so `..nil` spans `nil`, not `..`.
                    item_span = _parameter_span(pattern, name)
                    message = "Function definition cannot use reserved parameter " + quote_text(name)
                    if item_span is None or item_span.end_pos < 0:
                        raise self._syntax_at_node(message, item_span)
                    raise syntax_invalid(message, item_span.end_pos - len(name), item_span.end_pos)
        closed = self.at("IMMUTABLE_ASSIGN")
        if "." in name_tok.text and (closed or not legacy):
            raise self._syntax_at_token("Function declaration target must be a simple name", name_tok)
        docstring = None
        operator_tok = self.peek()  # `->`, `{`, `=` or `=:`: kept for the mixed-operator check
        body_tok = operator_tok  # updated below once `=` is consumed: the body opener
        if self.at("ARROW"):
            if not legacy:
                raise self._syntax_at_token("pattern/guard function headers cannot use ->", self.peek())
            self.eat("ARROW")
            self.skip_separators()
            body = self.parse_expr()
        elif self.at("LBRACE"):
            body = self.parse_block(allow_final_case=True)
        else:
            self.eat("IMMUTABLE_ASSIGN" if closed else "ASSIGN")
            self.skip_separators()
            body_tok = self.peek()
            if legacy and self.at("STRING"):
                save = self.i
                candidate = self._decode_literal(parse_string_literal, self.eat("STRING"))
                if self.at_expr_start():
                    docstring = candidate
                else:
                    self.i = save
            body = self.parse_function_body_after_intro(len(pattern.items) - (rest_param is not None))
        if not legacy:
            grouped = isinstance(body, CaseExpr) or (isinstance(body, Block)
                and body.exprs and isinstance(body.exprs[-1], CaseExpr))
            if grouped:
                raise self._syntax_at_token(
                    "pattern/guard function header cannot have a grouped case body", body_tok)
        span = self.merge_spans(self.span_for_tokens(name_tok, name_tok), body.span)
        declaration = (FuncDef(name_tok.text, params, rest_param, docstring, body, span=span)
                       if legacy else PatternFuncDef(name_tok.text, pattern, guard, body, span=span))
        result = ClosedFuncDef(name_tok.text, [declaration], span=span) if closed else declaration
        self._declaration_operators[id(result)] = (result, operator_tok)
        return result

    def _merge_model_b_toplevel(self, out: list[Node], node: Node) -> bool:
        """Merge only consecutive same-name closed clauses; reject mixed operators.

        Prefix annotations belong to the next child declaration, not the group.
        No parser state persists across completed submissions.
        """
        target = node.target if isinstance(node, AnnotatedNode) else node
        if isinstance(target, ClosedFuncDef) and isinstance(node, AnnotatedNode):
            target.declarations[0] = AnnotatedNode(node.annotations, target.declarations[0], span=node.span)
        if out:
            previous = out[-1]
            previous_target = previous.target if isinstance(previous, AnnotatedNode) else previous
            if (isinstance(target, (FuncDef, PatternFuncDef, ClosedFuncDef))
                    and isinstance(previous_target, (FuncDef, PatternFuncDef, ClosedFuncDef))
                    and target.name == previous_target.name):
                if isinstance(target, ClosedFuncDef) != isinstance(previous_target, ClosedFuncDef):
                    raise self._syntax_at_token(
                        "mixed-function-declaration-operators", self._declaration_operator(target))
                if isinstance(target, ClosedFuncDef):
                    previous_target.declarations.extend(target.declarations)
                    previous_target.span = self.merge_spans(previous_target.span, target.span)
                    return True
        if isinstance(target, ClosedFuncDef):
            out.append(target)
            return True
        return False

    def try_parse_named_pattern_def(self) -> NamedPatternDef | None:
        """Parse a `pattern Name(x) = ...` definition, or return None when none starts here."""
        if not (self.at("IDENT") and self.peek().text == "pattern"):
            return None

        pattern_tok = self.eat("IDENT")
        self.skip_newlines()
        if not self.at("IDENT"):
            bad = self.peek()
            raise self._syntax_expected(bad, ("identifier",), bad.pos)
        name_tok = self.eat("IDENT")
        name = name_tok.text
        self.skip_newlines()
        params_open = self.eat("LPAREN")
        self.skip_newlines()

        if not self.at("IDENT"):
            raise self._syntax_at_token(
                f"named pattern {name} expects exactly one parameter", params_open,
                self._through_closer(params_open), inspected=self.peek())
        param_tok = self.eat("IDENT")
        param = self.validate_parameter_name(param_tok, context="Named pattern")
        self.skip_newlines()
        if self.at("COMMA"):
            raise self._syntax_at_token(
                f"named pattern {name} expects exactly one parameter", params_open,
                self._through_closer(params_open))
        self.eat("RPAREN")
        self.skip_newlines()
        self.eat("ASSIGN")
        self.skip_separators()
        body = self.parse_function_body_after_intro(1)
        return NamedPatternDef(name, param, body, span=self.merge_spans(self.span_for_tokens(pattern_tok, name_tok), body.span))

    # ------------------------------------------------------------------
    # R20 open functions and extensible pattern dispatch
    # ------------------------------------------------------------------

    def try_parse_open_related_toplevel(self) -> Node | None:
        if self.at("IDENT") and self.peek().text == "open":
            save = self.i
            open_tok = self.eat("IDENT")
            self.skip_newlines()
            if not (self.at("IDENT") and self.peek(1).kind == "LPAREN"):
                self.i = save
                return None
            return self._parse_open_pattern_clause(open_tok=open_tok)

        if self.at("IDENT") and self.peek().text == "extend":
            save = self.i
            extend_tok = self.eat("IDENT")
            self.skip_newlines()
            parsed = self._try_parse_extend_clause(extend_tok)
            if parsed is not None:
                return parsed
            self.i = save
            return None

        if self.at("IDENT") and self.peek().text == "use":
            save = self.i
            use_tok = self.eat("IDENT")
            self.skip_newlines()
            parsed = self._try_parse_use_stmt(use_tok)
            if parsed is not None:
                return parsed
            self.i = save
            return None

        if self.at("IDENT") and self.peek(1).kind == "LPAREN" and self.peek().text in self._open_names:
            if not self._header_looks_like_open_clause():
                return None
            return self._parse_open_pattern_clause(open_tok=None)

        return None

    def _header_looks_like_open_clause(self) -> bool:
        """Speculatively confirm `name(<pattern-list>)` is followed by
        `? guard =`, `=`, or `{` before committing to clause parsing — a
        bare call expression like `gcd(48, 18)` used as an ordinary
        top-level statement must remain an ordinary call, not a rejected
        clause attempt."""
        save = self.i
        try:
            self.i += 1  # the name identifier
            self.i += 1  # the opening LPAREN
            depth = 1
            while depth > 0:
                if self.at("EOF"):
                    return False
                kind = self.peek().kind
                if kind == "LPAREN":
                    depth += 1
                elif kind == "RPAREN":
                    depth -= 1
                self.i += 1
            self.skip_newlines()
            return self.at("QMARK", "ASSIGN", "LBRACE")
        finally:
            self.i = save

    def _open_header_is_trivial(self, pattern: TuplePattern) -> bool:
        """True when every item is a plain identifier bind (a trailing rest
        pattern allowed) — i.e. the header adds no dispatch constraint of its
        own, exactly like an ordinary FuncDef parameter list."""
        items = pattern.items
        for index, item in enumerate(items):
            if isinstance(item, RestPattern):
                if index != len(items) - 1:
                    return False
                continue
            if not isinstance(item, Var):
                return False
        return True

    def _parse_open_clause_list(self, header_tok: Token) -> list[CaseClause]:
        """Shared header parsing for `open`/repeated/`extend` clauses: an
        already-consumed name token is followed by `(<pattern-list>)`, an
        optional `? guard`, then `= body` or `{ block }`. Reuses the
        existing lambda-parameter pattern parser verbatim (R20 adds no new
        pattern grammar). A grouped case-with-`|` body over a trivial
        (plain-identifier) header is flattened here into one IrCaseClause per
        arm so grouped and repeated local clause syntax normalize to an
        identical ordered clause list (contract §3.1, design doc §2.1)."""
        params_open = self.eat("LPAREN")
        self.skip_newlines()
        pattern, _params, rest_param = self.parse_lambda_parameter_pattern()
        params_close = self.eat("RPAREN")
        self.skip_newlines()
        guard: Node | None = None
        if self.at("QMARK"):
            self.eat("QMARK")
            self.skip_newlines()
            guard = self.parse_expr()
            self.skip_newlines()
        fixed_arity = len(pattern.items) - (1 if rest_param is not None else 0)
        if self.at("LBRACE"):
            body = self.parse_block(allow_final_case=True)
        else:
            self.eat("ASSIGN")
            self.skip_separators()
            body = self.parse_function_body_after_intro(fixed_arity)

        case_expr: CaseExpr | None = None
        if isinstance(body, CaseExpr):
            case_expr = body
        elif isinstance(body, Block) and len(body.exprs) == 1 and isinstance(body.exprs[0], CaseExpr):
            case_expr = body.exprs[0]

        if case_expr is not None:
            if guard is not None:
                raise self._syntax_at_node(
                    "open clause with a grouped case body cannot also have a header guard",
                    guard, legacy=header_tok.pos)
            if not self._open_header_is_trivial(pattern):
                raise self._syntax_at_token(
                    "open clause with a grouped case body requires plain identifier parameters "
                    "(dispatch belongs in the case arms)", params_open, params_close, legacy=header_tok.pos)
            capture = find_header_capture(pattern, case_expr.clauses)
            if capture is not None:
                raise self._syntax_at_node(
                    f"open-function-header-capture: {quote_text(capture[0])} is a header name of "
                    f"{quote_text(header_tok.text.split('.')[-1])} and is not bound in this clause",
                    capture[1] if len(capture) > 1 else None)
            return [CaseClause(arm.pattern, arm.guard, arm.result, span=arm.span) for arm in case_expr.clauses]

        clause = CaseClause(pattern, guard, body, span=self.merge_spans(self.span_for_tokens(header_tok, header_tok), body.span))
        return [clause]

    def _parse_open_pattern_clause(self, *, open_tok: Optional[Token]) -> OpenFuncDef:
        """Parse one `open`/repeated clause statement for an open interface.

        `open_tok` is the `open` keyword token for a declaration and None for a
        bare repeated clause; the node records which it was (`is_declaration`)
        so only a declaration can carry interface annotations. Raises
        `SyntaxError` when `open` redeclares a name already open in this module.
        """
        name_tok = self.eat("IDENT")
        name = name_tok.text
        if open_tok is not None:
            if name in self._open_names:
                raise self._syntax_at_token(
                    f"open-function-redeclaration: {quote_text(name)} is already declared open in this module",
                    name_tok, legacy=name_tok.pos)
            self._open_names.add(name)
        clauses = self._parse_open_clause_list(name_tok)
        start_tok = open_tok if open_tok is not None else name_tok
        span = self.merge_spans(self.span_for_tokens(start_tok, start_tok), clauses[-1].span)
        return OpenFuncDef(name, clauses, None, span=span, is_declaration=open_tok is not None)

    def _try_parse_extend_clause(self, extend_tok: Token) -> OpenExtendDef | None:
        """Parse `extend alias.name(...) = ...` after `extend`, or None if it is not one.

        The node keeps where the module alias is written (`target_span`) so an undefined
        alias reports that text (R33, C§4.3).
        """
        if not (self.at("IDENT") and "." in self.peek().text and self.peek(1).kind == "LPAREN"):
            return None
        qualified_tok = self.eat("IDENT")
        parts = qualified_tok.text.split(".")
        if len(parts) != 2 or not all(parts):
            raise self._syntax_at_token("extend target must be spelled alias.name", qualified_tok, legacy=qualified_tok.pos)
        alias, target_name = parts
        clauses = self._parse_open_clause_list(qualified_tok)
        span = self.merge_spans(self.span_for_tokens(extend_tok, extend_tok), clauses[-1].span)
        return OpenExtendDef(alias, target_name, clauses, span=span,
                             target_span=self._span_for_text(qualified_tok.pos, len(alias)))

    def _try_parse_use_stmt(self, use_tok: Token) -> OpenUseDef | None:
        """Parse `use name from alias with units`, keeping the `from` target's span (C§4.3)."""
        if not self.at("IDENT"):
            return None
        name_tok = self.eat("IDENT")
        self.skip_newlines()
        if not (self.at("IDENT") and self.peek().text == "from"):
            return None
        self.eat("IDENT")
        self.skip_newlines()
        if not self.at("IDENT"):
            bad = self.peek()
            raise self._syntax_expected(bad, ("identifier",), bad.pos)
        base_alias_tok = self.eat("IDENT")
        self.skip_newlines()
        if not (self.at("IDENT") and self.peek().text == "with"):
            bad = self.peek()
            raise self._syntax_expected(bad, ('"with"',), bad.pos)
        self.eat("IDENT")
        self.skip_newlines()
        contribution_aliases: list[str] = []
        contribution_spans: list[SourceSpan] = []
        last_tok = base_alias_tok
        while True:
            if not self.at("IDENT"):
                bad = self.peek()
                raise self._syntax_expected(bad, ("identifier",), bad.pos)
            last_tok = self.eat("IDENT")
            contribution_aliases.append(last_tok.text)
            contribution_spans.append(self.span_for_tokens(last_tok, last_tok))
            self.skip_newlines()
            if not self.maybe("COMMA"):
                break
            self.skip_newlines()
        span = self.merge_spans(self.span_for_tokens(use_tok, use_tok), self.span_for_tokens(last_tok, last_tok))
        return OpenUseDef(name_tok.text, base_alias_tok.text, name_tok.text, contribution_aliases, span=span,
                          target_span=self.span_for_tokens(base_alias_tok, base_alias_tok),
                          contribution_spans=tuple(contribution_spans))

    def parse_prefix_annotations(self) -> list[Annotation]:
        """Parse the `@name value` annotations that precede a declaration."""
        annotations: list[Annotation] = []
        while self.at("AT"):
            start_tok = self.eat("AT")
            if not self.at("IDENT"):
                bad = self.peek()
                raise self._syntax_expected(bad, ("identifier",), bad.pos)
            name_tok = self.eat("IDENT")
            if not self.at_expr_start():
                bad = self.peek()
                raise self._syntax_at_token(f"Annotation @{name_tok.text} expected a value expression", bad, legacy=bad.pos)
            value = self.parse_expr()
            end_tok = self.peek(-1)
            annotations.append(
                Annotation(
                    name_tok.text,
                    value,
                    span=self.span_for_tokens(start_tok, end_tok),
                )
            )
            if not self.at("NEWLINE", "SEMI", "EOF"):
                bad = self.peek()
                raise self._syntax_expected(bad, ("end of line",), bad.pos)
            self.skip_separators()
        return annotations

    def try_parse_name_assignment(self) -> Assign | None:
        """Parse bindings, preserving legacy dotted names only for ordinary =."""
        if not (self.at("IDENT") and self.peek(1).kind in {"ASSIGN", "IMMUTABLE_ASSIGN"}):
            return None
        name_tok = self.eat("IDENT")
        name = name_tok.text
        immutable = self.at("IMMUTABLE_ASSIGN")
        if immutable and "." in name:
            raise self._syntax_at_token("Assignment target must be a simple name", name_tok)
        self.eat("IMMUTABLE_ASSIGN" if immutable else "ASSIGN")
        self.skip_separators()
        expr = self.parse_expr()
        return (ImmutableBind if immutable else Assign)(name, expr, span=self.merge_spans(self.span_for_tokens(name_tok, name_tok), expr.span))

    def at_expr_start(self) -> bool:
        return self.at("NUMBER", "STRING", "IDENT", "MINUS", "BANG", "LPAREN", "LBRACK", "LBRACE")

    def leading_parenthesized_item_count_before_arrow(self) -> int | None:
        if not self.at("LPAREN"):
            return None
        j = self.i + 1
        nested_depth = 0
        item_count = 0
        in_item = False
        opening_kinds = {"LPAREN", "LBRACK", "LBRACE"}
        matching_close = {"LPAREN": "RPAREN", "LBRACK": "RBRACK", "LBRACE": "RBRACE"}
        close_stack: list[str] = []
        while j < len(self.tokens):
            tok = self.tokens[j]
            kind = tok.kind
            if nested_depth == 0 and kind == "RPAREN":
                if in_item:
                    item_count += 1
                j += 1
                while j < len(self.tokens) and self.tokens[j].kind == "NEWLINE":
                    j += 1
                if j >= len(self.tokens) or self.tokens[j].kind != "ARROW":
                    return None
                return item_count
            if kind == "EOF":
                return None
            if nested_depth == 0 and kind == "NEWLINE":
                j += 1
                continue
            if nested_depth == 0 and kind == "COMMA":
                if in_item:
                    item_count += 1
                    in_item = False
                j += 1
                continue

            in_item = True
            if kind in opening_kinds:
                close_stack.append(matching_close[kind])
                nested_depth += 1
            elif close_stack and kind == close_stack[-1]:
                close_stack.pop()
                nested_depth -= 1
            j += 1
        return None

    def parse_function_body_after_intro(self, param_count: int) -> Node:
        parenthesized_case = self.try_parse_parenthesized_case_expr(param_count)
        if parenthesized_case is not None:
            return parenthesized_case
        if self.looks_like_case_start():
            leading_tuple_arity = self.leading_parenthesized_item_count_before_arrow()
            if leading_tuple_arity is not None and leading_tuple_arity != param_count:
                return self.parse_expr()
            return self.parse_case_expr(single_param_shorthand_ok=True)
        return self.parse_expr()

    def try_parse_parenthesized_case_expr(self, param_count: int) -> Node | None:
        if not self.at("LPAREN"):
            return None
        save = self.i
        try:
            self.eat("LPAREN")
            self.skip_separators()
            if not self.looks_like_case_start():
                self.i = save
                return None
            leading_tuple_arity = self.leading_parenthesized_item_count_before_arrow()
            if leading_tuple_arity is not None and leading_tuple_arity != param_count:
                self.i = save
                return None
            case_expr = self.parse_case_expr(single_param_shorthand_ok=True)
            self.skip_separators()
            self.eat("RPAREN")
            return case_expr
        except SyntaxError:
            self.i = save
            return None

    def parse_block(self, allow_final_case: bool) -> Block:
        """Parse a lexical block with simple bindings and optionally a final grouped case body."""
        start = self.eat("LBRACE")
        exprs: list[Node] = []
        self.skip_separators()
        while not self.at("RBRACE"):
            if allow_final_case and self.looks_like_case_start():
                case_expr = self.parse_case_expr(single_param_shorthand_ok=True)
                exprs.append(case_expr)
                self.skip_separators()
                if not self.at("RBRACE"):
                    raise self._syntax_at_node("Case expression must be final in a block", case_expr)
                break
            assign = self.try_parse_name_assignment()
            if assign is not None:
                exprs.append(assign)
            else:
                expr_start = self.peek()
                expr = self.parse_expr()
                if self.at("ASSIGN", "IMMUTABLE_ASSIGN"):
                    raise self._syntax_at_target(expr_start, expr)
                exprs.append(expr)
            self.skip_separators()
        end = self.eat("RBRACE")
        return Block(exprs, span=self.span_for_tokens(start, end))

    def looks_like_case_start(self) -> bool:
        # single param shorthand cases: 0 ->, name ->, [x, y] ->, name ? ... ->
        # tuple case: ( ... ) ->
        # We only detect enough for v0.1.
        if self.at("IDENT") and self.peek(1).kind == "LPAREN":
            depth = 0
            j = self.i + 1
            while True:
                tok = self.tokens[j]
                if tok.kind == "LPAREN":
                    depth += 1
                elif tok.kind == "RPAREN":
                    depth -= 1
                    if depth == 0:
                        j += 1
                        while self.tokens[j].kind == "NEWLINE":
                            j += 1
                        return self.tokens[j].kind in {"ARROW", "QMARK"}
                elif tok.kind == "EOF":
                    return False
                j += 1
        if self.at("NUMBER", "STRING", "IDENT", "GLOB"):
            j = self.i + 1
            while self.tokens[j].kind == "NEWLINE":
                j += 1
            if self.tokens[j].kind in {"ARROW", "QMARK"}:
                return True
        if self.at("LPAREN", "LBRACK", "LBRACE"):
            open_kind = self.peek().kind
            close_kind = {"LPAREN": "RPAREN", "LBRACK": "RBRACK", "LBRACE": "RBRACE"}[open_kind]
            depth = 0
            j = self.i
            while True:
                tok = self.tokens[j]
                if tok.kind == open_kind:
                    depth += 1
                elif tok.kind == close_kind:
                    depth -= 1
                    if depth == 0:
                        j += 1
                        while self.tokens[j].kind == "NEWLINE":
                            j += 1
                        return self.tokens[j].kind in {"ARROW", "QMARK"}
                elif tok.kind == "EOF":
                    return False
                j += 1
        return False

    def parse_case_expr(self, single_param_shorthand_ok: bool) -> CaseExpr:
        clauses = [self.parse_case_clause(single_param_shorthand_ok)]
        while self.maybe("PIPE"):
            self.skip_separators()
            clauses.append(self.parse_case_clause(single_param_shorthand_ok))
        return CaseExpr(clauses, span=self.merge_spans(clauses[0].span, clauses[-1].span))

    def parse_case_clause(self, single_param_shorthand_ok: bool) -> CaseClause:
        pattern = self.parse_pattern(single_param_shorthand_ok)
        guard = None
        if self.maybe("QMARK"):
            guard = self.parse_expr()
        self.eat("ARROW")
        result = self.parse_expr()
        return CaseClause(pattern, guard, result, span=self.merge_spans(pattern.span, result.span))

    def parse_pattern(self, single_param_shorthand_ok: bool) -> Node:
        if self.at("LPAREN"):
            start = self.eat("LPAREN")
            items: list[Node] = []
            if not self.at("RPAREN"):
                while True:
                    items.append(self.parse_pattern_atom())
                    if not self.maybe("COMMA"):
                        break
            end = self.eat("RPAREN")
            return TuplePattern(items, span=self.span_for_tokens(start, end))
        atom = self.parse_pattern_atom()
        if single_param_shorthand_ok:
            return atom
        return TuplePattern([atom], span=atom.span)

    def parse_pattern_atom(self) -> Node:
        """Parse one pattern atom: a literal, name, tuple, list, map, glob or named pattern use."""
        tok = self.peek()
        if tok.kind == "NUMBER":
            self.i += 1
            return _number_node(tok, self.span_for_tokens(tok, tok))
        if tok.kind == "STRING":
            self.i += 1
            return String(self._decode_literal(parse_string_literal, tok), span=self.span_for_tokens(tok, tok))
        if tok.kind == "GLOB":
            self.i += 1
            return GlobPattern(self._decode_literal(parse_glob_literal, tok), span=self.span_for_tokens(tok, tok))
        if tok.kind == "DOTDOT":
            self.i += 1
            if self.at("IDENT"):
                name_tok = self.eat("IDENT")
                name = name_tok.text
                # R33 (Appendix A): a rest item spans `..` and its name.
                if name == "_":
                    return RestPattern(None, span=self.span_for_tokens(tok, name_tok))
                return RestPattern(name, span=self.span_for_tokens(tok, name_tok))
            return RestPattern(None, span=self.span_for_tokens(tok, tok))
        if tok.kind == "IDENT":
            self.i += 1
            if tok.text == "true":
                return Boolean(True, span=self.span_for_tokens(tok, tok))
            if tok.text == "false":
                return Boolean(False, span=self.span_for_tokens(tok, tok))
            if tok.text == "nil":
                return Nil(span=self.span_for_tokens(tok, tok))
            if tok.text == "none":
                if self.at("LPAREN"):
                    return self.finish_none_pattern(tok)
                return NoneOption(span=self.span_for_tokens(tok, tok))
            if tok.text == "some" and self.at("LPAREN"):
                start = self.eat("LPAREN")
                self.skip_newlines()
                inner = self.parse_pattern_atom()
                self.skip_newlines()
                context: Node | None = None
                if self.at("COMMA"):
                    self.eat("COMMA")
                    self.skip_newlines()
                    context = self.parse_pattern_atom()
                    self.skip_newlines()
                    if self.at("COMMA"):
                        comma = self.eat("COMMA")
                        raise self._syntax_at_token("some(...) pattern expects at most 2 inner patterns", comma, legacy=comma.pos)
                end = self.eat("RPAREN")
                return SomePattern(inner, context, span=self.span_for_tokens(tok, end))
            if tok.text == "err" and self.at("LPAREN"):
                start = self.eat("LPAREN")
                self.skip_newlines()
                if self.at("RPAREN"):
                    raise self._syntax_at_token("err(...) pattern expects 1 or 2 inner patterns", self.peek(), legacy=self.peek().pos)
                reason = self.parse_none_reason_pattern_atom()
                self.skip_newlines()
                context: Node | None = None
                if self.at("COMMA"):
                    self.eat("COMMA")
                    self.skip_newlines()
                    context = self.parse_pattern_atom()
                    self.skip_newlines()
                    if self.at("COMMA"):
                        comma = self.eat("COMMA")
                        raise self._syntax_at_token("err(...) pattern expects at most 2 inner patterns", comma, legacy=comma.pos)
                end = self.eat("RPAREN")
                return ErrPattern(reason, context, span=self.span_for_tokens(tok, end))
            if tok.text == "_":
                return WildcardPattern(span=self.span_for_tokens(tok, tok))
            if self.at("LPAREN"):
                lparen = self.eat("LPAREN")
                self.skip_newlines()
                if self.at("RPAREN"):
                    raise self._syntax_at_token(
                        f"named pattern {tok.text} expects exactly one pattern argument", lparen, self.peek())
                inner = self.parse_pattern_atom()
                self.skip_newlines()
                if self.at("COMMA"):
                    raise self._syntax_at_token(
                        f"named pattern {tok.text} expects exactly one pattern argument", lparen,
                        self._through_closer(lparen))
                end = self.eat("RPAREN")
                return NamedPatternUse(tok.text, inner, span=self.span_for_tokens(tok, end))
            return Var(tok.text, span=self.span_for_tokens(tok, tok))
        if tok.kind == "LBRACK":
            start = self.eat("LBRACK")
            items: list[Node] = []
            saw_rest = False
            self.skip_newlines()
            if not self.at("RBRACK"):
                while True:
                    item = self.parse_pattern_atom()
                    if saw_rest:
                        raise self._syntax_at_node("..rest must be the final item in a list pattern", items[-1])
                    items.append(item)
                    if isinstance(item, RestPattern):
                        saw_rest = True
                    self.skip_newlines()
                    if not self.maybe("COMMA"):
                        break
                    self.skip_newlines()
            end = self.eat("RBRACK")
            return ListPattern(items, span=self.span_for_tokens(start, end))
        if tok.kind == "LBRACE":
            return self.parse_map_pattern()
        raise self._syntax_unexpected(tok, tok.pos)

    def parse_none_reason_pattern_atom(self) -> Node:
        """Parse the reason pattern inside `none(...)`."""
        tok = self.peek()
        if tok.kind == "NUMBER":
            self.i += 1
            return _number_node(tok, self.span_for_tokens(tok, tok))
        if tok.kind == "STRING":
            self.i += 1
            return String(self._decode_literal(parse_string_literal, tok), span=self.span_for_tokens(tok, tok))
        if tok.kind == "IDENT":
            self.i += 1
            if tok.text == "true":
                return Boolean(True, span=self.span_for_tokens(tok, tok))
            if tok.text == "false":
                return Boolean(False, span=self.span_for_tokens(tok, tok))
            if tok.text == "nil":
                return Nil(span=self.span_for_tokens(tok, tok))
            if tok.text == "none":
                return NoneOption(span=self.span_for_tokens(tok, tok))
            if tok.text == "_":
                return WildcardPattern(span=self.span_for_tokens(tok, tok))
            return Var(tok.text, span=self.span_for_tokens(tok, tok))
        raise self._syntax_at_token("none(...) reason pattern expects a literal, symbol label, or _", tok, legacy=tok.pos)

    def finish_none_pattern(self, none_tok: Token) -> Node:
        """Parse the `(reason[, context])` after `none` in a pattern."""
        self.eat("LPAREN")
        self.skip_newlines()
        if self.at("RPAREN"):
            raise self._syntax_at_token("none(...) pattern expects 1 or 2 inner patterns", self.peek(), legacy=self.peek().pos)
        reason = self.parse_none_reason_pattern_atom()
        self.skip_newlines()
        context: Node | None = None
        if self.at("COMMA"):
            self.eat("COMMA")
            self.skip_newlines()
            context = self.parse_pattern_atom()
            self.skip_newlines()
            if self.at("COMMA"):
                comma = self.eat("COMMA")
                raise self._syntax_at_token("none(...) pattern expects at most 2 inner patterns", comma, legacy=comma.pos)
        end = self.eat("RPAREN")
        return NoneOption(reason, context, span=self.span_for_tokens(none_tok, end))

    def finish_none_expr(self, none_tok: Token) -> Node:
        """Parse the `(reason[, context])` after `none` in an expression."""
        self.eat("LPAREN")
        self.skip_newlines()
        if self.at("RPAREN"):
            raise self._syntax_at_token("none(...) expects 1 or 2 arguments", self.peek(), legacy=self.peek().pos)
        reason = self.parse_expr()
        self.skip_newlines()
        context: Node | None = None
        if self.at("COMMA"):
            self.eat("COMMA")
            self.skip_newlines()
            context = self.parse_expr()
            self.skip_newlines()
            if self.at("COMMA"):
                comma = self.eat("COMMA")
                raise self._syntax_at_token("none(...) expects at most 2 arguments", comma, legacy=comma.pos)
        end = self.eat("RPAREN")
        return NoneOption(reason, context, span=self.span_for_tokens(none_tok, end))

    def parse_expr(self, min_prec: int = 0) -> Node:
        """Parse an expression by precedence; a call on a parenthesized callee spans its `(`."""
        prefix_start = self.peek()
        left = self.parse_prefix()
        while True:
            tok = self.peek()
            if tok.kind == "NEWLINE":
                next_tok = self.next_non_newline_token()
                if next_tok.kind == "PIPE_FWD":
                    self.skip_newlines()
                    tok = self.peek()
                else:
                    break
            if tok.kind == "LPAREN":
                left = self.finish_call(left, prefix_start)
                # R33 (C§4.4): a call on a parenthesized callee spans from the grouping `(`, so
                # the call expression's span is balanced.
                span = getattr(left, "span", None)
                if (prefix_start.kind == "LPAREN" and isinstance(left, Call) and span is not None
                        and span.start_pos > prefix_start.pos):
                    left.span = self.merge_spans(
                        self.span_for_tokens(prefix_start, prefix_start), span)
                continue
            prec = PRECEDENCE.get(tok.kind)
            if prec is None or prec < min_prec:
                break
            op = tok.kind
            self.i += 1
            if op == "PIPE_FWD":
                self.skip_newlines()
            right = self.parse_expr(prec + 1)
            left = Binary(left, op, right, span=self.merge_spans(left.span, right.span))
        return left

    def parse_prefix(self) -> Node:
        """Parse a prefix expression: a literal, name, group, collection, lambda or unary operator."""
        tok = self.peek()
        if tok.kind == "NUMBER":
            self.i += 1
            return _number_node(tok, self.span_for_tokens(tok, tok))
        if tok.kind == "STRING":
            self.i += 1
            return String(self._decode_literal(parse_string_literal, tok), span=self.span_for_tokens(tok, tok))
        if tok.kind == "SHELL_STAGE":
            self.i += 1
            return ShellStage(tok.text, span=self.span_for_tokens(tok, tok))
        if tok.kind == "IDENT":
            self.i += 1
            if tok.text == "true":
                return Boolean(True, span=self.span_for_tokens(tok, tok))
            if tok.text == "false":
                return Boolean(False, span=self.span_for_tokens(tok, tok))
            if tok.text == "nil":
                return Nil(span=self.span_for_tokens(tok, tok))
            if tok.text == "none":
                if self.at("LPAREN"):
                    return self.finish_none_expr(tok)
                return NoneOption(span=self.span_for_tokens(tok, tok))
            if "." in tok.text:
                return self.parse_dotted_identifier_expr(tok)
            return Var(tok.text, span=self.span_for_tokens(tok, tok))
        if tok.kind in ("MINUS", "BANG"):
            self.i += 1
            expr = self.parse_expr(70)
            return Unary(tok.kind, expr, span=self.merge_spans(self.span_for_tokens(tok, tok), expr.span))
        if tok.kind == "LPAREN":
            save = self.i
            start = self.peek()
            try:
                self.i += 1
                self.skip_newlines()
                pattern, params, rest_param = self.parse_lambda_parameter_pattern()
                self.eat("RPAREN")
                self.skip_newlines()
                if self.at("ARROW"):
                    self.eat("ARROW")
                    self.skip_newlines()
                    body = self.parse_expr()
                    return Lambda(
                        params,
                        rest_param,
                        body,
                        span=self.merge_spans(self.span_for_tokens(start, start), body.span),
                        pattern=pattern,
                    )
                self.i = save
            except SyntaxError:
                self.i = save
                if self.parenthesized_intro_has_arrow(save):
                    raise

            self.i += 1
            self.skip_newlines()
            expr = self.parse_expr()
            self.skip_newlines()
            self.eat("RPAREN")
            return expr
        if tok.kind == "LBRACK":
            return self.parse_list_literal()
        if tok.kind == "LBRACE":
            return self.parse_brace_expr()
        raise self._syntax_unexpected(tok, tok.pos)

    def parse_dotted_identifier_expr(self, tok: Token) -> Node:
        """Turn a dotted identifier token into module access or named-field access."""
        parts = tok.text.split(".")
        if len(parts) == 2 and all(parts):
            span = self.span_for_tokens(tok, tok)
            return Binary(
                Var(parts[0], span=span),
                "SLASH",
                Var(parts[1], span=span),
                named_access=True,
                span=span,
            )
        if parts and parts[-1] == "":
            raise self._syntax_expected(self.peek(), ("identifier",), tok.pos)
        return Var(tok.text, span=self.span_for_tokens(tok, tok))

    def parse_brace_expr(self) -> Node:
        save = self.i
        try:
            return self.parse_map_literal()
        except SyntaxError:
            self.i = save
            return self.parse_block(allow_final_case=False)

    def parse_list_literal(self) -> ListLiteral:
        start = self.eat("LBRACK")
        self.skip_newlines()
        items: list[Node] = []
        self.skip_separators()
        if not self.at("RBRACK"):
            while True:
                if self.at("DOTDOT"):
                    dotdot = self.eat("DOTDOT")
                    expr = self.parse_expr()
                    items.append(Spread(expr, span=self.merge_spans(self.span_for_tokens(dotdot, dotdot), expr.span)))
                else:
                    items.append(self.parse_expr())
                self.skip_separators()
                if not self.maybe("COMMA"):
                    break
                self.skip_newlines()
                if self.at("RBRACK"):
                    break
                self.skip_newlines()
        self.skip_newlines()
        end = self.eat("RBRACK")
        return ListLiteral(items, span=self.span_for_tokens(start, end))

    def parse_map_literal_key(self) -> Node:
        """Parse a map literal key: an identifier or a string."""
        if self.at("IDENT"):
            tok = self.eat("IDENT")
            return Var(tok.text, span=self.span_for_tokens(tok, tok))
        if self.at("STRING"):
            tok = self.eat("STRING")
            return String(self._decode_literal(parse_string_literal, tok), span=self.span_for_tokens(tok, tok))
        tok = self.peek()
        raise self._syntax_unexpected(tok, tok.pos)

    def parse_map_literal(self) -> MapLiteral:
        start = self.eat("LBRACE")
        self.skip_newlines()
        items: list[tuple[Node, Node]] = []
        if not self.at("RBRACE"):
            while True:
                key = self.parse_map_literal_key()
                self.skip_newlines()
                self.eat("COLON")
                self.skip_newlines()
                value = self.parse_expr()
                items.append((key, value))
                self.skip_separators()
                if not self.maybe("COMMA"):
                    break
                self.skip_newlines()
                if self.at("RBRACE"):
                    break
                self.skip_newlines()
        self.skip_newlines()
        end = self.eat("RBRACE")
        return MapLiteral(items, span=self.span_for_tokens(start, end))

    def parse_map_pattern(self) -> MapPattern:
        """Parse a `{key: pattern, ...}` map pattern."""
        start = self.eat("LBRACE")
        self.skip_newlines()
        items: list[tuple[str, Node]] = []
        if not self.at("RBRACE"):
            while True:
                if self.at("IDENT"):
                    key_tok = self.eat("IDENT")
                    key = key_tok.text
                    if self.maybe("COLON"):
                        self.skip_newlines()
                        value_pattern = self.parse_pattern_atom()
                    else:
                        value_pattern = Var(key, span=self.span_for_tokens(key_tok, key_tok))
                    items.append((key, value_pattern))
                elif self.at("STRING"):
                    key_tok = self.eat("STRING")
                    key = self._decode_literal(parse_string_literal, key_tok)
                    if not self.maybe("COLON"):
                        raise self._syntax_at_token(
                            "Map pattern shorthand is only allowed for identifier keys", key_tok, legacy=key_tok.pos)
                    self.skip_newlines()
                    value_pattern = self.parse_pattern_atom()
                    items.append((key, value_pattern))
                else:
                    bad = self.peek()
                    raise self._syntax_unexpected(bad, bad.pos)

                self.skip_newlines()
                if not self.maybe("COMMA"):
                    break
                self.skip_newlines()
                if self.at("RBRACE"):
                    break
                self.skip_newlines()
        end = self.eat("RBRACE")
        return MapPattern(items, span=self.span_for_tokens(start, end))

    def parse_quoted_form(self) -> Node:
        """Parse inert quoted syntax using the same binding-target and case grammar."""
        assign = self.try_parse_name_assignment()
        if assign is not None:
            return assign
        if not self.at("LPAREN") and self.looks_like_case_start():
            return self.parse_case_expr(single_param_shorthand_ok=True)
        expr_start = self.peek()
        expr = self.parse_expr()
        if self.at("ASSIGN", "IMMUTABLE_ASSIGN"):
            raise self._syntax_at_target(expr_start, expr)
        return expr

    def finish_call(self, fn: Node, start_tok: Token | None = None) -> Node:
        """Parse a call's argument list after its callee, including the quote/delay special forms.

        `start_tok` is the callee expression's first token, so an error spans the call as
        written, `(delay)()` included (Appendix A: the call).
        """
        def call_error(message: str, end_tok: Token) -> GeniaSyntaxError:
            """`invalid` spanning the call from its first token through `end_tok`."""
            span = getattr(fn, "span", None)
            if start_tok is not None:
                start = start_tok.pos
            elif span is not None and span.start_pos >= 0:
                start = span.start_pos
            else:
                return syntax_invalid(message)
            return syntax_invalid(message, start, _token_extent(end_tok)[1])

        lparen = self.eat("LPAREN")
        self.skip_newlines()
        if isinstance(fn, Var) and fn.name in {"quote", "quasiquote"}:
            if self.at("RPAREN"):
                raise call_error(f"{fn.name}(...) expects exactly one argument", self.peek())
            expr = self.parse_quoted_form()
            self.skip_separators()
            if self.maybe("COMMA"):
                raise call_error(
                    f"{fn.name}(...) expects exactly one argument", self._through_closer(lparen))
            self.skip_newlines()
            end = self.eat("RPAREN")
            if isinstance(fn, Var) and fn.name == "quote":
                return Quote(expr, span=self.merge_spans(fn.span, self.span_for_tokens(end, end)))
            return QuasiQuote(expr, span=self.merge_spans(fn.span, self.span_for_tokens(end, end)))
        args: list[Node] = []
        spread_extents: dict[int, tuple[Token, Token]] = {}  # a spread argument's tokens, as written
        self.skip_separators()
        if not self.at("RPAREN"):
            while True:
                if self.at("DOTDOT"):
                    dotdot = self.eat("DOTDOT")
                    expr = self.parse_expr()
                    spread = Spread(expr, span=self.merge_spans(self.span_for_tokens(dotdot, dotdot), expr.span))
                    spread_extents[id(spread)] = (dotdot, self.peek(-1))
                    args.append(spread)
                else:
                    args.append(self.parse_expr())
                self.skip_separators()
                if not self.maybe("COMMA"):
                    break
                self.skip_newlines()
                if self.at("RPAREN"):
                    break
                self.skip_newlines()
        self.skip_newlines()
        end = self.eat("RPAREN")
        call_span = self.merge_spans(fn.span, self.span_for_tokens(end, end))

        def spread_error(message: str, spread: Node) -> GeniaSyntaxError:
            """`invalid` spanning a spread argument from its `..` through its last token."""
            first, last = spread_extents[id(spread)]
            return self._syntax_at_token(message, first, last)

        if isinstance(fn, Var) and fn.name == "delay":
            if len(args) != 1:
                raise call_error("delay(...) expects exactly one argument", end)
            if isinstance(args[0], Spread):
                raise spread_error("delay(...) does not accept spread arguments", args[0])
            return Delay(args[0], span=call_span)
        if isinstance(fn, Var) and fn.name == "unquote":
            if len(args) != 1:
                raise call_error("unquote(...) expects exactly one argument", end)
            if isinstance(args[0], Spread):
                raise spread_error("unquote(...) does not accept spread arguments", args[0])
            return Unquote(args[0], span=call_span)
        if isinstance(fn, Var) and fn.name == "unquote_splicing":
            if len(args) != 1:
                raise call_error("unquote_splicing(...) expects exactly one argument", end)
            if isinstance(args[0], Spread):
                raise spread_error("unquote_splicing(...) does not accept spread arguments", args[0])
            return UnquoteSplicing(args[0], span=call_span)
        return Call(fn, args, span=call_span)
