"""R32 reads, requests and key lookup on the fixture (contract §6, §7, §14; issue #1393 E32-3)."""

import pytest

from genia import run_source
from genia.utf8 import format_debug

PEER = ("p = datastore_peer(quote(db), datastore_fixture_binding, datastore_fixture_config, "
        "some(datastore_fixture_authority))\n"
        "calls() = { st = datastore_fixture_stats(datastore_fixture_binding)\n st.provider_calls }\n")
USERS = {"collections": {"users": {"items": [
    {"key": 1, "value": {"name": "a"}}, {"key": 2, "value": {"name": "b"}}, {"key": 3, "value": {"name": "c"}}]}}}
FAILED = "keep_some expected items to be some(...) or none(...), received err"


def _env(seed):
    """A fresh fixture environment for one case."""
    from hosts.python.exec_datastore_fixture import fixture_env

    return fixture_env(seed)


def _run(seed, work, tail="o", defs=""):
    """Run `work` (a body using `d`, the live DataStore) in a scope and render `tail`."""
    source = (PEER + defs + "o = lifecycle_scope([p], (s) -> {\n d = unwrap_or(nil, lifecycle_context(s, quote(db)))\n"
              + work + "\n})\n" + tail)
    return format_debug(run_source(source, _env(seed)))


def _scan(collection="users", params="[]"):
    """A fixture scan request expression."""
    return f'unwrap_or(nil, datastore_request(quote(fixture), {{op: quote(scan), collection: "{collection}"}}, {params}))'


def test_capabilities_report_reads_truthfully():
    """Reads and key lookup are on; writes, transactions and Sheets are not yet (§4)."""
    assert _run({}, "datastore_capabilities(d)", "o.result") == (
        "some({provider: fixture, read: true, key_lookup: true, tabular_read: true, submit: true, "
        "atomic_submit: true, transaction: true, change_feed: false, resume: false, dialects: [fixture], "
        "values: {nil: true, string: true, boolean: true, bytes: true, integer: none(\"unbounded\"), "
        "decimal: none(\"unbounded\"), rational: true, float64: true, list: true, map: true, map_keys: any}})")


def test_a_scan_yields_some_items_in_seed_order():
    """Each item is `some(value)`, in seed order (r-3)."""
    assert _run(USERS, f"datastore_read(d, {_scan()}) |> collect", "o.result") == \
        'some([some({name: "a"}), some({name: "b"}), some({name: "c"})])'


def test_a_missing_collection_is_empty():
    """Scanning a collection that does not exist gives no items (r-3)."""
    assert _run(USERS, f'datastore_read(d, {_scan("none_here")}) |> collect', "o.result") == "some([])"


@pytest.mark.parametrize("n, pages, items", [(2, 1, 2), (3, 2, 3)])
def test_reads_pull_only_the_pages_demand_needs(n, pages, items):
    """On 1000 items with page size 2, `take` pulls one page per two items and finalizes once (R1, R3)."""
    seed = {"collections": {"big": {"generate": 1000}}}
    out = _run(seed, f'datastore_read(d, {_scan("big")}) |> take({n}) |> collect',
               "st = datastore_fixture_stats(datastore_fixture_binding)\n[st.pages_served, st.items_served, st.finalizations]")
    assert out == f"[{pages}, {items}, 1]"


def _failing(route, defs):
    """Five items with `fail_after: 3`, read through `route`."""
    seed = {"collections": {"users": {"generate": 5}}, "fail_after": 3}
    return _run(seed, f"r = datastore_read(d, {_scan()})\n{route}", "[o.status, o.result]", defs)


def test_a_provider_failure_ends_the_flow_with_one_err():
    """Three `some` items, then one final `err(reason, context)` (R2)."""
    out = _failing("r |> map(g) |> collect", 'g(x) = some(v) -> v.n | err(r, c) -> "failed"\n')
    assert out == '[ok, some([1, 2, 3, "failed"])]'


def test_the_tabular_route_fails_work_on_a_provider_failure():
    """`keep_some` raises, so a partial read is never treated as complete (R6)."""
    seed = {"collections": {"users": {"generate": 5}}, "fail_after": 3}
    out = _run(seed, f"datastore_read(d, {_scan()}) |> keep_some |> collect",
               "f = o.primary_failure\n[o.status, f.phase, f.reason]")
    assert out.startswith("[error, work, ") and out.endswith(FAILED + '"]')


def test_keep_some_else_routes_the_failure_to_dead():
    """A stage that maps `err` to `none` sends the original item to `dead` once (R6)."""
    out = _failing("rows = r |> keep_some_else(g, (x) -> ref_update(dead, (k) -> k + 1)) |> collect\n[rows, ref_get(dead)]",
                   'dead = ref(0)\ng(x) = some(v) -> some(v.n) | err(r, c) -> none("read-failed")\n')
    assert out == "[ok, some([[1, 2, 3], 1])]"


@pytest.mark.parametrize("params, identifier", [
    ('[secret_get(datastore_fixture_config, "user", quote(use))]', "protected-value: datastore.read"),
    ("[datastore_fixture_authority]", "declassification-authority: datastore.read"),
    ('{k: cons(1, secret_get(datastore_fixture_config, "user", quote(use)))}', "protected-value: datastore.read"),
])
def test_a_secret_in_params_raises_at_the_call(params, identifier):
    """The security check raises before any Flow exists or the provider is called (R1a, S1)."""
    out = _run(USERS, f"before = calls()\nr = datastore_read(d, {_scan(params=params)})\n0",
               "f = o.primary_failure\n[o.status, f.phase, f.reason, calls()]")
    assert out.startswith("[error, work, ") and identifier in out and out.endswith(", 1]")
    assert "fixture-user" not in out


def test_an_unsupported_dialect_is_the_flows_only_item():
    """A local check failure is one `err` item, with no provider call (R1a)."""
    work = ('req = unwrap_or(nil, datastore_request(quote(sqlite_sql), "select 1", []))\nbefore = calls()\n'
            'items = datastore_read(d, req) |> collect\n[map(g, items), calls() - before]')
    assert _run(USERS, work, "o.result", "g(x) = err(r, c) -> r\n") == 'some([["datastore-unsupported"], 0])'


def test_an_unadmitted_param_is_the_flows_only_item():
    """A Rational param where the seed does not admit Rationals fails V3 at the call (§16 Mapping)."""
    seed = dict(USERS, values={"integer": "unbounded", "list": True, "map": True, "string": True})
    work = f"before = calls()\nitems = datastore_read(d, {_scan(params='[rational(1, 3)]')}) |> collect\n[items, calls() - before]"
    assert _run(seed, work, "o.result") == \
        'some([[err("datastore-value-unrepresentable", {path: [{item: 1}], kind: rational})], 0])'


def test_a_body_the_fixture_cannot_run_fails_on_first_pull():
    """r-5: one provider call, then one `err` with `cause: quote(body)`."""
    work = ('req = unwrap_or(nil, datastore_request(quote(fixture), {op: quote(nope)}, []))\nbefore = calls()\n'
            "items = datastore_read(d, req) |> collect\n[items, calls() - before]")
    assert _run(USERS, work, "o.result") == \
        'some([[err("datastore-request-invalid", {cause: body})], 1])'


@pytest.mark.parametrize("call", [
    'datastore_request("fixture", {op: quote(scan)}, [])',
    "datastore_request(quote(fixture), {op: quote(scan)}, 5)",
])
def test_a_badly_shaped_request_is_an_err(call):
    """r-4: only the dialect and params shapes are checked at construction."""
    assert format_debug(run_source(call, _env({}))) == 'err("datastore-request-invalid", {cause: shape})'


def test_a_request_never_renders_its_body():
    """The opaque request hides body and params."""
    out = format_debug(run_source('datastore_request(quote(fixture), {op: quote(scan), collection: "x-secret"}, ["p"])', _env({})))
    assert out == "some(<datastore-request>)"


def test_a_flow_returned_from_work_expires_with_the_scope():
    """Pulling an escaped read Flow after the scope raises `datastore-expired` (R4)."""
    env = _env(USERS)
    run_source(PEER + f"o = lifecycle_scope([p], (s) -> {{\n d = unwrap_or(nil, lifecycle_context(s, quote(db)))\n"
               f" datastore_read(d, {_scan()})\n}})\nescaped = unwrap_or(nil, o.result)", env)
    with pytest.raises(TypeError, match="datastore-expired"):
        run_source("escaped |> collect", env)


def test_a_partly_pulled_read_cannot_continue_after_expiry():
    """Pull one item inside the scope, then the next pull after exit raises although one row was buffered."""
    env = _env(USERS)
    held = {}

    def keep(flow):
        """Pull one item and keep the rest of the iteration for later."""
        items = iter(flow.consume())
        held["first"], held["rest"] = next(items), items
        return 0

    env.set_host("keep_one", keep, visibility="entry-only")
    run_source(PEER + f"o = lifecycle_scope([p], (s) -> {{\n d = unwrap_or(nil, lifecycle_context(s, quote(db)))\n"
               f" keep_one(datastore_read(d, {_scan()}))\n}})", env)
    assert format_debug(held["first"]) == 'some({name: "a"})'
    with pytest.raises(TypeError, match="datastore-expired"):
        next(held["rest"])
    stats = run_source("st = datastore_fixture_stats(datastore_fixture_binding)\n[st.pages_served, st.finalizations]", env)
    assert format_debug(stats) == "[1, 1]"


def test_key_lookup_finds_present_and_absent_keys():
    """`some(value)` or `none("datastore-absent")` (R5, r-1)."""
    work = 'a = datastore_get(d, {collection: "users", key: 2})\nb = datastore_get(d, {collection: "users", key: 9})\n[a, b]'
    assert _run(USERS, work, "o.result") == 'some([some({name: "b"}), none("datastore-absent")])'


def test_a_key_that_cannot_be_stored_fails_before_the_provider():
    """The key passes V3 first (R5, r-1)."""
    work = 'before = calls()\nr = datastore_get(d, {collection: "users", key: (x) -> x})\n[r, calls() - before]'
    assert _run(USERS, work, "o.result") == \
        'some([err("datastore-value-unrepresentable", {path: [{entry: 2}], kind: function}), 0])'


def test_a_secret_key_raises():
    """A protected key is a security raise at the call (S1)."""
    out = _run(USERS, 'datastore_get(d, {collection: "users", key: secret_get(datastore_fixture_config, "user", quote(use))})',
               "f = o.primary_failure\nf.reason")
    assert "protected-value: datastore.get" in out and "fixture-user" not in out


@pytest.mark.parametrize("call", ["datastore_read(5, 1)", 'datastore_get(5, {collection: "users", key: 1})'])
def test_a_non_datastore_is_misuse(call):
    """Argument errors raise `datastore-misuse` (§13)."""
    with pytest.raises(TypeError, match="datastore-misuse"):
        run_source(call, _env({}))


@pytest.mark.parametrize("seed", [
    {"collections": []},
    {"collections": {"users": {"items": [{"key": 1}]}}},
    {"collections": {"users": {"columns": ["id", "email"], "items": [{"key": 1, "value": {"id": 1}}]}}},
    {"collections": {"users": {"generate": -1}}},
    {"collections": {"users": {"items": [{"key": 1, "value": 1.5}]}}},
    {"values": {"integer": "sometimes"}},
    {"fail_after": "3"},
    {"collections": {"users": {"items": [{"key": 1, "value": 1}, {"key": 1, "value": 2}]}}},
    {"collections": {"users": {"generate": 2, "items": [{"key": 2, "value": 1}]}}},
    {"collections": {"users": {"items": [{"key": {"a": 1, "b": 2}, "value": 1},
                                         {"key": {"b": 2, "a": 1}, "value": 2}]}}},
])
def test_a_bad_seed_fails_at_setup(seed):
    """A seed that breaks a rule is rejected before any Genia runs (r-2)."""
    with pytest.raises(ValueError, match="datastore_seed"):
        _env(seed)


@pytest.mark.parametrize("generate, pages", [(2, 1), (3, 1)])
def test_a_pull_after_expiry_raises_at_a_page_boundary(generate, pages):
    """Pull a whole page, exit, pull again: raise, without asking the provider for another page (R4)."""
    env = _env({"collections": {"users": {"generate": generate}}})
    held = {}

    def keep(flow):
        """Pull two items and keep the rest of the iteration for later."""
        items = iter(flow.consume())
        held["two"], held["rest"] = [next(items), next(items)], items
        return 0

    env.set_host("keep_two", keep, visibility="entry-only")
    run_source(PEER + f"o = lifecycle_scope([p], (s) -> {{\n d = unwrap_or(nil, lifecycle_context(s, quote(db)))\n"
               f" keep_two(datastore_read(d, {_scan()}))\n}})", env)
    with pytest.raises(TypeError, match="datastore-expired"):
        next(held["rest"])
    stats = run_source("st = datastore_fixture_stats(datastore_fixture_binding)\n[st.pages_served, st.finalizations]", env)
    assert format_debug(stats) == f"[{pages}, 1]"


def test_expiry_while_a_cursor_opens_closes_it_and_raises():
    """Expiry between registration and the cursor opening leaves no open cursor (R3, R4)."""
    from genia import datastore

    class Cursor:
        """Counts closes."""

        closed = 0

        def next_page(self):
            """No rows."""
            return None

        def close(self):
            """Count one close."""
            Cursor.closed += 1

    def opening(session, request):
        """Expire the handle while the provider opens the cursor."""
        handle.expire()
        return Cursor()

    binding = datastore.Binding("t", (), None, None, read=opening)
    handle = datastore._Handle("t", binding, object())
    with pytest.raises(TypeError, match="datastore-expired"):
        list(datastore._Read(handle, None).items())
    assert Cursor.closed == 1


def test_a_read_after_expiry_never_registers():
    """The liveness check and registration are one step (R4)."""
    from genia import datastore

    handle = datastore._Handle("t", None, None)
    handle.expire()
    with pytest.raises(TypeError, match="datastore-expired"):
        list(datastore._Read(handle, None).items())
    assert handle.reads == set()


def test_finalize_closes_once_under_concurrent_calls():
    """Two finalizers racing still close the cursor once (R3)."""
    import threading
    from genia import datastore

    closes = []
    handle = datastore._Handle("t", None, None)
    for _ in range(200):
        read = datastore._Read(handle, None)

        class Slow:
            """A close that yields the thread before counting."""

            def close(self):
                """Count, after a pause that invites a second caller."""
                threading.Event().wait(0.0005)
                closes.append(1)

        read.cursor = Slow()
        threads = [threading.Thread(target=read.finalize) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    assert len(closes) == 200


def test_a_close_failure_on_early_stop_surfaces():
    """`take` is not a primary error, so a finalization failure surfaces (R3)."""
    from genia import datastore

    class Cursor:
        """One page of two items, and a close that fails."""

        def next_page(self):
            """Two items."""
            return [1, 2]

        def close(self):
            """Fail to close."""
            raise RuntimeError("close failed")

    handle = datastore._Handle("t", datastore.Binding("t", (), None, None, read=lambda s, r: Cursor()), object())
    items = datastore._Read(handle, None).items()
    next(items)
    with pytest.raises(RuntimeError, match="close failed"):
        items.close()


def test_the_end_of_a_read_after_expiry_raises():
    """Exhaustion found after exit still raises (R4)."""
    from genia import datastore

    class Cursor:
        """No rows; the handle expires while the provider answers."""

        def next_page(self):
            """Expire, then report the end."""
            handle.live = False
            return None

        def close(self):
            """Nothing to release."""

    handle = datastore._Handle("t", datastore.Binding("t", (), None, None, read=lambda s, r: Cursor()), object())
    with pytest.raises(TypeError, match="datastore-expired"):
        list(datastore._Read(handle, None).items())


def test_a_late_cursor_that_fails_to_close_still_raises_expired():
    """Expiry wins over a failure to close a cursor that opened too late (R4)."""
    from genia import datastore

    class Cursor:
        """A cursor whose close fails."""

        def next_page(self):
            """No rows."""
            return None

        def close(self):
            """Fail to close."""
            raise RuntimeError("close failed")

    def opening(session, request):
        """Expire the handle while the provider opens the cursor."""
        handle.expire()
        return Cursor()

    handle = datastore._Handle("t", datastore.Binding("t", (), None, None, read=opening), object())
    with pytest.raises(TypeError, match="datastore-expired"):
        list(datastore._Read(handle, None).items())


def test_seed_keys_are_distinct_under_r18_equality_not_python_equality():
    """e-2 compares keys as Genia values: 1, true, "1" and 1 in another collection are all distinct (guard)."""
    _env({"collections": {"users": {"items": [{"key": 1, "value": 1}, {"key": True, "value": 2},
                                              {"key": "1", "value": 3}]},
                          "other": {"items": [{"key": 1, "value": 4}]}}})
