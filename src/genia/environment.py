"""Lexical environment and binding metadata model."""

from __future__ import annotations

import copy
import sys
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterator, Optional

from .closed_publication import _PublicationTransaction, _publication_admitted
from .values import GeniaMap, ModuleValue, _merge_metadata_maps


def _note_load(exc: BaseException) -> BaseException:
    """Tag `exc` with the `load` phase unless an inner boundary set one (R33 design §2.4)."""
    from .diagnostics import note_phase

    return note_phase(exc, "load")


def _undefined_name(name: str) -> NameError:
    """The undefined-name error, tagged `genia.name.undefined` (R33 C§4.3)."""
    from .diagnostics import tag

    return tag(NameError(f"Undefined name: {name}"), "genia.name.undefined", name=name)


def _interpreter_runtime() -> Any:
    for module_name in ("__main__", "genia.interpreter", "src.genia.interpreter"):
        module = sys.modules.get(module_name)
        if module is not None and hasattr(module, "run_source"):
            return module
    from . import interpreter

    return interpreter


class ImmutableBindingError(RuntimeError):
    """A language-visible write targeted, or declared over, a binding the policy forbids.

    Raised for assignment to or rebinding of an immutable (`=:`) binding, and for
    a fresh `=:` declaration over an existing same-scope or runtime-reserved name.
    Messages never render the value.
    """


# One process-wide, non-reentrant lock makes every binding-policy check-and-write
# atomic against concurrent writers (Processes run on threads). Held only for the
# short check and table write, never across initializer, RHS or annotation
# evaluation; code under it must not call another locking method.
_BINDING_LOCK = threading.Lock()


class _LibraryLoads:
    """Let one thread at a time autoload library files; others wait at the root scope.

    A file defines its names one by one in the shared root, so a reader there
    could meet a function before its helpers or later clauses exist. `epoch` is
    odd during a load. Readers take an even epoch with `settled`, read, then
    check with `unchanged`. The loading thread may load further files and reads
    freely. Nothing here is taken while holding `_BINDING_LOCK`, and a loading
    file must not wait for another thread, which could itself be waiting here.
    """

    def __init__(self) -> None:
        """Start with no load in progress."""
        self._lock = threading.RLock()
        self._owner: int | None = None
        self.epoch = 0

    @contextmanager
    def turn(self) -> Iterator[None]:
        """Hold the right to load, waiting for another thread's whole load."""
        with self._lock:
            if self.epoch & 1 and self._owner == threading.get_ident():
                yield
                return
            self._owner = threading.get_ident()
            try:
                # An interrupted turn may have left the epoch odd: start a new one.
                self.epoch += 2 if self.epoch & 1 else 1
                yield
            finally:
                self.epoch += 1
                self._owner = None

    def settled(self) -> int:
        """Return the epoch once no other thread is loading."""
        while True:
            epoch = self.epoch
            if not epoch & 1 or self._owner == threading.get_ident():
                return epoch
            with self._lock:
                # Holding the lock, so nobody is loading: an odd epoch was left
                # by an interrupted turn, and waiting for it would never end.
                if self.epoch & 1:
                    self.epoch += 1

    def unchanged(self, epoch: int) -> bool:
        """Whether no other thread's load began since `settled` returned `epoch`."""
        return self.epoch == epoch

    def loading_elsewhere(self) -> bool:
        """Whether another thread is loading a library file now."""
        return bool(self.epoch & 1) and self._owner != threading.get_ident()

    def note_write(self, env: "Env", key: Any) -> None:
        """Before this thread's load writes `key` in the root, let every open snapshot record it.

        A completed inner load's writes are then kept even when the new value is the same
        object as the old one, which a before/after comparison cannot see (#1440 review).
        """
        if env.parent is None and self.epoch & 1 and self._owner == threading.get_ident():
            for snapshot in self.snapshots:
                snapshot.written.add(key)

    def note_group(self, group: Any) -> None:
        """Before this thread's load changes a function group, let every open snapshot save it."""
        if self.epoch & 1 and self._owner == threading.get_ident():
            for snapshot in self.snapshots:
                snapshot.save_group(group)


_LIBRARY_LOADS = _LibraryLoads()
# Snapshots of the loads open on the loading thread, outermost first (#1415).
_LIBRARY_LOADS.snapshots = []


@contextmanager
def _binding_write(env: "Env", writes_root: Any = None) -> Iterator[None]:
    """Hold `_BINDING_LOCK` for a write to `env`'s tables.

    A write to a root waits until no other thread is loading a library file, so
    a failed load's restore can only ever undo that load's own writes (#1415).
    The check is made under the lock and a snapshot is taken under it too, so a
    write either precedes the snapshot or waits for the whole load.
    `writes_root`, called under the lock, decides for writers whose target is
    found by a lookup.
    """
    while True:
        with _BINDING_LOCK:
            if not _LIBRARY_LOADS.loading_elsewhere() or not (
                writes_root() if writes_root is not None else env.parent is None
            ):
                yield
                return
        _LIBRARY_LOADS.settled()


def _settled_root_value(root: "Env", name: str) -> Any:
    """Read `name` from the root once no other thread's load is in progress."""
    while True:
        epoch = _LIBRARY_LOADS.settled()
        if name not in root.values:
            raise _undefined_name(name)
        value = root.values[name]
        if _LIBRARY_LOADS.unchanged(epoch):
            return value


def _group_state(group: Any) -> tuple:
    """The mutable state of an ordinary function group."""
    return (dict(group.functions), list(group.records), group.docstring, group.metadata, group._complex)


def _set_group_state(group: Any, state: tuple) -> None:
    """Put a function group back to a state from `_group_state`, in place."""
    functions, records, docstring, metadata, complex_ = state
    group.functions.clear()
    group.functions.update(functions)
    group.records[:] = records
    group.docstring, group.metadata, group._complex = docstring, metadata, complex_


class _LoadSnapshot:
    """What a library load may change, kept so a failed load can be undone (#1415).

    A file defines its names one by one, so a failure part way through would
    otherwise leave the names, clauses, metadata and contributions defined so far.
    Taken and restored inside the loading turn: readers wait on the epoch and
    root writers wait in `_binding_write`, so no other thread sees, or writes
    into, a load that fails. Root tables are copied when the load starts and
    restored in place. A function group anywhere, including a module export, is
    saved the first time the load changes it (`_LibraryLoads.note_group`).
    The module cache is left alone: a module that finished importing is complete
    on its own, whichever thread imported it.
    """

    _TABLES = (
        "values", "host_binding_visibility", "host_internal_visibility", "host_autoload_visibility",
        "internal_values", "binding_metadata", "assignable", "autoloads", "trusted_autoloads",
        "loaded_files", "open_contributions", "ordinary_contributions",
    )

    def __init__(self, root: "Env") -> None:
        """Copy the root's tables; groups are saved later, when first changed."""
        with _BINDING_LOCK:
            self.root = root
            # The state when the load started; never changed, so an enclosing load can
            # compare against it (second rebase review of #1440).
            self.tables = {name: copy.copy(getattr(root, name)) for name in self._TABLES}
            self.immutable = root._immutable
            self.slots = None if root._provisional_slots is None else dict(root._provisional_slots)
            self.groups: dict[int, tuple[Any, tuple]] = {}
            # What completed loads inside this one changed, kept through a restore:
            # per table, key -> value (`_FALLTHROUGH` = removed) or set member -> present.
            self.kept: dict[str, dict[Any, Any]] = {name: {} for name in self._TABLES}
            self.kept_immutable: frozenset[str] = frozenset()
            self.kept_groups: set[int] = set()
            # Root keys this load, or a load inside it, wrote (`_LibraryLoads.note_write`).
            self.written: set[Any] = set()

    def save_group(self, group: Any) -> None:
        """Save `group`'s state unless this snapshot already holds an earlier one."""
        if id(group) not in self.groups:
            self.groups[id(group)] = (group, _group_state(group))

    def restore(self) -> None:
        """Put the root and every saved group back as they were when the load started."""
        root = self.root
        with _BINDING_LOCK:
            for name, saved in self.tables.items():
                table = getattr(root, name)
                table.clear()
                table.update(saved)
                for key, value in self.kept[name].items():
                    if isinstance(table, dict):
                        if value is _FALLTHROUGH:
                            table.pop(key, None)
                        else:
                            table[key] = value
                    elif value:
                        table.add(key)
                    else:
                        table.discard(key)
            root._immutable = self.immutable | self.kept_immutable
            if self.slots is None:
                root._provisional_slots = None
            elif root._provisional_slots is None:
                root._provisional_slots = dict(self.slots)
            else:
                root._provisional_slots.clear()
                root._provisional_slots.update(self.slots)
            for group, state in self.groups.values():
                _set_group_state(group, state)

    def keep_from_failed(self, inner: "_LoadSnapshot", touched_before: set[int]) -> None:
        """Keep what completed loads inside a failed load, `inner`, did (#1440 review).

        `inner` has restored itself to its start plus what it kept; only that kept part
        carries over, under the same group rule as `keep`.
        """
        if touched_before & inner.kept_groups:
            return
        with _BINDING_LOCK:
            for name, kept in inner.kept.items():
                self.kept[name].update(kept)
            for key in inner.kept_groups:
                self.groups.pop(key, None)
            self.kept_groups |= inner.kept_groups
            self.kept_immutable = self.kept_immutable | inner.kept_immutable

    def keep(self, inner: "_LoadSnapshot", touched_before: set[int]) -> None:
        """Make this snapshot keep what a load inside it, `inner`, did and finished.

        Without this, a failure of this load would undo the inner file too, and
        its top-level code would run again on the next use. When the inner load
        changed a group this load had already changed (`touched_before`), the
        two cannot be separated, so the inner load is undone as well.
        """
        inner_groups = inner.groups.keys() | inner.kept_groups
        if touched_before & inner_groups:
            return
        with _BINDING_LOCK:
            # Compared with the inner load's unchanged starting state, so the changes of
            # loads it kept in turn are kept here too.
            for name, before in inner.tables.items():
                now, kept = getattr(self.root, name), self.kept[name]
                # Keys the inner load wrote count as changed even when the value is the
                # same object; the rest are found by comparison.
                written = inner.written & (before.keys() | now.keys()) if isinstance(now, dict) else (
                    inner.written & (before | now)
                )
                if isinstance(now, dict):
                    for key in (before.keys() | now.keys()):
                        if key not in now:
                            if key in before:
                                kept[key] = _FALLTHROUGH
                        elif key in written or before.get(key, _FALLTHROUGH) is not now[key]:
                            kept[key] = now[key]
                else:
                    for key in (before | now):
                        if key in written or (key in before) != (key in now):
                            kept[key] = key in now
            for key in inner_groups:
                self.groups.pop(key, None)
            self.kept_groups |= inner_groups
            # The inner load's `=:` declarations protect the bindings kept above.
            self.kept_immutable = self.kept_immutable | (self.root._immutable - inner.immutable)


# Identity-hashed descriptors; membership is an optimization, never authority.
# All membership/slot mutations require _BINDING_LOCK. No lifecycle transitions
# or cleanup protocol is implemented here; E2.3 will compose these primitives.
_OPEN_TRANSACTIONS: set[_PublicationTransaction] = set()
_FALLTHROUGH = object()


@dataclass(frozen=True)
class _ProvisionalSlot:
    """Private reservation owned by one descriptor; strict denotes its self frame."""

    transaction: _PublicationTransaction
    strict: bool

    def resolve(self, *, metadata: bool) -> Any:
        """Decide from one lifecycle read, retaining the slot across owner removal.

        Unadmitted declaring lookups skip the local ordinary table too. Metadata
        is never returned for an initializing/failed callable, even to its owner.
        Only initializing reads consult the stable descriptor and local lineage.
        """
        callable = self.transaction.callable
        state = callable._state
        if state == 'committed':
            return callable.metadata if metadata else callable
        if state == 'failed':
            if not self.strict:
                return _FALLTHROUGH
            if metadata:
                raise RuntimeError('closed-function-failed-publication: closed function failed publication')
            return callable
        if state == 'initializing' and _publication_admitted(callable._txn):
            if not metadata:
                return callable
        elif not self.strict:
            return _FALLTHROUGH
        raise RuntimeError(f'closed-function-not-yet-published: {callable.name} is not yet published')


def _register_open_transaction(txn: _PublicationTransaction) -> None:
    """Add the exact descriptor before installing slots; caller holds the lock.

    Idempotent; does not change callable state, open a window or install a slot.
    Closed descriptors cannot acquire reservations again.
    """
    if txn.closed:
        raise RuntimeError('publication transaction is closed')
    _OPEN_TRANSACTIONS.add(txn)


def _unregister_open_transaction(txn: _PublicationTransaction) -> None:
    """Discard only this descriptor after its slots are gone, under the lock.

    Idempotent, including aborted installation. Refuse removal with live owned
    slots so another transaction can never induce an incorrect empty-set path.
    Does not write closed or perform E2.3's terminal cleanup protocol.
    """
    for env in (txn.declaring_scope, txn.self_frame):
        if env is not None and env._provisional_slots:
            if any(slot.transaction is txn for slot in env._provisional_slots.values()):
                raise RuntimeError('publication transaction still owns live slots')
    _OPEN_TRANSACTIONS.discard(txn)


class DeclarationTicket:
    """Internal proof that `prepare_immutable_declaration` accepted `name` in `env`.

    Not language authority and not a reservation: the declaration is revalidated
    at commit, because the initializer may have run arbitrary code in between.
    """

    __slots__ = ("env", "name", "committed")

    def __init__(self, env: "Env", name: str):
        """Record the scope and name that preparation accepted; not yet committed."""
        self.env = env
        self.name = name
        self.committed = False


def _check_host_visibility(visibility: str) -> None:
    """Reject an undeclared host class before installation, without rendering values."""
    if not isinstance(visibility, str) or visibility not in ("runtime-public", "entry-only"):
        raise ValueError("host visibility must be runtime-public or entry-only")


@lru_cache(maxsize=None)
def _declared_prelude_names(path: str) -> frozenset[str]:
    """Parse one autoload-target prelude file and return its top-level declared names.

    Inert: the file is parsed, never evaluated. Functions, named patterns,
    assignments, immutable (`=:`) bindings, pattern-headed and closed function
    declarations and open declarations count; an annotated declaration is
    unwrapped. Cached per process because prelude sources are immutable.
    """
    from .ast_nodes import (
        AnnotatedNode, Assign, ClosedFuncDef, FuncDef, ImmutableBind, NamedPatternDef, OpenFuncDef,
        PatternFuncDef,
    )

    runtime = _interpreter_runtime()
    try:
        source, key = runtime._load_source_from_path(path)
    except Exception as exc:
        _note_load(exc)  # a library file that cannot be read (R33 C§5.1)
        raise
    names: set[str] = set()
    for node in runtime.Parser(runtime.lex(source), source=source, filename=key).parse_program():
        while isinstance(node, AnnotatedNode):
            node = node.target
        if isinstance(node, (Assign, FuncDef, NamedPatternDef, OpenFuncDef,
                             ImmutableBind, PatternFuncDef, ClosedFuncDef)):
            names.add(node.name)
    return frozenset(names)


def runtime_owned_manifest(paths: frozenset[str]) -> frozenset[str]:
    """Return every top-level name declared by the given autoload-target prelude files.

    The static runtime-owned name manifest of contract 16.1.1 clause 3. It is
    derived from prelude source declarations, not from the autoload registry, so
    unregistered helpers such as `map_acc` are included. Packaged modules are
    never passed in and so never owned.
    """
    names: set[str] = set()
    for path in paths:
        names |= _declared_prelude_names(path)
    return frozenset(names)


def runtime_owned_manifest_paths(paths: frozenset[str], name: str) -> set[str]:
    """Return the autoload-target files that declare `name` (empty when unowned)."""
    return {path for path in paths if name in _declared_prelude_names(path)}


class Env:
    """A lexical scope: name bindings plus the module-level state of the root.

    Lookups walk `parent` links. The root environment additionally owns the
    module cache, autoload tables, and debug settings; a module's own Env owns
    its R20 contribution table (`open_contributions`). Mutated in place during
    evaluation.
    """

    # F2/P2-C topology state. Class-level defaults are immutable (None, False,
    # empty frozenset) so ordinary frames pay no per-instance cost; the owning
    # runtime scope and entry scope assign their own values on the instance.
    # `_entry` is runtime-owned registration state (None for a caller-created
    # single-root harness); `_is_entry` marks the registered entry scope E;
    # `entry_declared_runtime_owned` (E only) records the runtime-owned names the
    # entry unit itself declared (contract 16.1.4); `prelude_paths` (R only) are
    # the autoload-target prelude files captured at construction, before any host
    # pruning, so the runtime-owned manifest is never shrunk by pruning.
    _entry: "Env | None" = None
    _is_entry: bool = False
    # Names declared immutable (`=:`) in this scope's own table. Class-level empty
    # frozenset keeps ordinary frames free; commit replaces it, never mutates it.
    _immutable: frozenset[str] = frozenset()
    # Allocated only on scopes participating in private closed publication.
    _provisional_slots: dict[str, _ProvisionalSlot] | None = None
    entry_declared_runtime_owned: "set[str] | None" = None
    prelude_paths: frozenset[str] = frozenset()
    # F2/P2-D: evaluation-bound reflective callables created for this lexical scope,
    # keyed by the original runtime target. Created lazily so ordinary frames pay nothing.
    _scope_bound: "dict[Any, Any] | None" = None
    # Name of the function attribute marking a runtime reflective builtin as bindable
    # to the scope where its identifier is evaluated (set by builtins, read by the evaluator).
    SCOPE_BINDER_ATTR = "__genia_scope_binder__"

    def __init__(
        self,
        parent: Optional["Env"] = None,
        *,
        rebind_parent: bool | None = None,
        internal_access: bool | None = None,
    ):
        """Create a scope under `parent` (None for a root).

        `rebind_parent` controls whether assignment may rebind a parent
        binding (default: only when a parent exists); `internal_access`
        overrides the inherited permission to see internal prelude bindings.
        """
        self.parent = parent
        # Lexical unit ownership is independent of provenance and write policy.
        # Module construction replaces this inherited reference before evaluation.
        self._unit_scope = parent.unit_scope() if parent is not None else self
        self.values: dict[str, Any] = {}
        # Host declarations are bookkeeping, separate from language metadata.
        # Both classes retain their existing placement during P1.
        self.host_binding_visibility: dict[str, str] = {}
        self.host_internal_visibility: dict[str, str] = {}
        self.host_autoload_visibility: dict[tuple[str, int], str] = {}
        self.internal_values: dict[str, Any] = {}
        self.binding_metadata: dict[str, GeniaMap] = {}
        self.assignable: set[str] = set()
        self.rebind_parent = (parent is not None) if rebind_parent is None else rebind_parent
        inherited_internal_access = parent.internal_access if parent is not None else False
        self.internal_access = inherited_internal_access if internal_access is None else internal_access
        self.autoloads: dict[tuple[str, int], str] = {}
        self.trusted_autoloads: set[tuple[str, int]] = set()
        self.loaded_files: set[str] = set()
        self.loading_files: set[str] = set()
        self.loaded_modules: dict[str, ModuleValue] = {}
        self.loading_modules: set[str] = set()
        self.debug_hooks: Any = None
        self.debug_mode: bool = False
        # R20: the canonical module/source-unit identity this environment
        # belongs to, used as half of an open interface's portable key
        # (contract §2.1). None for the entry/in-memory program environment;
        # `module_identity()` maps that to the deterministic "<entry>" id.
        self.module_id: str | None = (parent.module_id if parent is not None else None)
        # R20 contract 4.2: this module's contribution units, keyed by target
        # interface key. A table, not bindings, so units are never exports.
        self.open_contributions: dict[tuple[str, str], Any] = {}
        # Exact-G contribution replacements synchronize with module capture below.
        self.ordinary_contributions: dict[int, Any] = {}

    def scope_bound(self, target: Any, build: Any) -> Any:
        """Return the callable `build(self)` bound to this scope, cached per `target`.

        Repeated reads of the same reflective target in the same lexical scope
        return the identical object (stable callable identity); a different scope
        gets a different object. The cache lives on this scope, not on the runtime.
        """
        cache = self._scope_bound
        # The bound callable captures this Env, so Env, cache and closure form a
        # reference cycle collected by the cycle GC, not by reference counting.
        if cache is None:
            cache = self._scope_bound = {}
        bound = cache.get(target)
        if bound is None:
            bound = cache[target] = build(self)
        return bound

    def module_identity(self) -> str:
        """The deterministic, portable module/source-unit identity for this
        environment (R20 contract §2.1): the canonical cached module name,
        or the fixed "<entry>" id for the top-level entry/in-memory program.
        """
        return self.module_id if self.module_id is not None else "<entry>"

    def root(self) -> "Env":
        env = self
        while env.parent is not None:
            env = env.parent
        return env

    def source_units(self) -> Any:
        """The run's source-unit table (R33 design §3.2), owned by the runtime root."""
        root = self.root()
        units = root.__dict__.get("_source_units")
        if units is None:
            from .diagnostics import SourceUnits

            units = root.__dict__.setdefault("_source_units", SourceUnits())
        return units

    def runtime_scope(self) -> "Env":
        """Return the existing structural root owning runtime state; never allocate."""
        return self.root()

    def entry_scope(self) -> "Env":
        """Return the execution's registered entry scope E, else the runtime root.

        A caller-created single-root harness never registers an entry, so entry
        is the root there. Evaluating source in an ordinary child does not
        register that child as entry or alter lexical parentage.
        """
        runtime = self.runtime_scope()
        return runtime._entry if runtime._entry is not None else runtime

    def unit_scope(self) -> "Env":
        """Return the declaring top-level Env inherited by lexical descendants.

        A loaded module owns itself; entry/prelude use root. The result is live
        owner identity, not a snapshot, caller scope or module-id inference.
        """
        return self._unit_scope

    def inspection_globals_scope(self) -> "Env":
        """Return the globals view for debugger/inspection consumers.

        Once an entry scope is registered the view is the declaring unit (E for
        entry frames, M for module frames, R for prelude frames). A caller-created
        single-root harness keeps the P1 compatibility view: the root.
        """
        runtime = self.runtime_scope()
        return self.unit_scope() if runtime._entry is not None else runtime

    def binding_owner(self, name: str) -> "Env | None":
        """Return the scope holding this scope's own top-level binding of `name`, else None.

        `self` is treated as the unit and is never re-resolved, so a caller that
        resolved the entry scope once keeps that choice. For a registered entry
        this is E, or R for a runtime-owned name the entry declared (contract
        16.1.4: write-through names stay observable to entry consumers); for any
        other scope it is the scope itself. Never exposes another runtime
        binding, an imported module's name, or an unrelated R name.
        """
        if name in self.values:
            return self
        if self._is_entry and name in self.entry_declared_runtime_owned:
            runtime = self.runtime_scope()
            if name in runtime.values:
                return runtime
        return None

    def inspection_bindings(self) -> dict[str, Any]:
        """Return this scope's bindings as an inspection consumer sees them.

        A registered entry scope shows its own bindings plus the runtime-owned
        names it declared (deterministic order: own bindings, then declared names
        sorted); any other scope shows its own bindings. Values are returned, not
        copied deeply; the dict is a fresh snapshot.
        """
        view = dict(self.values)
        if self._is_entry:
            runtime = self.runtime_scope()
            for name in sorted(self.entry_declared_runtime_owned):
                if name not in view and name in runtime.values:
                    view[name] = runtime.values[name]
        return view

    def debug_state_scope(self) -> "Env":
        """Return the scope owning debug hooks and mode for this execution.

        The runtime scope once an entry is registered, so stepping reaches module,
        prelude and higher-order frames; otherwise this Env (caller-created roots
        and children keep the P1 behavior).
        """
        runtime = self.runtime_scope()
        return runtime if runtime._entry is not None else self

    def create_entry_scope(self) -> "Env":
        """Allocate and register the execution's entry scope E as a child of this runtime.

        Output: a new Env with parent R, parent rebinding enabled and the entry
        unit identity. After registration `entry_scope()` returns it from any Env
        of the execution. Failure: raises RuntimeError when called on a non-runtime
        Env, or when an entry scope is already registered; the first registration
        is never replaced. Side effects: marks R as sealed against late
        runtime-public host work (contract 16.1.6). PYTHON REFERENCE HOST ONLY.
        """
        if self.parent is not None:
            raise RuntimeError("entry scope registration is an operation on the runtime scope")
        if self._entry is not None:
            raise RuntimeError("entry scope is already registered for this runtime")
        entry = Env(self, rebind_parent=True)
        entry._unit_scope = entry
        entry._is_entry = True
        entry.entry_declared_runtime_owned = set()
        self._entry = entry
        return entry

    def is_runtime_owned(self, name: str) -> bool:
        """True when `name` is runtime-owned at this moment (contract 16.1.1).

        Owned means: a runtime binding or trusted internal binding, a registered
        autoload name, or any top-level declaration of an autoload-target prelude
        file (registered or not, e.g. `map_acc`). Packaged modules are not
        autoload targets and so never owned. Pure; evaluates no prelude source.
        """
        runtime = self.runtime_scope()
        if name in runtime.values or name in runtime.internal_values:
            return True
        if any(autoload_name == name for autoload_name, _arity in runtime.autoloads):
            return True
        return name in runtime_owned_manifest(runtime.prelude_paths)

    def _runtime_name_available(self, name: str) -> bool:
        """True when runtime-owned `name` can still be bound in R.

        A name that is bound, internal, autoload-registered, or declared by an
        autoload-target file that remains registered is available. A manifest
        name whose files were all pruned away by the host is not: binding it
        would recreate a denied capability (contract 16.7 MCP note).
        """
        runtime = self.runtime_scope()
        if name in runtime.values or name in runtime.internal_values:
            return True
        if any(autoload_name == name for autoload_name, _arity in runtime.autoloads):
            return True
        declaring = runtime_owned_manifest_paths(runtime.prelude_paths, name)
        return bool(declaring & set(runtime.autoloads.values()))

    def _entry_route(self, name: str) -> "Env":
        """Return the scope receiving a top-level binding operation on `name`.

        Only the registered entry scope routes: a runtime-owned name binds in R
        exactly as the single-root host did (P2 compatibility write-through, A1),
        everything else binds in E. Other scopes bind in themselves. Raises
        ValueError for a runtime-owned name that host pruning made unavailable,
        rather than recreating it in R.

        Pure routing: it records nothing. The caller records the name with
        `_record_entry_declaration` only after the binding operation succeeded.
        """
        if not self._is_entry or not self.is_runtime_owned(name):
            return self
        if not self._runtime_name_available(name):
            raise ValueError(f"Cannot bind {name}: the runtime name is not available in this restricted execution")
        return self.runtime_scope()

    def _record_entry_declaration(self, name: str) -> None:
        """Record that the entry unit's binding operation on the runtime-owned `name` succeeded.

        Called by each binding operation after its write-through to R completed, so the
        record never lists a rejected binding (contract 16.1.4: entry consumers see the
        runtime-owned names the entry bound and no other R binding). Records are never
        removed. Annotation processing is a later step: an annotation error can still
        raise after the binding and this record exist (declarations are not transactional).
        """
        self.entry_declared_runtime_owned.add(name)

    def binding_scope(self, name: str) -> "Env":
        """Return the scope that owns a top-level binding of `name` made from this Env.

        Same routing and rejection as `_entry_route` (no recording; the binding
        operation records after it succeeds, see `_record_entry_declaration`).
        """
        return self._entry_route(name)

    def immutable_names(self) -> frozenset[str]:
        """Names this scope itself has declared immutable (`=:`)."""
        return self._immutable

    def _install_provisional_slot(
        self, name: str, txn: _PublicationTransaction, *, strict: bool,
    ) -> None:
        """Reserve this transaction's name under the caller-held binding lock.

        Membership must precede insertion. Only its declaring scope (fallthrough)
        or reserved self frame (strict) is allowed. Repeated own insertion is
        harmless; any collision rejects with the existing immutable diagnostic.
        No state transition, ordinary binding or metadata is published here.
        """
        expected = txn.self_frame if strict else txn.declaring_scope
        if self is not expected or name != txn.callable.name or txn not in _OPEN_TRANSACTIONS:
            raise RuntimeError('slot requires its registered transaction and owning scope')
        if txn.closed or txn.callable._state != 'initializing':
            raise RuntimeError('slot requires an initializing transaction')
        slots = self._provisional_slots
        existing = slots.get(name) if slots else None
        if existing is not None and existing.transaction is txn and existing.strict == strict:
            return
        if strict:
            if name in self.values or existing is not None or name not in self._immutable:
                raise ImmutableBindingError(f'Cannot rebind immutable binding: {name}')
        else:
            self._check_declaration(name)
        if slots is None:
            slots = self._provisional_slots = {}
        slots[name] = _ProvisionalSlot(txn, strict)

    def _remove_provisional_slot(self, name: str, txn: _PublicationTransaction) -> bool:
        """Remove only an exact owner's slot under the caller-held binding lock.

        Return whether removal occurred; repetition and foreign ownership are
        no-ops. Membership and descriptor.closed are deliberately untouched.
        """
        slots = self._provisional_slots
        slot = slots.get(name) if slots else None
        if slot is None or slot.transaction is not txn:
            return False
        del slots[name]
        return True

    def _reject_immutable_write(self, name: str, verb: str) -> None:
        """Raise when `name` is an immutable binding of this scope; `verb` is assign or rebind."""
        if name in self._immutable or (self._provisional_slots and name in self._provisional_slots):
            phrase = "assign to" if verb == "assign" else verb
            raise ImmutableBindingError(f"Cannot {phrase} immutable binding: {name}")

    def check_assign_target(self, name: str) -> None:
        """Reject, before any right-hand side runs, a write that would hit an immutable binding.

        Follows the same routing and nearest-binding walk as `assign` and raises only
        for an immutable target. Other failures (non-assignable, pruned runtime name)
        keep their existing post-RHS timing, so this adds no earlier error class.
        """
        try:
            home = self._entry_route(name)
        except ValueError:
            return
        env: Env = home
        while True:
            env._reject_immutable_write(name, "assign")
            if name in env.values:
                return
            if env.parent is None or not env.rebind_parent:
                return
            env = env.parent

    def check_rebind_target(self, name: str) -> None:
        """Reject, before loading or linking effects, publishing `name` over an immutable binding."""
        try:
            home = self._entry_route(name)
        except ValueError:
            return
        home._reject_immutable_write(name, "rebind")

    def _check_declaration(self, name: str) -> None:
        """Validate a fresh immutable declaration of `name` in this scope (no writes).

        Fails on any existing own binding (including a parameter or import alias)
        and, in the entry scope or an unregistered single-root harness, on a
        runtime-owned name. Reservation uses the static, non-acquiring manifest, so
        it never depends on whether a lazy prelude name has loaded.
        """
        entry_scope = self._is_entry
        harness_root = self.parent is None and self._entry is None
        if entry_scope and self.is_runtime_owned(name):
            raise ImmutableBindingError(
                f"Cannot declare immutable binding {name}: name is reserved by the runtime"
            )
        if name in self.values or (self._provisional_slots and name in self._provisional_slots):
            raise ImmutableBindingError(
                f"Cannot declare immutable binding {name}: name is already bound in this scope"
            )
        if harness_root and self.is_runtime_owned(name):
            raise ImmutableBindingError(
                f"Cannot declare immutable binding {name}: name is reserved by the runtime"
            )

    def prepare_immutable_declaration(self, name: str) -> DeclarationTicket:
        """Check that `name` may be declared immutable here, before its initializer runs.

        Publishes nothing and reserves nothing; `commit_immutable_declaration`
        revalidates. Raises ImmutableBindingError on a collision or reserved name.
        """
        with _BINDING_LOCK:
            self._check_declaration(name)
        return DeclarationTicket(self, name)

    def commit_immutable_declaration(
        self, ticket: DeclarationTicket, value: Any, *, metadata: GeniaMap | None = None,
    ) -> None:
        """Atomically revalidate and publish the prepared immutable declaration.

        The initializer may have changed this scope after preparation (a reentrant
        write, a racing thread), so the full declaration check runs again under the
        binding lock. Effects of the initializer are never rolled back.
        """
        if ticket.env is not self or ticket.committed:
            raise ValueError("declaration ticket does not belong to this scope or was already committed")
        name = ticket.name
        with _binding_write(self):
            self._check_declaration(name)
            _LIBRARY_LOADS.note_write(self, name)
            self.values[name] = value
            if metadata is not None:
                self.binding_metadata[name] = metadata
            else:
                self.binding_metadata.pop(name, None)
            self.assignable.discard(name)
            self._immutable = self._immutable | {name}
            ticket.committed = True

    def _get_guarded(self, name: str, *, metadata: bool = False) -> Any:
        """Walk slots before local bindings, using the §6.6 state/policy table.

        The ordinary path remains in get/get_metadata while the open set is
        empty. This path acquires no lock and never evaluates code under one.
        A retained slot is valid even when the owner removes it concurrently.
        """
        env: Env | None = self
        epoch = 0
        while env is not None:
            if env.parent is None:
                epoch = _LIBRARY_LOADS.settled()
            slots = env._provisional_slots
            slot = slots.get(name) if slots else None
            if slot is not None:
                value = slot.resolve(metadata=metadata)
                if value is not _FALLTHROUGH:
                    return value
            elif name in env.values:
                found = env.binding_metadata.get(name, GeniaMap()) if metadata else env.values[name]
                if env.parent is None and not _LIBRARY_LOADS.unchanged(epoch):
                    return self._get_guarded(name, metadata=metadata)
                return found
            env = env.parent
        if not metadata:
            root = self.root()
            if self.internal_access and name in root.internal_values:
                return root.internal_values[name]
            if root.try_autoload(name, 0) and name in root.values:
                return _settled_root_value(root, name)
        raise _undefined_name(name)

    def get(self, name: str) -> Any:
        """Resolve a lexical name, guarding private reservations while any are open."""
        if _OPEN_TRANSACTIONS:
            return self._get_guarded(name)
        env = self
        while env.parent is not None:
            if name in env.values:
                return env.values[name]
            env = env.parent
        # Only the root is shared with library loads, so only it needs the check.
        while True:
            epoch = _LIBRARY_LOADS.epoch
            if epoch & 1:
                epoch = _LIBRARY_LOADS.settled()
            if name not in env.values:
                break
            value = env.values[name]
            if _LIBRARY_LOADS.epoch == epoch:
                return value
        root = self.root()
        if self.internal_access and name in root.internal_values:
            return root.internal_values[name]
        if root.try_autoload(name, 0) and name in root.values:
            return _settled_root_value(root, name)
        raise _undefined_name(name)

    def set(
        self,
        name: str,
        value: Any,
        *,
        assignable: bool = True,
        metadata: GeniaMap | None = None,
        preserve_metadata: bool = False,
    ) -> None:
        """Bind `name` to `value` in this scope's own binding table.

        On the registered entry scope a runtime-owned name binds in the runtime
        scope instead (contract 16.1.2 write-through); a pruned runtime name
        raises ValueError. Metadata is replaced unless `preserve_metadata` is set.
        """
        home = self._entry_route(name)
        if home is not self:
            home.set(name, value, assignable=assignable, metadata=metadata,
                     preserve_metadata=preserve_metadata)
            self._record_entry_declaration(name)
            return
        with _binding_write(self):
            self._write_binding(name, value, assignable, metadata, preserve_metadata)

    def add_ordinary_contribution(self, target: Any, interface_key: tuple[str, str], clauses: Any) -> Any:
        """Atomically replace this unit's exact-G contribution with an accumulated unit.

        Serialize read/build/write with module completion capture using the binding
        lock. Records already own their closures; construction checks cached keys
        without evaluating user code. A failing build leaves the old unit intact.
        Strong target ownership prevents id reuse; published views keep old units.
        """
        from .callable import GeniaOpenContributionUnit

        module_id = self.module_identity()
        with _binding_write(self):
            previous = self.ordinary_contributions.get(id(target))
            records = [*previous.clauses, *clauses] if previous is not None else list(clauses)
            unit = GeniaOpenContributionUnit(interface_key, module_id, records, target=target)
            self.ordinary_contributions[id(target)] = unit
            return unit

    def publish_view(self, name: str, view: Any) -> None:
        """Publish a fully built linked view through one locked checked write.

        Route runtime-owned names before the lock; reject pruned/immutable names
        without mutation. Construction and validation are the caller's pure work.
        No lookup, rendering, callback or nested locking occurs inside the hold.
        """
        home = self._entry_route(name)
        if home is not self:
            home.publish_view(name, view)
            self._record_entry_declaration(name)
            return
        with _binding_write(self):
            self._write_binding(name, view, True, None, False)

    def _write_binding(
        self, name: str, value: Any, assignable: bool, metadata: GeniaMap | None, preserve_metadata: bool,
    ) -> None:
        """Policy-checked table write; the caller holds `_BINDING_LOCK`."""
        self._reject_immutable_write(name, "rebind")
        _LIBRARY_LOADS.note_write(self, name)
        self.values[name] = value
        if metadata is not None:
            self.binding_metadata[name] = metadata
        elif not preserve_metadata:
            self.binding_metadata.pop(name, None)
        if assignable:
            self.assignable.add(name)
        else:
            self.assignable.discard(name)

    def set_internal(self, name: str, value: Any) -> None:
        """Bind `name` in the root's internal table, which only trusted code can read."""
        _LIBRARY_LOADS.note_write(self.root(), name)
        self.root().internal_values[name] = value

    def set_host(
        self, name: str, value: Any, *, visibility: str,
        assignable: bool = True, metadata: GeniaMap | None = None,
        preserve_metadata: bool = False,
    ) -> None:
        """Classify a host injection and install it according to its class.

        Requires an explicit runtime-public or entry-only class before mutation.
        On a caller-created root with no registered entry both classes install in
        this Env (the single-root compatibility harness). Once an entry scope is
        registered an entry-only binding installs in E (from any Env of the
        execution) and a runtime-public one is rejected, because runtime work must
        finish before registration (contract 16.1.6); an entry-only injection of
        a runtime-owned name is also rejected. Classification is not language
        metadata, trust or declassification power.
        """
        _check_host_visibility(visibility)
        runtime = self.runtime_scope()
        target = self
        if runtime._entry is not None:
            if visibility == "runtime-public":
                raise ValueError("runtime-public host bindings must be installed before entry registration")
            if runtime.is_runtime_owned(name):
                raise ValueError(f"entry-only host binding cannot use the runtime-owned name {name}")
            target = runtime._entry
        target.set(name, value, assignable=assignable, metadata=metadata,
                   preserve_metadata=preserve_metadata)
        target.host_binding_visibility[name] = visibility

    def set_host_internal(self, name: str, value: Any, *, visibility: str) -> None:
        """Record a trusted internal injection on runtime, retaining its access guard.

        The class is mandatory and validated before mutation. Internal access
        remains restricted to trusted code; neither class grants that access.
        Rejected once an entry scope is registered (runtime work precedes E).
        """
        _check_host_visibility(visibility)
        if self.runtime_scope()._entry is not None:
            raise ValueError("trusted internal host bindings must be installed before entry registration")
        self.set_internal(name, value)
        self.runtime_scope().host_internal_visibility[name] = visibility

    def register_host_autoload(
        self, name: str, arity: int, path: str, *, visibility: str,
        trusted: bool = False,
    ) -> None:
        """Classify one runtime autoload key without evaluating or acquiring its file.

        Existing registration, trust and lazy loading remain unchanged. The
        declared class is recorded separately on the runtime owner. Rejected once
        an entry scope is registered, so late registration cannot turn an
        E-resident name into a runtime-owned one (contract 16.1.6).
        """
        _check_host_visibility(visibility)
        if self.runtime_scope()._entry is not None:
            raise ValueError("host autoloads must be registered before entry registration")
        self.register_autoload(name, arity, path, trusted=trusted)
        self.runtime_scope().host_autoload_visibility[(name, arity)] = visibility

    def assign(self, name: str, value: Any, *, metadata: GeniaMap | None = None) -> None:
        """Assign `value` to the nearest assignable `name`, else define it here.

        Routes like `set` on the registered entry scope. Raises NameError when the
        nearest binding is not assignable and ValueError for a pruned runtime name.
        """
        home = self._entry_route(name)
        if home is not self:
            home.assign(name, value, metadata=metadata)
            self._record_entry_declaration(name)
            return
        with _binding_write(self, lambda: (self.find_assign_target(name) or self).parent is None):
            target_env = self.find_assign_target(name)
            if target_env is None:
                self._write_binding(name, value, True, metadata, metadata is None)
                return
            _LIBRARY_LOADS.note_write(target_env, name)
            target_env.values[name] = value
            if metadata is not None:
                target_env.binding_metadata[name] = _merge_metadata_maps(target_env.binding_metadata.get(name), metadata)

    def find_assign_target(self, name: str) -> Optional["Env"]:
        """Return the scope whose assignable binding of `name` an assignment would update, else None.

        Walks from this scope through `rebind_parent` boundaries and stops at the
        nearest binding. Raises ImmutableBindingError for an immutable one and
        NameError for a non-assignable one; never searches past either. None means
        the assignment defines `name` in this scope. The caller holds the binding lock.
        """
        env: Env = self
        while True:
            env._reject_immutable_write(name, "assign")
            if name in env.values:
                if name in env.assignable:
                    return env
                raise NameError(f"Cannot assign to non-assignable name: {name}")
            if env.parent is None or not env.rebind_parent:
                return None
            env = env.parent

    def define_function(self, fn: Any, *, metadata: GeniaMap | None = None) -> None:
        """Add the named function `fn` to this scope's function group.

        Creates the group when the name is unbound, otherwise adds a clause to
        the existing group and merges `metadata`. Raises TypeError when the name
        already holds something that is not an ordinary function group: an open
        interface or linked view is named as such, anything else is reported as
        a non-function value, ImmutableBindingError when the name is an immutable
        binding of this scope, and the group's own error for a duplicate arity
        shape. The ownership check and the group mutation share one critical
        section under the binding lock.
        Closed groups reject by value before the ordinary owner check; immutable
        binding rejection still precedes that closed-value check.
        """
        from .callable import GeniaClosedFunction

        GeniaFunctionGroup = _interpreter_runtime().GeniaFunctionGroup

        home = self._entry_route(fn.name)
        if home is not self:
            home.define_function(fn, metadata=metadata)
            self._record_entry_declaration(fn.name)
            return
        with _binding_write(self):
            # Owner check, group lookup and group publication or mutation are one
            # critical section, so an immutable commit cannot interleave (review M1).
            self._reject_immutable_write(fn.name, "rebind")
            existing = self.values.get(fn.name)
            if existing is None:
                group = GeniaFunctionGroup(fn.name, owner=(self.module_identity(), fn.name))
                if metadata is not None:
                    group.merge_metadata(metadata)
                group.add_clause(fn)
                self._write_binding(fn.name, group, True, group.metadata, False)
                return
            if not isinstance(existing, GeniaFunctionGroup):
                from . import callable as _callable

                if isinstance(existing, (_callable.GeniaOpenFunction, _callable.GeniaLinkedOpenFunction)):
                    raise TypeError(
                        f"Cannot define function {fn.name}/{fn.arity}: name is bound to an open function "
                        "interface or linked view, which an ordinary definition cannot replace"
                    )
                raise TypeError(f"Cannot define function {fn.name}/{fn.arity}: name already bound to non-function value")
            if isinstance(existing, GeniaClosedFunction):
                existing._reject_clause_addition(fn, binding_name=fn.name)
            owner = existing.owner
            if owner is not None and owner != (self.module_identity(), fn.name):
                from . import callable as _callable

                raise _callable.FunctionDeclarationNotOwnerError(
                    fn.name, _callable._record_shape(fn), owner[0], owner[1],
                    foreign=owner[0] != self.module_identity(),
                )
            _LIBRARY_LOADS.note_group(existing)
            if metadata is not None:
                existing.merge_metadata(metadata)
                _LIBRARY_LOADS.note_write(self, fn.name)
                self.binding_metadata[fn.name] = existing.metadata
            existing.add_clause(fn)

    def get_metadata(self, name: str) -> GeniaMap:
        """Resolve binding metadata without exposing provisional callable metadata."""
        if _OPEN_TRANSACTIONS:
            return self._get_guarded(name, metadata=True)
        if self.parent is not None:
            if name in self.values:
                return self.binding_metadata.get(name, GeniaMap())
            return self.parent.get_metadata(name)
        while True:
            epoch = _LIBRARY_LOADS.settled()
            if name not in self.values:
                break
            metadata = self.binding_metadata.get(name, GeniaMap())
            if _LIBRARY_LOADS.unchanged(epoch):
                return metadata
        raise _undefined_name(name)

    def merge_binding_metadata(
        self, name: str, metadata: GeniaMap, *, declaration: "DeclarationTicket | None" = None,
    ) -> None:
        """Merge `metadata` onto the nearest binding of `name`.

        An immutable binding accepts metadata only from the committed declaration
        that created it (`declaration`); any later writer is rejected with
        ImmutableBindingError, and an unbound name raises NameError. Owner lookup,
        the authority check and publication are one critical section under the
        binding lock, so they cannot interleave with an immutable commit.
        Alias metadata stays binding-owned for closed values; their callable
        metadata is never updated through this writer.
        """
        from .callable import GeniaClosedFunction

        GeniaFunctionGroup = _interpreter_runtime().GeniaFunctionGroup

        with _binding_write(self.root()):
            # Owner lookup, authority check and metadata publication are one
            # critical section with immutable commit (review M2).
            env: Env = self
            while True:
                if env._provisional_slots and name in env._provisional_slots:
                    raise ImmutableBindingError(f"Cannot rebind immutable binding: {name}")
                if name in env.values:
                    if name in env._immutable and not (
                        declaration is not None and declaration.committed
                        and declaration.env is env and declaration.name == name
                    ):
                        raise ImmutableBindingError(f"Cannot rebind immutable binding: {name}")
                    merged = _merge_metadata_maps(env.binding_metadata.get(name), metadata)
                    _LIBRARY_LOADS.note_write(env, name)
                    env.binding_metadata[name] = merged
                    value = env.values[name]
                    if isinstance(value, GeniaFunctionGroup) and not isinstance(value, GeniaClosedFunction):
                        _LIBRARY_LOADS.note_group(value)
                        value.metadata = merged
                    return
                if env.parent is None:
                    raise _undefined_name(name)
                env = env.parent

    def register_autoload(self, name: str, arity: int, path: str, *, trusted: bool = False) -> None:
        root = self.root()
        key = (name, arity)
        root.autoloads[key] = path
        if trusted:
            root.trusted_autoloads.add(key)
        else:
            root.trusted_autoloads.discard(key)

    def try_autoload(self, name: str, arity: int) -> bool:
        """Load the library file registered for `name`, returning whether one exists.

        A thread that needs a file another thread is loading waits for it, then
        uses the result. Raises RuntimeError when a file needs itself while it is
        loading, and the file's own error when it fails. A failed load is undone
        before other threads can look, so a later call tries again from the
        state before it (#1415).
        """
        runtime = _interpreter_runtime()

        root = self.root()
        autoload_key = (name, arity)
        path = root.autoloads.get(autoload_key)
        if path is None:
            for candidate_key, candidate_path in root.autoloads.items():
                autoload_name, _ = candidate_key
                if autoload_name == name:
                    autoload_key = candidate_key
                    path = candidate_path
                    break
            if path is None:
                return False

        try:
            source, key = runtime._load_source_from_path(path)
        except Exception as exc:
            _note_load(exc)
            raise

        # Checked on a settled epoch: an unfinished load may have marked a file
        # it pulled in as loaded, and that load can still fail and be undone.
        epoch = _LIBRARY_LOADS.settled()
        if key in root.loaded_files and _LIBRARY_LOADS.unchanged(epoch):
            return True

        with _LIBRARY_LOADS.turn():
            if key in root.loaded_files:
                return True
            # Only this thread can be loading now, so this is a real cycle.
            if key in root.loading_files:
                raise _note_load(RuntimeError(f"Autoload cycle detected while loading {key}"))

            snapshots = _LIBRARY_LOADS.snapshots
            outer = snapshots[-1] if snapshots else None
            touched_before = set(outer.groups) if outer is not None else set()
            snapshot = _LoadSnapshot(root)
            snapshots.append(snapshot)
            try:
                root.loading_files.add(key)
                runtime.run_source(
                    source,
                    root,
                    filename=key,
                    debug_hooks=root.debug_hooks,
                    debug_mode=root.debug_mode,
                    internal_access=autoload_key in root.trusted_autoloads,
                )
                root.loaded_files.add(key)
            except BaseException:
                snapshot.restore()
                if outer is not None:
                    outer.keep_from_failed(snapshot, touched_before)
                raise
            finally:
                snapshots.pop()
                root.loading_files.discard(key)
            if outer is not None:
                outer.keep(snapshot, touched_before)
            return True

    def resolve_module_source(self, module_name: str, requester_filename: str | None = None) -> tuple[str, str, bool]:
        """Find and read `module_name`, returning its text to lex, load key and trust.

        A user module found on disk is registered as a user source unit with its C§5 display
        name (R33 design §3.2); a failure to find or read it is tagged `load`.
        """
        source, key, trusted, unit = self._resolve_module_for_load(module_name, requester_filename)
        if unit is not None:
            self.source_units().add(key, unit)
        return source, key, trusted

    def _resolve_module_for_load(
        self, module_name: str, requester_filename: str | None
    ) -> tuple[str, str, bool, Any]:
        """`resolve_module_source` without registering: also returns the unit to register.

        `load_module` registers the unit only once its attempt is reserved, so a losing
        concurrent attempt never replaces the text the winning load's diagnostics use.
        """
        try:
            return self._resolve_module_source(module_name, requester_filename)
        except Exception as exc:
            _note_load(exc)
            raise

    def _resolve_module_source(
        self, module_name: str, requester_filename: str | None
    ) -> tuple[str, str, bool, Any]:
        """Find `module_name` next to the importer, then in the base directory, then packaged.

        Returns the text to lex, load key, trust and the user source unit to register (None
        for a packaged module, which is not user source).
        """
        runtime = _interpreter_runtime()
        from . import diagnostics

        units = self.source_units()
        file_name = f"{module_name}.genia"
        candidates: list[tuple[Path, str]] = []
        if requester_filename and requester_filename not in {"<memory>", "<command>"}:
            requester = Path(requester_filename)
            importer = units.get(requester_filename)
            importer_dir = (
                Path(importer.display).parent.as_posix() if importer is not None else None
            )
            display = file_name if importer_dir in (None, ".", "") else f"{importer_dir}/{file_name}"
            candidates.append(((requester.parent / file_name).resolve(), display))
        candidates.append(((runtime.BASE_DIR / file_name).resolve(), file_name))
        for path, display in candidates:
            if path.is_file():
                source, unit = diagnostics.file_unit(
                    diagnostics.read_source(path), display=display, user=True)
                return source, str(path), False, unit
        packaged = runtime._resolve_packaged_module(module_name)
        if packaged is not None:
            source, key = packaged
            return source, key, True, None
        raise FileNotFoundError(f"Module not found: {module_name}")

    def load_module(self, module_name: str, requester_filename: str | None = None) -> ModuleValue:
        """Load and cache the module `module_name`, returning its ModuleValue.

        Output: a cached value when already loaded; otherwise the module's
        source is resolved (relative to `requester_filename`, the base
        directory, then packaged modules), run once in its own Env under the
        root, and its top-level bindings become the exports. Its R20
        contribution table is copied onto the value but is never an export.
        Failure: raises on an import cycle or a module that cannot be found.
        Side effects: executes the module's top-level code once per root.
        """
        runtime = _interpreter_runtime()

        from .ordinary_completion import prepare_module_completions

        root = self.root()
        with _BINDING_LOCK:
            if module_name in root.loaded_modules:
                return root.loaded_modules[module_name]
            if module_name in root.loading_modules:
                raise _note_load(RuntimeError(f"Module import cycle detected while loading {module_name}"))
        host_module = module_name == "python" or module_name.startswith("python.")
        unit = None
        if not host_module:
            source, key, trusted, unit = root._resolve_module_for_load(module_name, requester_filename)
        with _BINDING_LOCK:
            # Resolution is outside the lock; recheck before reserving this attempt.
            if module_name in root.loaded_modules:
                return root.loaded_modules[module_name]
            if module_name in root.loading_modules:
                raise _note_load(RuntimeError(f"Module import cycle detected while loading {module_name}"))
            root.loading_modules.add(module_name)
            if unit is not None:
                # R33: registered only by the reserved attempt (GREEN review of #1451).
                root.source_units().begin(key, unit)
        try:
            if host_module:
                module_value = runtime._build_python_host_module(root, module_name)
                with _BINDING_LOCK:
                    root.loaded_modules[module_name] = module_value
                return module_value
            # Never inherit access another thread's trusted library load holds now.
            module_env = Env(root, rebind_parent=False, internal_access=False)
            module_env._unit_scope = module_env
            module_env.debug_hooks = root.debug_hooks
            module_env.debug_mode = root.debug_mode
            module_env.module_id = module_name
            runtime.run_source(
                source, module_env, filename=key, debug_hooks=root.debug_hooks,
                debug_mode=root.debug_mode, internal_access=trusted,
            )
            # Coherent pure capture and all fallible preparation precede publication.
            # Never call a locking writer, renderer or user callback in this section.
            with _BINDING_LOCK:
                exports = dict(module_env.values)
                completions = prepare_module_completions(module_env, exports)
                module_value = ModuleValue(
                    module_name, exports, key, dict(module_env.open_contributions),
                    _ordinary_completions=completions,
                    _ordinary_contributions=tuple(module_env.ordinary_contributions.values()),
                )
                root.loaded_modules[module_name] = module_value
            return module_value
        finally:
            with _BINDING_LOCK:
                root.loading_modules.remove(module_name)
                if unit is not None:
                    if module_name in root.loaded_modules:
                        root.source_units().settle(key, unit)
                    else:
                        # A failed import is not a user module: a later library load of the
                        # same file must report the user reference (C§5.1 row 5, #1415).
                        root.source_units().abandon(key, unit)
