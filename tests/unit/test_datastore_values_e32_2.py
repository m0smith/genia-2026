"""R32 stored-value admission, V1 to V6 (contract section 5), issue #1393 E32-2."""

import pytest

from genia import make_global_env, run_source
from genia.datastore_values import admissions, check_storable
from genia.utf8 import format_debug
from genia.values import GeniaOptionErr

ALL = admissions(nil=True, string=True, boolean=True, bytes=True, integer="unbounded", decimal="unbounded",
                 rational=True, float64=True, list=True, map=True, map_keys="any")
NONE = admissions()


def _value(source):
    """Evaluate a Genia expression for the check."""
    return run_source(source, make_global_env([]))


def _check(source, values=ALL, operation="submit"):
    """Return the check's err as text, or None when the value is storable."""
    result = check_storable(_value(source), values, operation)
    assert result is None or isinstance(result, GeniaOptionErr)
    return None if result is None else format_debug(result)


def _unrepresentable(path, kind):
    """The expected err, with the proposed path and kind vocabulary."""
    return f'err("datastore-value-unrepresentable", {{path: {path}, kind: {kind}}})'


@pytest.mark.parametrize("source", [
    "nil", '"text"', "true", 'utf8_encode("x")', "12345678901234567890123", "1.25", "rational(1, 3)",
    "float64(0.5)", "[1, [2, nil]]", '{a: 1, b: {c: "d"}}', 'map_put({}, 1, "integer key")', "[]", "{}",
])
def test_every_admitted_kind_is_storable(source):
    """With every kind admitted, plain data passes unchanged."""
    assert _check(source) is None


@pytest.mark.parametrize("source, kind", [
    ("nil", "nil"), ('"text"', "string"), ("true", "boolean"), ('utf8_encode("x")', "bytes"), ("1", "integer"),
    ("1.5", "decimal"), ("rational(1, 3)", "rational"), ("float64(0.5)", "float64"), ("[]", "list"), ("{}", "map"),
])
def test_an_undeclared_kind_is_unrepresentable(source, kind):
    """Each admission flag is honored; nothing widens or converts (V1, V2)."""
    assert _check(source, NONE) == _unrepresentable("[]", kind)


@pytest.mark.parametrize("source, kind", [
    ("(x) -> x", "function"), ("print", "function"), ('cons(1, 2)', "pair"), ('represent("json", 1)', "represented"),
    ('none("missing")', "none"), ("some(1)", "some"), ('err("bad", {})', "err"), ("quote(a)", "symbol"),
    ("ref(1)", "ref"), ("cell(1)", "cell"), ("spawn((m) -> m)", "process"), ("lines([])", "flow"),
    ('sheet([["a", [1]]])', "sheet"), ("delay(1)", "promise"),
])
def test_a_never_storable_kind_is_unrepresentable(source, kind):
    """Values with no stored form fail the kind check, even with everything admitted."""
    assert _check(source) == _unrepresentable("[]", kind)


def test_the_path_locates_the_value_without_rendering_keys():
    """Path segments are positions; map keys never appear (S3)."""
    assert _check('[1, {name: "a", secret_label: [2, (x) -> x]}]') == _unrepresentable(
        "[{item: 2}, {entry: 2}, {item: 2}]", "function")


def test_a_key_that_is_not_text_fails_where_only_text_keys_are_admitted():
    """`map_keys: string` admits only string keys; the key itself is located."""
    values = admissions(integer="unbounded", map=True, map_keys="string", string=True)
    assert _check('{a: 1, b: map_put({}, 7, 1)}', values) == _unrepresentable(
        "[{entry: 2}, {key: 1}]", "integer")


def test_the_first_failure_in_order_is_reported():
    """Traversal is depth-first in list and map order (R17)."""
    assert _check("[[1, quote(x)], (x) -> x]") == _unrepresentable("[{item: 1}, {item: 2}]", "symbol")
    values = admissions(integer="unbounded", map=True, map_keys="string", string=True)
    assert _check('map_put({a: quote(x)}, 2, 1)', values) == _unrepresentable("[{entry: 1}]", "symbol")


@pytest.mark.parametrize("bound, source, expected", [
    ("{min: -128, max: 127}", "127", None),
    ("{min: -128, max: 127}", "-129", _unrepresentable("[]", "integer")),
    ("{min: -128, max: 127}", "128", _unrepresentable("[]", "integer")),
])
def test_integer_ranges_are_checked_exactly(bound, source, expected):
    """A bounded provider rejects out-of-range Integers instead of wrapping (V1, V3 step 3)."""
    values = admissions(integer=_value(bound))
    assert _check(source, values) == expected


@pytest.mark.parametrize("source, expected", [
    ("12.345", None), ("0.0001", None), ("1234.5", None),
    ("123.456", _unrepresentable("[]", "decimal")), ("1e10", None), ("12345e10", None), ("1.23456e10", _unrepresentable("[]", "decimal")),
])
def test_decimal_digits_count_significant_digits(source, expected):
    """`digits` bounds the canonical coefficient's digits; no rounding (V1)."""
    values = admissions(decimal=_value("{digits: 5}"))
    assert _check(source, values) == expected


def test_a_non_finite_float_is_unrepresentable():
    """Overflow to infinity has no exact stored form."""
    assert _check("float64(1e308) * float64(10.0)") == _unrepresentable("[]", "float64")


def test_only_nil_none_is_storable():
    """`none("nil")` needs `values.nil`; every other reason fails (V5)."""
    assert _check("[nil]", admissions(list=True)) == _unrepresentable("[{item: 1}]", "nil")
    assert _check('[none("other")]') == _unrepresentable("[{item: 1}]", "none")


def test_a_protected_value_raises_before_any_kind_check():
    """Security comes first even beside a never-storable kind (V3 step 1)."""
    env = make_global_env([])
    value = run_source('p = config_provider([{kind: quote(values), values: {k: "sentinel-77"}}]) |> unwrap_or(none)\n'
                       '[(x) -> x, cons(1, secret_get(p, "k", quote(use)))]', env)
    with pytest.raises(TypeError) as raised:
        check_storable(value, ALL, "submit")
    assert str(raised.value) == "protected-value: datastore.submit"
    assert "sentinel-77" not in str(raised.value)


def test_a_protected_value_inside_a_closure_fails_only_the_kind_check():
    """A detector cannot see into a closure, so the closure kind fails and nothing renders."""
    env = make_global_env([])
    value = run_source('p = config_provider([{kind: quote(values), values: {k: "sentinel-78"}}]) |> unwrap_or(none)\n'
                       's = secret_get(p, "k", quote(use))\n[() -> s]', env)
    result = format_debug(check_storable(value, ALL, "submit"))
    assert result == _unrepresentable("[{item: 1}]", "function") and "sentinel-78" not in result


def test_admissions_are_a_closed_map_in_contract_order():
    """The capability record has every key of V2, in order."""
    assert format_debug(NONE) == (
        '{nil: false, string: false, boolean: false, bytes: false, integer: none("unsupported"), '
        'decimal: none("unsupported"), rational: false, float64: false, list: false, map: false, map_keys: string}')


def test_nil_with_a_context_is_not_nil():
    """`none("nil", context)` is not plain nil, so its context is never stored or skipped (V5)."""
    assert _check('none("nil", {secret: (x) -> x})') == _unrepresentable("[]", "none")


def _timed(value, values=ALL, limit=5):
    """Run the check on a thread, failing if it takes longer than `limit` seconds."""
    import threading

    out = []
    worker = threading.Thread(target=lambda: out.append(check_storable(value, values, "submit")), daemon=True)
    worker.start()
    worker.join(limit)
    assert not worker.is_alive(), "the check did not finish"
    return None if out[0] is None else format_debug(out[0])


def test_shared_sub_values_are_checked_once():
    """A value that reuses one List many times is checked in linear time."""
    value = _value("v = reduce((acc, _) -> [acc, acc], 0, range(1, 60))\n[v, (x) -> x]")
    assert _timed(value) == _unrepresentable("[{item: 2}]", "function")


def test_a_shared_sub_value_reports_its_first_path():
    """A failing value reached twice is reported where it is first met."""
    value = _value("bad = [(x) -> x]\n[bad, bad]")
    assert _timed(value) == _unrepresentable("[{item: 1}, {item: 1}]", "function")


def test_deep_nesting_is_fast():
    """Path copying does not make a deep value slow.

    Depth stays under the security detectors' recursion limit, which is
    older than this check and applies at every sink.
    """
    value = 0
    for _ in range(500):
        value = [value]
    value = [value, (lambda x: x)]
    assert _timed(value, limit=3) == _unrepresentable("[{item: 2}]", "function")
    failing = (lambda x: x)
    for _ in range(500):
        failing = [failing]
    path = "[" + ", ".join(["{item: 1}"] * 500) + "]"
    assert _timed(failing, limit=3) == _unrepresentable(path, "function")


@pytest.mark.parametrize("bound", ["{max: 5}", '{min: "a", max: 5}', "{digits: 3}"])
def test_a_malformed_integer_bound_admits_nothing(bound):
    """A bounds map without integer `min` and `max` fails closed with the err, never a raise."""
    assert _check("1", admissions(integer=_value(bound))) == _unrepresentable("[]", "integer")


def test_a_malformed_decimal_bound_admits_nothing():
    """A bounds map without an integer `digits` fails closed."""
    assert _check("1.5", admissions(decimal=_value("{digits: true}"))) == _unrepresentable("[]", "decimal")


def test_the_longest_decimal_is_counted():
    """The largest Decimal the host allows has its digits counted exactly."""
    from genia.numeric_runtime import GeniaDecimal

    value = GeniaDecimal(10 ** 4200 + 1, 0)
    assert check_storable(value, admissions(decimal=_value("{digits: 4201}")), "submit") is None
    assert format_debug(check_storable(value, admissions(decimal=_value("{digits: 4200}")), "submit")) == \
        _unrepresentable("[]", "decimal")
