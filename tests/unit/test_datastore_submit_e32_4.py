"""R32 `datastore_submit` on the fixture (contract §8 D5, W1–W3, v3.13 w-1 to w-9; §11 S1/S3/S4; issue #1393 E32-4)."""

import pytest

from genia import run_source
from genia.utf8 import format_debug

PEER = ("p = datastore_peer(quote(db), datastore_fixture_binding, datastore_fixture_config, "
        "some(datastore_fixture_authority))\n"
        "calls() = { st = datastore_fixture_stats(datastore_fixture_binding)\n st.provider_calls }\n"
        "items_of(d, c) = datastore_read(d, unwrap_or(nil, datastore_request(quote(fixture), {op: quote(scan), collection: c}, [])))"
        " |> collect\n")
USERS = {"collections": {"users": {"items": [
    {"key": 1, "value": {"name": "a"}}, {"key": 2, "value": {"name": "b"}}]}}}
SECRET = 'secret_get(datastore_fixture_config, "user", quote(use))'


def _env(seed):
    """A fresh fixture environment for one case."""
    from hosts.python.exec_datastore_fixture import fixture_env

    return fixture_env(seed)


def _submit(seed, body, after='items_of(d, "users")', params="[]"):
    """Submit `body`, then report the result, the call's provider calls and `after`, all inside one scope."""
    source = (PEER + "o = lifecycle_scope([p], (s) -> {\n d = unwrap_or(nil, lifecycle_context(s, quote(db)))\n"
              f" q = unwrap_or(nil, datastore_request(quote(fixture), {body}, {params}))\n"
              " before = calls()\n r = datastore_submit(d, q)\n used = calls() - before\n"
              f" [r, used, {after}]\n}})\no.result")
    return format_debug(run_source(source, _env(seed)))


def _put(key, value, collection="users", if_absent="false"):
    """A fixture put op."""
    return f'{{op: quote(put), collection: "{collection}", key: {key}, value: {value}, if_absent: {if_absent}}}'


def _delete(key, collection="users"):
    """A fixture delete op."""
    return f'{{op: quote(delete), collection: "{collection}", key: {key}}}'


def test_submit_is_reported():
    """w-9: the fixture now declares submit and atomic_submit."""
    out = format_debug(run_source(PEER + "o = lifecycle_scope([p], (s) -> datastore_capabilities("
                                  "unwrap_or(nil, lifecycle_context(s, quote(db)))))\nc = unwrap_or(nil, o.result)\n"
                                  "[c.submit, c.atomic_submit]", _env({})))
    assert out == "[true, true]"


def test_a_single_put_appends_and_returns_a_receipt():
    """w-1, w-2, w-7, w-8: one op map; a new key goes to the end of scan order."""
    assert _submit(USERS, _put(3, '{name: "c"}')) == \
        'some([some({applied: 1}), 1, [some({name: "a"}), some({name: "b"}), some({name: "c"})]])'


def test_a_change_set_applies_in_order():
    """w-1, w-7: replace in place, delete, then a new key; one provider call."""
    body = "[" + _put(1, '{name: "A"}') + ", " + _delete(2) + ", " + _put(4, '{name: "d"}') + "]"
    assert _submit(USERS, body) == \
        'some([some({applied: 3}), 1, [some({name: "A"}), some({name: "d"})]])'


def test_an_empty_change_set_is_a_no_op():
    """w-1, w-8."""
    assert _submit(USERS, "[]") == 'some([some({applied: 0}), 1, [some({name: "a"}), some({name: "b"})]])'


def test_deleting_an_absent_key_counts_as_applied():
    """w-5."""
    assert _submit(USERS, _delete(9)) == 'some([some({applied: 1}), 1, [some({name: "a"}), some({name: "b"})]])'


def test_if_absent_false_replaces():
    """w-7."""
    assert _submit(USERS, _put(2, '{name: "B"}')) == \
        'some([some({applied: 1}), 1, [some({name: "a"}), some({name: "B"})]])'


def test_an_if_absent_collision_is_a_conflict_and_applies_nothing():
    """w-5, §16: atomic, with the failing op's position."""
    body = "[" + _put(3, '{name: "c"}') + ", " + _put(1, '{name: "x"}', if_absent="true") + "]"
    assert _submit(USERS, body) == ('some([err("datastore-conflict", {position: 2, cause: exists}), 1, '
                                    '[some({name: "a"}), some({name: "b"})]])')


def test_a_write_is_visible_to_key_lookup():
    """w-7."""
    after = 'datastore_get(d, {collection: "users", key: 3})'
    assert _submit(USERS, _put(3, '{name: "c"}'), after) == 'some([some({applied: 1}), 1, some({name: "c"})])'


def test_a_put_into_a_missing_collection_creates_it():
    """w-7."""
    assert _submit({}, _put(1, "{n: 1}", collection="new"), 'items_of(d, "new")') == \
        'some([some({applied: 1}), 1, [some({n: 1})]])'


def test_an_unstorable_value_fails_before_the_provider_with_its_path():
    """w-3, w-4: nothing applied, no provider call."""
    body = "[" + _put(3, '{name: "c"}') + ", " + _put(4, "{f: (x) -> x}") + "]"
    assert _submit(USERS, body) == ('some([err("datastore-value-unrepresentable", '
                                    '{path: [{item: 2}, {field: value}, {entry: 1}], kind: function}), 0, '
                                    '[some({name: "a"}), some({name: "b"})]])')


def test_an_unstorable_key_names_the_key_field():
    """w-4: key before value."""
    assert _submit(USERS, _put("cons(1, 2)", "(x) -> x")) == \
        ('some([err("datastore-value-unrepresentable", {path: [{item: 1}, {field: key}], kind: pair}), 0, '
         '[some({name: "a"}), some({name: "b"})]])')


def test_an_unadmitted_value_fails_v3():
    """w-3 step 5 against the seed's admissions."""
    seed = dict(USERS, values={"integer": "unbounded", "string": True, "list": True, "map": True})
    assert _submit(seed, _put(3, "rational(1, 3)")) == \
        ('some([err("datastore-value-unrepresentable", {path: [{item: 1}, {field: value}], kind: rational}), 0, '
         '[some({name: "a"}), some({name: "b"})]])')


@pytest.mark.parametrize("value, missing, extra", [
    ("{id: 3}", '["email"]', 0),
    ('{id: 3, email: "e", secret_note: "x", more: 1}', "[]", 2),
])
def test_a_put_must_match_declared_columns(value, missing, extra):
    """§14, w-3 step 6: missing names in declared order; extra keys only counted."""
    seed = {"collections": {"users": {"columns": ["id", "email"], "items": []}}}
    out = _submit(seed, _put(3, value))
    assert out == (f'some([err("datastore-value-unrepresentable", {{kind: columns_mismatch, missing: {missing}, '
                   f'extra: {extra}}}), 0, []])')
    assert "secret_note" not in out


@pytest.mark.parametrize("body", [
    "{op: quote(nope), collection: \"users\"}",
    "{op: quote(scan), collection: \"users\"}",
    "{op: quote(put), collection: \"users\", value: 1, if_absent: false}",
    "{op: quote(put), collection: \"users\", key: 1, if_absent: false}",
    "{op: quote(put), collection: \"users\", key: 1, value: 1, if_absent: 1}",
    "{op: quote(delete), key: 1}",
    "5",
])
def test_a_body_the_fixture_cannot_run(body):
    """w-6: one provider call, nothing applied."""
    assert _submit(USERS, body) == ('some([err("datastore-request-invalid", {cause: body}), 1, '
                                    '[some({name: "a"}), some({name: "b"})]])')


def test_a_bad_op_later_in_a_change_set_applies_nothing():
    """w-6 with w-1 atomicity."""
    body = "[" + _put(3, '{name: "c"}') + ", {op: quote(nope)}]"
    assert _submit(USERS, body) == ('some([err("datastore-request-invalid", {cause: body}), 1, '
                                    '[some({name: "a"}), some({name: "b"})]])')


@pytest.mark.parametrize("value, params", [(SECRET, "[]"), ("1", f"[{SECRET}]"), ("datastore_fixture_authority", "[]")])
def test_a_secret_in_change_data_raises_and_applies_nothing(value, params):
    """S1, w-3 step 1, S5."""
    source = (PEER + "o = lifecycle_scope([p], (s) -> {\n d = unwrap_or(nil, lifecycle_context(s, quote(db)))\n"
              f" q = unwrap_or(nil, datastore_request(quote(fixture), {_put(3, value)}, {params}))\n"
              " datastore_submit(d, q)\n})\nf = o.primary_failure\n"
              'o2 = lifecycle_scope([p], (s) -> items_of(unwrap_or(nil, lifecycle_context(s, quote(db))), "users"))\n'
              "[o.status, f.phase, f.reason, o2.result]")
    out = format_debug(run_source(source, _env(USERS)))
    assert out.startswith("[error, work, ") and "datastore.submit" in out
    assert out.endswith('some([some({name: "a"}), some({name: "b"})])]') and "fixture-user" not in out


def test_an_unsupported_dialect_applies_nothing():
    """w-3 step 3."""
    source = (PEER + "o = lifecycle_scope([p], (s) -> {\n d = unwrap_or(nil, lifecycle_context(s, quote(db)))\n"
              ' q = unwrap_or(nil, datastore_request(quote(sqlite_sql), "insert", []))\n'
              " before = calls()\n r = datastore_submit(d, q)\n [r, calls() - before]\n})\no.result")
    assert format_debug(run_source(source, _env(USERS))) == \
        'some([err("datastore-unsupported", {capability: dialects}), 0])'


def test_without_submit_is_unsupported():
    """w-3 step 2."""
    from genia import datastore

    handle = datastore._Handle("t", datastore.Binding("t", (), None, None, capabilities=datastore.record(
        read=True, submit=False, dialects=[])), object())
    request = datastore._Request(datastore.symbol("other"), None, [])
    assert format_debug(datastore.datastore_submit(handle, request)) == \
        'err("datastore-unsupported", {capability: submit})'


def test_a_non_datastore_is_misuse():
    """§13."""
    with pytest.raises(TypeError, match="datastore-misuse"):
        run_source("datastore_submit(5, 1)", _env({}))


def test_submit_after_expiry_raises():
    """R4 for the DataStore itself."""
    env = _env(USERS)
    run_source(PEER + "o = lifecycle_scope([p], (s) -> lifecycle_context(s, quote(db)))\n"
               "escaped = unwrap_or(nil, unwrap_or(nil, o.result))", env)
    with pytest.raises(TypeError, match="datastore-expired: datastore_submit"):
        run_source(f"datastore_submit(escaped, unwrap_or(nil, datastore_request(quote(fixture), {_put(3, 1)}, [])))", env)


def test_a_non_map_entry_keeps_later_positions():
    """w-4: positions count every entry of the List, map or not (review B1)."""
    body = "[5, " + _put(4, "{f: (x) -> x}") + "]"
    assert _submit(USERS, body) == ('some([err("datastore-value-unrepresentable", '
                                    '{path: [{item: 2}, {field: value}, {entry: 1}], kind: function}), 0, '
                                    '[some({name: "a"}), some({name: "b"})]])')


def test_v3_on_params_comes_first():
    """w-3 step 4 before step 5."""
    seed = dict(USERS, values={"integer": "unbounded", "string": True, "list": True, "map": True})
    assert _submit(seed, _put(3, "rational(1, 3)"), params="[rational(1, 2)]") == \
        ('some([err("datastore-value-unrepresentable", {path: [{item: 1}], kind: rational}), 0, '
         '[some({name: "a"}), some({name: "b"})]])')


def test_v3_wins_over_the_column_rule_and_the_column_rule_over_a_body_error():
    """w-3 steps 5 and 6 come before the provider's body check."""
    seed = {"collections": {"users": {"columns": ["id", "email"], "items": []}}}
    v3_first = "[" + _put(3, "{id: 3}") + ", " + _put(4, "(x) -> x") + "]"
    assert _submit(seed, v3_first, 'items_of(d, "users")') == (
        'some([err("datastore-value-unrepresentable", {path: [{item: 2}, {field: value}], kind: function}), 0, []])')
    columns_first = "[" + _put(3, "{id: 3}") + ", {op: quote(nope)}]"
    assert _submit(seed, columns_first, 'items_of(d, "users")') == (
        'some([err("datastore-value-unrepresentable", {kind: columns_mismatch, missing: ["email"], extra: 0}), 0, []])')


def test_a_repeated_declared_column_is_one_name():
    """§14 with TS3's repeated names: a put with that key once matches."""
    seed = {"collections": {"users": {"columns": ["id", "id"], "items": []}}}
    assert _submit(seed, _put(3, "{id: 3}")) == 'some([some({applied: 1}), 1, [some({id: 3})]])'


def test_delete_then_put_reappends():
    """w-7: the key returns at the end of scan order, and if_absent does not conflict."""
    body = "[" + _delete(1) + ", " + _put(1, '{name: "A"}', if_absent="true") + "]"
    assert _submit(USERS, body) == 'some([some({applied: 2}), 1, [some({name: "b"}), some({name: "A"})]])'


def test_a_binding_without_callbacks_is_misuse():
    """A binding that declares submit must supply its callbacks."""
    from genia import datastore

    handle = datastore._Handle("t", datastore.Binding("t", (), None, None, capabilities=datastore.record(
        read=True, submit=True, dialects=[datastore.symbol("t")])), object())
    request = datastore._Request(datastore.symbol("t"), None, [])
    with pytest.raises(TypeError, match="datastore-misuse: datastore_submit"):
        datastore.datastore_submit(handle, request)


def test_expiry_during_local_checks_applies_nothing():
    """A write never runs on a released session (review N4)."""
    from genia import datastore
    from genia.datastore_values import admissions

    applied = []

    def change_data(request):
        """Expire the handle while the local checks run."""
        handle.expire()
        return []

    caps = datastore.record(read=True, submit=True, dialects=[datastore.symbol("t")],
                            values=admissions(list=True, map=True, string=True, integer="unbounded"))
    binding = datastore.Binding("t", (), None, None, capabilities=caps, change_data=change_data,
                                apply_change=lambda session, request: applied.append(1) or 1)
    handle = datastore._Handle("t", binding, object())
    with pytest.raises(TypeError, match="datastore-expired: datastore_submit"):
        datastore.datastore_submit(handle, datastore._Request(datastore.symbol("t"), None, []))
    assert applied == []
