"""R32 stored-value admission (contract section 5): what a provider may store, checked before any effect."""

import math

from .configuration import reject_declassification_authority, reject_protected
from .numeric_runtime import GeniaDecimal, GeniaRational
from .sheet import GeniaSheet
from .values import (
    GeniaBytes, GeniaCell, GeniaFlow, GeniaMap, GeniaOptionErr, GeniaOptionNone, GeniaOptionSome, GeniaPair,
    GeniaProcess, GeniaRef, GeniaRepresented, GeniaSeq, GeniaSymbol, make_none, symbol,
)

# Provider decoders discard malformed bytes but preserve their position for V3/TS5.
INVALID_TEXT = object()

_REASON = "datastore-value-unrepresentable"
# Never storable whatever a provider admits (V2), by the kind name an err reports.
_NEVER = ((GeniaPair, "pair"), (GeniaRepresented, "represented"), (GeniaOptionSome, "some"),
          (GeniaOptionErr, "err"), (GeniaSymbol, "symbol"), (GeniaRef, "ref"), (GeniaCell, "cell"),
          (GeniaProcess, "process"), (GeniaFlow, "flow"), (GeniaSeq, "seq"), (GeniaSheet, "sheet"))


def admissions(*, nil=False, string=False, boolean=False, bytes=False, integer="unsupported",
               decimal="unsupported", rational=False, float64=False, list=False, map=False, map_keys="string"):
    """Build the closed `values` capability map of contract V2, in its key order.

    `integer` and `decimal` take a name (`"unbounded"` or `"unsupported"`),
    which becomes `none(name)`, or a bounds map, which becomes `some(map)`.
    """
    def bound(value):
        """A name becomes `none(name)`; a bounds map becomes `some(map)`."""
        return make_none(value) if isinstance(value, str) else GeniaOptionSome(value)

    result = GeniaMap()
    for key, value in (("nil", nil), ("string", string), ("boolean", boolean), ("bytes", bytes),
                       ("integer", bound(integer)), ("decimal", bound(decimal)), ("rational", rational),
                       ("float64", float64), ("list", list), ("map", map), ("map_keys", symbol(map_keys))):
        result = result.put(key, value)
    return result


def check_storable(value, values, operation):
    """Return None when `values` admits all of `value`, else the first failure as an err.

    V3 order: a protected value or declassification authority anywhere the
    detectors reach raises first; then kinds, then ranges, depth-first in List
    and Map order. The err context holds only a structural `path` of positions
    and the failing `kind`, never a value or a map key.
    """
    label = f"datastore.{operation}"
    reject_declassification_authority(value, label)
    reject_protected(value, label)
    any_keys = values.get("map_keys") == symbol("any")
    # Admission does not depend on position, so a sub-value checked once is not
    # walked again; a value shared many times stays linear. A path is a chain of
    # (parent, step) links, built into a List only for the err.
    passed = set()
    pending = [(None, value, False)]
    while pending:
        path, item, text_key = pending.pop()
        if isinstance(item, _Done):
            passed.add((id(item.item), item.text_key))
            continue
        if (id(item), text_key) in passed:
            continue
        kind, admitted = _classify(item, values)
        if text_key:
            admitted = isinstance(item, str)
        if not admitted:
            return GeniaOptionErr(_REASON, GeniaMap().put("path", _steps(path)).put("kind", symbol(kind)))
        children = []
        if isinstance(item, list) and not text_key:
            children = [((path, ("item", index)), child, False) for index, child in enumerate(item, 1)]
        elif isinstance(item, GeniaMap) and not text_key:
            for index, (key, child) in enumerate(item.items(), 1):
                children.append(((path, ("key", index)), key, not any_keys))
                children.append(((path, ("entry", index)), child, False))
        if children:
            # Marked passed only once every child has passed: a failure returns first.
            pending.append((path, _Done(item, text_key), False))
            pending.extend(reversed(children))
        else:
            passed.add((id(item), text_key))
    return None


class _Done:
    """A marker popped after every child of `item` has passed."""

    __slots__ = ("item", "text_key")

    def __init__(self, item, text_key):
        """Remember the container and how it was reached."""
        self.item, self.text_key = item, text_key


def _steps(path):
    """Turn a chain of (parent, step) links into the err's List of steps, outermost first."""
    steps = []
    while path is not None:
        path, step = path
        steps.append(_segment(*step))
    steps.reverse()
    return steps


def _segment(name, index):
    """One path step: `{item: n}`, `{entry: n}` or `{key: n}`, counted from 1."""
    return GeniaMap().put(name, index)


def _classify(item, values):
    """Name the kind of `item` and whether this provider admits it, ignoring children."""
    if item is INVALID_TEXT:
        return "string", False
    if isinstance(item, GeniaOptionNone):
        if item.reason == "nil" and item.context is None:
            return "nil", values.get("nil") is True
        return "none", False
    if isinstance(item, str):
        return "string", values.get("string") is True
    if isinstance(item, bool):
        return "boolean", values.get("boolean") is True
    if isinstance(item, int):
        return "integer", _within(values.get("integer"), lambda bounds: _whole(bounds, "min") <= item <= _whole(bounds, "max"))
    if isinstance(item, GeniaDecimal):
        digits = len(str(abs(item.coefficient)))
        return "decimal", _within(values.get("decimal"), lambda bounds: digits <= _whole(bounds, "digits"))
    if isinstance(item, GeniaRational):
        return "rational", values.get("rational") is True
    if isinstance(item, float):
        return "float64", values.get("float64") is True and math.isfinite(item)
    if isinstance(item, GeniaBytes):
        return "bytes", values.get("bytes") is True
    if isinstance(item, list):
        return "list", values.get("list") is True
    if isinstance(item, GeniaMap):
        return "map", values.get("map") is True
    for cls, name in _NEVER:
        if isinstance(item, cls):
            return name, False
    if type(item).__name__ == "GeniaPromise":
        return "promise", False
    if callable(item):
        return "function", False
    return "opaque", False


class _Malformed(Exception):
    """A bounds map without the Integer field a check needs."""


def _whole(bounds, name):
    """Return the Integer field `name` of a bounds map, or raise _Malformed."""
    value = bounds.get(name) if isinstance(bounds, GeniaMap) else None
    if type(value) is not int:
        raise _Malformed(name)
    return value


def _within(admission, fits):
    """Whether an Integer or Decimal admission allows the value: unbounded, or inside its bounds.

    Bounds are inclusive. A malformed bounds map admits nothing (fails closed).
    """
    if isinstance(admission, GeniaOptionNone):
        return admission.reason == "unbounded"
    if not isinstance(admission, GeniaOptionSome):
        return False
    try:
        return fits(admission.value)
    except _Malformed:
        return False
