"""Surface AST node definitions for the Python reference host."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

SourceSpan = Any


class Node:
    pass


@dataclass
class Number(Node):
    value: int | float
    span: SourceSpan | None = None
    # R21 E21-1 numeric source classification (docs/design/
    # r21-numeric-source-portable-representation-contract.md sections 2-3).
    # Inert metadata for now; E21-2 consumes it when building the tagged
    # portable IrLiteral payload. `value` remains the pre-existing
    # evaluator-facing int/float and is unchanged by this classification.
    source_kind: str = "integer"
    digits: str | None = None
    coefficient: str | None = None
    exponent: str | None = None


@dataclass
class String(Node):
    value: str
    span: SourceSpan | None = None


@dataclass
class Boolean(Node):
    value: bool
    span: SourceSpan | None = None


@dataclass
class Nil(Node):
    span: SourceSpan | None = None


@dataclass
class NoneOption(Node):
    reason: Node | None = None
    context: Node | None = None
    span: SourceSpan | None = None


@dataclass
class SymbolLiteral(Node):
    name: str
    span: SourceSpan | None = None


@dataclass
class Var(Node):
    name: str
    span: SourceSpan | None = None


@dataclass
class Quote(Node):
    expr: Node
    span: SourceSpan | None = None


@dataclass
class Delay(Node):
    expr: Node
    span: SourceSpan | None = None


@dataclass
class QuasiQuote(Node):
    expr: Node
    span: SourceSpan | None = None


@dataclass
class Unquote(Node):
    expr: Node
    span: SourceSpan | None = None


@dataclass
class UnquoteSplicing(Node):
    expr: Node
    span: SourceSpan | None = None


@dataclass
class Unary(Node):
    op: str
    expr: Node
    span: SourceSpan | None = None


@dataclass
class Binary(Node):
    left: Node
    op: str
    right: Node
    named_access: bool = False
    span: SourceSpan | None = None


@dataclass
class Call(Node):
    fn: Node
    args: list[Node]
    span: SourceSpan | None = None


@dataclass
class ExprStmt(Node):
    expr: Node
    span: SourceSpan | None = None


@dataclass
class Block(Node):
    exprs: list[Node]
    span: SourceSpan | None = None


@dataclass
class ListLiteral(Node):
    items: list[Node]
    span: SourceSpan | None = None


@dataclass
class MapLiteral(Node):
    items: list[tuple[Node, Node]]
    span: SourceSpan | None = None


@dataclass
class Spread(Node):
    expr: Node
    span: SourceSpan | None = None


@dataclass
class ListPattern(Node):
    items: list[Node]
    span: SourceSpan | None = None


@dataclass
class GlobPattern(Node):
    pattern: str
    span: SourceSpan | None = None


@dataclass
class WildcardPattern(Node):
    span: SourceSpan | None = None


@dataclass
class RestPattern(Node):
    name: str | None
    span: SourceSpan | None = None


@dataclass
class TuplePattern(Node):
    items: list[Node]
    span: SourceSpan | None = None


@dataclass
class MapPattern(Node):
    items: list[tuple[str, Node]]
    span: SourceSpan | None = None


@dataclass
class SomePattern(Node):
    inner: Node
    context: Node | None = None
    span: SourceSpan | None = None


@dataclass
class ErrPattern(Node):
    reason: Node
    context: Node | None = None
    span: SourceSpan | None = None


@dataclass
class NamedPatternUse(Node):
    name: str
    inner: Node
    span: SourceSpan | None = None


@dataclass
class CaseClause(Node):
    pattern: Node
    guard: Optional[Node]
    result: Node
    span: SourceSpan | None = None


@dataclass
class CaseExpr(Node):
    clauses: list[CaseClause]
    span: SourceSpan | None = None


@dataclass
class Lambda(Node):
    params: list[str]
    rest_param: str | None
    body: Node
    span: SourceSpan | None = None
    pattern: Node | None = None


@dataclass
class Assign(Node):
    name: str
    expr: Node
    span: SourceSpan | None = None


@dataclass
class Annotation(Node):
    name: str
    value: Node
    span: SourceSpan | None = None


@dataclass
class AnnotatedNode(Node):
    annotations: list[Annotation]
    target: Node
    span: SourceSpan | None = None


@dataclass
class FuncDef(Node):
    name: str
    params: list[str]
    rest_param: str | None
    docstring: str | None
    body: Node
    span: SourceSpan | None = None


@dataclass
class NamedPatternDef(Node):
    name: str
    param: str
    body: Node
    span: SourceSpan | None = None


@dataclass
class ImportStmt(Node):
    module_name: str
    alias: str
    span: SourceSpan | None = None


@dataclass
class OpenFuncDef(Node):
    """R20 open-interface declaration/repeated clause: ordered pattern clauses
    that accumulate into one interface (issue: R20 open functions)."""

    name: str
    clauses: list[CaseClause]
    docstring: str | None
    span: SourceSpan | None = None
    # True when the first clause carried the `open` keyword (the interface
    # declaration); False for a bare repeated clause. Only a declaration may
    # carry interface metadata annotations (contract 7.2.1).
    is_declaration: bool = False


@dataclass
class OpenExtendDef(Node):
    """R20 explicit cross-module contribution clause targeting one open
    interface exported by an already-imported module alias."""

    target_module_alias: str
    target_name: str
    clauses: list[CaseClause]
    span: SourceSpan | None = None
    # R33 (C§4.3): where the module alias is written, for an undefined-name span. Location
    # metadata only: not part of equality or structural keys.
    target_span: SourceSpan | None = field(default=None, compare=False)


@dataclass
class OpenUseDef(Node):
    """R20 explicit contribution selection/linking statement."""

    local_name: str
    target_module_alias: str
    target_name: str
    contribution_module_aliases: list[str]
    span: SourceSpan | None = None
    # R33 (C§4.3): where the `from` target and each `with` alias are written, for an
    # undefined-name span. Location metadata only: not part of equality or structural keys.
    target_span: SourceSpan | None = field(default=None, compare=False)
    contribution_spans: tuple[SourceSpan, ...] = field(default=(), compare=False)


@dataclass
class ShellStage(Node):
    command: str
    span: SourceSpan | None = None


@dataclass
class ImmutableBind(Node):
    """Fresh immutable declaration syntax; execution is not enabled by Slice A."""
    name: str
    expr: Node
    span: SourceSpan | None = None


@dataclass
class PatternFuncDef(Node):
    """Named full-tuple pattern header, with no legacy parameter/docstring channel."""
    name: str
    pattern: Node
    guard: Node | None
    body: Node
    span: SourceSpan | None = None


@dataclass
class ClosedFuncDef(Node):
    """One submission-local atomic group of ordered, possibly annotated declarations."""
    name: str
    declarations: list[Node]
    span: SourceSpan | None = None
