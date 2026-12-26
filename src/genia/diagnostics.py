"""R33 structured diagnostics: the record model (design slice S1).

One record per reported error, built once from the exception at report time and rendered
either as the human lines or as one JSON line. See
docs/design/r33-structured-diagnostics-contract.md (the contract, "C§") and
docs/design/r33-structured-diagnostics-design.md (the design).

This module defines the model only. Producers tag exceptions with `tag`, the evaluator records
the innermost user-source span with `note_span`, and the CLI reporter calls `build` and a
renderer. No Genia value ever reaches a record: params are plain `int`, `str`, `bool` or
`list[str]` values checked against `REGISTRY`.
"""

from __future__ import annotations

import json
import re
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Optional, Union

from .lexer import SourceSpan

SCHEMA = "genia.diagnostic.v1"
PHASES = ("parse", "load", "eval")

_LIST_OF_STR = "list[str]"
ALWAYS = "always"
OPTIONAL = "optional"

# C§4: every code and its params, in the order the JSON projection writes them.
# Each entry is (param, type, presence); type is int, str, bool or "list[str]".
REGISTRY: dict[str, tuple[tuple[str, Any, str], ...]] = {
    "genia.parse.syntax": (
        ("expected", _LIST_OF_STR, OPTIONAL),
        ("found", str, OPTIONAL),
        ("incomplete", bool, ALWAYS),
    ),
    "genia.name.undefined": (("name", str, ALWAYS),),
    "genia.match.no_case": (
        ("function", str, OPTIONAL),
        ("arity", int, ALWAYS),
        ("arguments", str, OPTIONAL),
        ("expected_arity", int, OPTIONAL),
        ("at_least", bool, OPTIONAL),
    ),
    "genia.match.no_function": (
        ("function", str, ALWAYS),
        ("arity", int, ALWAYS),
        ("available", _LIST_OF_STR, ALWAYS),
    ),
    "genia.pipeline.stage_failed": (
        ("stage", int, ALWAYS),
        ("mode", str, ALWAYS),
        ("stage_text", str, ALWAYS),
        ("received", str, ALWAYS),
    ),
    "genia.cli.usage": (),
    "genia.eval.unclassified": (),
    "genia.load.unclassified": (),
    "genia.parse.unclassified": (),
    "genia.argument.invalid": (
        ("function", str, ALWAYS),
        ("expected", str, ALWAYS),
        ("received", str, ALWAYS),
    ),
}

# C§6: the codes whose human rendering adds the `-->` location line.
_LOCATED_CODES = frozenset({
    "genia.parse.syntax",
    "genia.name.undefined",
    "genia.match.no_case",
    "genia.match.no_function",
    "genia.pipeline.stage_failed",
})

_SEED_ATTR = "__genia_diagnostic__"
_SPAN_ATTR = "__genia_span__"
# The span converted when it was recorded, so a retry that replaces the unit before the report
# is built cannot move or drop the failure's location, and the exception keeps only this small
# immutable record, never the source text (GREEN re-reviews of #1451).
_LOCATED_ATTR = "__genia_located__"
_PHASE_ATTR = "__genia_phase__"

Params = tuple[tuple[str, Any], ...]


@dataclass(frozen=True)
class DiagnosticSpan:
    """A C§5 span: 1-based line/column and 0-based code-point offsets, ends exclusive."""

    file: str
    line: int
    column: int
    end_line: int
    end_column: int
    start_offset: int
    end_offset: int


@dataclass(frozen=True)
class RelatedEntry:
    """A C§8 related entry: `relation` and `of`, then the record fields it carries."""

    relation: str
    of: int
    code: str
    message: str
    params: Params
    span: Optional[DiagnosticSpan] = None


@dataclass(frozen=True)
class Diagnostic:
    """The C§3 record. Empty `help`/`related` and a zero `related_truncated` mean absent."""

    code: str
    message: str
    params: Params
    span: Optional[DiagnosticSpan] = None
    help: tuple[str, ...] = ()
    related: tuple[RelatedEntry, ...] = ()
    related_truncated: int = 0
    severity: str = "error"


# --- Source units (design §3.2) -----------------------------------------------------------


@dataclass(frozen=True)
class SourceUnit:
    """One lexed source, keyed by its load key in a `SourceUnits` table.

    `original` is the text before newline translation; `collapsed` lists translated positions
    where an original `\\r\\n` became one `\\n`. `user_range` is the translated range of the
    user's text in what was lexed and `shift` is its start; for `<pipe>` the unit stores the
    user's `-p` text, while the lexed wrapper places it at `shift`.
    """

    display: str
    user: bool
    original: str
    collapsed: tuple[int, ...]
    user_range: tuple[int, int]
    shift: int


def file_unit(original: str, *, display: str, user: bool) -> tuple[str, SourceUnit]:
    """The text to lex and the unit for text read from a file, without registering it."""
    text, collapsed = _translate_newlines(original)
    return text, SourceUnit(
        display=display, user=user, original=original, collapsed=collapsed,
        user_range=(0, len(text)), shift=0,
    )


class SourceUnits:
    """The source-unit table for one run or one standalone parse (design §3.2).

    A unit is registered on every lex; registering the same key again replaces it.
    """

    def __init__(self) -> None:
        """Start an empty table."""
        self._units: dict[str, SourceUnit] = {}
        # Imports still in progress, per key: [unit, the unit it replaced or None] (#1415).
        self._pending: dict[str, list[list[Any]]] = {}

    def register_file(self, key: str, original: str, *, display: str, user: bool) -> str:
        """Register text read from a file and return the text to lex.

        The returned text applies the translation Python's universal-newline reading applies
        (`\\r\\n`, then a lone `\\r`, become `\\n`), so lexing and evaluation are unchanged.
        """
        text, unit = file_unit(original, display=display, user=user)
        self._units[key] = unit
        return text

    def add(self, key: str, unit: SourceUnit) -> None:
        """Register a unit built earlier with `file_unit`, e.g. once a load is reserved."""
        self._units[key] = unit

    def begin(self, key: str, unit: SourceUnit) -> None:
        """Register `unit` for an import in progress, remembering the unit it replaces."""
        self._pending.setdefault(key, []).append([unit, self._units.get(key)])
        self.add(key, unit)

    def settle(self, key: str, unit: SourceUnit) -> None:
        """The import that began `unit` succeeded: it stays registered."""
        self._take_pending(key, unit)

    def abandon(self, key: str, unit: SourceUnit) -> None:
        """The import that began `unit` failed: undo its registration.

        If `unit` is still registered, the unit it replaced comes back (or nothing). If a
        later import has replaced it since, that import will come back to what `unit`
        replaced, never to `unit` itself.
        """
        replaced = self._take_pending(key, unit)
        if self._units.get(key) is unit:
            if replaced is None:
                del self._units[key]
            else:
                self._units[key] = replaced
            return
        for entry in self._pending.get(key, ()):
            if entry[1] is unit:
                entry[1] = replaced

    def _take_pending(self, key: str, unit: SourceUnit) -> Optional[SourceUnit]:
        """Remove and return what `unit`'s import replaced."""
        entries = self._pending.get(key, [])
        for index, entry in enumerate(entries):
            if entry[0] is unit:
                del entries[index]
                if not entries:
                    del self._pending[key]
                return entry[1]
        return None

    def register_text(
        self, key: str, text: str, *, display: str, user: bool, shift: int = 0
    ) -> str:
        """Register `-c`/`-p` style text, which is lexed as given, and return it.

        `shift` is where the text starts inside the lexed source: 0 when the text itself is
        lexed, or the wrapper prefix length for the `-p` wrapper.
        """
        self._units[key] = SourceUnit(
            display=display, user=user, original=text, collapsed=(),
            user_range=(shift, shift + len(text)), shift=shift,
        )
        return text

    def get(self, key: str) -> Optional[SourceUnit]:
        """The unit registered under `key`, or None."""
        return self._units.get(key)


_NEWLINE_RE = re.compile(r"\r\n|\r")


def _translate_newlines(original: str) -> tuple[str, tuple[int, ...]]:
    """Universal-newline translation of `original`, with the translated CRLF positions."""
    if "\r" not in original:
        return original, ()
    parts: list[str] = []
    collapsed: list[int] = []
    out_len = 0
    last = 0
    for match in _NEWLINE_RE.finditer(original):
        begin, finish = match.span()
        chunk = original[last:begin]
        parts.append(chunk)
        out_len += len(chunk)
        if finish - begin == 2:  # an original "\r\n"
            collapsed.append(out_len)
        parts.append("\n")
        out_len += 1
        last = finish
    parts.append(original[last:])
    return "".join(parts), tuple(collapsed)


def read_source(path: Union[str, Path]) -> str:
    """Read a source file as UTF-8 text with its original newlines (design §3.2)."""
    with open(path, encoding="utf-8", newline="") as handle:
        return handle.read()


# --- Span conversion (design §3.3) ---------------------------------------------------------


def _user_positions(span: SourceSpan, units: SourceUnits) -> Optional[tuple[SourceUnit, int, int]]:
    """The unit and user-text positions of `span`, or None when it is not user source."""
    unit = units.get(span.filename)
    if unit is None or not unit.user:
        return None
    start, end = span.start_pos, span.end_pos
    if start < 0 or end < 0 or end < start:
        return None
    low, high = unit.user_range
    if start < low or end > high:
        return None
    return unit, start - unit.shift, end - unit.shift


PIPE_UNIT = "<pipe>"


def is_pipe_wrapper_suffix(span: Any, units: SourceUnits) -> bool:
    """Whether `span` lies in the generated suffix of a registered `-p` wrapper.

    Only text the CLI added after the user's `-p` text qualifies: a span from any other
    source, or from `<pipe>` text that was never registered, does not (DF1).
    """
    if not isinstance(span, SourceSpan) or span.filename != PIPE_UNIT:
        return False
    unit = units.get(PIPE_UNIT)
    return unit is not None and span.start_pos >= unit.user_range[1]


def _is_user_span(span: Optional[SourceSpan], units: SourceUnits) -> bool:
    """Whether `span` is a known position in user source (C§5.1)."""
    # Recording and conversion share one rule. A span without known positions is not a
    # usable location (C§10.5), so it never blocks a later known span.
    return isinstance(span, SourceSpan) and _user_positions(span, units) is not None


def is_user_span(span: Optional[SourceSpan], units: SourceUnits) -> bool:
    """Whether `span` is a known user-source position; never raises (the tail-call trampoline)."""
    try:
        return _is_user_span(span, units)
    except Exception:  # noqa: BLE001 - annotation never replaces the error
        return False


def _original_offset(unit: SourceUnit, position: int) -> int:
    """Map a translated position to a code-point offset into the original text.

    A position on the `\n` of an original `\r\n` maps to its `\r`, so a line end covers
    the whole `\r\n` and the same text gives the same span from a file (whose translated
    `\n` already maps to the `\r`) and from untranslated `-c`/`-p` text.
    """
    offset = position + bisect_left(unit.collapsed, position)
    if offset > 0 and unit.original[offset - 1:offset + 1] == "\r\n":
        offset -= 1
    return offset


def _line_column(line_ends: list[int], offset: int) -> tuple[int, int]:
    """The C§5 1-based line and column of an original offset, given the `\\n` positions."""
    # C§5: `\n` ends a line (a `\r\n` ends at its `\n`); a lone `\r` does not. Offsets never
    # sit on the `\n` of a `\r\n` (`_original_offset`), so its `\r` is never a column.
    index = bisect_right(line_ends, offset - 1)
    line_start = line_ends[index - 1] + 1 if index else 0
    return index + 1, offset - line_start + 1


def convert(span: Optional[SourceSpan], units: SourceUnits) -> Optional[DiagnosticSpan]:
    """Convert a parser span to a C§5 span, or None when no user-source location is known."""
    if span is None:
        return None
    located = _user_positions(span, units)
    if located is None:
        return None
    unit, start, end = located
    start_offset = _original_offset(unit, start)
    end_offset = _original_offset(unit, end)
    original = unit.original
    if end_offset > len(original):
        return None
    line_ends = [i for i, ch in enumerate(original) if ch == "\n"]
    line, column = _line_column(line_ends, start_offset)
    end_line, end_column = _line_column(line_ends, end_offset)
    return DiagnosticSpan(
        file=unit.display, line=line, column=column, end_line=end_line,
        end_column=end_column, start_offset=start_offset, end_offset=end_offset,
    )


# --- Tagging (design §2.3, §3.4) -----------------------------------------------------------


def tag(exc: BaseException, code: str, **params: Any) -> BaseException:
    """Record a `(code, params)` seed on `exc` and return it. `str(exc)` is unchanged."""
    try:
        setattr(exc, _SEED_ATTR, (code, dict(params)))
    except Exception:  # noqa: BLE001 - an exception refusing attributes is reported unclassified
        pass
    return exc


def note_phase(exc: BaseException, phase: str) -> BaseException:
    """Record the phase (`parse`, `load` or `eval`) on `exc` unless one is set, and return it.

    The innermost boundary wins (design §2.4); an unknown phase is ignored.
    """
    if phase not in PHASES:
        return exc
    try:
        if getattr(exc, _PHASE_ATTR, None) is None:
            setattr(exc, _PHASE_ATTR, phase)
    except Exception:  # noqa: BLE001 - an exception refusing attributes stays `eval`
        pass
    return exc


def note_span(exc: BaseException, span: Optional[SourceSpan], units: SourceUnits) -> None:
    """Record `span` on `exc` if it is user source and no user-source span is set yet.

    A span already set that is not user source (a library parse error's span) is replaced, so
    the innermost user-source node that led to the error wins (C§5.1, R6, R13).
    """
    # Annotation runs while an error unwinds, so it must never raise: a failure here would
    # replace the error being reported (GREEN review of #1451).
    try:
        if not _is_user_span(span, units):
            return
        if isinstance(getattr(exc, _LOCATED_ATTR, None), DiagnosticSpan):
            return
        located = convert(span, units)
        if located is None:
            return
        setattr(exc, _SPAN_ATTR, span)
        setattr(exc, _LOCATED_ATTR, located)
    except Exception:  # noqa: BLE001
        return


def _located(exc: BaseException, raw_span: Any, units: SourceUnits) -> Optional[DiagnosticSpan]:
    """The span converted when it was recorded, else `raw_span` converted against `units`."""
    try:
        located = getattr(exc, _LOCATED_ATTR, None)
    except Exception:  # noqa: BLE001
        located = None
    if isinstance(located, DiagnosticSpan):
        return located
    return convert(raw_span, units) if isinstance(raw_span, SourceSpan) else None


# --- Construction (design §2.2, §2.3) ------------------------------------------------------


def _valid_value(value: Any, kind: Any) -> bool:
    """Whether `value` has the registry type `kind`; a bool is never an int."""
    if kind is bool:
        return type(value) is bool
    if kind is int:
        return type(value) is int
    if kind is str:
        return isinstance(value, str)
    if kind == _LIST_OF_STR:
        return isinstance(value, list) and all(isinstance(item, str) for item in value)
    return False


def _validated_params(code: str, params: dict[str, Any]) -> Optional[Params]:
    """`params` in registry order for `code`, or None when they fail validation."""
    schema = REGISTRY.get(code)
    if schema is None:
        return None
    # C§3: a param with no value is left out, never written as null.
    given = {name: value for name, value in params.items() if value is not None}
    if any(name not in {entry[0] for entry in schema} for name in given):
        return None
    stored: list[tuple[str, Any]] = []
    for name, kind, presence in schema:
        if name not in given:
            if presence == ALWAYS:
                return None
            continue
        value = given[name]
        if not _valid_value(value, kind):
            return None
        stored.append((name, tuple(value) if kind == _LIST_OF_STR else value))
    return tuple(stored)


def _phase(phase: Any) -> str:
    """`phase` when it is a known phase, otherwise `eval`."""
    return phase if phase in PHASES else "eval"


def make(
    code: str,
    message: str,
    params: Optional[dict[str, Any]] = None,
    *,
    phase: str = "eval",
    span: Optional[DiagnosticSpan] = None,
    help: tuple[str, ...] = (),  # noqa: A002 - the C§3 field name
    related: tuple[RelatedEntry, ...] = (),
    related_truncated: int = 0,
) -> Diagnostic:
    """Build a record, checking `code` and `params` against `REGISTRY`.

    A param given as None is left out. An unknown code, an unlisted param, a value of the
    wrong type or a missing `always` param falls back to the phase's unclassified code with
    the message unchanged and no params (design §7): the error is never dropped.
    """
    stored = _validated_params(code, dict(params or {}))
    if stored is None:
        code, stored = f"genia.{_phase(phase)}.unclassified", ()
    return Diagnostic(
        code=code, message=message, params=stored, span=span, help=tuple(help),
        related=tuple(related), related_truncated=related_truncated,
    )


def _message(exc: BaseException) -> str:
    """`str(exc)`, or under A7 the message of the failure that rendering raised."""
    try:
        return str(exc)
    except Exception as failure:  # noqa: BLE001 - A7: keep the record, use the failure's text
        return str(failure)


def _seed_parts(exc: BaseException) -> tuple[Optional[tuple[str, dict[str, Any]]], str, Any]:
    """The seed, phase and raw span recorded on `exc`, tolerating attribute failures."""
    try:
        seed = getattr(exc, _SEED_ATTR, None)
        phase = getattr(exc, _PHASE_ATTR, "eval")
        span = getattr(exc, _SPAN_ATTR, None)
    except Exception:  # noqa: BLE001
        return None, "eval", None
    return seed, _phase(phase), span


def _record(exc: BaseException, units: SourceUnits) -> Diagnostic:
    """The record for `exc` alone: code, params, message and span, without related."""
    seed, phase, raw_span = _seed_parts(exc)
    message = _message(exc)
    span = _located(exc, raw_span, units)
    if seed is None:
        return make(f"genia.{phase}.unclassified", message, {}, phase=phase, span=span)
    code, params = seed
    return make(code, message, params, phase=phase, span=span)


def build(exc: BaseException, *, units: SourceUnits, related_limit: int = 16) -> Diagnostic:
    """Build the one record for a reported exception (design §2.3).

    `str(exc)` is computed here once; if it raises, the record keeps every other field and
    its message is the rendering failure's message (contract A7). For
    `genia.pipeline.stage_failed` the wrapped `__cause__` becomes one `cause` entry. The
    first `related_limit` entries are kept and the rest counted in `related_truncated`.
    """
    diag = _record(exc, units)
    if diag.code != "genia.pipeline.stage_failed":
        return diag
    cause = exc.__cause__
    if cause is None:
        return diag
    inner = _record(cause, units)
    entries = [RelatedEntry(
        relation="cause", of=0, code=inner.code, message=inner.message,
        params=inner.params, span=inner.span,
    )]
    kept = entries[:max(related_limit, 0)]
    return replace(diag, related=tuple(kept), related_truncated=len(entries) - len(kept))


# --- Rendering (design §5.1, §5.2) ---------------------------------------------------------


def render_human(diag: Diagnostic) -> list[str]:
    """The human lines (C§6): `Error: <message>`, the `-->` line when it applies, then help.

    Only the record is read, never the exception, so a rendering failure cannot repeat.
    """
    lines = [f"Error: {diag.message}"]
    if diag.span is not None and diag.code in _LOCATED_CODES:
        lines.append(f"  --> {diag.span.file}:{diag.span.line}:{diag.span.column}")
    lines.extend(diag.help)
    return lines


def _span_object(span: DiagnosticSpan) -> dict[str, Any]:
    """The JSON object for a span, in C§5 member order."""
    return {
        "file": span.file,
        "line": span.line,
        "column": span.column,
        "end_line": span.end_line,
        "end_column": span.end_column,
        "start_offset": span.start_offset,
        "end_offset": span.end_offset,
    }


def _params_object(params: Params) -> dict[str, Any]:
    """The JSON object for params, in registry order, with lists for list values."""
    return {name: list(value) if isinstance(value, tuple) else value for name, value in params}


def _related_object(entry: RelatedEntry) -> dict[str, Any]:
    """The JSON object for a related entry: `relation` and `of`, then the record order."""
    obj: dict[str, Any] = {
        "relation": entry.relation,
        "of": entry.of,
        "code": entry.code,
        "message": entry.message,
        "params": _params_object(entry.params),
    }
    if entry.span is not None:
        obj["span"] = _span_object(entry.span)
    return obj


_LONE_SURROGATE_RE = re.compile("[\ud800-\udfff]")


def json_object(diag: Diagnostic, *, schema: bool = True) -> dict[str, Any]:
    """The C§7.2 JSON projection as an ordered dict; without `schema` for the parse
    protocol's `diagnostic` key (design §8.1)."""
    obj: dict[str, Any] = {"schema": SCHEMA} if schema else {}
    obj.update({
        "code": diag.code,
        "severity": diag.severity,
        "message": diag.message,
        "params": _params_object(diag.params),
    })
    if diag.span is not None:
        obj["span"] = _span_object(diag.span)
    if diag.help:
        obj["help"] = list(diag.help)
    if diag.related:
        obj["related"] = [_related_object(entry) for entry in diag.related]
    if diag.related_truncated > 0:
        obj["related_truncated"] = diag.related_truncated
    return obj


def render_json(diag: Diagnostic) -> str:
    """The C§7.2 JSON line, without its trailing newline.

    Members are written in contract order, absent members are skipped, and non-ASCII text is
    literal UTF-8. A lone surrogate (from a surrogate-escaped path) is written as a JSON
    `\\udcxx` escape so the line can always be encoded.
    """
    obj = json_object(diag)
    line = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return _LONE_SURROGATE_RE.sub(lambda match: f"\\u{ord(match.group()):04x}", line)


def write_json_line(stream: Any, line: str, *, at_line_start: bool) -> None:
    """Write one diagnostic line to `stream` as UTF-8, starting it on a fresh line (C§7.2, R9).

    The text layer is flushed first so the line follows earlier program output. The framing
    newline (only when `at_line_start` is false), the line and its final `\\n` are encoded as
    UTF-8 onto `stream.buffer`, whatever the stream's own encoding; lone surrogates are already
    escaped by `render_json`, so the encode cannot fail. A stream without `buffer` gets text.
    """
    text = ("" if at_line_start else "\n") + line + "\n"
    flush = getattr(stream, "flush", None)
    buffer = getattr(stream, "buffer", None)
    if buffer is None:
        stream.write(text)
        if flush is not None:
            flush()
        return
    if flush is not None:
        flush()
    buffer.write(text.encode("utf-8"))
    buffer.flush()


# --- Genia type names for `received` (design §4.3, DF5) -------------------------------------

# Names `_runtime_type_name` already gives explicitly; anything else it returns is a host
# class name (its fallback), which C§4.8 keeps out of params.
_GENIA_TYPE_NAMES = frozenset({
    "none", "err", "bool", "int", "decimal", "rational", "float", "symbol", "string", "list",
    "map", "named-pattern", "flow", "rng", "ref", "process", "sink", "bytes", "zip_entry",
    "python_handle", "pair", "stdin", "format", "represented", "protected",
    "declassification-authority", "config-provider", "model-provider", "index-handle",
    "function", "meta_env", "promise",
})

# Runtime value classes that reach `_runtime_type_name`'s class-name fallback (DF5 table).
_CLASS_TYPE_NAMES = {
    "GeniaCell": "cell",
    "GeniaSheet": "sheet",
    "GeniaSeq": "seq",
    "ModuleValue": "module",
    "GeniaLifecycleScope": "lifecycle-scope",
    "GeniaProcessCapability": "process-capability",
    "GeniaOpenContributionUnit": "open-contribution",
    "GeniaEmbedProvider": "embed-provider",
    "GeniaIndexProvider": "index-provider",
    "GeniaRerankProvider": "rerank-provider",
    "GeniaRetrieveProvider": "retrieve-provider",
}


def genia_type_name(value: Any) -> str:
    """The Genia type name of a runtime value, never a host class name (C§4.8, DF5).

    It agrees with `_runtime_type_name` wherever that gives a Genia name, names the other
    runtime classes Genia exposes, and gives `value` for a foreign host object. Option values
    are named recursively, as `some(cell)`.
    """
    from .values import GeniaOptionSome, _runtime_type_name

    # Computed on the failure path, so it is total: any inspection failure gives `value`.
    try:
        if isinstance(value, GeniaOptionSome):
            return f"some({genia_type_name(value.value)})"
        name = _runtime_type_name(value)
        if name in _GENIA_TYPE_NAMES:
            return name
        for cls in type(value).__mro__:
            mapped = _CLASS_TYPE_NAMES.get(cls.__name__)
            if mapped is not None:
                return mapped
    except Exception:  # noqa: BLE001
        return "value"
    return "value"
