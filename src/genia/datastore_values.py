"""R32 stored-value admission (contract section 5): what a provider may store, checked before any effect."""

import math

from .configuration import reject_declassification_authority, reject_protected
from .numeric_runtime import GeniaDecimal, GeniaRational
from .sheet import GeniaSheet
from .values import (
    GeniaBytes, GeniaCell, GeniaFlow, GeniaMap, GeniaOptionErr, GeniaOptionNone, GeniaOptionSome, GeniaPair,
    GeniaProcess, GeniaRef, GeniaRepresented, GeniaSeq, GeniaSymbol, make_none, symbol,
)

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
    pending = [((), value, False)]
    while pending:
        path, item, text_key = pending.pop()
        kind, admitted = _classify(item, values)
        if text_key:
            admitted = isinstance(item, str)
        if not admitted:
            return GeniaOptionErr(_REASON, GeniaMap().put("path", [_segment(*step) for step in path])
                                  .put("kind", symbol(kind)))
        children = []
        if isinstance(item, list) and not text_key:
            children = [(path + (("item", index),), child, False) for index, child in enumerate(item, 1)]
        elif isinstance(item, GeniaMap) and not text_key:
            for index, (key, child) in enumerate(item.items(), 1):
                children.append((path + (("key", index),), key, not any_keys))
                children.append((path + (("entry", index),), child, False))
        pending.extend(reversed(children))
    return None


def _segment(name, index):
    """One path step: `{item: n}`, `{entry: n}` or `{key: n}`, counted from 1."""
    return GeniaMap().put(name, index)


def _classify(item, values):
    """Name the kind of `item` and whether this provider admits it, ignoring children."""
    if isinstance(item, GeniaOptionNone):
        if item.reason == "nil":
            return "nil", values.get("nil") is True
        return "none", False
    if isinstance(item, str):
        return "string", values.get("string") is True
    if isinstance(item, bool):
        return "boolean", values.get("boolean") is True
    if isinstance(item, int):
        return "integer", _within(values.get("integer"), lambda bounds: bounds.get("min") <= item <= bounds.get("max"))
    if isinstance(item, GeniaDecimal):
        digits = len(str(abs(item.coefficient)))
        return "decimal", _within(values.get("decimal"), lambda bounds: digits <= bounds.get("digits"))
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


def _within(admission, fits):
    """Whether an Integer or Decimal admission allows the value: unbounded, or inside its bounds."""
    if isinstance(admission, GeniaOptionNone):
        return admission.reason == "unbounded"
    return isinstance(admission, GeniaOptionSome) and fits(admission.value)
