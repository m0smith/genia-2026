"""Lowering: surface AST nodes to portable Core IR.

`lower_program(nodes)` / `lower_node(node)` translate parser output into the Core
IR consumed by the evaluator, optimizer, and host normalizers. Lowering is pure
and also performs the parse-stage checks that depend on a whole declaration, such
as which annotations an R20 open declaration may carry (contract 7.2.1).
"""

from __future__ import annotations

from typing import Iterable

if __package__ in (None, ""):
    from genia.ast_nodes import (
        AnnotatedNode,
        Annotation,
        Assign,
        Binary,
        Block,
        Boolean,
        Call,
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
        SymbolLiteral,
        TuplePattern,
        Unary,
        Unquote,
        UnquoteSplicing,
        Var,
        WildcardPattern,
    )
    from genia.ir import (
        IrAnnotation,
        IrAssign,
        IrBinary,
        IrBlock,
        IrCall,
        IrCase,
        IrCaseClause,
        IrDelay,
        IrExprStmt,
        IrImmutableBind, IrClosedFuncDef, IrPatternFuncDef,
        IrFuncDef,
        IrImport,
        IrLambda,
        IrList,
        IrLiteral,
        IrMap,
        IrNamedPatternDef,
        IrNode,
        IrOpenContribution,
        IrOpenFuncDef,
        IrOpenUse,
        IrOptionNone,
        IrOptionSome,
        IrPipeline,
        IrQuote,
        IrQuasiQuote,
        IrShellStage,
        IrSpread,
        IrUnary,
        IrUnquote,
        IrUnquoteSplicing,
        IrVar,
    )
    from genia.pattern_match import (
        IrPatBind,
        IrPatErr,
        IrPatGlob,
        IrPatList,
        IrPatLiteral,
        IrPatMap,
        IrPatNamed,
        IrPatNone,
        IrPatRest,
        IrPatSome,
        IrPatTuple,
        IrPatWildcard,
        IrPattern,
        compile_glob_pattern,
    )
    from genia.values import symbol
    from genia.numeric_source import numeric_literal_payload
    from genia.lexer import GeniaSyntaxError, quote_text, syntax_invalid
else:
    from .ast_nodes import (
        AnnotatedNode,
        Annotation,
        Assign,
        Binary,
        Block,
        Boolean,
        Call,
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
        SymbolLiteral,
        TuplePattern,
        Unary,
        Unquote,
        UnquoteSplicing,
        Var,
        WildcardPattern,
    )
    from .ir import (
        IrAnnotation,
        IrAssign,
        IrBinary,
        IrBlock,
        IrCall,
        IrCase,
        IrCaseClause,
        IrDelay,
        IrExprStmt,
        IrImmutableBind, IrClosedFuncDef, IrPatternFuncDef,
        IrFuncDef,
        IrImport,
        IrLambda,
        IrList,
        IrLiteral,
        IrMap,
        IrNamedPatternDef,
        IrNode,
        IrOpenContribution,
        IrOpenFuncDef,
        IrOpenUse,
        IrOptionNone,
        IrOptionSome,
        IrPipeline,
        IrQuote,
        IrQuasiQuote,
        IrShellStage,
        IrSpread,
        IrUnary,
        IrUnquote,
        IrUnquoteSplicing,
        IrVar,
    )
    from .pattern_match import (
        IrPatBind,
        IrPatErr,
        IrPatGlob,
        IrPatList,
        IrPatLiteral,
        IrPatMap,
        IrPatNamed,
        IrPatNone,
        IrPatRest,
        IrPatSome,
        IrPatTuple,
        IrPatWildcard,
        IrPattern,
        compile_glob_pattern,
    )
    from .values import symbol
    from .numeric_source import numeric_literal_payload
    from .lexer import GeniaSyntaxError, quote_text, syntax_invalid



def _syntax_at(message: str, node: object) -> GeniaSyntaxError:
    """A lowering-time `genia.parse.syntax` error spanning `node` (Appendix A)."""
    span = getattr(node, "span", None)
    if span is None:
        return syntax_invalid(message)
    return syntax_invalid(message, span.start_pos, span.end_pos)

def lower_program(nodes: Iterable[Node]) -> list[IrNode]:
    return [lower_node(node) for node in nodes]


def _lower_annotations(annotations: list[Annotation]) -> list[IrAnnotation]:
    return [IrAnnotation(annotation.name, lower_node(annotation.value), span=annotation.span) for annotation in annotations]


def _map_literal_key_name(key: Node) -> str:
    if isinstance(key, Var):
        return key.name
    if isinstance(key, String):
        return key.value
    raise RuntimeError(f"Unsupported map literal key node: {key!r}")


def _flatten_pipeline_ast(node: Node) -> tuple[Node, list[Node]]:
    if isinstance(node, Binary) and node.op == "PIPE_FWD":
        source, stages = _flatten_pipeline_ast(node.left)
        return source, [*stages, node.right]
    return node, []


def lower_node(node: Node) -> IrNode:
    """Lower one surface AST node (recursively) to its Core IR node.

    An `AnnotatedNode` lowers its target with the annotations attached; the
    allowed targets are assignments, named functions, named patterns, and R20
    open declarations (only `@doc`/`@meta`, at most once each). Failure:
    raises `SyntaxError` for an annotation not allowed on its target and
    `RuntimeError` for an AST node kind this lowering does not know.
    """
    if isinstance(node, ImmutableBind):
        return IrImmutableBind(node.name, lower_node(node.expr), span=node.span)
    if isinstance(node, PatternFuncDef):
        return IrPatternFuncDef(node.name, lower_pattern(node.pattern),
            lower_node(node.guard) if node.guard is not None else None,
            lower_node(node.body), span=node.span)
    if isinstance(node, ClosedFuncDef):
        return IrClosedFuncDef(node.name, [lower_node(child) for child in node.declarations], span=node.span)
    if isinstance(node, AnnotatedNode):
        lowered_annotations = _lower_annotations(node.annotations)
        target = node.target
        if isinstance(target, (ImmutableBind, PatternFuncDef)):
            lowered = lower_node(target)
            lowered.annotations = lowered_annotations
            lowered.span = node.span
            return lowered
        if isinstance(target, Assign):
            return IrAssign(target.name, lower_node(target.expr), annotations=lowered_annotations, span=node.span)
        if isinstance(target, FuncDef):
            return IrFuncDef(
                target.name,
                target.params,
                target.rest_param,
                target.docstring,
                lower_node(target.body),
                annotations=lowered_annotations,
                span=node.span,
            )
        if isinstance(target, NamedPatternDef):
            return IrNamedPatternDef(
                target.name,
                target.param,
                lower_node(target.body),
                annotations=lowered_annotations,
                span=node.span,
            )
        if isinstance(target, OpenFuncDef):
            # R20 (contract §7.2.1): interface metadata belongs to the single
            # interface declaration, and only as @doc/@meta, at most once each.
            if not target.is_declaration:
                raise _syntax_at(
                    f"annotations on open interface {quote_text(target.name)} belong on its `open` declaration, "
                    "not on a repeated clause",
                    node.annotations[0] if node.annotations else node,
                )
            for annotation in node.annotations:
                if annotation.name not in ("doc", "meta"):
                    raise _syntax_at(
                        f"@{annotation.name} is not supported on the open declaration of {quote_text(target.name)}; "
                        "supported: @doc, @meta",
                        annotation,
                    )
            for allowed in ("doc", "meta"):
                same = [annotation for annotation in node.annotations if annotation.name == allowed]
                if len(same) > 1:
                    raise _syntax_at(
                        f"duplicate @{allowed} annotation on open interface {quote_text(target.name)}", same[1])
            return IrOpenFuncDef(
                target.name,
                [_lower_open_clause(clause) for clause in target.clauses],
                target.docstring,
                annotations=lowered_annotations,
                span=node.span,
            )
        if isinstance(target, (OpenExtendDef, OpenUseDef)):
            # R20 (contract §7.2): a contribution or selection cannot supply
            # interface metadata, so its annotations are rejected rather than
            # silently promoted to interface metadata.
            raise _syntax_at(
                "Prefix annotations are not supported on extend/use declarations: "
                "interface metadata belongs on the open declaration",
                node.annotations[0] if node.annotations else node,
            )
        raise RuntimeError(f"Annotated target is not bindable during lowering: {type(target).__name__}")
    if isinstance(node, ExprStmt):
        return IrExprStmt(lower_node(node.expr), span=node.span)
    if isinstance(node, Number):
        return IrLiteral(numeric_literal_payload(node), span=node.span)
    if isinstance(node, String):
        return IrLiteral(node.value, span=node.span)
    if isinstance(node, Boolean):
        return IrLiteral(node.value, span=node.span)
    if isinstance(node, Nil):
        return IrOptionNone(IrLiteral("nil", span=node.span), None, span=node.span)
    if isinstance(node, NoneOption):
        reason = IrQuote(node.reason, span=node.reason.span) if node.reason is not None else None
        context = lower_node(node.context) if node.context is not None else None
        return IrOptionNone(reason, context, span=node.span)
    if isinstance(node, SymbolLiteral):
        return IrLiteral(symbol(node.name), span=node.span)
    if isinstance(node, Var):
        return IrVar(node.name, span=node.span)
    if isinstance(node, Quote):
        return IrQuote(node.expr, span=node.span)
    if isinstance(node, Delay):
        return IrDelay(lower_node(node.expr), span=node.span)
    if isinstance(node, QuasiQuote):
        return IrQuasiQuote(node.expr, span=node.span)
    if isinstance(node, Unquote):
        return IrUnquote(lower_node(node.expr), span=node.span)
    if isinstance(node, UnquoteSplicing):
        return IrUnquoteSplicing(lower_node(node.expr), span=node.span)
    if isinstance(node, Unary):
        return IrUnary(node.op, lower_node(node.expr), span=node.span)
    if isinstance(node, Binary):
        if node.op == "PIPE_FWD":
            source, stages = _flatten_pipeline_ast(node)
            return IrPipeline(lower_node(source), [lower_node(stage) for stage in stages], span=node.span)
        return IrBinary(
            lower_node(node.left),
            node.op,
            lower_node(node.right),
            named_access=node.named_access,
            span=node.span,
        )
    if isinstance(node, Call):
        if isinstance(node.fn, Var) and node.fn.name == "some" and len(node.args) == 1:
            return IrOptionSome(lower_node(node.args[0]), span=node.span)
        return IrCall(lower_node(node.fn), [lower_node(arg) for arg in node.args], span=node.span)
    if isinstance(node, Block):
        return IrBlock([lower_node(expr) for expr in node.exprs], span=node.span)
    if isinstance(node, ListLiteral):
        return IrList([lower_node(item) for item in node.items], span=node.span)
    if isinstance(node, MapLiteral):
        return IrMap([(_map_literal_key_name(key), lower_node(value)) for key, value in node.items], span=node.span)
    if isinstance(node, Spread):
        return IrSpread(lower_node(node.expr), span=node.span)
    if isinstance(node, CaseExpr):
        return IrCase(
            [
                IrCaseClause(
                    lower_pattern(clause.pattern),
                    lower_node(clause.guard) if clause.guard is not None else None,
                    lower_node(clause.result),
                    span=clause.span,
                )
                for clause in node.clauses
            ],
            span=node.span,
        )
    if isinstance(node, Lambda):
        pattern = node.pattern
        if pattern is not None and _lambda_pattern_is_simple_parameter_shape(pattern, node.params, node.rest_param):
            pattern = None
        if pattern is None:
            items: list[Node] = [Var(name) for name in node.params]
            if node.rest_param is not None:
                items.append(RestPattern(node.rest_param))
            pattern = TuplePattern(items, span=node.span)
            lowered_pattern = None
        else:
            lowered_pattern = lower_pattern(pattern)
        return IrLambda(
            node.params,
            node.rest_param,
            lower_node(node.body),
            span=node.span,
            pattern=lowered_pattern,
        )
    if isinstance(node, Assign):
        return IrAssign(node.name, lower_node(node.expr), span=node.span)
    if isinstance(node, FuncDef):
        return IrFuncDef(
            node.name,
            node.params,
            node.rest_param,
            node.docstring,
            lower_node(node.body),
            annotations=[],
            span=node.span,
        )
    if isinstance(node, NamedPatternDef):
        return IrNamedPatternDef(node.name, node.param, lower_node(node.body), annotations=[], span=node.span)
    if isinstance(node, ImportStmt):
        return IrImport(node.module_name, node.alias, span=node.span)
    if isinstance(node, OpenFuncDef):
        return IrOpenFuncDef(
            node.name,
            [_lower_open_clause(clause) for clause in node.clauses],
            node.docstring,
            annotations=[],
            span=node.span,
        )
    if isinstance(node, OpenExtendDef):
        return IrOpenContribution(
            node.target_module_alias,
            node.target_name,
            [_lower_open_clause(clause) for clause in node.clauses],
            span=node.span,
            target_span=node.target_span,
        )
    if isinstance(node, OpenUseDef):
        return IrOpenUse(
            node.local_name,
            node.target_module_alias,
            node.target_name,
            list(node.contribution_module_aliases),
            span=node.span,
            target_span=node.target_span,
            contribution_spans=tuple(node.contribution_spans),
        )
    if isinstance(node, ShellStage):
        return IrShellStage(node.command, span=node.span)
    raise RuntimeError(f"Unknown AST node during lowering: {node!r}")


def _lower_open_clause(clause) -> IrCaseClause:
    """Lower one R20 open-function/contribution clause using exactly the
    same shape as an ordinary case-clause arm (issue: R20 open functions)."""
    return IrCaseClause(
        lower_pattern(clause.pattern),
        lower_node(clause.guard) if clause.guard is not None else None,
        lower_node(clause.result),
        span=clause.span,
    )


def lower_pattern(pattern: Node) -> IrPattern:
    """Lower an existing R20 pattern and retain its nonserialized source span."""
    lowered = _lower_pattern_value(pattern)
    lowered.span = pattern.span
    return lowered


def _lower_pattern_value(pattern: Node) -> IrPattern:
    """Construct a portable matcher carrier without evaluating pattern code."""
    if isinstance(pattern, Number):
        return IrPatLiteral(pattern.value)
    if isinstance(pattern, String):
        return IrPatLiteral(pattern.value)
    if isinstance(pattern, Boolean):
        return IrPatLiteral(pattern.value)
    if isinstance(pattern, Nil):
        return IrPatNone(IrPatLiteral("nil"), None)
    if isinstance(pattern, NoneOption):
        return IrPatNone(
            lower_pattern(pattern.reason) if pattern.reason is not None else None,
            lower_pattern(pattern.context) if pattern.context is not None else None,
        )
    if isinstance(pattern, SymbolLiteral):
        return IrPatLiteral(symbol(pattern.name))
    if isinstance(pattern, WildcardPattern):
        return IrPatWildcard()
    if isinstance(pattern, RestPattern):
        return IrPatRest(pattern.name)
    if isinstance(pattern, Var):
        return IrPatBind(pattern.name)
    if isinstance(pattern, NamedPatternUse):
        return IrPatNamed(pattern.name, lower_pattern(pattern.inner))
    if isinstance(pattern, TuplePattern):
        return IrPatTuple([lower_pattern(item) for item in pattern.items])
    if isinstance(pattern, ListPattern):
        return IrPatList([lower_pattern(item) for item in pattern.items])
    if isinstance(pattern, MapPattern):
        return IrPatMap([(key, lower_pattern(value)) for key, value in pattern.items])
    if isinstance(pattern, GlobPattern):
        try:
            compiled = compile_glob_pattern(pattern.pattern)
        except GeniaSyntaxError as exc:
            # Appendix A: a pattern-compilation error spans the glob literal.
            span = getattr(pattern, "span", None)
            if exc.start < 0 and span is not None:
                exc.start, exc.end = span.start_pos, span.end_pos
            raise
        return IrPatGlob(compiled)
    if isinstance(pattern, SomePattern):
        return IrPatSome(
            lower_pattern(pattern.inner),
            lower_pattern(pattern.context) if pattern.context is not None else None,
        )
    if isinstance(pattern, ErrPattern):
        return IrPatErr(
            lower_pattern(pattern.reason),
            lower_pattern(pattern.context) if pattern.context is not None else None,
        )
    raise RuntimeError(f"Unknown pattern during lowering: {pattern!r}")


def _lambda_pattern_is_simple_parameter_shape(
    pattern: Node,
    params: list[str],
    rest_param: str | None,
) -> bool:
    if not isinstance(pattern, TuplePattern):
        return False
    fixed_items = pattern.items
    rest_item: Node | None = None
    if fixed_items and isinstance(fixed_items[-1], RestPattern):
        rest_item = fixed_items[-1]
        fixed_items = fixed_items[:-1]
    if len(fixed_items) != len(params):
        return False
    if any(not isinstance(item, Var) for item in fixed_items):
        return False
    if [item.name for item in fixed_items if isinstance(item, Var)] != params:
        return False
    if rest_item is None:
        return rest_param is None
    return isinstance(rest_item, RestPattern) and rest_item.name == rest_param
