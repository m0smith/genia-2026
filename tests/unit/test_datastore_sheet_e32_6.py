"""R32 `datastore_read_sheet` on the fixture (contract §12 TS1–TS7, §14, v3.11 s-1 to s-7; issue #1393 E32-6)."""

import pytest

from genia import run_source
from genia.utf8 import format_debug

PEER = ("p = datastore_peer(quote(db), datastore_fixture_binding, datastore_fixture_config, "
        "some(datastore_fixture_authority))\n")
STATS = "st = datastore_fixture_stats(datastore_fixture_binding)\n"
COLS = ["id", "email"]
TWO = {"collections": {"users": {"columns": COLS, "items": [
    {"key": 1, "value": {"id": 1, "email": "a@example.test"}},
    {"key": 2, "value": {"id": 2, "email": None}}]}}}


def _env(seed):
    """A fresh fixture environment for one case."""
    from hosts.python.exec_datastore_fixture import fixture_env

    return fixture_env(seed)


def _body(op="scan", collection="users"):
    """A fixture body map expression."""
    extra = ', key: 3, value: {id: 3}, if_absent: false' if op == "put" else ""
    return f'{{op: quote({op}), collection: "{collection}"{extra}}}'


def _sheet(seed, body=None, params="[]", tail="o.result", defs=""):
    """Read a Sheet in a scope and render `tail`."""
    body = body or _body()
    source = (PEER + defs + "o = lifecycle_scope([p], (s) -> {\n d = unwrap_or(nil, lifecycle_context(s, quote(db)))\n"
              f" q = unwrap_or(nil, datastore_request(quote(fixture), {body}, {params}))\n"
              " datastore_read_sheet(d, q)\n})\n" + STATS + tail)
    return format_debug(run_source(source, _env(seed)))


def test_tabular_read_is_reported():
    """The fixture now declares `tabular_read` (s-7)."""
    out = format_debug(run_source(PEER + "o = lifecycle_scope([p], (s) -> datastore_capabilities("
                                  "unwrap_or(nil, lifecycle_context(s, quote(db)))))\nc = unwrap_or(nil, o.result)\n"
                                  "c.tabular_read", _env({})))
    assert out == "true"


def test_an_empty_declared_collection_keeps_its_columns():
    """TS2: zero rows, declared columns."""
    seed = {"collections": {"users": {"columns": COLS, "items": []}}}
    out = _sheet(seed, tail="sh = unwrap_or(nil, unwrap_or(nil, o.result))\n[shape(sh), columns(sh)]")
    assert out == '[[[rows, 0], [columns, 2]], ["id", "email"]]'


def test_rows_come_in_declared_column_order_with_null_as_nil():
    """TS2, TS5, s-3: two rows; a null is `none("nil")`."""
    out = _sheet(TWO, tail="sh = unwrap_or(nil, unwrap_or(nil, o.result))\n[shape(sh), rows(sh)]")
    assert out == ('[[[rows, 2], [columns, 2]], [[["id", 1], ["email", "a@example.test"]], '
                   '[["id", 2], ["email", none("nil")]]]]')


def test_the_sheet_outlives_its_scope():
    """TS4: the result is eager, so no expiry applies to it."""
    out = _sheet(TWO, tail="sh = unwrap_or(nil, unwrap_or(nil, o.result))\nshape(sh)")
    assert out == "[[rows, 2], [columns, 2]]"


def test_a_repeated_column_is_ambiguous():
    """TS3: the zero-based position of the first repeat."""
    seed = {"collections": {"users": {"columns": ["id", "id"], "items": [{"key": 1, "value": {"id": 1}}]}}}
    assert _sheet(seed) == 'some(err("datastore-columns-ambiguous", {position: 1}))'


@pytest.mark.parametrize("collection", ["plain", "missing"])
def test_no_declared_columns_is_no_columns(collection):
    """TS1, s-1: detected locally, with no provider call, and `tabular_read` stays true."""
    seed = {"collections": {"plain": {"items": [{"key": 1, "value": {"id": 1}}]}}}
    out = _sheet(seed, _body(collection=collection), tail="[o.result, st.provider_calls]")
    assert out == '[some(err("datastore-request-invalid", {cause: no_columns})), 1]'


@pytest.mark.parametrize("op", ["put", "delete"])
def test_a_write_body_is_not_read_only(op):
    """TS1, s-1: refused locally, with no provider call beyond acquisition."""
    body = _body(op) if op == "put" else '{op: quote(delete), collection: "users", key: 1}'
    out = _sheet(TWO, body, tail="[o.result, st.provider_calls]")
    assert out == '[some(err("datastore-request-invalid", {cause: not_read_only})), 1]'


def test_an_unknown_body_follows_r5():
    """s-1: one provider call, then `cause: body`, returned."""
    out = _sheet(TWO, "{op: quote(nope)}", tail="[o.result, st.provider_calls]")
    assert out == '[some(err("datastore-request-invalid", {cause: body})), 2]'


def test_check_order_puts_dialect_before_body_checks():
    """s-1: an unknown dialect wins over a write body."""
    source = (PEER + "o = lifecycle_scope([p], (s) -> {\n d = unwrap_or(nil, lifecycle_context(s, quote(db)))\n"
              ' q = unwrap_or(nil, datastore_request(quote(sqlite_sql), {op: quote(put)}, []))\n'
              " datastore_read_sheet(d, q)\n})\no.result")
    assert format_debug(run_source(source, _env(TWO))) == \
        'some(err("datastore-unsupported", {capability: dialects}))'


def test_a_secret_param_raises_at_the_call():
    """S1, s-1 step 1."""
    out = _sheet(TWO, params='[secret_get(datastore_fixture_config, "user", quote(use))]',
                 tail="f = o.primary_failure\n[o.status, f.phase, f.reason, st.pages_served]")
    assert out.startswith("[error, work, ") and "protected-value: datastore.read_sheet" in out
    assert out.endswith(", 0]") and "fixture-user" not in out


def test_an_unadmitted_cell_fails_the_whole_call_with_its_path():
    """TS5, s-2, s-3: row and column by position, then the m-1 steps."""
    seed = {"values": {"integer": "unbounded", "string": True, "list": True, "map": True},
            "collections": {"users": {"columns": ["id", "tags"], "items": [
                {"key": 1, "value": {"id": 1, "tags": []}},
                {"key": 2, "value": {"id": 2, "tags": ["x", True]}}]}}}
    assert _sheet(seed) == \
        'some(err("datastore-value-unrepresentable", {path: [{row: 2}, {column: 2}, {item: 2}], kind: boolean}))'


@pytest.mark.parametrize("n, rows, result", [(4, 4, "rows"), (3, 4, "limit")])
def test_the_row_limit(n, rows, result):
    """TS4, s-5: exactly n rows succeed; past n is `datastore-limit`, never a partial Sheet."""
    seed = {"collections": {"big": {"columns": ["n"], "generate": rows}}, "sheet_row_limit": n}
    shape = "g(r) = some(some(sh)) -> shape(sh) | other -> other\n"
    out = _sheet(seed, _body(collection="big"), tail="[g(o.result), st.items_served, st.finalizations]", defs=shape)
    expected = "[[rows, 4], [columns, 1]]" if result == "rows" else 'some(err("datastore-limit", {limit: sheet_rows}))'
    assert out == f"[{expected}, 4, 1]"


def test_the_row_limit_stops_at_the_page_past_n():
    """s-5: on 1000 rows with limit 3, only two pages are read."""
    seed = {"collections": {"big": {"columns": ["n"], "generate": 1000}}, "sheet_row_limit": 3}
    out = _sheet(seed, _body(collection="big"), tail="[o.result, st.pages_served, st.items_served]")
    assert out == '[some(err("datastore-limit", {limit: sheet_rows})), 2, 4]'


def test_paging_counts_like_a_scan():
    """s-4: 5 rows in pages of 2 is 3 pages, 5 items, one finalization."""
    seed = {"collections": {"big": {"columns": ["n"], "generate": 5}}}
    out = _sheet(seed, _body(collection="big"),
                 tail="sh = unwrap_or(nil, unwrap_or(nil, o.result))\n[shape(sh), st.pages_served, st.items_served, st.finalizations]")
    assert out == "[[[rows, 5], [columns, 1]], 3, 5, 1]"


def test_a_provider_failure_is_returned_never_a_partial_sheet():
    """TS6, s-6."""
    seed = {"collections": {"big": {"columns": ["n"], "generate": 5}}, "fail_after": 3}
    out = _sheet(seed, _body(collection="big"), tail="[o.status, o.result]")
    assert out == '[ok, some(err("datastore-unavailable", {stage: read}))]'


def test_without_tabular_read_is_unsupported():
    """TS1: the capability check comes before the dialect and body checks."""
    from genia import datastore

    handle = datastore._Handle("t", datastore.Binding("t", (), None, None, capabilities=datastore.record(
        read=True, tabular_read=False, dialects=[])), object())
    request = datastore._Request(datastore.symbol("other"), None, [])
    assert format_debug(datastore.datastore_read_sheet(handle, request)) == \
        'err("datastore-unsupported", {capability: tabular_read})'


@pytest.mark.parametrize("call", ["datastore_read_sheet(5, 1)"])
def test_a_non_datastore_is_misuse(call):
    """§13."""
    with pytest.raises(TypeError, match="datastore-misuse"):
        run_source(call, _env({}))


def test_an_empty_column_list_is_a_setup_error():
    """s-7."""
    with pytest.raises(ValueError, match="datastore_seed"):
        _env({"collections": {"users": {"columns": [], "items": []}}})


@pytest.mark.parametrize("seed", [{"sheet_row_limit": -1}, {"sheet_row_limit": "3"}])
def test_a_bad_row_limit_is_a_setup_error(seed):
    """TS4."""
    with pytest.raises(ValueError, match="datastore_seed"):
        _env(seed)


def _handle(cursor_factory, **capabilities):
    """A live handle on a binding whose read_sheet returns `cursor_factory()`."""
    from genia import datastore
    from genia.datastore_values import admissions

    caps = dict(read=True, tabular_read=True, dialects=[datastore.symbol("t")],
                values=admissions(nil=True, string=True, boolean=True, bytes=True, integer="unbounded",
                                  decimal="unbounded", rational=True, float64=True, list=True, map=True,
                                  map_keys="any"))
    caps.update(capabilities)
    binding = datastore.Binding("t", (), None, None, capabilities=datastore.record(**caps),
                                read_sheet=None if cursor_factory is None else (lambda s, r: cursor_factory()))
    return datastore._Handle("t", binding, object()), datastore._Request(datastore.symbol("t"), None, [])


def test_a_close_failure_does_not_hide_the_primary_error():
    """R3: while a primary error propagates, a close failure is suppressed."""
    from genia import datastore

    class Cursor:
        """next_page and close both fail."""

        columns, row_limit = ["a"], None

        def next_page(self):
            """Fail with a primary error."""
            raise ValueError("primary")

        def close(self):
            """Fail to close."""
            raise RuntimeError("close failed")

    handle, request = _handle(Cursor)
    with pytest.raises(ValueError, match="primary"):
        datastore.datastore_read_sheet(handle, request)


def test_a_close_failure_after_success_surfaces():
    """R3: with no primary error, a finalization failure surfaces."""
    from genia import datastore

    class Cursor:
        """No rows; close fails."""

        columns, row_limit = ["a"], None

        def next_page(self):
            """The end."""
            return None

        def close(self):
            """Fail to close."""
            raise RuntimeError("close failed")

    handle, request = _handle(Cursor)
    with pytest.raises(RuntimeError, match="close failed"):
        datastore.datastore_read_sheet(handle, request)


def test_a_binding_without_read_sheet_is_misuse():
    """A binding that declares tabular_read must supply read_sheet."""
    from genia import datastore

    handle, request = _handle(None)
    with pytest.raises(TypeError, match="datastore-misuse: datastore_read_sheet"):
        datastore.datastore_read_sheet(handle, request)


@pytest.mark.parametrize("body, cause", [
    ('{op: quote(delete), collection: "users", key: 1}', "not_read_only"),
    ('{op: quote(scan), collection: "missing"}', "no_columns"),
])
def test_local_refusals_make_no_provider_call(body, cause):
    """s-1: the call itself adds no provider call."""
    defs = "before = ref(0)\n"
    source = (PEER + defs + "o = lifecycle_scope([p], (s) -> {\n d = unwrap_or(nil, lifecycle_context(s, quote(db)))\n"
              " st = datastore_fixture_stats(datastore_fixture_binding)\n ref_set(before, st.provider_calls)\n"
              f" q = unwrap_or(nil, datastore_request(quote(fixture), {body}, []))\n"
              " datastore_read_sheet(d, q)\n})\n" + STATS + "[o.result, st.provider_calls - ref_get(before)]")
    out = format_debug(run_source(source, _env(TWO)))
    assert out == f'[some(err("datastore-request-invalid", {{cause: {cause}}})), 0]'


@pytest.mark.parametrize("seed", [
    {"collections": {"users": {"columns": ["id", "id"], "items": [{"key": 1, "value": {"id": 1}}]}}},
    {"collections": {"users": {"columns": ["n"], "generate": 5}}, "fail_after": 3},
])
def test_failure_paths_finalize_once(seed):
    """TS3 and TS6 paths still close the cursor exactly once."""
    out = _sheet(seed, tail="st.finalizations")
    assert out == "1"


def test_a_read_failure_wins_over_an_earlier_bad_cell():
    """An incomplete result reports the read failure, not a cell (s-3 applies to a complete result)."""
    seed = {"values": {"integer": "unbounded", "map": True, "list": True},
            "collections": {"users": {"columns": ["n", "tag"], "items": [{"key": 1, "value": {"n": 1, "tag": "x"}}],
                                      "generate": 0}},
            "fail_after": 0}
    assert _sheet(seed) == 'some(err("datastore-unavailable", {stage: read}))'


def test_a_sheet_read_cannot_continue_after_expiry():
    """s-8: a page requested after the owner's exit raises, and the cursor is closed once."""
    from genia import datastore

    class Cursor:
        """The first page arrives as the scope exits; a second page must not be requested."""

        columns, row_limit, pages, closed = ["n"], None, 0, 0

        def next_page(self):
            """Expire the handle while serving the first page."""
            Cursor.pages += 1
            if Cursor.pages == 1:
                holder["handle"].expire()
                return [datastore.record(n=1)]
            return None

        def close(self):
            """Count closes."""
            Cursor.closed += 1

    holder = {}
    handle, request = _handle(Cursor)
    holder["handle"] = handle
    with pytest.raises(TypeError, match="datastore-expired: datastore_read_sheet"):
        datastore.datastore_read_sheet(handle, request)
    assert (Cursor.pages, Cursor.closed) == (1, 1)


def test_a_sheet_read_on_an_expired_handle_never_opens_a_cursor():
    """s-8: expiry before the read starts raises without asking the provider."""
    from genia import datastore

    opened = []
    handle, request = _handle(lambda: opened.append(1))
    handle.expire()
    with pytest.raises(TypeError, match="datastore-expired: datastore_read_sheet"):
        datastore.datastore_read_sheet(handle, request)
    assert opened == []


@pytest.mark.parametrize("ending", ["end", "provider_failure"])
def test_expiry_during_the_last_page_returns_no_sheet(ending):
    """s-8: exit while the provider answers its last page raises instead of returning a Sheet or a provider err."""
    from genia import datastore

    class Cursor:
        """The scope exits while the provider is answering."""

        columns, row_limit = ["n"], None

        def next_page(self):
            """Expire, then end the result or fail."""
            holder["handle"].expire()
            if ending == "end":
                return None
            raise datastore.ProviderFailure("datastore-unavailable", datastore.record(stage=datastore.symbol("read")))

        def close(self):
            """Nothing to release."""

    holder = {}
    handle, request = _handle(Cursor)
    holder["handle"] = handle
    with pytest.raises(TypeError, match="datastore-expired: datastore_read_sheet"):
        datastore.datastore_read_sheet(handle, request)


@pytest.mark.parametrize("close_fails", [False, True])
def test_a_cursor_opened_during_expiry_is_closed_and_the_call_raises(close_fails):
    """s-8: expiry inside read_sheet; the late cursor is closed once and a close failure is swallowed."""
    from genia import datastore

    class Cursor:
        """Counts closes."""

        columns, row_limit, closed = ["n"], None, 0

        def next_page(self):
            """Never reached."""
            raise AssertionError("no page after expiry")

        def close(self):
            """Count, then maybe fail."""
            Cursor.closed += 1
            if close_fails:
                raise RuntimeError("close failed")

    def opening():
        """Expire while the provider opens the cursor."""
        holder["handle"].expire()
        return Cursor()

    holder = {}
    handle, request = _handle(opening)
    holder["handle"] = handle
    with pytest.raises(TypeError, match="datastore-expired: datastore_read_sheet"):
        datastore.datastore_read_sheet(handle, request)
    assert Cursor.closed == 1


def test_expiry_then_a_provider_failure_while_opening_raises_expired():
    """s-8: a provider failure that follows expiry during the open reports expiry."""
    from genia import datastore

    def opening():
        """Expire, then fail as the provider."""
        holder["handle"].expire()
        raise datastore.ProviderFailure("datastore-unavailable", datastore.record(stage=datastore.symbol("read")))

    holder = {}
    handle, request = _handle(opening)
    holder["handle"] = handle
    with pytest.raises(TypeError, match="datastore-expired: datastore_read_sheet"):
        datastore.datastore_read_sheet(handle, request)


def test_expiry_wins_over_the_row_limit():
    """s-8 before TS4: a result past the limit, found after exit, raises expiry."""
    from genia import datastore

    class Cursor:
        """One row past a limit of 0, served as the scope exits."""

        columns, row_limit = ["n"], 0

        def next_page(self):
            """Expire, then return one row."""
            holder["handle"].expire()
            return [datastore.record(n=1)]

        def close(self):
            """Nothing to release."""

    holder = {}
    handle, request = _handle(Cursor)
    holder["handle"] = handle
    with pytest.raises(TypeError, match="datastore-expired: datastore_read_sheet"):
        datastore.datastore_read_sheet(handle, request)
