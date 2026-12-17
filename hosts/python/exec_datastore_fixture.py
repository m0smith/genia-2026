"""Run one isolated R32 fixture without consulting ambient configuration."""

import json
import sys

from genia.builtins import make_program_env
from genia.configuration import create_declassification_authority
from genia import interpreter as genia_interpreter
from genia.datastore import Binding, record
from genia.utf8 import format_debug
from genia.values import GeniaConfigProvider, symbol
from tools.spec_runner.loader import validate_datastore_seed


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

    binding = Binding("fixture", ("user", "password"), acquire, release)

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
