"""Run one isolated R32 fixture without consulting ambient configuration."""

import json
import sys

from genia.builtins import make_program_env
from genia.configuration import create_declassification_authority
from genia import interpreter as genia_interpreter
from genia.datastore import ABSENT, Binding, ProviderFailure, record
from genia.datastore_values import admissions
from genia.equality import genia_equal
from genia.utf8 import format_debug
from genia.values import GeniaConfigProvider, GeniaMap, GeniaSymbol, make_none, symbol
from tools.spec_runner.loader import validate_datastore_seed

PAGE_SIZE = 2  # The only contracted page size (§14).
_ALL = dict(nil=True, string=True, boolean=True, bytes=True, integer="unbounded", decimal="unbounded",
            rational=True, float64=True, list=True, map=True, map_keys="any")


def _genia(value):
    """Turn validated seed JSON into Genia data: null is nil, objects are Maps."""
    if value is None:
        return make_none("nil")
    if isinstance(value, list):
        return [_genia(item) for item in value]
    if isinstance(value, dict):
        result = GeniaMap()
        for key, item in value.items():
            result = result.put(key, _genia(item))
        return result
    return value


def _admissions(values):
    """The V2 map a seed declares, or every kind with any keys (r-2)."""
    if values is None:
        return admissions(**_ALL)
    def bound(value):
        """A name stays a name; a bounds object becomes a Genia map."""
        return value if isinstance(value, str) else _genia(value)
    declared = {name: bound(value) if name in ("integer", "decimal") else value for name, value in values.items()}
    return admissions(**declared)


def _collections(seed):
    """Seeded items per collection, in seed order, then generated items (r-2, r-3)."""
    result = {}
    for name, collection in seed.get("collections", {}).items():
        items = [[_genia(item["key"]), _genia(item["value"])] for item in collection.get("items", [])]
        items += [[i, GeniaMap().put("n", i)] for i in range(1, collection.get("generate", 0) + 1)]
        result[name] = items
    return result


def _body_error():
    """r-5: a body the fixture cannot run."""
    return ProviderFailure("datastore-request-invalid", record(cause=symbol("body")))


def _op(body, name):
    """Whether a body is a fixture map for `op: quote(name)`."""
    op = body.get("op") if isinstance(body, GeniaMap) else None
    return isinstance(op, GeniaSymbol) and op.name == name


def fixture_env(seed):
    """Create fresh providers and purpose-bound audit recorders for each case."""
    validate_datastore_seed(seed)
    env = make_program_env([])
    counters = dict(provider_calls=0, pages_served=0, items_served=0, finalizations=0, commits=0, rollbacks=0)

    def acquire(credentials):
        """Count the attempt even when the deterministic fault fires."""
        counters["provider_calls"] += 1
        if seed.get("unavailable"):
            raise RuntimeError("unavailable")
        return object()

    def release(session):
        """Exercise cleanup failure only on the owning peer."""
        if seed.get("fail_exit"):
            raise RuntimeError("exit")

    store = _collections(seed)
    declared_columns = {name: collection["columns"] for name, collection in seed.get("collections", {}).items()
                        if "columns" in collection}
    fail_after = seed.get("fail_after")

    class Cursor:
        """Serve one scan page per provider call, failing after `fail_after` items when seeded."""

        def __init__(self, items):
            """Start before the first item."""
            self.items, self.position, self.served = items, 0, 0

        def next_page(self):
            """Return the next page of at most PAGE_SIZE values, or None at the end."""
            if self.position >= len(self.items):
                return None
            counters["provider_calls"] += 1
            counters["pages_served"] += 1
            page = self.items[self.position:self.position + PAGE_SIZE]
            self.position += len(page)
            return Page(self, page)

        def close(self):
            """Count one finalization."""
            counters["finalizations"] += 1

    class Page(list):
        """A page whose items count as served only when pulled."""

        def __init__(self, cursor, values):
            """Keep the cursor to count against."""
            super().__init__(values)
            self.cursor = cursor

        def __iter__(self):
            """Count each pulled item, and raise the seeded failure in place of item fail_after + 1."""
            for value in list.__iter__(self):
                if fail_after is not None and self.cursor.served >= fail_after:
                    raise ProviderFailure("datastore-unavailable", record(stage=symbol("read")))
                self.cursor.served += 1
                counters["items_served"] += 1
                yield value

    def read(session, request):
        """Open a scan; any other body fails on first pull (r-5)."""
        body = request.body
        if not (_op(body, "scan") and isinstance(body.get("collection"), str)):
            counters["provider_calls"] += 1
            raise _body_error()
        return Cursor([value for _key, value in store.get(body.get("collection"), [])])

    def read_sheet(session, request):
        """Open a scan with its declared columns; refuse writes and undeclared columns locally (s-1)."""
        body = request.body
        if _op(body, "put") or _op(body, "delete"):
            raise ProviderFailure("datastore-request-invalid", record(cause=symbol("not_read_only")))
        collection = body.get("collection") if isinstance(body, GeniaMap) else None
        if _op(body, "scan") and isinstance(collection, str):
            if collection not in declared_columns:
                raise ProviderFailure("datastore-request-invalid", record(cause=symbol("no_columns")))
            cursor = Cursor([value for _key, value in store[collection]])
            cursor.columns, cursor.row_limit = declared_columns[collection], seed.get("sheet_row_limit")
            return cursor
        counters["provider_calls"] += 1
        raise _body_error()

    def get(session, key):
        """Find one `{collection, key}` (r-1), by Genia equality."""
        counters["provider_calls"] += 1
        if not (isinstance(key, GeniaMap) and set(name for name, _value in key.items()) == {"collection", "key"}
                and isinstance(key.get("collection"), str)):
            raise ProviderFailure("datastore-request-invalid", record(cause=symbol("body")))
        for stored_key, value in store.get(key.get("collection"), []):
            if genia_equal(stored_key, key.get("key")):
                return value
        return ABSENT

    declared = record(read=True, key_lookup=True, tabular_read=True, submit=False, atomic_submit=False,
                      transaction=False, change_feed=False, resume=False, dialects=[symbol("fixture")],
                      values=_admissions(seed.get("values")))
    binding = Binding("fixture", ("user", "password"), acquire, release, capabilities=declared, read=read, get=get,
                      read_sheet=read_sheet)

    def stats(candidate):
        """Expose a snapshot of the counters for this binding only."""
        if candidate is not binding:
            raise TypeError("unknown fixture binding")
        return record(**counters)

    env.set_host("datastore_fixture_binding", binding, visibility="entry-only")
    env.set_host("datastore_fixture_stats", stats, visibility="entry-only")
    records = []
    for suffix, data in (("", {"user": "fixture-user", "password": "fixture-password"}),
                         ("_incomplete", {"user": "fixture-user"}), ("_mismatched", {})):
        provider = GeniaConfigProvider((data,))
        events = []
        authority = create_declassification_authority(provider, [symbol("datastore_connect")], events.append)
        records.append((authority, events))
        if suffix != "_mismatched":
            env.set_host("datastore_fixture_config" + suffix, provider, visibility="entry-only")
        env.set_host("datastore_fixture_authority" + suffix, authority, visibility="entry-only")

    def audit(candidate):
        """Count only events for an authority minted in this case."""
        for authority, events in records:
            if candidate is authority:
                return len(events)
        raise TypeError("unknown fixture authority")

    env.set_host("datastore_fixture_audit", audit, visibility="entry-only")
    return env


def main():
    """Evaluate a single source and normalize errors at the command boundary."""
    try:
        result = genia_interpreter.run_source(sys.argv[1], fixture_env(json.loads(sys.argv[2])), filename="<r32-fixture>")
        if result is not None:
            print(format_debug(result))
        return 0
    except Exception as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
