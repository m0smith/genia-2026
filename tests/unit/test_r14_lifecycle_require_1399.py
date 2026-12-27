"""lifecycle_require passes a nested scope's failure to the enclosing scope (#1399, F5)."""

import pytest

from genia import make_global_env, run_source
from genia.utf8 import format_debug
from genia.values import GeniaConfigProvider, GeniaSymbol

SECRET = "SYNTHETIC-FIXTURE-1399-F5"
MISUSE = "lifecycle_require expected a lifecycle result or a list of them"
NESTED = "lifecycle-nested-failure"
PRELUDE = """log = ref([])
tx = {name: quote(tx), enter: (s) -> some(1), exit: (s, r) -> { ref_update(log, (x) -> [..x, r.status])
  some(nil) }}
late = {name: quote(b), enter: (s) -> some(1), exit: (s, r) -> err("late", {n: 1})}
bad(t) = 1 / 0
fails(reason) = {name: quote(p), enter: (s) -> err(reason), exit: (s, r) -> some(nil)}
scope(work) = lifecycle_scope([tx], work)
inner(s, peers, work) = lifecycle_require(lifecycle_child(s, peers, work))
good = lifecycle_scope([], (s) -> 5)
failed = lifecycle_scope([], bad)
reason(f) = f.reason
nested(f) = { c = f.context
  c.nested }
at(n, xs) = nth(n, xs) |> unwrap_or(nil)
inside(n, f) = { e1 = at(n, nested(f))
  e1.primary_failure }
"""
DIVIDED = 'reason: "exact division by zero", context: {}}'
WORK = '{peer: none("lifecycle-no-peer"), phase: work, '


def _run(source, secret=False):
    """Run `source` after the prelude and return its debug text."""
    env = make_global_env([])
    if secret:
        env.set_host("CARRIER", GeniaConfigProvider(({"K": SECRET},)).protect(SECRET, GeniaSymbol("api")),
                     visibility="entry-only")
    return format_debug(run_source(PRELUDE + source, env))


@pytest.mark.parametrize("work, value", [("5", "5"), ('none("q")', 'none("q")'), ('err("q")', 'err("q")'),
                                         ("some(7)", "some(7)")])
def test_a_successful_result_gives_its_value_unchanged(work, value):
    """The value is whatever inner work returned, and the outer scope succeeds."""
    assert _run(f"o = scope((s) -> inner(s, [], (t) -> {work}))\n[o.status, o.result, ref_get(log)]") == (
        f"[ok, some({value}), [ok]]")


def test_a_failed_result_fails_the_enclosing_scope_and_keeps_every_failure():
    """The outer peer sees the error; the record holds the primary and cleanup failures."""
    assert _run("o = scope((s) -> inner(s, [late], bad))\n[o.status, ref_get(log), o.primary_failure]") == (
        f'[error, [error], {WORK}reason: "{NESTED}: exact division by zero", context: {{nested: [{{scope: child, '
        f'primary_failure: {WORK}{DIVIDED}, cleanup_failures: [{{peer: some(b), phase: exit, reason: "late", '
        "context: {n: 1}}]}]}}]")


def test_a_failed_inner_exit_counts_after_successful_work():
    """Inner work gave a value, but its scope failed."""
    assert _run("o = scope((s) -> inner(s, [late], (t) -> 7))\n[o.status, reason(o.primary_failure)]") == (
        f'[error, "{NESTED}: late"]')


def test_two_levels_keep_each_level_and_one_prefix():
    """The text has one prefix; the context holds both levels."""
    assert _run("o = scope((s) -> inner(s, [], (t) -> inner(t, [], bad)))\np = o.primary_failure\n"
                "q = inside(0, p)\n[p.reason, q.reason, length(nested(q))]") == (
        f'["{NESTED}: exact division by zero", "{NESTED}: exact division by zero", 1]')


@pytest.mark.parametrize("stage", ["|> lifecycle_require", "|> lifecycle_require |> id", "|> wrapped"])
def test_the_context_survives_pipeline_stages(stage):
    """No stage adds text to a nested failure or rebuilds it."""
    assert _run(f"id(x) = x\nwrapped(r) = r |> lifecycle_require |> id\n"
                f"o = scope((s) -> lifecycle_child(s, [], bad) {stage})\np = o.primary_failure\n"
                "[p.reason, length(nested(p))]") == f'["{NESTED}: exact division by zero", 1]'


@pytest.mark.parametrize("lazy", [False, True], ids=["list", "flow"])
def test_it_survives_a_mapped_callback(lazy):
    """A raise from a map callback keeps its context."""
    source = "lines([\"x\"])" if lazy else "[1]"
    assert _run(f"o = scope((s) -> {source} |> map((v) -> inner(s, [], bad)) |> collect)\n"
                "length(nested(o.primary_failure))" if lazy else
                f"o = scope((s) -> {source} |> map((v) -> inner(s, [], bad)))\n"
                "length(nested(o.primary_failure))") == "1"


@pytest.mark.parametrize("peer, expected", [
    ("{name: quote(p), enter: (s) -> some(lifecycle_require(failed)), exit: (s, r) -> some(nil)}", "[some(p), enter, 1]"),
    ("{name: quote(p), enter: (s) -> some(1), exit: (s, r) -> some(lifecycle_require(failed))}", "[some(p), exit, 1]"),
], ids=["enter", "exit"])
def test_the_phase_is_where_the_raise_happened(peer, expected):
    """A raise in a peer's callback is recorded with that peer and phase."""
    assert _run(f"o = scope((s) -> inner(s, [{peer}], (t) -> 1))\n"
                "p = inside(0, o.primary_failure)\n"
                "[p.peer, p.phase, length(nested(p))]") == expected


def test_a_raise_in_exit_after_a_failure_is_a_cleanup_failure_with_its_context():
    """The context is kept when the failure is not the primary one."""
    assert _run("p = {name: quote(p), enter: (s) -> some(1), exit: (s, r) -> some(lifecycle_require(failed))}\n"
                "o = lifecycle_scope([p], bad)\nc = at(0, o.cleanup_failures)\n"
                "[reason(o.primary_failure), c.reason, length(nested(c))]") == (
        f'["exact division by zero", "{NESTED}: exact division by zero", 1]')


def test_a_list_gives_every_value_or_every_failure():
    """Failures carry their position, counting from 1; an empty List is empty."""
    each = "lifecycle_repeat([], {0}, (t) -> 6 / unwrap_or(1, lifecycle_context(t, quote(element))))"
    assert _run(f"[lifecycle_require([]), lifecycle_require({each.format('[1, 2, 3]')})]") == "[[], [6, 3, 2]]"
    assert _run(f"o = scope((s) -> lifecycle_require({each.format('[1, 0, 2, 0]')}))\np = o.primary_failure\n"
                "[p.reason, nested(p) |> map((n) -> [n.index, n.scope])]") == (
        f'["{NESTED}: exact division by zero", [[2, element], [4, element]]]')


def test_a_mixed_list_keeps_the_real_failure():
    """An item that is not a result gets its own entry, and its value never appears."""
    assert _run("o = scope((s) -> lifecycle_require([CARRIER, good, failed]))\n[o.primary_failure]",
                secret=True) == (
        f'[{WORK}reason: "{NESTED}: exact division by zero", context: {{nested: [{{index: 1, cause: not_result}}, '
        f"{{index: 3, scope: root, primary_failure: {WORK}{DIVIDED}, cleanup_failures: []}}]}}}}]")


@pytest.mark.parametrize("reason, text", [
    ('""', NESTED), ("42", f"{NESTED}: 42"), ("quote(sym)", f"{NESTED}: sym"),
    ('"lifecycle-nested-failure: fake"', f"{NESTED}: {NESTED}: fake"),
], ids=["empty", "number", "symbol", "imitated-prefix"])
def test_unusual_reasons(reason, text):
    """Empty and non-string reasons have defined text; the recorded reason is unchanged."""
    assert _run(f"o = scope((s) -> inner(s, [fails({reason})], (t) -> 1))\nreason(o.primary_failure)") == f'"{text}"'


@pytest.mark.parametrize("context, prefixed", [
    ("{nested: []}", True), ("{nested: 1}", True), ("{nested: [1]}", True), ("{nested: [{scope: quote(x)}]}", True),
    ("{nested: [{index: 1, cause: quote(not_result)}]}", False),
])
def test_only_the_recorded_shape_counts_as_nested(context, prefixed):
    """A context that merely has a `nested` field keeps the prefix."""
    shown = _run(f'p = {{name: quote(p), enter: (s) -> err("boom", {context}), exit: (s, r) -> some(nil)}}\n'
                 "o = scope((s) -> inner(s, [p], (t) -> 1))\nreason(o.primary_failure)")
    assert shown == (f'"{NESTED}: boom"' if prefixed else '"boom"')


ODD = "odd = map_put({}, [1], 2)\n"


def test_a_map_with_an_unusual_key_is_misuse():
    """A key that is not text cannot break the shape check."""
    with pytest.raises(TypeError) as raised:
        _run(f"{ODD}lifecycle_require(odd)")
    assert str(raised.value) == MISUSE


@pytest.mark.parametrize("items, context", [
    ("[failed, odd]", "[[1, some(root)], [2, some(not_result)]]"),
    ("[odd, failed]", "[[1, some(not_result)], [2, some(root)]]"),
])
def test_an_unusual_map_never_hides_a_real_failure(items, context):
    """The failed result is kept whichever side the other item is on."""
    assert _run(f"{ODD}show(n) = [n.index, some(unwrap_or(unwrap_or(nil, get(\"cause\", n)), get(\"scope\", n)))]\n"
                f"o = scope((s) -> lifecycle_require({items}))\np = o.primary_failure\n"
                "[p.reason, nested(p) |> map(show)]") == f'["{NESTED}: exact division by zero", {context}]'


def test_an_unusual_map_inside_a_context_is_not_a_nested_entry():
    """A peer's own `nested` field is only copied."""
    assert _run(f"{ODD}p = {{name: quote(p), enter: (s) -> err(\"boom\", {{nested: [odd]}}), exit: (s, r) -> some(nil)}}\n"
                "o = scope((s) -> inner(s, [p], (t) -> 1))\nreason(o.primary_failure)") == f'"{NESTED}: boom"'


@pytest.mark.parametrize("call", ["apply_raw(lifecycle_require, [none(\"x\")])", "map(lifecycle_require, [none(\"x\")])"])
def test_higher_order_calls_refuse_none(call):
    """The helper receives `none` when it is called indirectly."""
    with pytest.raises(TypeError) as raised:
        _run(call)
    assert str(raised.value) == MISUSE


class _Hostile(Exception):
    """A host exception whose attributes and text cannot be read."""

    def __getattr__(self, name):
        """Fail for any missing attribute."""
        raise RuntimeError(name)

    def __str__(self):
        """Fail as text too."""
        raise RuntimeError("no text")


def test_a_hostile_exception_cannot_stop_the_unwind():
    """Recording reads attributes safely, so the peer still exits."""
    env = make_global_env([])

    def hostile():
        """Raise it."""
        raise _Hostile()

    env.set_host("hostile", hostile, visibility="entry-only")
    assert format_debug(run_source(PRELUDE + "o = scope((s) -> hostile())\n[reason(o.primary_failure), ref_get(log)]",
                                   env)) == '["lifecycle-failure", [error]]'


def test_protected_values_stay_protected():
    """A protected reason appears only as its marker, in the text and in the context."""
    shown = _run("o = scope((s) -> inner(s, [fails(CARRIER)], (t) -> 1))\no", secret=True)
    assert f"{NESTED}: <protected>" in shown and SECRET not in shown


@pytest.mark.parametrize("value", [
    "1", '"x"', "nil", "{}", 'none("x")', 'err("x", {})', "some(good)", "[1]", "[good, 1]", "CARRIER",
    "[CARRIER]", 'lines(["x"])', "map_put(good, \"extra\", 1)", "map_remove(good, \"peer\")",
    'map_put(good, "result", 5)', 'map_put(good, "primary_failure", 5)', 'map_put(good, "status", "ok")',
    'map_put(failed, "primary_failure", none("x"))', 'map_put(failed, "primary_failure", {reason: "x"})',
    'map_put(failed, "cleanup_failures", nil)',
])
def test_misuse_has_one_fixed_message(value):
    """Anything that is not a result, or a List of them, is refused without showing it."""
    with pytest.raises(TypeError) as raised:
        _run(f"lifecycle_require({value})", secret=True)
    assert str(raised.value) == MISUSE


def test_a_direct_call_catches_a_skipped_child():
    """`none` peers skip the child; the direct call still fails the outer scope."""
    assert _run('o = scope((s) -> lifecycle_require(lifecycle_child(s, none("no-config"), bad)))\n[o.status, ref_get(log), reason(o.primary_failure)]'
                ) == f'[error, [error], "{MISUSE}"]'


@pytest.mark.parametrize("absent", ['none("no-config")', 'err("no-config", {})'])
def test_a_pipeline_skips_the_helper(absent):
    """The documented weakness: an absent value stops the pipeline before the helper."""
    assert _run(f"load() = {absent}\nrun(s, p) = lifecycle_child(s, p, (t) -> 1)\n"
                "o = scope((s) -> load() |> run(s) |> lifecycle_require)\n[o.status, ref_get(log)]") == "[ok, [ok]]"


def test_a_function_around_the_helper_can_itself_be_skipped():
    """A program's own function given `none` never reaches the helper inside it."""
    assert _run('o = scope((s) -> inner(s, none("no-config"), bad))\n[o.status, ref_get(log)]') == "[ok, [ok]]"


def test_a_failed_cell_shows_no_internal_name():
    """A cell caches the error's own message, with no class or internal name (R25 §5, genia-cpp #85)."""
    assert _run("c = cell(0)\ncell_send(c, (n) -> lifecycle_require(failed))\n"
                "settle(n) = 0 -> cell_error(c) | n -> cell_failed?(c) |> check(n)\n"
                "check(done, n) = (true, n) -> cell_error(c) | (_, n) -> settle(n - 1)\n"
                "settle(100000)") == f'some("{NESTED}: exact division by zero")'


def test_an_uncaught_nested_failure_is_an_ordinary_error():
    """Outside a scope the program stops with the inner reason."""
    with pytest.raises(RuntimeError) as raised:
        _run("lifecycle_require(failed)")
    assert str(raised.value) == f"{NESTED}: exact division by zero"
    assert type(raised.value) is RuntimeError


def test_an_ordinary_raise_still_has_an_empty_context():
    """F6 is unchanged for every other raise, including misuse of the helper."""
    assert _run("o = scope((s) -> lifecycle_require(1))\np = o.primary_failure\n[p.reason, p.context]") == (
        f'["{MISUSE}", {{}}]')
