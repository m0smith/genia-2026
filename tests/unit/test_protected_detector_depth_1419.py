"""The protected-value detector handles any nesting depth (issue #1419).

`contains_protected` guards every sink that must not emit a protected value.
It used to recurse once per container level, so a value nested about 500
levels deep raised Python's internal `RecursionError` instead of answering.
These tests nest far beyond the host's recursion limit.
"""

import sys

from genia.configuration import contains_protected, reject_protected
from genia.values import (
    GeniaMap,
    GeniaOptionSome,
    GeniaPair,
    GeniaProtected,
    symbol,
)

import pytest

DEPTH = 10_000
OPERATION = "issue-1419-sink"


def _protected():
    """A protected carrier whose payload is a recognisable sentinel."""
    return GeniaProtected("PAYLOAD_SENTINEL_1419", object(), symbol("issue_1419"))


def _nested_lists(leaf):
    """Wrap `leaf` in DEPTH nested lists."""
    value = leaf
    for _ in range(DEPTH):
        value = [value]
    return value


def _nested_maps(leaf):
    """Wrap `leaf` in DEPTH nested maps under the key `inner`."""
    value = leaf
    for _ in range(DEPTH):
        value = GeniaMap().put("inner", value)
    return value


def _nested_somes(leaf):
    """Wrap `leaf` in DEPTH nested `some` values."""
    value = leaf
    for _ in range(DEPTH):
        value = GeniaOptionSome(value)
    return value


def _pair_chain(leaf):
    """Build a pair chain DEPTH links long that ends with `leaf`."""
    value = GeniaPair(leaf, None)
    for index in range(DEPTH):
        value = GeniaPair(index, value)
    return value


BUILDERS = [_nested_lists, _nested_maps, _nested_somes, _pair_chain]


def test_depth_exceeds_the_host_recursion_limit():
    """The test depth is meaningful only if recursion could not reach it."""
    assert DEPTH > sys.getrecursionlimit()


@pytest.mark.parametrize("build", BUILDERS, ids=lambda b: b.__name__)
def test_a_deep_value_without_protection_is_not_protected(build):
    assert contains_protected(build(0)) is False


@pytest.mark.parametrize("build", BUILDERS, ids=lambda b: b.__name__)
def test_a_protected_leaf_at_the_bottom_is_found(build):
    assert contains_protected(build(_protected())) is True


@pytest.mark.parametrize("build", BUILDERS, ids=lambda b: b.__name__)
def test_a_sink_rejects_a_deep_protected_leaf_with_its_own_message(build):
    with pytest.raises(TypeError) as raised:
        reject_protected(build(_protected()), OPERATION)
    assert str(raised.value) == f"protected-value: {OPERATION}"
    assert "PAYLOAD_SENTINEL_1419" not in str(raised.value)


@pytest.mark.parametrize("build", BUILDERS, ids=lambda b: b.__name__)
def test_a_sink_accepts_a_deep_unprotected_value(build):
    reject_protected(build(0), OPERATION)


def test_a_cycle_still_terminates():
    outer = []
    inner = [outer]
    outer.append(inner)
    assert contains_protected(outer) is False
    outer.append(_protected())
    assert contains_protected(outer) is True


def test_a_shared_sub_value_does_not_hide_a_later_protected_leaf():
    shared = [1, 2]
    assert contains_protected([shared, shared, [_protected()]]) is True
