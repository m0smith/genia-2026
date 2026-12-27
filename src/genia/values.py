"""Runtime value representations for the Python reference host."""

from __future__ import annotations

import queue
import threading
import weakref
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Iterator

from .closed_publication import _publication_barrier
from . import diagnostics
from .errors import GeniaQuietBrokenPipe
from .numeric_runtime import GeniaDecimal, GeniaRational


def _runtime_type_name(value: Any) -> str:
    if value is None:
        return "none"
    if isinstance(value, GeniaOptionNone):
        return "none"
    if isinstance(value, GeniaOptionSome):
        return f"some({_runtime_type_name(value.value)})"
    if isinstance(value, GeniaOptionErr):
        return "err"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, GeniaDecimal):
        return "decimal"
    if isinstance(value, GeniaRational):
        return "rational"
    if isinstance(value, float):
        return "float"
    if isinstance(value, GeniaSymbol):
        return "symbol"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "list"
    if isinstance(value, GeniaMap):
        return "map"
    if isinstance(value, GeniaNamedPattern):
        return "named-pattern"
    if isinstance(value, GeniaFlow):
        return "flow"
    if isinstance(value, GeniaRng):
        return "rng"
    if isinstance(value, GeniaRef):
        return "ref"
    if isinstance(value, GeniaProcess):
        return "process"
    if isinstance(value, GeniaOutputSink):
        return "sink"
    if isinstance(value, GeniaBytes):
        return "bytes"
    if isinstance(value, GeniaZipEntry):
        return "zip_entry"
    if isinstance(value, GeniaPythonHandle):
        return "python_handle"
    if isinstance(value, GeniaPair):
        return "pair"
    if isinstance(value, GeniaStdinSource):
        return "stdin"
    if isinstance(value, GeniaFormat):
        return "format"
    if isinstance(value, GeniaRepresented):
        return "represented"
    if isinstance(value, GeniaProtected):
        return "protected"
    if isinstance(value, GeniaDeclassificationAuthority):
        return "declassification-authority"
    if isinstance(value, GeniaConfigProvider):
        return "config-provider"
    if value.__class__.__name__ == "GeniaModelProvider":
        return "model-provider"
    if value.__class__.__name__ == "GeniaIndexHandle":
        return "index-handle"
    if value.__class__.__name__ == "GeniaModel":
        return "function"
    if value.__class__.__name__ == "GeniaMetaEnv":
        return "meta_env"
    if value.__class__.__name__ == "GeniaPromise":
        return "promise"
    if value.__class__.__name__ == "GeniaFunctionGroup":
        return "function"
    if callable(value):
        return "function"
    return type(value).__name__


@dataclass(frozen=True)
class GeniaSymbol:
    name: str

    def __repr__(self) -> str:
        return self.name

    def __str__(self) -> str:
        return self.name


@dataclass(frozen=True)
class GeniaPair:
    head: Any
    tail: Any

    def __repr__(self) -> str:
        return f"Pair({self.head!r}, {self.tail!r})"


@dataclass(frozen=True)
class GeniaRepresented:
    facet: str
    value: Any

    def __repr__(self) -> str:
        return "<represented>"


class GeniaProtected:
    """Opaque protected carrier used only by trusted acquisition code."""

    __slots__ = ("__provider_identity", "__purpose", "__value")

    def __init__(self, value: Any, provider_identity: object, purpose: GeniaSymbol):
        self.__value = value
        self.__provider_identity = provider_identity
        self.__purpose = purpose

    # R18 (#793): this type defines no `__eq__`, so host equality is identity,
    # which matches Genia's carrier-identity rule.
    #
    # It previously compared the carried payload. That made ordinary `==` a
    # payload oracle: unprivileged code could test whether two independently
    # acquired carriers held the same secret. Removing it here rather than only
    # handling carriers in the equality boundary makes the guarantee a property
    # of the type, so no internal host comparison — an assertion, a
    # deduplication, a membership test, an accidental `==` — can reopen the
    # oracle.
    #
    # `__hash__` stays None so carriers remain unhashable and cannot be placed
    # in a host set or dict, which would be another equality-shaped oracle. It
    # also matches their being illegal map keys.
    __hash__ = None

    def __repr__(self) -> str:
        return "<protected>"

    def _declassify_with(
        self, authority: "GeniaDeclassificationAuthority"
    ) -> tuple[bool, str, Any]:
        purpose = self.__purpose.name
        allowed = authority._allows(self.__provider_identity, purpose)
        return allowed, purpose, self.__value if allowed else None


class GeniaDeclassificationAuthority:
    """Opaque host-injected authority for one provider and purpose allowlist."""

    __slots__ = ("__provider_identity", "__purposes", "__audit_recorder")

    def __init__(
        self,
        provider_identity: object,
        purposes: frozenset[str],
        audit_recorder: Callable[[dict[str, Any]], Any],
    ):
        self.__provider_identity = provider_identity
        self.__purposes = purposes
        self.__audit_recorder = audit_recorder

    def _allows(self, provider_identity: object, purpose: str) -> bool:
        return (
            self.__provider_identity is provider_identity
            and purpose in self.__purposes
        )

    def _audit(self, purpose: str | None, success: bool) -> None:
        event = {
            "provider_identity": self.__provider_identity,
            "purpose": purpose,
            "success": success,
        }
        self.__audit_recorder(event)

    def __copy__(self) -> Any:
        raise TypeError("declassification authority cannot be copied")

    def __deepcopy__(self, memo: Any) -> Any:
        raise TypeError("declassification authority cannot be copied")

    __hash__ = None

    def __repr__(self) -> str:
        return "<declassification-authority>"


class GeniaConfigProvider:
    """Opaque immutable configuration source snapshots."""

    __slots__ = ("_identity", "_snapshots")

    def __init__(self, snapshots: tuple[Any, ...]):
        self._identity = object()
        self._snapshots = snapshots

    def lookup(self, key: str, missing: Any) -> Any:
        for snapshot in self._snapshots:
            if key in snapshot:
                return snapshot[key]
        return missing

    def protect(self, value: Any, purpose: GeniaSymbol) -> GeniaProtected:
        return GeniaProtected(value, self._identity, purpose)

    def __repr__(self) -> str:
        return "<config-provider>"


def contains_declassification_authority_value(
    value: Any, seen: set[int] | None = None
) -> bool:
    """Find a declassification authority in supported containers without recursion.

    Visit Outcome value/reason/context, list/tuple items, GeniaMap keys and
    values, Pair head and tail, represented carried values and Sheet names and
    cells with an explicit stack, so long cons chains cannot exhaust the host
    stack. Each container is visited once by identity, which also ends cycles;
    a supplied seen set is updated in place. Opaque objects, closures and lazy
    sources are not traversed.
    """
    if seen is None:
        seen = set()
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, GeniaDeclassificationAuthority):
            return True
        item_id = id(item)
        if item_id in seen:
            continue
        if isinstance(item, (list, tuple)):
            seen.add(item_id)
            pending.extend(reversed(item))
        elif isinstance(item, GeniaMap):
            seen.add(item_id)
            for key, entry in reversed(list(item.items())):
                pending.extend((entry, key))
        elif isinstance(item, (GeniaOptionSome, GeniaOptionNone, GeniaOptionErr)):
            seen.add(item_id)
            pending.extend(
                (item.context, getattr(item, "reason", None), getattr(item, "value", None))
            )
        elif isinstance(item, GeniaPair):
            seen.add(item_id)
            pending.extend((item.tail, item.head))
        elif isinstance(item, GeniaRepresented):
            seen.add(item_id)
            pending.append(item.value)
        elif item.__class__.__name__ == "GeniaSheet":
            seen.add(item_id)
            for name, column in reversed(item.columns):
                pending.extend((list(column), name))
    return False


_SYMBOL_INTERN_TABLE: dict[str, GeniaSymbol] = {}


def symbol(name: str) -> GeniaSymbol:
    existing = _SYMBOL_INTERN_TABLE.get(name)
    if existing is not None:
        return existing
    created = GeniaSymbol(name)
    _SYMBOL_INTERN_TABLE[name] = created
    return created


_canonical_map_key = None


def _freeze_map_key(value: Any) -> Any:
    """Map key identity, owned by the canonical equality boundary (R18 #792).

    Key legality and key identity are decided in one place,
    ``equality.canonical_map_key``, so map behavior and ``==`` cannot drift
    apart. Before R18 this function returned raw host values for booleans,
    integers, floats and strings, which left the host dictionary to decide key
    identity — and that dictionary merged ``true`` with ``1`` and accepted NaN.

    The import is function-local because ``equality`` imports this module; the
    resolved function is cached after the first call.
    """
    global _canonical_map_key
    if _canonical_map_key is None:
        from .equality import canonical_map_key

        _canonical_map_key = canonical_map_key
    return _canonical_map_key(value)


_MAP_GET_MISSING = object()


class GeniaMap:
    def __init__(self, entries: dict[Any, tuple[Any, Any]] | None = None):
        self._entries = {} if entries is None else entries

    def get(self, key: Any, default: Any = _MAP_GET_MISSING) -> Any:
        frozen_key = _freeze_map_key(key)
        entry = self._entries.get(frozen_key)
        if entry is None:
            if default is not _MAP_GET_MISSING:
                return default
            return make_none("missing-key", GeniaMap().put("key", key))
        return entry[1]

    def put(self, key: Any, value: Any) -> "GeniaMap":
        frozen_key = _freeze_map_key(key)
        next_entries = dict(self._entries)
        next_entries[frozen_key] = (key, value)
        return GeniaMap(next_entries)

    def has(self, key: Any) -> bool:
        frozen_key = _freeze_map_key(key)
        return frozen_key in self._entries

    def remove(self, key: Any) -> "GeniaMap":
        frozen_key = _freeze_map_key(key)
        if frozen_key not in self._entries:
            return self
        next_entries = dict(self._entries)
        del next_entries[frozen_key]
        return GeniaMap(next_entries)

    def count(self) -> int:
        return len(self._entries)

    def items(self) -> list[list[Any]]:
        return [[raw_key, raw_value] for raw_key, raw_value in self._entries.values()]

    def __repr__(self) -> str:
        return f"<map {len(self._entries)}>"


def _merge_metadata_maps(base: GeniaMap | None, override: GeniaMap | None) -> GeniaMap:
    result = base if base is not None else GeniaMap()
    if override is None:
        return result
    for key, value in override.items():
        result = result.put(key, value)
    return result


@dataclass(frozen=True)
class GeniaOptionNone:
    reason: Any = None
    context: Any = None

    @property
    def meta(self) -> "GeniaMap":
        metadata = GeniaMap().put("reason", self.reason)
        if self.context is not None:
            metadata = metadata.put("context", self.context)
        return metadata

    def __repr__(self) -> str:
        if self.reason is None:
            return 'none("nil")'
        if self.context is None:
            return f"none({self.reason!r})"
        return f"none({self.reason!r}, {self.context!r})"


def make_none(reason: Any = "nil", meta: Any = None) -> GeniaOptionNone:
    if reason is None:
        reason = "nil"
    if not isinstance(reason, str):
        raise TypeError(f"none reason expected string, received {_runtime_type_name(reason)}")
    if meta is not None and not isinstance(meta, GeniaMap):
        raise TypeError(f"none meta expected a map, received {_runtime_type_name(meta)}")
    return GeniaOptionNone(reason, meta)


def is_none(value: Any) -> bool:
    return isinstance(value, GeniaOptionNone)


def _is_nil_none(value: Any) -> bool:
    return is_none(value) and value.reason == "nil" and value.context is None


def _normalize_absence(value: Any) -> Any:
    if value is None:
        return OPTION_NONE
    return value


def _normalize_nil(value: Any) -> Any:
    return _normalize_absence(value)


OPTION_NONE = make_none("nil")


def truthy(value: Any) -> bool:
    if is_none(value):
        return False
    return bool(value)


_RNG_MODULUS = 2**32
_RNG_MULTIPLIER = 1664525
_RNG_INCREMENT = 1013904223


@dataclass(frozen=True)
class GeniaOptionSome:
    value: Any
    context: Any = None

    def __repr__(self) -> str:
        if self.context is not None:
            return f"some({self.value!r}, {self.context!r})"
        return f"some({self.value!r})"


@dataclass(frozen=True)
class GeniaOptionErr:
    reason: Any
    context: Any = None

    def __repr__(self) -> str:
        if self.context is not None:
            return f"err({self.reason!r}, {self.context!r})"
        return f"err({self.reason!r})"


def is_err(value: Any) -> bool:
    return isinstance(value, GeniaOptionErr)


@dataclass(frozen=True)
class GeniaNamedPattern:
    name: str
    matcher: Any

    def __call__(self, *args: Any) -> Any:
        result = self.matcher(*args)
        if not isinstance(result, (GeniaOptionSome, GeniaOptionNone, GeniaOptionErr)):
            raise TypeError(f"named pattern {self.name} returned non-Outcome value")
        return result

    def __repr__(self) -> str:
        return f"<pattern {self.name}>"


@dataclass(frozen=True)
class GeniaRng:
    state: int

    def __repr__(self) -> str:
        return "<rng>"


@dataclass(frozen=True)
class ModuleValue:
    """An immutable loaded module: its canonical `name`, source `path`, top-level
    `exports` read with `get_export`, and the R20 `contributions` table.

    `contributions` maps a target open-interface key to the unit this module
    declared with `extend`; it is consulted only by `use` and is never
    reachable as an export. Equality ignores the table.
    """

    name: str
    exports: dict[str, Any]
    path: str
    # R20 contribution table (target interface key -> unit); never an export.
    contributions: dict[Any, Any] = field(default_factory=dict, compare=False, repr=False)
    # D1 private completion witnesses; never exports, equality or reflection.
    _ordinary_completions: tuple = field(default=(), compare=False, repr=False)
    # Private, strongly target-owning units; never exports or reflection.
    _ordinary_contributions: tuple = field(default=(), compare=False, repr=False)

    def get_export(self, export_name: str) -> Any:
        if export_name not in self.exports:
            raise NameError(f"Module {self.name} has no export named {export_name}")
        return self.exports[export_name]

    def __repr__(self) -> str:
        return f"<module {self.name}>"


@dataclass(frozen=True)
class GeniaPythonHandle:
    kind: str
    value: Any

    def __repr__(self) -> str:
        return f"<python {self.kind}>"


_UNSET = object()
_CELL_TX = threading.local()


def _cell_tx_stack() -> list[list[tuple[str, Any, Any]]]:
    stack = getattr(_CELL_TX, "stack", None)
    if stack is None:
        stack = []
        _CELL_TX.stack = stack
    return stack


def _push_cell_tx() -> list[tuple[str, Any, Any]]:
    actions: list[tuple[str, Any, Any]] = []
    _cell_tx_stack().append(actions)
    return actions


def _pop_cell_tx() -> list[tuple[str, Any, Any]]:
    stack = _cell_tx_stack()
    if not stack:
        return []
    actions = stack.pop()
    if not stack:
        try:
            delattr(_CELL_TX, "stack")
        except AttributeError:
            pass
    return actions


def _stage_cell_action(kind: str, first: Any, second: Any) -> bool:
    stack = getattr(_CELL_TX, "stack", None)
    if not stack:
        return False
    stack[-1].append((kind, first, second))
    return True


class GeniaRef:
    """A thread-safe mutable cell that may start unset; readers can wait for a value."""

    def __init__(self, initial: Any = _UNSET):
        self._condition = threading.Condition()
        self._value = initial
        self._is_set = initial is not _UNSET

    def get(self) -> Any:
        with self._condition:
            while not self._is_set:
                self._condition.wait()
            return self._value

    def set(self, value: Any) -> Any:
        with self._condition:
            self._value = value
            self._is_set = True
            self._condition.notify_all()
            return value

    def is_set(self) -> bool:
        with self._condition:
            return self._is_set

    def update(self, fn: Any) -> Any:
        with self._condition:
            while not self._is_set:
                self._condition.wait()
            self._value = fn(self._value)
            self._condition.notify_all()
            return self._value

    def __repr__(self) -> str:
        """Render as `<ref VALUE>` with Genia debug text, or `<ref <unset>>`."""
        with self._condition:
            if self._is_set:
                from .utf8 import format_debug

                # Genia debug rendering, so a too-large Integer gives the Genia limit (#1418).
                return f"<ref {format_debug(self._value)}>"
            return "<ref <unset>>"


_R25_ENTITIES_LOCK = threading.Lock()
_R25_ENTITIES: weakref.WeakSet[Any] = weakref.WeakSet()


def _register_r25_entity(entity: Any) -> None:
    with _R25_ENTITIES_LOCK:
        _R25_ENTITIES.add(entity)


def r25_await_runtime_idle() -> None:
    """Test-fixture-only causal barrier for accepted Cell/Process work."""
    while True:
        with _R25_ENTITIES_LOCK:
            before = tuple(_R25_ENTITIES)
        for entity in before:
            entity._r25_wait_idle()
        with _R25_ENTITIES_LOCK:
            after = tuple(_R25_ENTITIES)
        before_state = sorted((id(entity), entity._r25_accepted_count()) for entity in before)
        after_state = sorted((id(entity), entity._r25_accepted_count()) for entity in after)
        if before_state == after_state and all(entity._r25_is_idle() for entity in after):
            return


class GeniaCell:
    """Serialize accepted state updates on a worker with staged actor effects.

    Each update is an independent publication-lineage boundary. Exceptions mark
    the generation failed; restart replaces its state/generation. Existing
    mailbox ordering, state commit and staged-effect behavior are unchanged.
    """
    _STOP = object()

    def __init__(self, state_ref: GeniaRef):
        self._state_ref = state_ref
        self._condition = threading.Condition()
        self._failed = False
        self._stopped = False
        self._error: str | None = None
        self._generation = 0
        self._accepted = 0
        self._completed = 0
        self._in_flight = False
        self._mailbox: queue.Queue[tuple[int, int, Any]] = queue.Queue()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        _register_r25_entity(self)

    def _error_text(self, exc: BaseException) -> str:
        """The portable cached failure text for `exc` (R25 §5)."""
        return diagnostics.failure_text(exc)

    def _commit_actions(self, actions: list[tuple[str, Any, Any]]) -> None:
        for kind, first, second in actions:
            if kind == "cell_send":
                first.send(second)
                continue
            if kind == "process_send":
                first.send(second)
                continue
            if kind == "cell_stop":
                first.stop()
                continue
            raise RuntimeError(f"Unknown cell action kind: {kind}")

    def _run(self) -> None:
        """Drain updates behind admission barriers, committing only a live generation.

        Always pop staged actions and the barrier on body exit. An Exception
        marks the current generation failed and wakes idle waiters.
        """
        while True:
            generation, sequence, update_fn = self._mailbox.get()
            if update_fn is GeniaCell._STOP:
                with self._condition:
                    self._completed = max(self._completed, sequence)
                    self._condition.notify_all()
                return
            with self._condition:
                if generation != self._generation or self._failed:
                    self._completed = max(self._completed, sequence)
                    self._condition.notify_all()
                    continue
                self._in_flight = True

            try:
                _push_cell_tx()
                try:
                    current_state = self._state_ref.get()
                    with _publication_barrier():
                        next_state = update_fn(current_state)
                finally:
                    actions = _pop_cell_tx()

                with self._condition:
                    if generation != self._generation or self._failed:
                        self._in_flight = False
                        self._completed = max(self._completed, sequence)
                        self._condition.notify_all()
                        continue
                    self._commit_actions(actions)
                    self._state_ref.set(next_state)
                    self._in_flight = False
                    self._completed = max(self._completed, sequence)
                    self._condition.notify_all()
            except Exception as exc:
                # A failure from an earlier generation is discarded without rendering.
                with self._condition:
                    if generation != self._generation:
                        self._in_flight = False
                        self._completed = max(self._completed, sequence)
                        self._condition.notify_all()
                        continue
                # Render outside the lock: the error's own __str__ may re-enter this
                # Cell (e.g. restart it), so the generation is checked again afterwards.
                error = self._error_text(exc)
                with self._condition:
                    if generation != self._generation:
                        self._in_flight = False
                        self._completed = max(self._completed, sequence)
                        self._condition.notify_all()
                        continue
                    self._failed = True
                    self._error = error
                    self._in_flight = False
                    self._completed = self._accepted
                    self._condition.notify_all()

    def send(self, update_fn: Any) -> None:
        with self._condition:
            if self._failed:
                raise RuntimeError(f"Cell has failed: {self._error}")
            if self._stopped:
                raise RuntimeError("Cell has been stopped")
            generation = self._generation
            self._accepted += 1
            sequence = self._accepted
        self._mailbox.put((generation, sequence, update_fn))

    def get(self) -> Any:
        with self._condition:
            if self._failed:
                raise RuntimeError(f"Cell has failed: {self._error}")
        return self._state_ref.get()

    def failed(self) -> bool:
        with self._condition:
            return self._failed

    def error_option(self) -> Any:
        with self._condition:
            if self._failed and self._error is not None:
                return GeniaOptionSome(self._error)
            return OPTION_NONE

    def restart(self, value: Any) -> "GeniaCell":
        with self._condition:
            self._generation += 1
            self._failed = False
            self._stopped = False
            self._error = None
            self._state_ref.set(value)
            self._completed = self._accepted
            self._condition.notify_all()
        if not self._thread.is_alive():
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()
        return self

    def stop(self) -> None:
        with self._condition:
            if self._stopped or self._failed:
                return
            self._stopped = True
            generation = self._generation
            self._accepted += 1
            sequence = self._accepted
        self._mailbox.put((generation, sequence, GeniaCell._STOP))

    def _r25_wait_idle(self) -> None:
        with self._condition:
            target = self._accepted
            self._condition.wait_for(lambda: self._completed >= target and not self._in_flight)

    def _r25_accepted_count(self) -> int:
        with self._condition:
            return self._accepted

    def _r25_is_idle(self) -> bool:
        with self._condition:
            return self._completed >= self._accepted and not self._in_flight

    def stopped(self) -> bool:
        with self._condition:
            return self._stopped

    def status(self) -> str:
        with self._condition:
            if self._failed:
                return "failed"
            if self._stopped:
                return "stopped"
            return "ready"

    def is_alive(self) -> bool:
        return self._thread.is_alive()

    def __repr__(self) -> str:
        return f"<cell {self.status()}>"


class GeniaProcess:
    """Thread-backed mailbox process used by the language-level process API."""

    def __init__(self, handler: Callable[[Any], Any]):
        """Start a daemon worker that invokes `handler` for queued messages."""

        self._handler = handler
        self._mailbox: queue.Queue[tuple[int, Any]] = queue.Queue()
        self._failed = False
        self._error: str | None = None
        self._lock = threading.Condition()
        self._accepted = 0
        self._completed = 0
        self._in_flight = False
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        _register_r25_entity(self)

    def _error_text(self, exc: BaseException) -> str:
        """The portable cached failure text for `exc` (R25 §6)."""

        return diagnostics.failure_text(exc)

    def _run(self) -> None:
        """Drain mailbox messages sequentially until the handler fails."""

        while True:
            sequence, message = self._mailbox.get()
            with self._lock:
                if self._failed:
                    self._completed = self._accepted
                    self._lock.notify_all()
                    return
                self._in_flight = True
            try:
                with _publication_barrier():
                    self._handler(message)
                with self._lock:
                    self._in_flight = False
                    self._completed = max(self._completed, sequence)
                    self._lock.notify_all()
            except Exception as exc:
                # Render outside the lock, as for a Cell: __str__ may re-enter this Process.
                error = self._error_text(exc)
                with self._lock:
                    self._failed = True
                    self._error = error
                    self._in_flight = False
                    self._completed = self._accepted
                    self._lock.notify_all()
                return

    def send(self, message: Any) -> None:
        """Enqueue one message unless the process has failed or carries authority."""

        if contains_declassification_authority_value(message):
            raise TypeError("declassification authority cannot be sent to a process")
        with self._lock:
            if self._failed:
                raise RuntimeError(f"Process has failed: {self._error}")
            self._accepted += 1
            sequence = self._accepted
        self._mailbox.put((sequence, message))

    def _r25_wait_idle(self) -> None:
        """Block test synchronization until all accepted messages finish."""

        with self._lock:
            target = self._accepted
            self._lock.wait_for(lambda: self._completed >= target and not self._in_flight)
            failed = self._failed
        if failed and threading.current_thread() is not self._thread:
            self._thread.join()

    def _r25_accepted_count(self) -> int:
        """Return the number of messages accepted for R25 fixture accounting."""

        with self._lock:
            return self._accepted

    def _r25_is_idle(self) -> bool:
        """Report whether accepted work is complete and no handler is in flight."""

        with self._lock:
            idle = self._completed >= self._accepted and not self._in_flight
            failed = self._failed
        return idle and (not failed or not self._thread.is_alive())

    def is_alive(self) -> bool:
        """Return whether the daemon worker thread is still running."""

        return self._thread.is_alive()

    def failed(self) -> bool:
        """Return whether the handler raised and closed the mailbox."""

        with self._lock:
            return self._failed

    def error(self) -> str | None:
        """Return the formatted handler error, if the process failed."""

        with self._lock:
            return self._error

    def __repr__(self) -> str:
        """Render only process state, never handler or queued message details."""

        with self._lock:
            if self._failed:
                return "<process failed>"
        status = "alive" if self.is_alive() else "dead"
        return f"<process {status}>"


class GeniaFormat:
    def __init__(
        self,
        template: str | None = None,
        tag: str | None = None,
        pieces: Iterable[str | "GeniaFormat"] | None = None,
    ):
        self.template = template
        self.tag = tag
        self.pieces = tuple(pieces) if pieces is not None else None

    def __repr__(self) -> str:
        return "<format>"


class GeniaBytes:
    def __init__(self, value: bytes):
        self.value = value

    def __repr__(self) -> str:
        return f"<bytes {len(self.value)}>"


class GeniaZipEntry:
    def __init__(self, name: str, data: GeniaBytes):
        self.name = name
        self.data = data

    def __repr__(self) -> str:
        return f"<zip-entry {self.name!r} {len(self.data.value)}>"


class GeniaSeq:
    def __init__(
        self,
        iterator_factory: Callable[[], Iterable[Any]],
        *,
        label: str = "seq",
        single_use: bool,
        close_on_early_termination: bool = True,
        reuse_error: str = "Flow has already been consumed",
        invalid_source_prefix: str = "Flow source",
    ):
        self._iterator_factory = iterator_factory
        self._label = label
        self._single_use = single_use
        self._consumed = False
        self._close_on_early_termination = close_on_early_termination
        self._reuse_error = reuse_error
        self._invalid_source_prefix = invalid_source_prefix

    @classmethod
    def reusable(
        cls,
        iterator_factory: Callable[[], Iterable[Any]],
        *,
        label: str = "seq",
        close_on_early_termination: bool = True,
    ) -> "GeniaSeq":
        return cls(
            iterator_factory,
            label=label,
            single_use=False,
            close_on_early_termination=close_on_early_termination,
        )

    @classmethod
    def single_use(
        cls,
        iterator_factory: Callable[[], Iterable[Any]],
        *,
        label: str = "seq",
        close_on_early_termination: bool = True,
    ) -> "GeniaSeq":
        return cls(
            iterator_factory,
            label=label,
            single_use=True,
            close_on_early_termination=close_on_early_termination,
        )

    def consume(self) -> Iterable[Any]:
        if self._single_use:
            if self._consumed:
                raise RuntimeError(self._reuse_error)
            self._consumed = True
        produced = self._iterator_factory()
        try:
            return iter(produced)
        except TypeError:
            raise TypeError(f"{self._invalid_source_prefix} {self._label} did not produce an iterable") from None

    @property
    def label(self) -> str:
        return self._label

    @property
    def consumed(self) -> bool:
        return self._consumed

    @property
    def is_single_use(self) -> bool:
        return self._single_use

    @property
    def close_on_early_termination(self) -> bool:
        return self._close_on_early_termination


class GeniaFlow:
    def __init__(
        self,
        iterator_factory: Callable[[], Iterable[Any]] | GeniaSeq,
        *,
        label: str = "flow",
        close_on_early_termination: bool = True,
    ):
        if isinstance(iterator_factory, GeniaSeq):
            if iterator_factory.is_single_use:
                self._seq = iterator_factory
            else:
                self._seq = GeniaSeq.single_use(
                    iterator_factory.consume,
                    label=iterator_factory.label,
                    close_on_early_termination=iterator_factory.close_on_early_termination,
                )
        else:
            self._seq = GeniaSeq.single_use(
                iterator_factory,
                label=label,
                close_on_early_termination=close_on_early_termination,
            )

    def consume(self) -> Iterable[Any]:
        return self._seq.consume()

    def __repr__(self) -> str:
        state = "consumed" if self._seq.consumed else "ready"
        return f"<flow {self._seq.label} {state}>"

    @property
    def close_on_early_termination(self) -> bool:
        return self._seq.close_on_early_termination


class GeniaOutputSink:
    """A runtime output sink (stdout or stderr) writing to a stream or a writer callback."""

    def __init__(
        self,
        name: str,
        *,
        stream: Any | None = None,
        writer: Callable[[str], Any] | None = None,
        swallow_broken_pipe: bool = False,
    ):
        """Create the sink; `swallow_broken_pipe` makes a broken pipe a silent no-op."""
        self.name = name
        self._stream = stream
        self._writer = writer
        self._swallow_broken_pipe = swallow_broken_pipe
        # R33 (C§7.2, R9): whether the last non-empty write through this sink ended a line.
        # Only the runtime stderr sink's value is read, before a JSON diagnostic line.
        self.at_line_start = True

    def write_text(self, text: str) -> None:
        """Write `text`, tracking whether it ended a line; an empty write changes nothing."""
        try:
            if self._writer is not None:
                self._writer(text)
            elif self._stream is not None:
                self._stream.write(text)
            else:
                raise RuntimeError(f"{self.name} sink is not configured")
        except BrokenPipeError:
            if self._swallow_broken_pipe:
                return
            raise GeniaQuietBrokenPipe() from None
        if text:
            self.at_line_start = text.endswith("\n")

    def write_diagnostic_line(self, line: str) -> None:
        """Write one JSON diagnostic line, framed to start a line, as UTF-8 (design §5.3)."""
        from .diagnostics import write_json_line

        if self._stream is None:
            raise RuntimeError(f"{self.name} sink is not configured")
        try:
            write_json_line(self._stream, line, at_line_start=self.at_line_start)
        except BrokenPipeError:
            if self._swallow_broken_pipe:
                return
            raise GeniaQuietBrokenPipe() from None
        self.at_line_start = True

    def flush(self) -> None:
        try:
            if self._stream is not None and hasattr(self._stream, "flush"):
                self._stream.flush()
        except BrokenPipeError:
            if self._swallow_broken_pipe:
                return
            raise GeniaQuietBrokenPipe() from None

    def __repr__(self) -> str:
        return f"<{self.name}>"


class GeniaStdinSource:
    def __init__(self, iterator_factory: Callable[[], Iterable[str]]):
        self._iterator_factory = iterator_factory
        self._iterator: Iterator[str] | None = None
        self._cache: list[str] = []
        self._exhausted = False

    def _ensure_iterator(self) -> Iterator[str] | None:
        if self._exhausted:
            return None
        if self._iterator is None:
            self._iterator = iter(self._iterator_factory())
        return self._iterator

    def iter_lines(self) -> Iterable[str]:
        while True:
            iterator = self._ensure_iterator()
            if iterator is None:
                return
            try:
                item = next(iterator)
            except StopIteration:
                self._iterator = None
                self._exhausted = True
                return
            if not isinstance(item, str):
                raise TypeError("stdin expected string input items")
            normalized = item.rstrip("\r\n")
            self._cache.append(normalized)
            yield normalized

    def materialize(self) -> list[str]:
        if not self._exhausted:
            for _ in self.iter_lines():
                pass
        return list(self._cache)

    def __call__(self) -> list[str]:
        return self.materialize()

    def __repr__(self) -> str:
        state = "exhausted" if self._exhausted else "ready"
        return f"<stdin-source {state}>"
