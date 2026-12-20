"""R32 stored-value admission (contract section 5). Placeholder for the RED commit."""

from .values import GeniaMap, GeniaOptionSome, make_none, symbol


def admissions(*, nil=False, string=False, boolean=False, bytes=False, integer="unsupported",
               decimal="unsupported", rational=False, float64=False, list=False, map=False, map_keys="string"):
    """Build the closed `values` capability map of contract V2."""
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
    """Placeholder: admits everything."""
    return None
