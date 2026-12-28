"""R14 E14-1/E14-2/E14-3 lifecycle instance, scope, and element core.

Implements the portable entry/work/unwind algorithm and scope lifetime state
machine locked by the approved R14 contract
(``docs/design/r14-composable-lifecycle-contract.md``). The algorithm is
peer-list general from the start — it is the exact same algorithm reused,
unchanged, by vertical composition (``lifecycle_scope``/``lifecycle_child``,
issue #621), horizontal peer attachment breadth (issue #692), and each fresh
element scope of ``lifecycle_repeat`` (``run_lifecycle_element``, issue
#693). This module knows nothing about ``list``/``Flow``/iteration:
dispatching one ``run_lifecycle_element`` call per consumed element, eagerly
or lazily, is ``genia.builtins``'s ``lifecycle_repeat_fn``'s concern, not
this module's. It adds no ``lifecycle_config`` or HTTP behavior; those
remain later tickets (#694, #622-#628).
"""

from __future__ import annotations

from threading import get_ident
from typing import Any, Callable

from .utf8 import format_display
from .values import (
    GeniaMap,
    GeniaOptionErr,
    GeniaOptionNone,
    GeniaOptionSome,
    GeniaSymbol,
    make_none,
    symbol,
)

Invoke = Callable[[Any, list], Any]

_PEER_FIELDS = {"name", "enter", "exit"}
_ALIVE_LIFETIMES = ("entering", "active", "exiting")

_NO_PEER = make_none("lifecycle-no-peer")
_NO_RESULT = make_none("lifecycle-no-result")
_NO_FAILURE = make_none("lifecycle-no-failure")
_EXPIRED = "lifecycle-scope-expired"
_NESTED = "lifecycle-nested-failure"
_NESTED_CONTEXT = "_genia_lifecycle_nested_context"

_RESULT_FIELDS = {
    "status", "state", "scope", "phase", "peer", "result", "primary_failure", "cleanup_failures",
}
_FAILURE_FIELDS = {"peer", "phase", "reason", "context"}
_ENTRY_FIELDS = {"scope", "primary_failure", "cleanup_failures"}


class GeniaLifecycleScope:
    """Opaque per-scope-operation handle passed to enter/exit/work callables.

    Not source-constructible and not a public value category: it is obtained
    only as the argument passed into one ``lifecycle_scope``/``lifecycle_child``
    operation's own callables. Valid only while ``lifetime`` is one of
    ``entering``/``active``/``exiting``; any later use raises the same
    single-valid-lifetime ``RuntimeError`` family as an already-consumed Flow.
    """

    __slots__ = ("kind", "parent", "lifetime", "context", "entering_peer", "entering_thread",
                 "exiting_peer", "exiting_thread")

    def __init__(self, kind: str, parent: "GeniaLifecycleScope | None"):
        """Create a scope handle before its enter phase begins."""

        self.kind = kind
        self.parent = parent
        self.lifetime = "created"
        self.context: dict[str, Any] = {}
        # The peer descriptor whose ``enter`` is running, and the thread running
        # it, so a host peer can confirm that the scope will run its own paired
        # ``exit`` and that the call comes from that entry, not another thread.
        self.entering_peer: GeniaMap | None = None
        self.entering_thread: int | None = None
        # Only the paired peer may consume its session during reverse unwind.
        self.exiting_peer: GeniaMap | None = None
        self.exiting_thread: int | None = None

    def __repr__(self) -> str:  # pragma: no cover - debugging aid only
        """Return a compact representation of the scope kind and lifetime."""

        return f"<lifecycle-scope {self.kind} {self.lifetime}>"


def _require_live(handle: Any, operation: str) -> GeniaLifecycleScope:
    """Return a live lifecycle scope handle or raise the operation error."""

    if not isinstance(handle, GeniaLifecycleScope):
        raise TypeError(
            f"{operation} expected a lifecycle scope handle, "
            f"received {type(handle).__name__}"
        )
    if handle.lifetime not in _ALIVE_LIFETIMES:
        raise RuntimeError(_EXPIRED)
    return handle


def _peer_name(peer: Any, operation: str) -> str:
    """Validate a peer descriptor and return its non-empty symbol name."""

    if not isinstance(peer, GeniaMap):
        raise TypeError(
            f"{operation} expected a lifecycle definition map, "
            f"received {type(peer).__name__}"
        )
    fields = {key for key, _value in peer.items() if isinstance(key, str)}
    if fields != _PEER_FIELDS:
        raise TypeError(
            f"{operation} expected a lifecycle definition with exactly "
            "'name', 'enter', and 'exit' fields"
        )
    name = peer.get("name")
    if not isinstance(name, GeniaSymbol) or name.name == "":
        raise TypeError(
            f"{operation} expected a non-empty peer name symbol, "
            f"received {type(name).__name__}"
        )
    return name.name


def _validate_peers(
    peers: Any, scope: GeniaLifecycleScope, operation: str
) -> list[tuple[str, GeniaMap]]:
    """Validate one scope operation's peer list before any ``enter`` runs.

    ``scope`` is the scope being entered, checked inclusive of itself: an
    element scope's reserved ``quote(element)``/``quote(index)`` context is
    pre-seeded into ``scope.context`` by its caller before this runs, so a
    peer name colliding with a reserved name is caught here as a
    self-collision, using the same walk that already climbs ``scope.parent``
    for ancestor non-shadowing. For a root/child scope, ``scope.context`` is
    always empty at this point, so checking it first is a no-op and this
    behaves exactly as before this scope-inclusive walk was introduced.
    """

    if not isinstance(peers, list):
        raise TypeError(
            f"{operation} expected a list of lifecycle definitions, "
            f"received {type(peers).__name__}"
        )
    validated: list[tuple[str, GeniaMap]] = []
    seen: set[str] = set()
    for peer in peers:
        name = _peer_name(peer, operation)
        if name in seen:
            raise TypeError(
                f"{operation} received duplicate peer name {name!r} in one peer list"
            )
        seen.add(name)
        ancestor: GeniaLifecycleScope | None = scope
        while ancestor is not None:
            if name in ancestor.context:
                raise TypeError(
                    f"{operation} peer name {name!r} shadows context already "
                    "exposed by this scope or an ancestor scope"
                )
            ancestor = ancestor.parent
        validated.append((name, peer))
    return validated


def _normalize_exception(error: Exception) -> tuple[str, GeniaMap]:
    """Return a raised failure's message as its reason, with an empty context.

    An empty or unreadable message becomes a fixed identifier, so recording a
    failure can neither lose it nor stop the unwind. Only a nested failure from
    ``require_lifecycle_result`` carries a context; a host exception's own
    ``reason`` or ``context`` is never read.
    """

    try:
        nested = getattr(error, _NESTED_CONTEXT, None)
    except Exception:  # noqa: BLE001 - a host exception's attributes may be unreadable
        nested = None
    try:
        reason = str(error)
    except Exception:  # noqa: BLE001 - a broken message must not replace the failure
        reason = ""
    return reason or "lifecycle-failure", nested if isinstance(nested, GeniaMap) else GeniaMap()


def _classify_outcome(outcome: Any, name: str, phase: str) -> GeniaMap | None:
    """Return the failure one peer outcome stands for, or None for some(...).

    A malformed outcome is itself a failure. Only its cause is recorded, never
    the returned value, which could be protected or large.
    """

    if isinstance(outcome, GeniaOptionSome):
        return None
    if not isinstance(outcome, GeniaOptionErr):
        cause = "not_outcome"
    elif outcome.context is None:
        return _failure_value(name, phase, outcome.reason, GeniaMap())
    elif isinstance(outcome.context, GeniaMap):
        return _failure_value(name, phase, outcome.reason, outcome.context)
    else:
        cause = "context_not_map"
    return _failure_value(name, phase, "lifecycle-malformed-outcome", GeniaMap().put("cause", symbol(cause)))


def _failure_value(peer_name: str | None, phase: str, reason: str, context: GeniaMap) -> GeniaMap:
    """Build the portable lifecycle failure map for one failed phase."""

    peer_opt = GeniaOptionSome(symbol(peer_name)) if peer_name is not None else _NO_PEER
    return (
        GeniaMap()
        .put("peer", peer_opt)
        .put("phase", symbol(phase))
        .put("reason", reason)
        .put("context", context)
    )


def _primary_summary(primary: GeniaMap | None) -> GeniaMap:
    """Build the status summary passed to exit handlers during unwind."""

    if primary is None:
        return (
            GeniaMap()
            .put("status", symbol("ok"))
            .put("phase", symbol("work"))
            .put("peer", _NO_PEER)
        )
    return (
        GeniaMap()
        .put("status", symbol("error"))
        .put("phase", primary.get("phase"))
        .put("peer", primary.get("peer"))
    )


_OPERATION_BY_KIND = {
    "root": "lifecycle_scope",
    "child": "lifecycle_child",
    "element": "lifecycle_repeat",
}


def _run_scope(
    kind: str,
    parent: GeniaLifecycleScope | None,
    peers: Any,
    work: Any,
    invoke: Invoke,
    *,
    preset_context: dict[str, Any] | None = None,
) -> GeniaMap:
    """Run the lifecycle enter/work/exit algorithm for one scope instance.

    Every failure is recorded in the returned map, including a malformed enter
    or exit outcome. Only invalid peers raise, before any peer enters.
    """

    operation = _OPERATION_BY_KIND[kind]

    scope = GeniaLifecycleScope(kind, parent)
    if preset_context:
        scope.context.update(preset_context)

    validated_peers = _validate_peers(peers, scope, operation)

    scope.lifetime = "entering"

    entered: list[tuple[str, GeniaMap]] = []
    primary_failure: GeniaMap | None = None

    for name, peer in validated_peers:
        enter_fn = peer.get("enter")
        scope.entering_peer = peer
        scope.entering_thread = get_ident()
        try:
            outcome = invoke(enter_fn, [scope])
        except Exception as error:  # noqa: BLE001 - normalized into the envelope
            reason, context = _normalize_exception(error)
            primary_failure = _failure_value(name, "enter", reason, context)
            break
        finally:
            scope.entering_peer = None
            scope.entering_thread = None
        primary_failure = _classify_outcome(outcome, name, "enter")
        if primary_failure is not None:
            break
        scope.context[name] = outcome.value
        entered.append((name, peer))

    result_value: Any = _NO_RESULT
    if primary_failure is None:
        scope.lifetime = "active"
        try:
            work_return = invoke(work, [scope])
        except Exception as error:  # noqa: BLE001
            reason, context = _normalize_exception(error)
            primary_failure = _failure_value(None, "work", reason, context)
        else:
            result_value = GeniaOptionSome(work_return)

    cleanup_failures: list[GeniaMap] = []
    if entered:
        scope.lifetime = "exiting"
        for name, peer in reversed(entered):
            exit_fn = peer.get("exit")
            summary = _primary_summary(primary_failure)
            failure: GeniaMap | None = None
            scope.exiting_peer = peer
            scope.exiting_thread = get_ident()
            try:
                outcome = invoke(exit_fn, [scope, summary])
            except Exception as error:  # noqa: BLE001
                reason, context = _normalize_exception(error)
                failure = _failure_value(name, "exit", reason, context)
            else:
                failure = _classify_outcome(outcome, name, "exit")
            finally:
                scope.exiting_peer = None
                scope.exiting_thread = None
            if failure is not None:
                if primary_failure is None:
                    primary_failure = failure
                else:
                    cleanup_failures.append(failure)

    scope.lifetime = "completed" if primary_failure is None else "failed"

    if primary_failure is None:
        return (
            GeniaMap()
            .put("status", symbol("ok"))
            .put("state", symbol("completed"))
            .put("scope", symbol(kind))
            .put("phase", symbol("exit"))
            .put("peer", _NO_PEER)
            .put("result", result_value)
            .put("primary_failure", _NO_FAILURE)
            .put("cleanup_failures", cleanup_failures)
        )

    return (
        GeniaMap()
        .put("status", symbol("error"))
        .put("state", symbol("failed"))
        .put("scope", symbol(kind))
        .put("phase", primary_failure.get("phase"))
        .put("peer", primary_failure.get("peer"))
        .put("result", result_value)
        .put("primary_failure", primary_failure)
        .put("cleanup_failures", cleanup_failures)
    )


def _nested_failure(reason: str, context: GeniaMap) -> RuntimeError:
    """Build the raise that carries inner failures to the enclosing scope.

    It stays a plain RuntimeError because cell and process error text shows the
    class name. The pipeline marker keeps stages from adding text and rebuilding
    it, which would lose the context.
    """

    error = RuntimeError(reason)
    setattr(error, "_genia_preserve_pipeline_error", True)
    setattr(error, _NESTED_CONTEXT, context)
    return error


def _has_fields(value: Any, fields: set[str]) -> bool:
    """Whether `value` is a map with exactly `fields`; its keys may be any value."""

    return (
        isinstance(value, GeniaMap)
        and value.count() == len(fields)
        and all(isinstance(key, str) and key in fields for key, _value in value.items())
    )


def _is_status(value: Any, name: str) -> bool:
    """Whether a status field is the symbol `name`."""

    return isinstance(value, GeniaSymbol) and value.name == name


def _is_failed_result(value: Any) -> bool:
    """Whether `value` has the shape of a failed LifecycleResult."""

    return (
        _has_fields(value, _RESULT_FIELDS)
        and _is_status(value.get("status"), "error")
        and _has_fields(value.get("primary_failure"), _FAILURE_FIELDS)
        and isinstance(value.get("cleanup_failures"), list)
    )


def _is_ok_result(value: Any) -> bool:
    """Whether `value` has the shape of a successful LifecycleResult."""

    return (
        _has_fields(value, _RESULT_FIELDS)
        and _is_status(value.get("status"), "ok")
        and isinstance(value.get("result"), GeniaOptionSome)
        and isinstance(value.get("primary_failure"), GeniaOptionNone)
    )


def _is_nested_entry(entry: Any) -> bool:
    """Whether `entry` has the shape `require_lifecycle_result` records."""

    if _has_fields(entry, {"index", "cause"}):
        return True
    return (
        (_has_fields(entry, _ENTRY_FIELDS) or _has_fields(entry, _ENTRY_FIELDS | {"index"}))
        and _has_fields(entry.get("primary_failure"), _FAILURE_FIELDS)
        and isinstance(entry.get("cleanup_failures"), list)
    )


def _nested_reason(failure: GeniaMap) -> str:
    """Return the text for an inner failure, with the identifier added only once."""

    reason = failure.get("reason")
    text = reason if isinstance(reason, str) else format_display(reason)
    context = failure.get("context")
    entries = context.get("nested") if isinstance(context, GeniaMap) and context.has("nested") else None
    if isinstance(entries, list) and entries and all(_is_nested_entry(entry) for entry in entries):
        return text or _NESTED
    return f"{_NESTED}: {text}" if text else _NESTED


def require_lifecycle_result(value: Any) -> Any:
    """Return a completed scope's value: ``lifecycle_require(result)``.

    A failed result raises a nested failure, so the enclosing scope fails and
    records every inner failure. A List gives all its values, or one nested
    failure holding every failed result; an item that is not a result is then
    recorded by position only. With nothing failed, a wrong argument is misuse,
    and the message never shows it.
    """

    many = isinstance(value, list)
    items = value if many else [value]
    entries: list[GeniaMap] = []
    first: GeniaMap | None = None
    misused = False
    for index, item in enumerate(items, start=1):
        entry = GeniaMap().put("index", index) if many else GeniaMap()
        if _is_failed_result(item):
            first = first or item.get("primary_failure")
            entries.append(
                entry.put("scope", item.get("scope"))
                .put("primary_failure", item.get("primary_failure"))
                .put("cleanup_failures", item.get("cleanup_failures"))
            )
        elif not _is_ok_result(item):
            misused = True
            entries.append(entry.put("cause", symbol("not_result")))
    if first is not None:
        raise _nested_failure(_nested_reason(first), GeniaMap().put("nested", entries))
    if misused:
        raise TypeError("lifecycle_require expected a lifecycle result or a list of them")
    values = [item.get("result").value for item in items]
    return values if many else values[0]


def run_lifecycle_scope(peers: Any, work: Any, invoke: Invoke) -> GeniaMap:
    """Run a fresh root execution scope: ``lifecycle_scope(peers, work)``."""

    return _run_scope("root", None, peers, work, invoke)


def run_lifecycle_child(parent_handle: Any, peers: Any, work: Any, invoke: Invoke) -> GeniaMap:
    """Run a child execution scope nested under an active parent handle.

    ``lifecycle_child(scope_handle, peers, work)`` may only be called while
    ``scope_handle``'s scope is ``active`` — i.e. synchronously from any code
    running during that scope's ``work``, including the work or peer
    ``enter``/``exit`` of a nested root, child or element scope (#1466). The
    child is nested under ``scope_handle`` itself, not the innermost scope. A handle that is alive but not
    ``active`` (mid ``entering``/``exiting``) is rejected with a distinct
    ``RuntimeError`` from the scope-expired identifier, since it is not
    expired, merely in the wrong phase for child creation; there is no
    asynchronous, stored-handle, or resumed-scope child creation path.
    """

    parent = _require_live(parent_handle, "lifecycle_child")
    if parent.lifetime != "active":
        raise RuntimeError(
            "lifecycle_child requires an active parent scope, "
            f"received lifetime {parent.lifetime!r}"
        )
    return _run_scope("child", parent, peers, work, invoke)


def run_lifecycle_element(
    peers: Any, element: Any, index: int, work: Any, invoke: Invoke
) -> GeniaMap:
    """Run one fresh element scope for ``lifecycle_repeat``'s caller.

    Reserved context ``quote(element)`` (the consumed ``element`` value) and
    ``quote(index)`` (its 1-based pull ordinal) are populated before any
    attached peer's own ``enter`` runs, readable by every peer and by
    ``work`` through the existing ``lifecycle_context`` accessor. A peer
    named ``element`` or ``index`` is construction-time misuse, rejected by
    the same non-shadowing mechanism ``_validate_peers`` already uses for
    ancestor context — see its docstring. Here construction-time means while
    this element scope is built: all peer-list validation runs per element,
    after the reserved names are published and before any peer enters, so an
    empty source never validates and a Flow reports misuse on its first pull
    (R14 contract, clarified 2026-12-28).

    An element scope has no R14 parent (``scope: quote(element)``, like a
    root scope): ``lifecycle_repeat`` itself has no lifecycle scope of its
    own, so each element scope is independent and never leaks context to
    another. This module has no knowledge of ``list``/``Flow``/iteration —
    dispatching one call of this function per consumed element, eagerly or
    lazily, is entirely genia.builtins's `lifecycle_repeat_fn`'s concern.
    """

    return _run_scope(
        "element",
        None,
        peers,
        work,
        invoke,
        preset_context={"element": element, "index": index},
    )


def lookup_lifecycle_context(handle: Any, name: Any) -> Any:
    """``lifecycle_context(scope_handle, name)``: inward-only context lookup.

    Checks the handle's own scope first, then its parent, then that parent's
    parent, up to the root, returning the first exposed value found. Never
    writes; only ``enter`` results populate context.
    """

    scope = _require_live(handle, "lifecycle_context")
    if not isinstance(name, GeniaSymbol) or name.name == "":
        raise TypeError(
            "lifecycle_context expected a non-empty context name symbol, "
            f"received {type(name).__name__}"
        )
    key = name.name
    cursor: GeniaLifecycleScope | None = scope
    while cursor is not None:
        if key in cursor.context:
            return GeniaOptionSome(cursor.context[key])
        cursor = cursor.parent
    return make_none("lifecycle-context-absent")
