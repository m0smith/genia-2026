"""Evaluator core: Evaluator class and tightly coupled helpers.

Extracted for issue #243. No logic changes.
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from functools import partial
from types import FunctionType
from typing import Any, Callable, Iterable, Optional

if __package__ in (None, ""):
    import sys
    from pathlib import Path
    _src_root = Path(__file__).resolve().parents[1]
    if str(_src_root) not in sys.path:
        sys.path.insert(0, str(_src_root))
    from genia.utf8 import format_debug, format_display
    from genia.equality import genia_equal
    from genia.environment import Env
    from genia.errors import GeniaQuietBrokenPipe
    from genia import diagnostics
    from genia.lexer import syntax_invalid
    from genia.ast_nodes import (
        Assign, Binary, Block, Boolean, Call, CaseClause, CaseExpr, Delay,
        GlobPattern, Lambda, ListLiteral, ListPattern, MapLiteral, MapPattern,
        Nil, Node, NoneOption, Number, QuasiQuote, Quote, RestPattern,
        SomePattern, Spread, String, SymbolLiteral, TuplePattern, Unary,
        Unquote, UnquoteSplicing, Var, WildcardPattern,
    )
    from genia.ir import (
        IrAnnotation, IrAssign, IrBinary, IrBlock, IrCall, IrCase, IrDelay,
        IrImmutableBind, IrClosedFuncDef, IrPatternFuncDef, IrExprStmt, IrFuncDef, IrImport, IrLambda, IrList, IrListTraversalLoop,
        IrLiteral, IrMap, IrNamedPatternDef, IrNode, IrOpenContribution,
        IrOpenFuncDef, IrOpenUse, IrOptionNone, IrOptionSome, IrPipeline,
        IrQuote, IrQuasiQuote, IrShellStage, IrSpread, IrUnary, IrUnquote,
        IrUnquoteSplicing, IrVar,
    )
    from genia.pattern_match import (
        IrPatBind, IrPatGlob, IrPatList, IrPatLiteral, IrPatMap, IrPatNone,
        IrPatRest, IrPatSome, IrPatTuple, IrPatWildcard, IrPattern,
        PatternOutcomeError, compile_glob_pattern, match_lambda_pattern, match_pattern,
        match_pattern_atom,
    )
    from genia.values import (
        OPTION_NONE, _is_nil_none, _merge_metadata_maps, _runtime_type_name, GeniaFlow, GeniaMap, GeniaOptionNone,
        GeniaNamedPattern, GeniaOptionErr, GeniaOptionSome, GeniaPair, GeniaSymbol, ModuleValue, is_err, is_none,
        make_none, symbol, truthy,
    )
    from genia.callable import (
        DebugHooks, NOOP_DEBUG_HOOKS, GeniaFunction, GeniaFunctionGroup, GeniaClosedFunction, TailCall, _no_case_error, invoke_callable as _invoke_callable,
        _callable_explicitly_handles_some,
        GeniaLinkedOpenFunction, GeniaOpenContributionUnit, GeniaOpenFunction, OpenClauseRecord,
        OpenFunctionDuplicateSelectionError, OpenFunctionIncompatibleContributionError,
        OpenFunctionRedeclarationError, OpenFunctionTargetNotOpenError,
    )
    from genia.closed_publication import _PublicationTransaction, _run_publication
    from genia.lowering import lower_node, _lambda_pattern_is_simple_parameter_shape
    from genia.numeric_runtime import GeniaDecimal, exact_divide, exact_remainder, is_exact_numeric, is_mixed_exact_and_float64
    from genia.numeric_source import numeric_literal_payload, numeric_literal_runtime_value
    from genia.server_config_binding import validate_server_descriptor
    from genia.server_cors_binding import validate_cors_descriptor
    from genia.server_route_binding import validate_route_descriptor
    from genia.http_annotation_binding import validate_http_annotation_descriptor
else:
    from .utf8 import format_debug, format_display
    from .equality import genia_equal
    from .environment import Env
    from .errors import GeniaQuietBrokenPipe
    from . import diagnostics
    from .lexer import syntax_invalid
    from .ast_nodes import (
        Assign, Binary, Block, Boolean, Call, CaseClause, CaseExpr, Delay,
        GlobPattern, Lambda, ListLiteral, ListPattern, MapLiteral, MapPattern,
        Nil, Node, NoneOption, Number, QuasiQuote, Quote, RestPattern,
        SomePattern, Spread, String, SymbolLiteral, TuplePattern, Unary,
        Unquote, UnquoteSplicing, Var, WildcardPattern,
    )
    from .ir import (
        IrAnnotation, IrAssign, IrBinary, IrBlock, IrCall, IrCase, IrDelay,
        IrImmutableBind, IrClosedFuncDef, IrPatternFuncDef, IrExprStmt, IrFuncDef, IrImport, IrLambda, IrList, IrListTraversalLoop,
        IrLiteral, IrMap, IrNamedPatternDef, IrNode, IrOpenContribution,
        IrOpenFuncDef, IrOpenUse, IrOptionNone, IrOptionSome, IrPipeline,
        IrQuote, IrQuasiQuote, IrShellStage, IrSpread, IrUnary, IrUnquote,
        IrUnquoteSplicing, IrVar,
    )
    from .pattern_match import (
        IrPatBind, IrPatGlob, IrPatList, IrPatLiteral, IrPatMap, IrPatNone,
        IrPatRest, IrPatSome, IrPatTuple, IrPatWildcard, IrPattern,
        PatternOutcomeError, compile_glob_pattern, match_lambda_pattern, match_pattern,
        match_pattern_atom,
    )
    from .values import (
        OPTION_NONE, _is_nil_none, _merge_metadata_maps, _runtime_type_name, GeniaFlow, GeniaMap, GeniaOptionNone,
        GeniaNamedPattern, GeniaOptionErr, GeniaOptionSome, GeniaPair, GeniaSymbol, ModuleValue, is_err, is_none,
        make_none, symbol, truthy,
    )
    from .callable import (
        DebugHooks, NOOP_DEBUG_HOOKS, GeniaFunction, GeniaFunctionGroup, GeniaClosedFunction, TailCall, _no_case_error, invoke_callable as _invoke_callable,
        _callable_explicitly_handles_some,
        GeniaLinkedOpenFunction, GeniaOpenContributionUnit, GeniaOpenFunction, OpenClauseRecord,
        OpenFunctionDuplicateSelectionError, OpenFunctionIncompatibleContributionError,
        OpenFunctionRedeclarationError, OpenFunctionTargetNotOpenError,
    )
    from .closed_publication import _PublicationTransaction, _run_publication
    from .lowering import lower_node, _lambda_pattern_is_simple_parameter_shape
    from .numeric_runtime import GeniaDecimal, exact_divide, exact_remainder, is_exact_numeric, is_mixed_exact_and_float64
    from .numeric_source import numeric_literal_payload, numeric_literal_runtime_value
    from .server_config_binding import validate_server_descriptor
    from .server_cors_binding import validate_cors_descriptor
    from .server_route_binding import validate_route_descriptor
    from .http_annotation_binding import validate_http_annotation_descriptor

QUOTE_OPERATOR_SYMBOLS = {
    "PLUS": "+",
    "MINUS": "-",
    "STAR": "*",
    "SLASH": "/",
    "PERCENT": "%",
    "LT": "<",
    "LE": "<=",
    "GT": ">",
    "GE": ">=",
    "EQEQ": "==",
    "NE": "!=",
    "AND": "&&",
    "OR": "||",
    "PIPE_FWD": "|>",
    "AT_CHECK": "@?",
    "AT_ASSERT": "@!",
    "AMP": "&",
    "BANG": "!",
}


def quote_node(node: Node) -> Any:
    def quoted_list(items: list[Any]) -> Any:
        result: Any = OPTION_NONE
        for item in reversed(items):
            result = GeniaPair(item, result)
        return result

    if isinstance(node, Number):
        return numeric_literal_runtime_value(numeric_literal_payload(node))
    if isinstance(node, String):
        return node.value
    if isinstance(node, Boolean):
        return node.value
    if isinstance(node, Nil):
        return OPTION_NONE
    if isinstance(node, NoneOption):
        reason = quote_node(node.reason) if node.reason is not None else "nil"
        context = quote_node(node.context) if node.context is not None else None
        return make_none(reason, context)
    if isinstance(node, SymbolLiteral):
        return symbol(node.name)
    if isinstance(node, Var):
        return symbol(node.name)
    if isinstance(node, Quote):
        return quoted_list([symbol("quote"), quote_node(node.expr)])
    if isinstance(node, Delay):
        return quoted_list([symbol("delay"), quote_node(node.expr)])
    if isinstance(node, QuasiQuote):
        return quoted_list([symbol("quasiquote"), quote_node(node.expr)])
    if isinstance(node, Unquote):
        return quoted_list([symbol("unquote"), quote_node(node.expr)])
    if isinstance(node, UnquoteSplicing):
        return quoted_list([symbol("unquote_splicing"), quote_node(node.expr)])
    if isinstance(node, Unary):
        return quoted_list([symbol("app"), symbol(QUOTE_OPERATOR_SYMBOLS[node.op]), quote_node(node.expr)])
    if isinstance(node, Binary):
        return quoted_list([symbol("app"), symbol(QUOTE_OPERATOR_SYMBOLS[node.op]), quote_node(node.left), quote_node(node.right)])
    if isinstance(node, Call):
        return quoted_list([symbol("app"), quote_node(node.fn), *(quote_node(arg) for arg in node.args)])
    if isinstance(node, Block):
        return quoted_list([symbol("block"), *(quote_node(expr) for expr in node.exprs)])
    if isinstance(node, ListLiteral):
        return quoted_list([quote_node(item) for item in node.items])
    if isinstance(node, MapLiteral):
        result = GeniaMap()
        for key, value in node.items:
            result = result.put(quote_node(key), quote_node(value))
        return result
    if isinstance(node, Assign):
        return quoted_list([symbol("assign"), symbol(node.name), quote_node(node.expr)])
    if isinstance(node, Spread):
        return quoted_list([symbol("spread"), quote_node(node.expr)])
    if isinstance(node, Lambda):
        header = quote_lambda_header(node)
        return quoted_list([symbol("lambda"), header, quote_node(node.body)])
    if isinstance(node, CaseExpr):
        return quoted_list([symbol("match"), *(quote_case_clause(clause, quote_node) for clause in node.clauses)])
    raise TypeError(f"quote does not support node type {type(node).__name__}")


def quote_pattern_node(pattern: Node) -> Any:
    def quoted_list(items: list[Any]) -> Any:
        result: Any = OPTION_NONE
        for item in reversed(items):
            result = GeniaPair(item, result)
        return result

    if isinstance(pattern, Number):
        return pattern.value
    if isinstance(pattern, String):
        return pattern.value
    if isinstance(pattern, Boolean):
        return pattern.value
    if isinstance(pattern, Nil):
        return OPTION_NONE
    if isinstance(pattern, NoneOption):
        reason = quote_pattern_node(pattern.reason) if pattern.reason is not None else "nil"
        context = quote_pattern_node(pattern.context) if pattern.context is not None else None
        return make_none(reason, context)
    if isinstance(pattern, SymbolLiteral):
        return symbol(pattern.name)
    if isinstance(pattern, Var):
        return symbol(pattern.name)
    if isinstance(pattern, WildcardPattern):
        return symbol("_")
    if isinstance(pattern, RestPattern):
        if pattern.name is None:
            return quoted_list([symbol("rest")])
        return quoted_list([symbol("rest"), symbol(pattern.name)])
    if isinstance(pattern, TuplePattern):
        return quoted_list([symbol("tuple"), *(quote_pattern_node(item) for item in pattern.items)])
    if isinstance(pattern, ListPattern):
        return quoted_list([quote_pattern_node(item) for item in pattern.items])
    if isinstance(pattern, MapPattern):
        result = GeniaMap()
        for key, value in pattern.items:
            result = result.put(key, quote_pattern_node(value))
        return result
    if isinstance(pattern, GlobPattern):
        return quoted_list([symbol("glob"), pattern.pattern])
    if isinstance(pattern, SomePattern):
        return quoted_list([symbol("some"), quote_pattern_node(pattern.inner)])
    raise TypeError(f"quote does not support pattern type {type(pattern).__name__}")


def quote_lambda_header(node: Lambda) -> Any:
    def quoted_list(items: list[Any]) -> Any:
        result: Any = OPTION_NONE
        for item in reversed(items):
            result = GeniaPair(item, result)
        return result

    if node.pattern is not None and not _lambda_pattern_is_simple_parameter_shape(
        node.pattern,
        node.params,
        node.rest_param,
    ):
        return quote_pattern_node(node.pattern)

    params = [symbol(name) for name in node.params]
    if node.rest_param is None:
        return quoted_list(params)
    return quoted_list([*params, quoted_list([symbol("rest"), symbol(node.rest_param)])])


def quote_case_clause(
    clause: CaseClause,
    quote_expr: Callable[[Node], Any],
) -> Any:
    def quoted_list(items: list[Any]) -> Any:
        result: Any = OPTION_NONE
        for item in reversed(items):
            result = GeniaPair(item, result)
        return result

    if clause.guard is None:
        return quoted_list([symbol("clause"), quote_pattern_node(clause.pattern), quote_expr(clause.result)])
    return quoted_list([symbol("clause"), quote_pattern_node(clause.pattern), quote_expr(clause.guard), quote_expr(clause.result)])


@dataclass(frozen=True)
class _QuasiquoteSplice:
    items: tuple[Any, ...]


def _quasiquote_splice_items(value: Any) -> tuple[Any, ...]:
    if value is None or _is_nil_none(value):
        return ()
    if isinstance(value, list):
        return tuple(value)
    if isinstance(value, GeniaPair):
        items: list[Any] = []
        current: Any = value
        while isinstance(current, GeniaPair):
            items.append(current.head)
            current = current.tail
        if current is not None and not _is_nil_none(current):
            raise TypeError("unquote_splicing expected a list or nil-terminated pair chain")
        return tuple(items)
    raise TypeError("unquote_splicing expected a list or nil-terminated pair chain")


def quasiquote_node(
    node: Node,
    env: "Env",
    debug_hooks: "DebugHooks | None" = None,
    debug_mode: bool = False,
) -> Any:
    effective_debug_hooks = debug_hooks or NOOP_DEBUG_HOOKS

    def quoted_list(items: list[Any]) -> Any:
        result: Any = OPTION_NONE
        for item in reversed(items):
            result = GeniaPair(item, result)
        return result

    def eval_unquoted(expr: Node) -> Any:
        return Evaluator(env, effective_debug_hooks, debug_mode).eval(lower_node(expr))

    def qq(current: Node, depth: int, *, list_context: bool = False) -> Any:
        if isinstance(current, Number):
            return numeric_literal_runtime_value(numeric_literal_payload(current))
        if isinstance(current, String):
            return current.value
        if isinstance(current, Boolean):
            return current.value
        if isinstance(current, Nil):
            return OPTION_NONE
        if isinstance(current, NoneOption):
            reason = qq(current.reason, depth) if current.reason is not None else "nil"
            context = qq(current.context, depth) if current.context is not None else None
            return make_none(reason, context)
        if isinstance(current, Var):
            return symbol(current.name)
        if isinstance(current, SymbolLiteral):
            return symbol(current.name)
        if isinstance(current, Quote):
            return quoted_list([symbol("quote"), quote_node(current.expr)])
        if isinstance(current, Delay):
            return quoted_list([symbol("delay"), qq(current.expr, depth)])
        if isinstance(current, QuasiQuote):
            return quoted_list([symbol("quasiquote"), qq(current.expr, depth + 1)])
        if isinstance(current, Unquote):
            if depth == 1:
                return eval_unquoted(current.expr)
            return quoted_list([symbol("unquote"), qq(current.expr, depth - 1)])
        if isinstance(current, UnquoteSplicing):
            if depth == 1:
                if not list_context:
                    raise RuntimeError("unquote_splicing(...) is only valid in quasiquote list context")
                return _QuasiquoteSplice(_quasiquote_splice_items(eval_unquoted(current.expr)))
            return quoted_list([symbol("unquote_splicing"), qq(current.expr, depth - 1)])
        if isinstance(current, Unary):
            return quoted_list([symbol("app"), symbol(QUOTE_OPERATOR_SYMBOLS[current.op]), qq(current.expr, depth)])
        if isinstance(current, Binary):
            return quoted_list([symbol("app"), symbol(QUOTE_OPERATOR_SYMBOLS[current.op]), qq(current.left, depth), qq(current.right, depth)])
        if isinstance(current, Call):
            return quoted_list([symbol("app"), qq(current.fn, depth), *(qq(arg, depth) for arg in current.args)])
        if isinstance(current, Block):
            return quoted_list([symbol("block"), *(qq(expr, depth) for expr in current.exprs)])
        if isinstance(current, ListLiteral):
            items: list[Any] = []
            for item in current.items:
                if isinstance(item, UnquoteSplicing):
                    resolved = qq(item, depth, list_context=True)
                    if isinstance(resolved, _QuasiquoteSplice):
                        items.extend(resolved.items)
                    else:
                        items.append(resolved)
                    continue
                if isinstance(item, Spread):
                    items.append(quoted_list([symbol("spread"), qq(item.expr, depth)]))
                    continue
                resolved = qq(item, depth)
                if isinstance(resolved, _QuasiquoteSplice):
                    raise RuntimeError("unquote_splicing(...) is only valid in quasiquote list context")
                items.append(resolved)
            return quoted_list(items)
        if isinstance(current, MapLiteral):
            result = GeniaMap()
            for key, value in current.items:
                quoted_value = qq(value, depth)
                if isinstance(quoted_value, _QuasiquoteSplice):
                    raise RuntimeError("unquote_splicing(...) is only valid in quasiquote list context")
                result = result.put(qq(key, depth), quoted_value)
            return result
        if isinstance(current, Assign):
            return quoted_list([symbol("assign"), symbol(current.name), qq(current.expr, depth)])
        if isinstance(current, Spread):
            return quoted_list([symbol("spread"), qq(current.expr, depth)])
        if isinstance(current, Lambda):
            header = quote_lambda_header(current)
            return quoted_list([symbol("lambda"), header, qq(current.body, depth)])
        if isinstance(current, CaseExpr):
            return quoted_list([symbol("match"), *(quote_case_clause(clause, lambda expr: qq(expr, depth)) for clause in current.clauses)])
        raise TypeError(f"quasiquote does not support node type {type(current).__name__}")

    return qq(node, 1)


def _annotation_metadata_error(name: str, value: Any, expected: str) -> TypeError:
    return TypeError(f"@{name} annotation expected {expected}, received {_runtime_type_name(value)}")


def _syntax_tagged_list(value: Any, tag: Any) -> bool:
    return isinstance(value, GeniaPair) and value.head == tag


def _syntax_pair_nth(value: Any, index: int, name: str) -> Any:
    current = value
    for _ in range(index):
        if not isinstance(current, GeniaPair):
            raise TypeError(f"{name} expected the quoted form to have enough parts")
        current = current.tail
    if not isinstance(current, GeniaPair):
        raise TypeError(f"{name} expected the quoted form to have enough parts")
    return current.head


def _meta_lower_quoted_pattern(pattern: Any) -> IrPattern:
    if pattern is None or isinstance(pattern, (bool, int, float, str)):
        return IrPatLiteral(pattern)
    if isinstance(pattern, GeniaOptionNone):
        reason = _meta_lower_quoted_pattern(pattern.reason) if pattern.reason is not None else None
        context = _meta_lower_quoted_pattern(pattern.context) if pattern.context is not None else None
        return IrPatNone(reason, context)
    if isinstance(pattern, GeniaSymbol):
        if pattern.name == "_":
            return IrPatWildcard()
        return IrPatBind(pattern.name)
    if isinstance(pattern, GeniaMap):
        items: list[tuple[str, IrPattern]] = []
        for _, (original_key, original_value) in pattern._entries.items():
            if not isinstance(original_key, str):
                raise TypeError("metacircular quoted map patterns require string keys")
            items.append((original_key, _meta_lower_quoted_pattern(original_value)))
        return IrPatMap(items)
    if isinstance(pattern, GeniaPair):
        if _syntax_tagged_list(pattern, symbol("rest")):
            if _is_nil_none(pattern.tail):
                return IrPatRest(None)
            rest_name = _syntax_pair_nth(pattern, 1, "_meta_match_pattern_env")
            if not isinstance(rest_name, GeniaSymbol):
                raise TypeError("metacircular rest patterns require a symbol name")
            if not _is_nil_none(pattern.tail.tail):
                raise TypeError("metacircular rest patterns accept at most one symbol name")
            return IrPatRest(rest_name.name)
        if _syntax_tagged_list(pattern, symbol("tuple")):
            items: list[IrPattern] = []
            current = pattern.tail
            while not _is_nil_none(current):
                if not isinstance(current, GeniaPair):
                    raise TypeError("metacircular tuple patterns must be proper lists")
                items.append(_meta_lower_quoted_pattern(current.head))
                current = current.tail
            return IrPatTuple(items)
        if _syntax_tagged_list(pattern, symbol("glob")):
            glob_text = _syntax_pair_nth(pattern, 1, "_meta_match_pattern_env")
            if not isinstance(glob_text, str):
                raise TypeError("metacircular glob patterns require a string")
            if not _is_nil_none(pattern.tail.tail):
                raise TypeError("metacircular glob patterns accept exactly one string")
            return IrPatGlob(compile_glob_pattern(glob_text))
        if _syntax_tagged_list(pattern, symbol("some")):
            if _is_nil_none(pattern.tail) or not isinstance(pattern.tail, GeniaPair):
                raise TypeError("metacircular some patterns require an inner pattern")
            if not _is_nil_none(pattern.tail.tail):
                raise TypeError("metacircular some patterns accept exactly one inner pattern")
            return IrPatSome(_meta_lower_quoted_pattern(pattern.tail.head))
        items: list[IrPattern] = []
        current = pattern
        while not _is_nil_none(current):
            if not isinstance(current, GeniaPair):
                raise TypeError("metacircular list patterns must be proper lists")
            items.append(_meta_lower_quoted_pattern(current.head))
            current = current.tail
        return IrPatList(items)
    raise TypeError(f"metacircular quoted match pattern is unsupported: {format_debug(pattern)}")


def _syntax_reserved_tag_name(value: Any) -> str | None:
    if isinstance(value, GeniaSymbol):
        if value.name in {
            "quote",
            "quasiquote",
            "app",
            "assign",
            "lambda",
            "block",
            "match",
            "delay",
            "unquote",
            "unquote_splicing",
            "spread",
            "clause",
            "tuple",
            "rest",
            "glob",
            "some",
        }:
            return value.name
    return None


# -----------------------------
# Runtime
# -----------------------------


class GeniaPromise:
    def __init__(
        self,
        expr: IrNode,
        env: "Env",
        debug_hooks: DebugHooks = NOOP_DEBUG_HOOKS,
        debug_mode: bool = False,
    ):
        self._expr = expr
        self._env = env
        self._debug_hooks = debug_hooks
        self._debug_mode = debug_mode
        self._forced = False
        self._forcing = False
        self._value: Any = None

    def force(self) -> Any:
        if self._forced:
            return self._value
        if self._forcing:
            raise RuntimeError("Promise is already being forced")
        self._forcing = True
        try:
            value = Evaluator(self._env, self._debug_hooks, self._debug_mode).eval(self._expr)
        except Exception:
            self._forcing = False
            raise
        self._value = value
        self._forced = True
        self._forcing = False
        return value

    def status(self) -> str:
        if self._forcing:
            return "forcing"
        if self._forced:
            return "forced"
        return "delayed"

    def __repr__(self) -> str:
        return f"<promise {self.status()}>"

    def __str__(self) -> str:
        return repr(self)


class GeniaMetaEnv:
    """Host-backed metacircular environment value (`<meta-env>`) wrapping one `Env` frame.

    Created by `empty_env()` (a child of the runtime scope R, never of the entry scope E, seeded with the
    metacircular operators) and extended by `extend`, which makes a child frame. A frame sees names
    bound in it by `define`/`extend`, rebinds the nearest assignable one with `assign`, and otherwise
    resolves up the chain to R. `lookup` binds raw `doc`/`meta`/`help` to the
    frame it is read in.
    """

    def __init__(self, env: Env):
        self._env = env

    @property
    def env(self) -> Env:
        return self._env

    def lookup(self, name: str) -> Any:
        """Resolve `name` in this metacircular frame chain, retrying one autoload.

        A raw runtime reflective builtin (`doc`/`meta`/`help`) is returned bound to this
        frame, so it sees names supplied through `define`/`extend` (contract 16.2, maintainer
        ruling on PR #1244). Any other value, including an already scope-bound callable
        transferred into the frame, is returned unchanged and keeps its captured scope. The
        chain is the frame up to the runtime root.
        """
        try:
            value = self._env.get(name)
        except NameError:
            if not self._env.try_autoload(name, 0):
                raise
            value = self._env.get(name)
        if type(value) is FunctionType:
            binder = getattr(value, Env.SCOPE_BINDER_ATTR, None)
            if binder is not None:
                return self._env.scope_bound(value, binder)
        return value

    def define(self, name: str, value: Any) -> "GeniaMetaEnv":
        self._env.set(name, value)
        return self

    def assign(self, name: str, value: Any) -> Any:
        self._env.assign(name, value)
        return value

    def extend(self, params: Any, args: list[Any]) -> "GeniaMetaEnv":
        if _syntax_tagged_list(params, symbol("tuple")):
            bindings = Evaluator(self._env).match_pattern(_meta_lower_quoted_pattern(params), tuple(args))
            if bindings is None:
                raise RuntimeError(f"metacircular match failed for lambda parameters with args {format_debug(args)}")
            child = Env(self._env)
            for name, value in bindings.items():
                child.set(name, value)
            return GeniaMetaEnv(child)

        required, rest = self._parse_params(params)
        if rest is None:
            if len(args) != len(required):
                raise TypeError(f"extend expected {len(required)} args, got {len(args)}")
        elif len(args) < len(required):
            raise TypeError(f"extend expected at least {len(required)} args, got {len(args)}")

        child = Env(self._env)
        for index, name in enumerate(required):
            child.set(name, args[index])
        if rest is not None:
            child.set(rest, args[len(required):])
        return GeniaMetaEnv(child)

    def _parse_params(self, params: Any) -> tuple[list[str], str | None]:
        required: list[str] = []
        rest_name: str | None = None
        current = params
        while isinstance(current, GeniaPair):
            item = current.head
            if isinstance(item, GeniaSymbol):
                if rest_name is not None:
                    raise TypeError("extend expected rest parameter to be final")
                required.append(item.name)
            elif _syntax_tagged_list(item, symbol("rest")):
                if rest_name is not None or not _is_nil_none(current.tail):
                    raise TypeError("extend expected at most one final rest parameter")
                rest_value = _syntax_pair_nth(item, 1, "extend")
                if not isinstance(rest_value, GeniaSymbol):
                    raise TypeError("extend expected the rest parameter name to be a symbol")
                rest_name = rest_value.name
            else:
                raise TypeError("extend expected lambda parameter data")
            current = current.tail
        if not _is_nil_none(current):
            raise TypeError("extend expected lambda parameter data")
        return required, rest_name

    def __repr__(self) -> str:
        return "<meta-env>"


class _ComposedMatcher:
    def __init__(self, evaluator: "Evaluator", left: Any, right: Any):
        self.evaluator = evaluator
        self.left = left
        self.right = right

    def __call__(self, value: Any) -> Any:
        first = self.evaluator.call_matcher(self.left, value, "&")
        if isinstance(first, (GeniaOptionNone, GeniaOptionErr)):
            return first
        second = self.evaluator.call_matcher(self.right, value, "&")
        if isinstance(second, GeniaOptionSome):
            return GeniaOptionSome(value)
        return second

    def __repr__(self) -> str:
        return "<matcher-composition>"


def _format_args_for_diagnostic(args: tuple[Any, ...]) -> str:
    # R19 E19-3: render call-argument values in a "no matching case"
    # diagnostic using Genia's own debug rendering (format_debug), never
    # Python's repr(). Python repr() on a tuple of runtime Genia values
    # (e.g. quoting strings with single quotes, per Python convention)
    # is host-specific wording that a non-Python host could not
    # reproduce; the portable rendering below matches Genia's own list
    # debug syntax ("[" + ", ".join(...) + "]") used elsewhere by
    # format_debug.
    return "[" + ", ".join(format_debug(arg) for arg in args) + "]"


class Evaluator:
    """Tree-walking evaluator for Core IR nodes over one lexical Env.

    One instance evaluates against a single environment (and optional debug
    hooks); calls create a fresh instance per function frame.
    """

    def __init__(self, env: Env, debug_hooks: DebugHooks = NOOP_DEBUG_HOOKS, debug_mode: bool = False):
        self.env = env
        self.debug_hooks = debug_hooks
        self.debug_mode = debug_mode

    def eval_program(self, nodes: Iterable[IrNode]) -> Any:
        result = OPTION_NONE
        for node in nodes:
            result = self.eval(node)
        return result

    def eval_annotations(
        self,
        annotations: list[IrAnnotation],
        *,
        target_name: str,
        target_kind: str,
    ) -> GeniaMap:
        metadata = GeniaMap()
        string_metadata_annotations = {
            "doc": "doc",
            "since": "since",
            "deprecated": "deprecated",
            "category": "category",
            "test": "test",
        }
        for canonical_name in ("route", "server", "cors"):
            count = sum(annotation.name == canonical_name for annotation in annotations)
            if count > 1:
                raise TypeError(f"duplicate @{canonical_name} annotation on {target_name}")
        if sum(annotation.name in ("get", "post") for annotation in annotations) > 1:
            raise TypeError(f"duplicate outbound HTTP annotation on {target_name}")

        for annotation in annotations:
            value = self.eval(annotation.value)
            metadata_key = string_metadata_annotations.get(annotation.name)
            if metadata_key is not None:
                if not isinstance(value, str):
                    raise _annotation_metadata_error(annotation.name, value, "a string")
                metadata = metadata.put(metadata_key, value)
                continue
            if annotation.name == "meta":
                if not isinstance(value, GeniaMap):
                    raise _annotation_metadata_error("meta", value, "a map")
                metadata = _merge_metadata_maps(metadata, value)
                continue
            if annotation.name == "route":
                if target_kind != "function":
                    raise TypeError("@route annotation requires a top-level named function")
                metadata = metadata.put("route", validate_route_descriptor(value))
                continue
            if annotation.name == "server":
                if target_kind != "assignment":
                    raise TypeError("@server annotation requires a top-level assignment")
                metadata = metadata.put("server", validate_server_descriptor(value))
                continue
            if annotation.name == "cors":
                if target_kind != "assignment":
                    raise TypeError("@cors annotation requires a top-level assignment")
                metadata = metadata.put("cors", validate_cors_descriptor(value))
                continue
            if annotation.name in ("get", "post"):
                if target_kind != "function":
                    raise TypeError(
                        f"@{annotation.name} annotation requires a top-level named function"
                    )
                metadata = metadata.put(
                    "http_annotation",
                    validate_http_annotation_descriptor(annotation.name, value),
                )
                continue
            raise RuntimeError(
                "Unsupported annotation: "
                f"@{annotation.name}. Supported annotations: @doc, @meta, @since, @deprecated, @category, @test, @route, @server, @cors, @get, @post"
            )
        return metadata

    def _reject_route_metadata_rebinding(
        self,
        name: str,
        annotations: list[IrAnnotation],
    ) -> None:
        if not any(annotation.name == "route" for annotation in annotations):
            return
        try:
            existing = self.env.get_metadata(name)
        except NameError:
            return
        if existing.has("route"):
            raise TypeError(f"cannot replace @route metadata for {name}")

    def _reject_route_metadata_replacement(
        self,
        name: str,
        metadata: GeniaMap,
    ) -> None:
        if not metadata.has("route"):
            return
        try:
            existing = self.env.get_metadata(name)
        except NameError:
            return
        if existing.has("route"):
            raise TypeError(f"cannot replace @route metadata for {name}")

    def _reject_http_annotation_metadata_rebinding(
        self,
        name: str,
        annotations: list[IrAnnotation],
    ) -> None:
        if not any(annotation.name in ("get", "post") for annotation in annotations):
            return
        try:
            existing = self.env.get_metadata(name)
        except NameError:
            return
        if existing.has("http_annotation"):
            raise TypeError(f"cannot replace @http_annotation metadata for {name}")

    def _reject_http_annotation_metadata_replacement(
        self,
        name: str,
        metadata: GeniaMap,
    ) -> None:
        if not metadata.has("http_annotation"):
            return
        try:
            existing = self.env.get_metadata(name)
        except NameError:
            return
        if existing.has("http_annotation"):
            raise TypeError(f"cannot replace @http_annotation metadata for {name}")

    def _reject_server_metadata_replacement(
        self,
        name: str,
        metadata: GeniaMap,
    ) -> None:
        if not metadata.has("server"):
            return
        try:
            existing = self.env.get_metadata(name)
        except NameError:
            return
        if existing.has("server"):
            raise TypeError(f"cannot replace @server metadata for {name}")

    def _reject_cors_metadata_replacement(
        self,
        name: str,
        metadata: GeniaMap,
    ) -> None:
        if not metadata.has("cors"):
            return
        try:
            existing = self.env.get_metadata(name)
        except NameError:
            return
        if existing.has("cors"):
            raise TypeError(f"cannot replace @cors metadata for {name}")

    def eval_function_body(
        self,
        params: list[str],
        args: tuple[Any, ...],
        body: IrNode,
        fn_name: str | None = None,
    ) -> Any:
        """Evaluate a selected function body in tail position inside the bound header frame.

        A list-traversal loop takes its fast path or falls back to its retained case; a grouped
        case (also a block's final case) matches the original arguments, with a miss raising the
        terminal `No matching case`; any other body evaluates as an ordinary tail expression.
        """
        if isinstance(body, IrListTraversalLoop):
            return self.eval_list_traversal_loop(params, args, body, fn_name)
        if isinstance(body, IrCase):
            return self.eval_case_expr(args, body, fn_name)
        if isinstance(body, IrBlock):
            # If the final expr is a case expr, it matches against function args.
            for expr in body.exprs[:-1]:
                self.eval(expr)
            if not body.exprs:
                return OPTION_NONE
            last = body.exprs[-1]
            if isinstance(last, IrCase):
                return self.eval_case_expr(args, last, fn_name)
            return self.eval_tail(last)
        return self.eval_tail(body)

    def eval_list_traversal_loop(
        self,
        params: list[str],
        args: tuple[Any, ...],
        body: IrListTraversalLoop,
        fn_name: str | None = None,
    ) -> Any:
        """Run the nth-style fast path for a numeric counter and list, else the retained case.

        The loop is exact only when the counter is an Integer (a Python int, not Boolean or Float64:
        `n - 1` on a Float64 is a mixed-domain type error, and Decimal/Rational arithmetic has its own
        resource checks) and the second argument is a list; any other call evaluates the original grouped case, so values,
        errors, effects and the terminal grouped miss agree with the unoptimized program.
        """
        values = dict(zip(params, args))
        n_value = values.get(body.counter_var)
        xs_value = values.get(body.list_var)
        if body.case is not None and not (
            isinstance(xs_value, list)
            and type(n_value) is int
            and self._traversal_recursion_is_stable(fn_name, body)
        ):
            return self.eval_case_expr(args, body.case, fn_name)

        while True:
            current_args = (n_value, xs_value)
            if not isinstance(xs_value, list) or len(xs_value) == 0:
                match_env = self.match_pattern(body.empty_clause.pattern, current_args)
                if match_env is None:
                    return OPTION_NONE
                local = Env(self.env)
                for k, v in match_env.items():
                    local.set(k, v)
                return Evaluator(local, self.debug_hooks, self.debug_mode).eval_tail(body.empty_clause.result)

            if n_value == 0:
                match_env = self.match_pattern(body.zero_clause.pattern, current_args)
                if match_env is None:
                    return OPTION_NONE
                local = Env(self.env)
                for k, v in match_env.items():
                    local.set(k, v)
                return Evaluator(local, self.debug_hooks, self.debug_mode).eval_tail(body.zero_clause.result)

            if not isinstance(n_value, (int, float)):
                return OPTION_NONE
            if n_value < 0:
                return OPTION_NONE
            n_value = n_value - body.step_size
            xs_value = xs_value[body.step_size:]

    def _traversal_recursion_is_stable(self, fn_name: str | None, body: IrListTraversalLoop) -> bool:
        """True when the unoptimized recursive call would re-enter exactly this declaration.

        The recursive call resolves `fn_name` through ordinary lookup at every step and
        dispatches through the whole group. The fast path is equivalent only while that
        lookup yields a group whose sole arity-2 fixed candidate is the function owning
        `body`. No user code runs between steps (the recognized arms are pure), so one
        check at entry covers the whole traversal. Anything else deoptimizes to the case.
        """
        if fn_name is None:
            return False
        try:
            callee = self.env.get(fn_name)
        except NameError:
            return False
        if not isinstance(callee, GeniaFunctionGroup):
            return False
        candidates = [record for record in callee.records if record.shape == ("fixed", 2)]
        return len(candidates) == 1 and candidates[0].body is body

    def eval_case_expr(self, args: tuple[Any, ...], case_expr: IrCase, fn_name: str | None = None) -> Any:
        """Select the first matching clause; a miss is tagged `genia.match.no_case` (C§4.4)."""
        for clause in case_expr.clauses:
            try:
                match_env = self.match_pattern(clause.pattern, args)
            except PatternOutcomeError as exc:
                return exc.outcome
            if match_env is None:
                continue
            local = Env(self.env)
            for k, v in match_env.items():
                local.set(k, v)
            if clause.guard is not None and not truthy(Evaluator(local, self.debug_hooks, self.debug_mode).eval(clause.guard)):
                continue
            return Evaluator(local, self.debug_hooks, self.debug_mode).eval_tail(clause.result)
        if fn_name is not None:
            raise _no_case_error(
                lambda rendered: f"No matching case for function {fn_name}/{len(args)} with arguments {rendered}",
                function=fn_name, args=args,
            )
        raise _no_case_error(
            lambda rendered: f"No matching case for arguments {rendered}", function=None, args=args)

    def eval_tail(self, node: IrNode) -> Any:
        """Evaluate `node` in tail position; record its span on a failure (R33 design §3.4)."""
        try:
            if isinstance(node, IrCall):
                return self.eval_call(node, tail_position=True)
            if isinstance(node, IrPipeline):
                return self.eval_pipeline(node, tail_position=True)
            if isinstance(node, IrBlock):
                local = Env(self.env)
                ev = Evaluator(local, self.debug_hooks, self.debug_mode)
                for expr in node.exprs[:-1]:
                    ev.eval(expr)
                if not node.exprs:
                    return OPTION_NONE
                return ev.eval_tail(node.exprs[-1])
            return self.eval(node)
        except GeniaQuietBrokenPipe:
            raise
        except Exception as exc:
            diagnostics.note_span(exc, getattr(node, "span", None), self.env.source_units())
            raise

    def eval_call(self, node: IrCall, tail_position: bool) -> Any:
        """Evaluate a call: arguments left to right (spreads expanded), then the callee.

        A named callee resolves through `_resolve_identifier` (one autoload retry at
        the call's arity, reflective builtins bound to this scope); any other callee
        expression is evaluated. Returns the invocation result, or a tail call
        marker when `tail_position` is set. Raises NameError for an unbound callee.
        """
        args: list[Any] = []
        for arg_node in node.args:
            if isinstance(arg_node, IrSpread):
                value = self.eval(arg_node.expr)
                if not isinstance(value, list):
                    raise TypeError("Cannot spread non-list into function arguments")
                args.extend(value)
            else:
                args.append(self.eval(arg_node))

        if isinstance(node.fn, IrVar):
            fn = self._resolve_named(node.fn, len(args))
        else:
            fn = self.eval(node.fn)

        result = self.invoke_callable(fn, args, tail_position=tail_position, callee_node=node.fn)
        if tail_position and isinstance(result, TailCall) and result.span is None:
            result.span = node.span
            result.span_env = self.env
        return result

    def _pipeline_stage_name(self, node: IrNode) -> str | None:
        if isinstance(node, IrShellStage):
            return f"$({node.command})"
        if isinstance(node, IrVar):
            return node.name
        if isinstance(node, IrCall) and isinstance(node.fn, IrVar):
            return node.fn.name
        return None

    def _render_pipeline_stage(self, node: IrNode) -> str:
        """Render a pipeline stage's expression as source-like text for a stage error message."""
        if isinstance(node, IrVar):
            return node.name
        if isinstance(node, IrLiteral):
            value = node.value
            if isinstance(value, dict):
                value = numeric_literal_runtime_value(value)
            return format_debug(value)
        if isinstance(node, IrOptionSome):
            return f"some({self._render_pipeline_stage(node.value)})"
        if isinstance(node, IrOptionNone):
            if node.reason is None:
                return "none"
            reason_text = self._render_pipeline_stage(node.reason)
            if node.context is None:
                return f"none({reason_text})"
            return f"none({reason_text}, {self._render_pipeline_stage(node.context)})"
        if isinstance(node, IrList):
            item_texts: list[str] = []
            for item in node.items:
                if isinstance(item, IrSpread):
                    item_texts.append(f"..{self._render_pipeline_stage(item.expr)}")
                else:
                    item_texts.append(self._render_pipeline_stage(item))
            return f"[{', '.join(item_texts)}]"
        if isinstance(node, IrMap):
            entry_texts = [
                f"{key}: {self._render_pipeline_stage(value)}"
                for key, value in node.items
            ]
            return f"{{{', '.join(entry_texts)}}}"
        if isinstance(node, IrUnary):
            op = "-" if node.op == "MINUS" else "!"
            return f"{op}{self._render_pipeline_stage(node.expr)}"
        if isinstance(node, IrBinary):
            op_map = {
                "PLUS": "+",
                "MINUS": "-",
                "STAR": "*",
                "SLASH": "/",
                "PERCENT": "%",
                "LT": "<",
                "LE": "<=",
                "GT": ">",
                "GE": ">=",
                "EQEQ": "==",
                "NE": "!=",
                "AND": "&&",
                "OR": "||",
                "PIPE_FWD": "|>",
            }
            op = op_map.get(node.op, node.op)
            return f"{self._render_pipeline_stage(node.left)} {op} {self._render_pipeline_stage(node.right)}"
        if isinstance(node, IrCall):
            fn_text = self._render_pipeline_stage(node.fn)
            arg_texts: list[str] = []
            for arg in node.args:
                if isinstance(arg, IrSpread):
                    arg_texts.append(f"..{self._render_pipeline_stage(arg.expr)}")
                else:
                    arg_texts.append(self._render_pipeline_stage(arg))
            return f"{fn_text}({', '.join(arg_texts)})"
        if isinstance(node, IrBlock):
            return "{ ... }"
        if isinstance(node, IrLambda):
            params = ", ".join(node.params)
            if node.rest_param is not None:
                params = f"{params}, ..{node.rest_param}" if params else f"..{node.rest_param}"
            return f"({params}) -> ..."
        if isinstance(node, IrQuote):
            return "quote(...)"
        if isinstance(node, IrQuasiQuote):
            return "quasiquote(...)"
        if isinstance(node, IrShellStage):
            return f"$({node.command})"
        if isinstance(node, IrPipeline):
            stage_text = " |> ".join(self._render_pipeline_stage(stage) for stage in node.stages)
            return f"{self._render_pipeline_stage(node.source)} |> {stage_text}"
        return node.__class__.__name__

    def _pipeline_stage_mode(self, node: IrNode, stage_input: Any) -> str:
        stage_name = self._pipeline_stage_name(node)
        if stage_name == "lines" or (stage_name == "collect" and isinstance(stage_input, GeniaFlow)):
            return "Explicit bridge mode"
        if isinstance(stage_input, GeniaFlow):
            return "Flow mode"
        return "Value mode"

    def _format_pipeline_stage_span(self, node: IrNode) -> str | None:
        span = getattr(node, "span", None)
        if span is None:
            return None
        return f"{span.filename}:{span.line}"

    def _wrap_pipeline_stage_error(self, exc: Exception, stage_index: int, node: IrNode, stage_input: Any) -> Exception:
        """Keep preserved diagnostics; otherwise add stage text and rebuild the error.

        An unreadable preservation marker is treated as absent. Inspect the
        actual exception type without invoking its attribute hooks.
        """
        # A host or library stage fails without a user-source frame of its own: the stage is
        # the user-source node that led into it (C§5.1). Recorded before the preservation
        # checks, so a preserved error gets it too; an inner user-source span still wins.
        diagnostics.note_span(exc, getattr(node, "span", None), self.env.source_units())
        try:
            if getattr(exc, "_genia_preserve_pipeline_error", False):
                return exc
        except Exception:  # noqa: BLE001 - host exception attributes may be unreadable
            pass
        exc_type = type(exc)
        message = str(exc)
        if message.startswith("pipeline stage ") and " failed in " in message:
            return exc
        if issubclass(exc_type, ValueError) and message.startswith("python.json/loads invalid JSON:"):
            return exc
        stage_text = self._render_pipeline_stage(node)
        mode_text = self._pipeline_stage_mode(node, stage_input)
        span_text = self._format_pipeline_stage_span(node)
        rendered = f"pipeline stage {stage_index + 1} failed in {mode_text} at {stage_text}"
        if span_text is not None:
            rendered += f" [{span_text}]"
        input_type = _runtime_type_name(stage_input)
        if isinstance(stage_input, GeniaOptionSome):
            rendered += f": pipeline value was {input_type} (auto-unwrapped)"
        elif isinstance(stage_input, (GeniaOptionNone, GeniaOptionErr)):
            rendered += f": pipeline value was {input_type}"
        else:
            rendered += f": stage received {input_type}"
        if message:
            rendered += f"; {message}"
        try:
            wrapped = exc_type(rendered)
        except Exception:  # pragma: no cover - defensive fallback
            wrapped = RuntimeError(rendered)
        # R33 (C§4.5, design §4.3): the stage failure's code and params, and the stage's span.
        # The `-p` wrapper's own `_pipe_run` step (the synthetic suffix, which is not user
        # source) is shown as `run`, the name the CLI help gives it (DF1). A `_pipe_run` the
        # user wrote keeps its spelling, matching the message.
        units = self.env.source_units()
        if stage_text == "_pipe_run" and diagnostics.is_pipe_wrapper_suffix(getattr(node, "span", None), units):
            stage_text = "run"
        diagnostics.tag(
            wrapped, "genia.pipeline.stage_failed",
            stage=stage_index + 1,
            mode=mode_text[: -len(" mode")] if mode_text.endswith(" mode") else mode_text,
            stage_text=stage_text,
            received=diagnostics.genia_type_name(stage_input),
        )
        diagnostics.note_span(wrapped, getattr(node, "span", None), units)
        return wrapped

    def eval_pipeline(self, node: IrPipeline, tail_position: bool) -> Any:
        """Apply stages in order, chaining new wrappers and keeping preserved errors intact.

        A final stage in tail position may come back as a deferred `TailCall`. Its
        failure happens later, so the call carries what is needed to report this stage,
        unless a stage inside it already does.
        """
        stage_value = self.eval(node.source)
        for index, stage in enumerate(node.stages):
            if is_none(stage_value) or is_err(stage_value):
                return stage_value
            try:
                result = self.eval_pipeline_stage(
                    stage,
                    stage_value,
                    tail_position=tail_position and index == len(node.stages) - 1,
                )
            except GeniaQuietBrokenPipe:
                raise
            except Exception as exc:  # noqa: BLE001
                wrapped = self._wrap_pipeline_stage_error(exc, index, stage, stage_value)
                if wrapped is exc:
                    raise
                raise wrapped from exc
            if isinstance(result, TailCall) and result.stage_error is None:
                result.stage_error = partial(self._deferred_stage_error, index, stage, stage_value)
                if result.span is None:
                    # R33 (C§5.1 row 3): a failure after this stage returned reports the stage.
                    result.span = getattr(stage, "span", None)
                    result.span_env = self.env
            stage_value = result
        return stage_value

    def _deferred_stage_error(self, index: int, stage: IrNode, stage_input: Any, exc: Exception) -> Exception:
        """Return `exc` with this stage's text, or `exc` itself when it must stay as it is."""
        if issubclass(type(exc), GeniaQuietBrokenPipe):
            return exc
        return self._wrap_pipeline_stage_error(exc, index, stage, stage_input)

    def eval_pipeline_stage(self, node: IrNode, stage_value: Any, *, tail_position: bool) -> Any:
        """Apply one pipeline stage to `stage_value` and return the stage result.

        Shell stages run through the shell evaluator; call and bare-name stages
        resolve their callee with `_resolve_identifier` (autoload at arity + 1),
        so reflective builtins bind to this scope; other stages evaluate to a callable.
        """
        if isinstance(node, IrShellStage):
            return self._eval_shell_stage(node, stage_value)

        def invoke_with_pipeline_option_lifting(fn: Any, base_args: list[Any], callee_node: IrNode) -> Any:
            """Call stage `fn` with `base_args` plus the piped value, lifting over `some(...)`.

            When the piped value is `some(x)` and `fn` does not explicitly handle
            Some at that arity, `fn` is called with `x` outside tail position and
            its result is classified: Option/Outcome and Flow results are returned
            unchanged; any other value is rewrapped as `some(result, context)`
            with the input's context. Otherwise `fn` receives the piped value
            itself and the call keeps the enclosing stage's tail position, so it
            may return a deferred tail call for the trampoline. Synchronous
            invocation errors escape this helper; `eval_pipeline` adds stage
            diagnostics except for explicitly preserved errors. A deferred call's
            failures occur later, in the trampoline.
            """
            if (
                isinstance(stage_value, GeniaOptionSome)
                and not _callable_explicitly_handles_some(fn, len(base_args) + 1, callee_node)
            ):
                # A lifted stage is never in tail position: its result is
                # classified and rewrapped below, so a deferred tail call
                # would leak into the Some (issue #1353).
                result = self.invoke_callable(
                    fn,
                    [*base_args, stage_value.value],
                    tail_position=False,
                    callee_node=callee_node,
                )
                if isinstance(result, (GeniaOptionSome, GeniaOptionNone, GeniaOptionErr)):
                    return result
                if isinstance(result, GeniaFlow):
                    return result
                return GeniaOptionSome(result, stage_value.context)
            return self.invoke_callable(
                fn,
                [*base_args, stage_value],
                tail_position=tail_position,
                callee_node=callee_node,
            )

        if isinstance(node, IrCall):
            args: list[Any] = []
            for arg_node in node.args:
                if isinstance(arg_node, IrSpread):
                    value = self.eval(arg_node.expr)
                    if not isinstance(value, list):
                        raise TypeError("Cannot spread non-list into function arguments")
                    args.extend(value)
                else:
                    args.append(self.eval(arg_node))

            if isinstance(node.fn, IrVar):
                fn = self._resolve_named(node.fn, len(args) + 1)
            else:
                fn = self.eval(node.fn)

            return invoke_with_pipeline_option_lifting(fn, args, node.fn)

        if isinstance(node, IrVar):
            fn_value = self._resolve_named(node, 1)
        else:
            fn_value = self.eval(node)
        return invoke_with_pipeline_option_lifting(fn_value, [], node)

    def _shell_stage_input_to_bytes(self, value: Any) -> bytes:
        if isinstance(value, str):
            return value.encode("utf-8")
        if isinstance(value, bool):
            return format_display(value).encode("utf-8")
        if isinstance(value, (int, float, GeniaDecimal)):
            return format_display(value).encode("utf-8")
        if isinstance(value, list):
            return "\n".join(format_display(item) for item in value).encode("utf-8")
        if isinstance(value, GeniaFlow):
            items = value.consume()
            return "\n".join(format_display(item) for item in items).encode("utf-8")
        raise TypeError(f"shell stage: cannot convert {type(value).__name__} to stdin bytes")

    def _eval_shell_stage(self, node: IrShellStage, stage_value: Any) -> Any:
        # Option lifting: unwrap some, propagate none
        unwrapped = stage_value
        was_some = False
        if isinstance(stage_value, GeniaOptionNone):
            return stage_value
        if isinstance(stage_value, GeniaOptionSome):
            unwrapped = stage_value.value
            was_some = True

        stdin_bytes = self._shell_stage_input_to_bytes(unwrapped)
        try:
            result = subprocess.run(
                node.command,
                shell=True,
                input=stdin_bytes,
                capture_output=True,
            )
        except Exception as exc:
            raise RuntimeError(f"shell stage: failed to execute: {node.command}") from exc

        if result.returncode != 0:
            raise RuntimeError(
                f"shell stage: command failed (exit {result.returncode}): {node.command}"
            )

        stdout_text = result.stdout.decode("utf-8", errors="replace")
        if stdout_text.endswith("\n"):
            stdout_text = stdout_text[:-1]

        if stdout_text == "":
            out: Any = make_none("empty-shell-output")
        else:
            out = stdout_text

        if was_some and not isinstance(out, (GeniaOptionSome, GeniaOptionNone, GeniaOptionErr)):
            out = GeniaOptionSome(out, stage_value.context)
        return out

    def _resolve_named(self, var: IrVar, autoload_arity: int) -> Any:
        """Resolve a callee written as a name; a failure records the name's span (C§4.3).

        The call itself is never evaluated through `eval`, so without this the span hook would
        see the call, not the name reference (R33 design §4.2).
        """
        try:
            return self._resolve_identifier(var.name, autoload_arity)
        except GeniaQuietBrokenPipe:
            raise
        except Exception as exc:
            diagnostics.note_span(exc, var.span, self.env.source_units())
            raise

    def _resolve_identifier(self, name: str, autoload_arity: int) -> Any:
        """Resolve identifier `name` in the evaluating scope, retrying one autoload.

        The single identifier-resolution path for variable reads, call targets and
        pipeline stages. A marked reflective runtime builtin (`doc`/`meta`/`help`) is
        returned bound to the evaluating scope (F2/P2-D, contract 16.2); any other
        value, including a user rebinding of those names or an already-bound
        callable, is returned unchanged. Host `Env.get` is deliberately unbound.
        Raises NameError when the name is unbound and not autoloadable.
        """
        try:
            value = self.env.get(name)
        except NameError:
            if not self.env.try_autoload(name, autoload_arity):
                raise
            value = self.env.get(name)
        if type(value) is FunctionType:
            binder = getattr(value, Env.SCOPE_BINDER_ATTR, None)
            if binder is not None:
                return self.env.scope_bound(value, binder)
        return value

    def invoke_callable(
        self,
        fn: Any,
        args: list[Any],
        *,
        tail_position: bool,
        callee_node: IrNode | None = None,
        skip_none_propagation: bool = False,
    ) -> Any:
        def _autoload(name: str, arity: int) -> Any:
            if self.env.try_autoload(name, arity):
                return self.env.get(name)
            return None

        return _invoke_callable(
            fn,
            args,
            tail_position=tail_position,
            callee_node=callee_node,
            skip_none_propagation=skip_none_propagation,
            autoload_resolver=_autoload,
        )

    def is_matcher_callable(self, value: Any) -> bool:
        return isinstance(value, (GeniaNamedPattern, GeniaFunctionGroup, GeniaMap, str)) or callable(value)

    def ensure_matcher(self, value: Any, diagnostic: str) -> Any:
        if self.is_matcher_callable(value):
            if isinstance(value, GeniaNamedPattern):
                return value.matcher
            return value
        raise TypeError(f"{diagnostic}, received {_runtime_type_name(value)}")

    def ensure_outcome(self, value: Any, diagnostic: str) -> Any:
        if isinstance(value, (GeniaOptionSome, GeniaOptionNone, GeniaOptionErr)):
            return value
        raise TypeError(f"{diagnostic}, received {_runtime_type_name(value)}")

    def call_matcher(self, matcher: Any, value: Any, operator_name: str) -> Any:
        result = self.invoke_callable(
            matcher,
            [value],
            tail_position=False,
            skip_none_propagation=True,
        )
        if operator_name in {"@?", "@!"}:
            diagnostic = f"matcher used with {operator_name} must return Outcome"
        else:
            diagnostic = "matcher composed with & must return Outcome"
        return self.ensure_outcome(result, diagnostic)

    def apply_matcher_check(self, value: Any, matcher_candidate: Any) -> Any:
        matcher = self.ensure_matcher(matcher_candidate, "@? expected matcher function")
        outcome = self.call_matcher(matcher, value, "@?")
        if isinstance(outcome, GeniaOptionSome):
            return GeniaOptionSome(value)
        return outcome

    def apply_matcher_assert(self, value: Any, matcher_candidate: Any) -> Any:
        outcome = self.call_matcher(
            self.ensure_matcher(matcher_candidate, "@! expected matcher function"),
            value,
            "@!",
        )
        if isinstance(outcome, GeniaOptionSome):
            return value
        if isinstance(outcome, GeniaOptionErr):
            raise RuntimeError(f"@! assertion failed: matcher returned err: {format_display(outcome.reason)}")
        raise RuntimeError(f"@! assertion failed: matcher returned none: {format_display(outcome.reason)}")

    def compose_matchers(self, left_candidate: Any, right_candidate: Any) -> Any:
        left = self.ensure_matcher(left_candidate, "& expected matcher function on left")
        right = self.ensure_matcher(right_candidate, "& expected matcher function on right")
        return _ComposedMatcher(self, left, right)

    def _find_open_contribution_unit(self, module_value: ModuleValue, interface_key: tuple[str, str]) -> Optional["GeniaOpenContributionUnit"]:
        """R20: the contribution unit in `module_value`'s contribution table
        targeting exactly `interface_key`, or None. Lookup is by portable
        interface key, never by an import alias or a binding name (contract
        §2.1, §4.2)."""
        return module_value.contributions.get(interface_key)

    def match_pattern(self, pattern: IrPattern, args: tuple[Any, ...]) -> Optional[dict[str, Any]]:
        return match_pattern(pattern, args, named_pattern_resolver=self.resolve_named_pattern)

    def match_lambda_pattern(self, pattern: IrPattern, args: tuple[Any, ...]) -> Optional[dict[str, Any]]:
        return match_lambda_pattern(pattern, args, named_pattern_resolver=self.resolve_named_pattern)

    def match_pattern_atom(self, pattern: IrPattern, arg: Any) -> Optional[dict[str, Any]]:
        return match_pattern_atom(pattern, arg, named_pattern_resolver=self.resolve_named_pattern)

    def resolve_named_pattern(self, name: str, value: Any) -> Any:
        try:
            candidate = self.env.get(name)
        except NameError as exc:
            raise RuntimeError(f"unknown named pattern {name}") from exc
        if not isinstance(candidate, GeniaNamedPattern):
            raise RuntimeError(f"{name} is not a named pattern")
        return self.invoke_callable(
            candidate.matcher,
            [value],
            tail_position=False,
            skip_none_propagation=True,
        )

    def eval(self, node: IrNode) -> Any:
        """Evaluate `node`; a failure records the innermost user-source span (R33 design §3.4)."""
        if self.debug_mode:
            self.debug_hooks.before_node(node, self.env)
        try:
            result = self._eval_impl(node)
        except GeniaQuietBrokenPipe:
            raise
        except Exception as exc:
            # R33 (design §3.4): the innermost user-source node records its span.
            diagnostics.note_span(exc, getattr(node, "span", None), self.env.source_units())
            raise
        if self.debug_mode:
            self.debug_hooks.after_node(node, self.env, result)
        return result

    def _eval_impl(self, node: IrNode) -> Any:
        """Evaluate one Core IR node and return its value (the dispatcher behind `eval`).

        Handles every node kind, including R20 `open`/`extend`/`use`
        declarations, by `isinstance` dispatch in order. Tail-position calls
        may return a `TailCall` for the caller's trampoline. Unknown nodes and
        language errors raise; there is no recovery here.
        """
        if isinstance(node, (IrImmutableBind, IrClosedFuncDef, IrPatternFuncDef)):
            from .ir import assert_portable_core_ir
            assert_portable_core_ir([node])
            if isinstance(node, IrPatternFuncDef):
                return self._eval_function_declaration(node)
            if isinstance(node, IrClosedFuncDef):
                return self._eval_closed_declaration(node)
            return self._eval_immutable_bind(node)
        if isinstance(node, IrShellStage):
            span = node.span
            raise syntax_invalid(
                "shell stage $(...) is only valid as a pipeline stage",
                span.start_pos if span is not None else -1, span.end_pos if span is not None else -1)
        if isinstance(node, IrExprStmt):
            return self.eval(node.expr)
        if isinstance(node, IrLiteral):
            if isinstance(node.value, dict):
                return numeric_literal_runtime_value(node.value)
            return node.value
        if isinstance(node, IrOptionNone):
            reason = self.eval(node.reason) if node.reason is not None else None
            context = self.eval(node.context) if node.context is not None else None
            return make_none(reason, context)
        if isinstance(node, IrOptionSome):
            return GeniaOptionSome(self.eval(node.value))
        if isinstance(node, IrList):
            result: list[Any] = []
            for item in node.items:
                if isinstance(item, IrSpread):
                    value = self.eval(item.expr)
                    if not isinstance(value, list):
                        raise TypeError("Cannot spread non-list")
                    result.extend(value)
                else:
                    result.append(self.eval(item))
            return result
        if isinstance(node, IrMap):
            result = GeniaMap()
            for key, value_node in node.items:
                result = result.put(key, self.eval(value_node))
            return result
        if isinstance(node, IrQuote):
            return quote_node(node.expr)
        if isinstance(node, IrQuasiQuote):
            return quasiquote_node(node.expr, self.env, self.debug_hooks, self.debug_mode)
        if isinstance(node, IrDelay):
            return GeniaPromise(node.expr, self.env, self.debug_hooks, self.debug_mode)
        if isinstance(node, IrUnquote):
            raise RuntimeError("unquote(...) is only valid inside quasiquote")
        if isinstance(node, IrUnquoteSplicing):
            raise RuntimeError("unquote_splicing(...) is only valid inside quasiquote")
        if isinstance(node, IrVar):
            return self._resolve_identifier(node.name, 0)
        if isinstance(node, IrUnary):
            value = self.eval(node.expr)
            if is_none(value):
                return value
            if node.op == "MINUS":
                try:
                    return -value
                except TypeError:
                    return make_none("type-error", GeniaMap().put("source", "unary-minus").put("received", _runtime_type_name(value)))
            if node.op == "BANG":
                return not truthy(value)
            raise RuntimeError(f"Unknown unary operator {node.op}")
        if isinstance(node, IrPipeline):
            return self.eval_pipeline(node, tail_position=False)
        if isinstance(node, IrBinary):
            return self.eval_binary(node)
        if isinstance(node, IrCall):
            return self.eval_call(node, tail_position=False)

        if isinstance(node, IrBlock):
            local = Env(self.env)
            result = OPTION_NONE
            ev = Evaluator(local, self.debug_hooks, self.debug_mode)
            for expr in node.exprs:
                result = ev.eval(expr)
            return result
        if isinstance(node, IrLambda):
            params = node.params
            rest_param = node.rest_param
            pattern = node.pattern
            body = node.body
            closure = self.env
            internal_access = self.env.internal_access

            def fn(*args):
                """Run the lambda; a plain-lambda arity miss is tagged `genia.match.no_case` (R14)."""
                frame = Env(closure, internal_access=internal_access)
                if pattern is None:
                    if rest_param is None:
                        if len(args) != len(params):
                            raise diagnostics.tag(
                                TypeError(f"lambda expected {len(params)} args, got {len(args)}"),
                                "genia.match.no_case", arity=len(args),
                                expected_arity=len(params), at_least=False,
                            )
                    elif len(args) < len(params):
                        raise diagnostics.tag(
                            TypeError(f"lambda expected at least {len(params)} args, got {len(args)}"),
                            "genia.match.no_case", arity=len(args),
                            expected_arity=len(params), at_least=True,
                        )
                    for p, a in zip(params, args):
                        frame.set(p, a)
                    if rest_param is not None:
                        frame.set(rest_param, list(args[len(params):]))
                else:
                    match_env = Evaluator(closure, self.debug_hooks, self.debug_mode).match_lambda_pattern(pattern, args)
                    if match_env is None:
                        raise _no_case_error(
                            lambda rendered: f"No matching case for arguments {rendered}",
                            function=None, args=args,
                        )
                    for name, value in match_env.items():
                        frame.set(name, value)
                return Evaluator(frame, self.debug_hooks, self.debug_mode).eval(body)

            fn.__genia_body__ = body
            if pattern is not None:
                fn.__genia_pattern__ = pattern
            return fn

        if isinstance(node, IrAssign):
            self.env.check_assign_target(node.name)
            value = self.eval(node.expr)
            self.env.assign(node.name, value)
            if node.annotations:
                metadata = self.eval_annotations(
                    node.annotations,
                    target_name=node.name,
                    target_kind="assignment",
                )
                self._reject_route_metadata_replacement(node.name, metadata)
                self._reject_server_metadata_replacement(node.name, metadata)
                self._reject_cors_metadata_replacement(node.name, metadata)
                self._reject_http_annotation_metadata_replacement(node.name, metadata)
                self.env.merge_binding_metadata(node.name, metadata)
            return value

        if isinstance(node, IrFuncDef):
            return self._eval_function_declaration(node)
        if isinstance(node, IrNamedPatternDef):
            matcher = GeniaFunction(
                node.name,
                [node.param],
                None,
                None,
                node.body,
                self.env,
                span=node.span,
                debug_hooks=self.debug_hooks,
                debug_mode=self.debug_mode,
                internal_access=self.env.internal_access,
            )
            value = GeniaNamedPattern(node.name, matcher)
            self.env.set(node.name, value)
            if node.annotations:
                metadata = self.eval_annotations(
                    node.annotations,
                    target_name=node.name,
                    target_kind="named_pattern",
                )
                self._reject_route_metadata_replacement(node.name, metadata)
                self._reject_http_annotation_metadata_replacement(node.name, metadata)
                self.env.merge_binding_metadata(node.name, metadata)
            return value
        if isinstance(node, IrImport):
            self.env.check_rebind_target(node.alias)
            requester = node.span.filename if node.span is not None else None
            module_value = self.env.load_module(node.module_name, requester)
            self.env.set(node.alias, module_value)
            return module_value
        if isinstance(node, IrOpenFuncDef):
            self.env.check_rebind_target(node.name)
            home = self.env.binding_scope(node.name)
            if node.name in home.values:
                held = home.values[node.name]
                if isinstance(held, (GeniaOpenFunction, GeniaLinkedOpenFunction)):
                    existing = "open interface"
                elif isinstance(held, GeniaFunctionGroup):
                    existing = "ordinary function"
                else:
                    existing = "non-function value"
                raise OpenFunctionRedeclarationError((self.env.module_identity(), node.name), existing)
            # Contract 7.2.1: evaluate interface metadata once, before the
            # interface exists, so a failing annotation leaves nothing bound.
            interface_metadata = (
                self.eval_annotations(node.annotations, target_name=node.name, target_kind="open_function")
                if node.annotations
                else GeniaMap()
            )
            clauses = [
                OpenClauseRecord(clause.pattern, clause.guard, clause.result, self.env, clause.span)
                for clause in node.clauses
            ]
            open_fn = GeniaOpenFunction(
                node.name,
                self.env.module_identity(),
                clauses,
                docstring=node.docstring,
                metadata=interface_metadata,
                span=node.span,
            )
            self.env.set(node.name, open_fn, assignable=True)
            return open_fn
        if isinstance(node, IrOpenContribution):
            try:
                target_module = self.env.get(node.target_module_alias)
            except NameError as exc:
                diagnostics.note_span(exc, node.target_span, self.env.source_units())
                raise
            if not isinstance(target_module, ModuleValue):
                raise OpenFunctionTargetNotOpenError(node.target_module_alias)
            target = target_module.get_export(node.target_name)
            if isinstance(target, GeniaClosedFunction):
                target._check_use()
            from genia.ordinary_completion import completion_for
            projection = completion_for(target_module, target)
            if not isinstance(target, GeniaOpenFunction) and projection is None:
                raise OpenFunctionTargetNotOpenError(f"{node.target_module_alias}.{node.target_name}")
            clauses = [
                OpenClauseRecord(clause.pattern, clause.guard, clause.result, self.env, clause.span)
                for clause in node.clauses
            ]
            if projection is not None:
                return self.env.add_ordinary_contribution(target, projection.provenance, clauses)
            existing = self.env.open_contributions.get(target.interface_key)
            if existing is not None:
                clauses = [*existing.clauses, *clauses]
            unit = GeniaOpenContributionUnit(target.interface_key, self.env.module_identity(), clauses)
            self.env.open_contributions[target.interface_key] = unit
            return unit
        if isinstance(node, IrOpenUse):
            self.env.check_rebind_target(node.local_name)
            try:
                base_module = self.env.get(node.target_module_alias)
            except NameError as exc:
                diagnostics.note_span(exc, node.target_span, self.env.source_units())
                raise
            if not isinstance(base_module, ModuleValue):
                raise OpenFunctionTargetNotOpenError(node.target_module_alias)
            base = base_module.get_export(node.target_name)
            if isinstance(base, GeniaClosedFunction):
                base._check_use()
            from genia.ordinary_completion import completion_for
            from genia.function_linking import FrozenOrdinaryBase, link_view
            projection = completion_for(base_module, base)
            if projection is not None:
                base = FrozenOrdinaryBase.from_projection(projection)
            elif not isinstance(base, GeniaOpenFunction):
                raise OpenFunctionTargetNotOpenError(f"{node.target_module_alias}.{node.target_name}")
            seen_unit_module_ids: set[str] = set()
            units: list[GeniaOpenContributionUnit] = []
            for index, contrib_alias in enumerate(node.contribution_module_aliases):
                try:
                    contrib_module = self.env.get(contrib_alias)
                except NameError as exc:
                    if index < len(node.contribution_spans):
                        diagnostics.note_span(
                            exc, node.contribution_spans[index], self.env.source_units())
                    raise
                if not isinstance(contrib_module, ModuleValue):
                    raise OpenFunctionIncompatibleContributionError(base.interface_key, contrib_alias)
                if isinstance(base, FrozenOrdinaryBase):
                    unit = next((candidate for candidate in contrib_module._ordinary_contributions
                                 if candidate.target is base.group), None)
                else:
                    unit = self._find_open_contribution_unit(contrib_module, base.interface_key)
                if unit is None:
                    raise OpenFunctionIncompatibleContributionError(base.interface_key, contrib_module.name)
                if unit.declaring_module_id in seen_unit_module_ids:
                    raise OpenFunctionDuplicateSelectionError(base.interface_key, unit.declaring_module_id)
                seen_unit_module_ids.add(unit.declaring_module_id)
                units.append(unit)
            linked = link_view(base, units)
            self.env.publish_view(node.local_name, linked)
            return linked
        if isinstance(node, IrCase):
            raise RuntimeError("Standalone case expressions are only valid as function bodies or final block expressions")
        if isinstance(node, IrListTraversalLoop):
            raise RuntimeError("Optimized list traversal nodes are only valid as function bodies")
        raise RuntimeError(f"Unknown node: {node!r}")

    def _eval_function_declaration(self, node: "IrFuncDef | IrPatternFuncDef") -> GeniaFunction:
        """Declare one ordinary function clause (identifier or pattern/guard header) in this scope.

        The clause is installed through `Env.define_function` (ordered record in the
        shared group, ownership and duplicate checks included) before its annotations
        run; annotation failures leave the installed clause and the prior metadata.
        """
        self._reject_route_metadata_rebinding(node.name, node.annotations)
        self._reject_http_annotation_metadata_rebinding(node.name, node.annotations)
        if sum(annotation.name == "route" for annotation in node.annotations) > 1:
            raise TypeError(f"duplicate @route annotation on {node.name}")
        if isinstance(node, IrPatternFuncDef):
            items = node.pattern.items
            rest = None
            if items and isinstance(items[-1], IrPatRest):
                rest = items[-1].name or ""
            fn = GeniaFunction(
                node.name,
                [],
                rest,
                None,
                node.body,
                self.env,
                span=node.span,
                debug_hooks=self.debug_hooks,
                debug_mode=self.debug_mode,
                internal_access=self.env.internal_access,
                pattern=node.pattern,
                guard=node.guard,
            )
        else:
            fn = GeniaFunction(
                node.name,
                node.params,
                node.rest_param,
                node.docstring,
                node.body,
                self.env,
                span=node.span,
                debug_hooks=self.debug_hooks,
                debug_mode=self.debug_mode,
                internal_access=self.env.internal_access,
            )
        self.env.define_function(fn)
        if node.annotations:
            metadata = self.eval_annotations(
                node.annotations,
                target_name=node.name,
                target_kind="function",
            )
            self._reject_route_metadata_replacement(node.name, metadata)
            self._reject_http_annotation_metadata_replacement(node.name, metadata)
            self.env.merge_binding_metadata(node.name, metadata)
        return fn

    # Annotation names a closed group may carry (design 5.1). Names are static in Core IR,
    # so the scan below runs no user code and gives direct IR callers the source rejection.
    _CLOSED_PERMITTED_ANNOTATIONS = frozenset({"doc", "meta", "since", "deprecated", "category", "test"})

    def _eval_closed_declaration(self, node: IrClosedFuncDef) -> GeniaClosedFunction:
        """Evaluate one closed group (Slice E design 4, T1-T7); T0 already ran in `_eval_impl`.

        T1 checks the name, T2 scans annotation names of the whole group in source order, and
        T3 builds the callable, its guarded records, descriptor and self frame privately; none of
        them evaluates user code. T4-T7 belong to the private `_run_publication` driver, which
        evaluates annotations in the self frame inside the admission window, publishes with one
        linearization point or fails the callable, and releases every provisional reservation.
        The value is the committed callable, never a clause record; effects of annotations are
        never rolled back.
        """
        name = node.name
        self.env._check_declaration(name)
        for declaration in node.declarations:
            for annotation in declaration.annotations:
                if annotation.name not in self._CLOSED_PERMITTED_ANNOTATIONS:
                    raise RuntimeError(
                        f"closed-function-annotation-not-permitted: @{annotation.name} "
                        f"is not permitted on closed function {name}"
                    )
        records = [self._closed_clause_record(declaration) for declaration in node.declarations]
        group = GeniaClosedFunction._with_self_frame(name, records, self.env)
        transaction = _PublicationTransaction(group)

        def evaluate_annotations(frame: Env) -> GeniaMap:
            """Fold each clause's permitted annotations, in group order, in the self frame."""
            inner = Evaluator(frame, debug_hooks=self.debug_hooks, debug_mode=self.debug_mode)
            metadata = GeniaMap()
            for declaration in node.declarations:
                if declaration.annotations:
                    metadata = _merge_metadata_maps(
                        metadata,
                        inner.eval_annotations(
                            declaration.annotations, target_name=name, target_kind="function",
                        ),
                    )
            return metadata

        return _run_publication(transaction, evaluate_annotations)

    def _closed_clause_record(self, node: "IrFuncDef | IrPatternFuncDef") -> GeniaFunction:
        """Build one clause record of a closed group; the self-frame builder re-closes it."""
        if isinstance(node, IrPatternFuncDef):
            items = node.pattern.items
            rest = None
            if items and isinstance(items[-1], IrPatRest):
                rest = items[-1].name or ""
            return GeniaFunction(
                node.name, [], rest, None, node.body, self.env, span=node.span,
                debug_hooks=self.debug_hooks, debug_mode=self.debug_mode,
                internal_access=self.env.internal_access, pattern=node.pattern, guard=node.guard,
            )
        return GeniaFunction(
            node.name, node.params, node.rest_param, node.docstring, node.body, self.env,
            span=node.span, debug_hooks=self.debug_hooks, debug_mode=self.debug_mode,
            internal_access=self.env.internal_access,
        )

    def _eval_immutable_bind(self, node: IrImmutableBind) -> Any:
        """Declare a fresh immutable binding in the current lexical scope (Model B Slice B).

        Preparation (collision and runtime-reserved-name checks) runs before the
        initializer, so a known-invalid target causes none of its effects. The
        initializer runs once; commit revalidates because it may have changed the
        scope, and never rolls back effects already performed. Annotations attach
        only to the committed declaration, after commit, like ordinary assignment.
        """
        ticket = self.env.prepare_immutable_declaration(node.name)
        value = self.eval(node.expr)
        self.env.commit_immutable_declaration(ticket, value)
        if node.annotations:
            metadata = self.eval_annotations(
                node.annotations,
                target_name=node.name,
                target_kind="assignment",
            )
            self._reject_route_metadata_replacement(node.name, metadata)
            self._reject_server_metadata_replacement(node.name, metadata)
            self._reject_cors_metadata_replacement(node.name, metadata)
            self._reject_http_annotation_metadata_replacement(node.name, metadata)
            self.env.merge_binding_metadata(node.name, metadata, declaration=ticket)
        return value

    def eval_binary(self, node: IrBinary) -> Any:
        left = self.eval(node.left)
        if node.op == "AT_CHECK":
            return self.apply_matcher_check(left, self.eval(node.right))
        if node.op == "AT_ASSERT":
            return self.apply_matcher_assert(left, self.eval(node.right))
        if node.op == "AMP":
            return self.compose_matchers(left, self.eval(node.right))
        if node.op in {"EQEQ", "NE"}:
            right = self.eval(node.right)
            # R18 (#791): both operators are decided by the one canonical Genia
            # equality relation. `!=` is exactly the negation of `==`, so the
            # two arms share a single call rather than two host operators.
            equal = genia_equal(left, right)
            match node.op:
                case "EQEQ":
                    return equal
                case "NE":
                    return not equal
        if is_none(left):
            return left
        if node.op == "AND":
            right = self.eval(node.right)
            if is_none(right):
                return right
            return left and right
        if node.op == "OR":
            right = self.eval(node.right)
            if is_none(right):
                return right
            return left or right
        if node.op == "SLASH" and node.named_access and isinstance(left, (GeniaMap, ModuleValue)):
            if isinstance(node.right, IrVar):
                key_name = node.right.name
                if isinstance(left, GeniaMap):
                    return left.get(key_name)
                return left.get_export(key_name)
            if isinstance(node.right, IrCall) and isinstance(node.right.fn, IrVar):
                key_name = node.right.fn.name
                if isinstance(left, GeniaMap):
                    callee = left.get(key_name)
                else:
                    callee = left.get_export(key_name)
                args: list[Any] = []
                for arg_node in node.right.args:
                    if isinstance(arg_node, IrSpread):
                        value = self.eval(arg_node.expr)
                        if not isinstance(value, list):
                            raise TypeError("Cannot spread non-list into function arguments")
                        args.extend(value)
                    else:
                        args.append(self.eval(arg_node))
                return self.invoke_callable(callee, args, tail_position=False, callee_node=node.right.fn)
            raise TypeError("named access requires a bare identifier on the right-hand side")
        try:
            right = self.eval(node.right)
        except NameError:
            if node.op == "SLASH" and node.named_access and isinstance(node.right, IrVar):
                raise TypeError("named access is only supported for map and module values") from None
            raise
        if is_none(right):
            return right
        match node.op:
            case "PLUS":
                if is_mixed_exact_and_float64(left, right):
                    return make_none("type-error", GeniaMap().put("source", "+").put("left", _runtime_type_name(left)).put("right", _runtime_type_name(right)))
                try:
                    return left + right
                except TypeError:
                    return make_none("type-error", GeniaMap().put("source", "+").put("left", _runtime_type_name(left)).put("right", _runtime_type_name(right)))
            case "MINUS":
                if is_mixed_exact_and_float64(left, right):
                    return make_none("type-error", GeniaMap().put("source", "-").put("left", _runtime_type_name(left)).put("right", _runtime_type_name(right)))
                try:
                    return left - right
                except TypeError:
                    return make_none("type-error", GeniaMap().put("source", "-").put("left", _runtime_type_name(left)).put("right", _runtime_type_name(right)))
            case "STAR":
                if is_mixed_exact_and_float64(left, right):
                    return make_none("type-error", GeniaMap().put("source", "*").put("left", _runtime_type_name(left)).put("right", _runtime_type_name(right)))
                try:
                    return left * right
                except TypeError:
                    return make_none("type-error", GeniaMap().put("source", "*").put("left", _runtime_type_name(left)).put("right", _runtime_type_name(right)))
            case "SLASH":
                if is_mixed_exact_and_float64(left, right):
                    return make_none("type-error", GeniaMap().put("source", "/").put("left", _runtime_type_name(left)).put("right", _runtime_type_name(right)))
                if is_exact_numeric(left) and is_exact_numeric(right):
                    return exact_divide(left, right)
                if isinstance(left, float) and isinstance(right, float) and right == 0.0:
                    raise ZeroDivisionError("float64 division by zero")
                try:
                    return left / right
                except TypeError:
                    return make_none("type-error", GeniaMap().put("source", "/").put("left", _runtime_type_name(left)).put("right", _runtime_type_name(right)))
            case "PERCENT":
                if is_mixed_exact_and_float64(left, right):
                    return make_none("type-error", GeniaMap().put("source", "%").put("left", _runtime_type_name(left)).put("right", _runtime_type_name(right)))
                if is_exact_numeric(left) and is_exact_numeric(right):
                    return exact_remainder(left, right)
                if isinstance(left, float) and isinstance(right, float) and right == 0.0:
                    raise ZeroDivisionError("float64 remainder by zero")
                try:
                    return left % right
                except TypeError:
                    return make_none("type-error", GeniaMap().put("source", "%").put("left", _runtime_type_name(left)).put("right", _runtime_type_name(right)))
            case "LT":
                try:
                    return left < right
                except TypeError:
                    return make_none("type-error", GeniaMap().put("source", "<").put("left", _runtime_type_name(left)).put("right", _runtime_type_name(right)))
            case "LE":
                try:
                    return left <= right
                except TypeError:
                    return make_none("type-error", GeniaMap().put("source", "<=").put("left", _runtime_type_name(left)).put("right", _runtime_type_name(right)))
            case "GT":
                try:
                    return left > right
                except TypeError:
                    return make_none("type-error", GeniaMap().put("source", ">").put("left", _runtime_type_name(left)).put("right", _runtime_type_name(right)))
            case "GE":
                try:
                    return left >= right
                except TypeError:
                    return make_none("type-error", GeniaMap().put("source", ">=").put("left", _runtime_type_name(left)).put("right", _runtime_type_name(right)))
            case _:
                raise RuntimeError(f"Unknown binary operator {node.op}")
