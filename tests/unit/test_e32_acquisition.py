"""E32-1 runner and acquisition boundaries with synthetic, case-local fixtures."""

import json
import pytest
from genia.utf8 import format_debug
from hosts.python.protocol_adapter import _python_claimed_capabilities, handle
from tools.spec_runner.executor import execute_spec
from tools.spec_runner.host_executor import build_host_request
from tools.spec_runner.loader import load_spec


def _case(tmp_path, source, seed=None):
    """Write one offline eval case, retaining the loader's validation path."""
    path = tmp_path / "e32.yaml"
    path.write_text(json.dumps(dict(name="e32", category="eval", input=dict(
        source=source, fixtures=["r32_datastore"], datastore_seed={} if seed is None else seed
    ), expected=dict(stdout="", stderr="", exit_code=0))))
    return load_spec(path)


def test_staged_capabilities():
    """E32-9 completes the SQLite proof and enables the tabular cases."""
    claims = _python_claimed_capabilities()
    assert claims["lifecycle"] == "supported"
    assert claims["datastore_core"] == "supported"
    assert claims["datastore_tabular"] == "supported"


@pytest.mark.parametrize("seed", [[], {"unavailable": 1}, {"fail_after": -1}])
def test_bad_seed(tmp_path, seed):
    """Reject invalid fixture setup before executing Genia."""
    with pytest.raises(ValueError, match="datastore_seed"):
        _case(tmp_path, "1", seed)


def test_fixture_transport(tmp_path):
    """Exercise actual local and protocol dispatch without claiming core support."""
    spec = _case(tmp_path, "datastore_fixture_audit(datastore_fixture_authority)", {"unavailable": True})
    request = build_host_request(spec)
    assert request["input"]["datastore_seed"] == {"unavailable": True}
    assert execute_spec(spec).stdout == "0\n"
    assert json.loads(handle(request))["result"]["stdout"] == "0\n"


def _peer_source(config="", authority=""):
    """Build a real lifecycle peer expression against the requested providers."""
    return (f"datastore_peer(quote(db), datastore_fixture_binding, datastore_fixture_config{config}, "
            f"some(datastore_fixture_authority{authority}))")


def test_wrong_identity():
    """Reject a separately minted authority before any acquisition."""
    from hosts.python.exec_datastore_fixture import fixture_env
    from genia import run_source
    env = fixture_env({})
    with pytest.raises(TypeError, match="datastore-misuse"):
        run_source(_peer_source(authority="_mismatched"), env)
    assert run_source("datastore_fixture_audit(datastore_fixture_authority_mismatched)", env) == 0


@pytest.mark.parametrize("suffix, count, calls", [("", 2, 1), ("_incomplete", 0, 0)])
def test_acquisition(tmp_path, suffix, count, calls):
    """Observe actual scope results and host counters through both execution paths."""
    source = f"""p = {_peer_source(suffix, suffix)}
report = lifecycle_scope([p], (s) -> datastore_capabilities(lifecycle_context(s, quote(db)) |> unwrap_or(none)))
stats = datastore_fixture_stats(datastore_fixture_binding)
[datastore_fixture_audit(datastore_fixture_authority{suffix}), stats.provider_calls, report]"""
    spec = _case(tmp_path, source)
    result = execute_spec(spec)
    assert result.exit_code == 0, result.stderr
    assert result.stdout.startswith(f"[{count}, {calls}, ")
    assert ("config_missing" if suffix else "change_feed: false") in result.stdout
    assert "fixture-password" not in result.stdout and "password" not in result.stdout
    assert json.loads(handle(build_host_request(spec)))["result"]["stdout"] == result.stdout


def test_order_expiry_and_failed_release():
    """Verify lookup order and expiry inside cleanup, including normalized failure."""
    from genia.configuration import create_declassification_authority
    from genia.datastore import Binding, capabilities, datastore_peer
    from genia.lifecycle_runtime import run_lifecycle_scope
    from genia.values import GeniaConfigProvider, GeniaOptionSome, symbol

    events, handles = [], []

    class Provider(GeniaConfigProvider):
        """Record synthetic lookups without changing their results."""

        def lookup(self, key, missing):
            """Track the lookup before delegating to the real snapshot."""
            events.append(key)
            return super().lookup(key, missing)

    def acquire(credentials):
        """Only contact the provider once both credentials are available."""
        assert credentials == ("one", "two")
        events.append("acquire")
        return object()

    def release(session):
        """Verify expiry while release is in progress and fail without disclosure."""
        with pytest.raises(TypeError, match="datastore-expired"):
            capabilities(handles[0])
        events.append("release")
        raise RuntimeError("PRIVATE_MARKER")

    provider = Provider(({"first": "one", "second": "two"},))
    binding = Binding("fixture", ("first", "second"), acquire, release)
    for purpose in ("wrong", "datastore_connect"):
        auth = create_declassification_authority(provider, [symbol(purpose)], lambda e: events.append("audit"))
        if purpose == "wrong":
            with pytest.raises(TypeError, match="datastore-misuse"):
                datastore_peer(symbol("db"), binding, provider, GeniaOptionSome(auth))
            assert events == []
    peer = datastore_peer(symbol("db"), binding, provider, GeniaOptionSome(auth))
    report = run_lifecycle_scope([peer], lambda s: handles.append(s.context["db"]), lambda fn, args: fn(*args))
    assert events == ["first", "second", "audit", "audit", "acquire", "release"]
    assert report.get("status") == symbol("error")
    assert "PRIVATE_MARKER" not in format_debug(report)
    with pytest.raises(TypeError, match="datastore-expired"):
        capabilities(handles[0])


@pytest.mark.parametrize("unavailable", [True, False])
def test_case_isolation_and_seed(tmp_path, unavailable):
    """A fault applies to this acquisition only and leaves audit counts intact."""
    source = f"""p = {_peer_source()}
report = lifecycle_scope([p], (s) -> 1)
[report.status, datastore_fixture_audit(datastore_fixture_authority)]"""
    spec = _case(tmp_path, source, {"unavailable": unavailable})
    expected = "[error, 2]\n" if unavailable else "[ok, 2]\n"
    assert execute_spec(spec).stdout == expected
    assert json.loads(handle(build_host_request(spec)))["result"]["stdout"] == expected


@pytest.mark.parametrize("directive", ["fail_commit", "fail_rollback"])
def test_transaction_faults_require_booleans(tmp_path, directive):
    """Allow transaction fault flags and reject integer lookalikes."""
    for flag in (True, False):
        _case(tmp_path, "1", {directive: flag})
    with pytest.raises(ValueError, match="datastore_seed"):
        _case(tmp_path, "1", {directive: 1})


def test_seed_without_fixture_is_invalid():
    """The wire path must reject orphan seed data even without a loader."""
    from hosts.python.exec_eval import run_eval_subprocess
    with pytest.raises(ValueError, match="datastore_seed"):
        run_eval_subprocess("1", None, datastore_seed={})


def test_fixture_cleanup_failure(tmp_path):
    """A release fault appears as a primary exit failure after successful work."""
    spec = _case(tmp_path, f"""p = {_peer_source()}
report = lifecycle_scope([p], (s) -> 1)
[report.status, report.phase]""", {"fail_exit": True})
    assert json.loads(handle(build_host_request(spec)))["result"]["stdout"] == "[error, exit]\n"


def test_parallel_peer_reuse():
    """Concurrent work sees two independent handles and releases each once."""
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from genia.datastore import Binding, capabilities, datastore_peer
    from genia.lifecycle_runtime import run_lifecycle_scope
    from genia.values import GeniaConfigProvider, make_none, symbol

    barrier = Barrier(2)
    releases = []
    binding = Binding("fixture", (), lambda keys: object(), releases.append)
    peer = datastore_peer(symbol("db"), binding, GeniaConfigProvider(()), make_none("nil"))

    def work(scope):
        """Hold both sessions open until the other thread enters."""
        handle = scope.context["db"]
        barrier.wait(timeout=5)
        caps = capabilities(handle)
        assert {k for k, v in caps.items()} == {
            "provider", "read", "key_lookup", "tabular_read", "submit", "atomic_submit",
            "transaction", "change_feed", "resume", "dialects", "values"}
        return handle

    def run():
        """Use the same peer descriptor in each real R14 scope."""
        return run_lifecycle_scope([peer], work, lambda fn, args: fn(*args))

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run) for _ in range(2)]
        reports = [future.result() for future in futures]
    assert all(report.get("status") == symbol("ok") for report in reports)
    assert len(set(releases)) == 2
    assert reports[0].get("result").value is not reports[1].get("result").value


def test_construction_and_audit_failure():
    """Reject misuse before lookup and withhold access on recorder failure."""
    from genia.configuration import create_declassification_authority
    from genia.datastore import Binding, datastore_peer
    from genia.lifecycle_runtime import run_lifecycle_scope
    from genia.values import GeniaConfigProvider, GeniaOptionSome, make_none, symbol

    def fail(event):
        """Model an untrusted recorder that must never leak its error."""
        raise ValueError("PRIVATE_MARKER")

    calls = []
    provider = GeniaConfigProvider(({"k": "v"},))
    auth = GeniaOptionSome(create_declassification_authority(provider, [symbol("datastore_connect")], fail))
    binding = Binding("fixture", ("k",), calls.append, calls.append)
    public = Binding("fixture", (), calls.append, calls.append)
    for name, target, authority in [(symbol("db"), binding, make_none("nil")),
                                    (symbol("db"), public, auth), ("db", binding, auth)]:
        with pytest.raises(TypeError, match="datastore-misuse"):
            datastore_peer(name, target, provider, authority)
    peer = datastore_peer(symbol("db"), binding, provider, auth)
    report = run_lifecycle_scope([peer], calls.append, lambda fn, args: fn(*args))
    rendered = format_debug(report)
    assert "cause: audit_error" in rendered and "config_error" not in rendered
    assert "PRIVATE_MARKER" not in rendered
    assert not calls


@pytest.mark.parametrize("enter", ["p.enter", "(s) -> (p.enter)(s)"])
def test_peer_callbacks_cannot_be_detached(tmp_path, enter):
    """Replacing cleanup must fail before the real enter callback has effects."""
    source = f"""p = {_peer_source()}
x = {{name: quote(db), enter: {enter}, exit: (s,r) -> some(nil)}}
report = lifecycle_scope([x], (s) -> 1)
stats = datastore_fixture_stats(datastore_fixture_binding)
[report.status, stats.provider_calls, datastore_fixture_audit(datastore_fixture_authority), get("reason", report.primary_failure)]"""
    result = execute_spec(_case(tmp_path, source))
    assert result.exit_code == 0, result.stderr
    assert result.stdout == "[error, 0, 0, some(\"datastore-misuse: datastore_peer\")]\n"


def test_rebuilt_descriptor_with_paired_exit_acquires(tmp_path):
    """Matching cleanup is the requirement, not the original record's identity."""
    source = f"""p = {_peer_source()}
x = {{name: quote(db), enter: p.enter, exit: p.exit}}
report = lifecycle_scope([x], (s) -> 1)
stats = datastore_fixture_stats(datastore_fixture_binding)
[report.status, stats.provider_calls, datastore_fixture_audit(datastore_fixture_authority)]"""
    result = execute_spec(_case(tmp_path, source))
    assert result.exit_code == 0, result.stderr
    assert result.stdout == "[ok, 1, 2]\n"


@pytest.mark.parametrize("after", ['err("later", {h: h})', "1 / 0"])
def test_wrapped_enter_with_paired_exit_cannot_acquire(tmp_path, after):
    """A wrapper that keeps the paired exit must not acquire then fail before cleanup."""
    source = f"""p = {_peer_source()}
wrap(s) = {{ h = (p.enter)(s)
  {after} }}
x = {{name: quote(db), enter: wrap, exit: p.exit}}
report = lifecycle_scope([x], (s) -> 1)
stats = datastore_fixture_stats(datastore_fixture_binding)
[report.status, stats.provider_calls, datastore_fixture_audit(datastore_fixture_authority), get("reason", report.primary_failure)]"""
    result = execute_spec(_case(tmp_path, source))
    assert result.exit_code == 0, result.stderr
    assert result.stdout == "[error, 0, 0, some(\"datastore-misuse: datastore_peer\")]\n"


def test_enter_from_another_thread_is_refused():
    """Only the thread R14 is entering with may acquire for that descriptor."""
    from concurrent.futures import ThreadPoolExecutor
    from genia.datastore import Binding, datastore_peer, record
    from genia.lifecycle_runtime import run_lifecycle_scope
    from genia.values import GeniaConfigProvider, GeniaOptionSome, make_none, symbol

    acquired, results = [], []
    binding = Binding("fixture", (), lambda keys: acquired.append(1) or object(), lambda s: None)
    peer = datastore_peer(symbol("db"), binding, GeniaConfigProvider(()), make_none("nil"))

    def stray_enter(scope):
        """Hand the scope to another thread in the state R14 holds while entering p.

        Setting entering_peer directly makes the race deterministic: it is what a
        spawned process would observe if it called p.enter during p's real entry.
        """
        scope.entering_peer = peer
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(peer.get("enter"), scope)
            try:
                results.append(future.result(timeout=5))
            except TypeError as error:
                results.append(str(error))
        return GeniaOptionSome(None)

    helper = record(name=symbol("helper"), enter=stray_enter, exit=lambda s, r: GeniaOptionSome(None))
    run_lifecycle_scope([helper], lambda s: 1, lambda fn, args: fn(*args))
    assert results == ["datastore-misuse: datastore_peer"]
    assert acquired == []


@pytest.mark.parametrize("key", ["", "a\0b", 7])
def test_invalid_binding_key_is_misuse_at_construction(key):
    """Binding keys are validated before any scope exists (contract S3 messages)."""
    from genia.configuration import create_declassification_authority
    from genia.datastore import Binding, datastore_peer
    from genia.values import GeniaConfigProvider, GeniaOptionSome, symbol

    provider = GeniaConfigProvider(({"k": "v"},))
    auth = GeniaOptionSome(create_declassification_authority(
        provider, [symbol("datastore_connect")], lambda event: None))
    binding = Binding("fixture", ("k", key), lambda c: object(), lambda s: None)
    with pytest.raises(TypeError) as failure:
        datastore_peer(symbol("db"), binding, provider, auth)
    assert str(failure.value) == "datastore-misuse: datastore_peer"


def test_raising_lookup_is_misuse_without_its_message(monkeypatch):
    """A lookup that raises surfaces only the portable identifier and operation
    (contract S3; R14 copies a raised message into reason), never config_error,
    and never audits or acquires."""
    import genia.datastore as datastore
    from genia.configuration import create_declassification_authority
    from genia.datastore import Binding, datastore_peer
    from genia.lifecycle_runtime import run_lifecycle_scope
    from genia.values import GeniaConfigProvider, GeniaOptionSome, symbol

    audits, calls = [], []
    provider = GeniaConfigProvider(({"k": "v"},))
    auth = GeniaOptionSome(create_declassification_authority(
        provider, [symbol("datastore_connect")], audits.append))
    peer = datastore_peer(symbol("db"), Binding("fixture", ("k",), calls.append, calls.append),
                          provider, auth)

    def raising_lookup(*args):
        """Stand in for a provider fault whose message must not escape."""
        raise RuntimeError("E32-SYNTHETIC-PROVIDER-DETAIL")

    monkeypatch.setattr(datastore, "get_secret_configuration", raising_lookup)
    report = run_lifecycle_scope([peer], lambda s: 1, lambda fn, args: fn(*args))
    rendered = format_debug(report)
    assert report.get("status") == symbol("error")
    assert format_debug(report.get("primary_failure").get("reason")) == '"datastore-misuse: datastore_peer"'
    assert "E32-SYNTHETIC-PROVIDER-DETAIL" not in rendered and "config_error" not in rendered
    assert audits == [] and calls == []


def _public_peer(acquired=None, released=None):
    """Build a no-secret fixture peer that records acquisitions and releases."""
    from genia.datastore import Binding, datastore_peer
    from genia.values import GeniaConfigProvider, make_none, symbol
    acquired = [] if acquired is None else acquired
    released = [] if released is None else released
    binding = Binding("fixture", (), lambda keys: acquired.append(1) or object(), released.append)
    return datastore_peer(symbol("db"), binding, GeniaConfigProvider(()), make_none("nil"))


def test_empty_name_is_misuse():
    """An empty peer name is rejected at construction, before any scope exists."""
    from genia.datastore import Binding, datastore_peer
    from genia.values import GeniaConfigProvider, make_none, symbol
    binding = Binding("fixture", (), lambda keys: object(), lambda s: None)
    with pytest.raises(TypeError, match="datastore-misuse"):
        datastore_peer(symbol(""), binding, GeniaConfigProvider(()), make_none("nil"))


def test_same_scope_reentry_is_refused_and_first_entry_released():
    """A second entry of the same peer on one scope fails; the first is unwound once."""
    from genia.lifecycle_runtime import run_lifecycle_scope
    from genia.datastore import record
    from genia.values import symbol
    acquired, released = [], []
    peer = _public_peer(acquired, released)
    again = record(name=symbol("db2"), enter=peer.get("enter"), exit=peer.get("exit"))
    report = run_lifecycle_scope([peer, again], lambda s: 1, lambda fn, args: fn(*args))
    rendered = format_debug(report)
    assert report.get("status") == symbol("error")
    assert "peer: some(db2), phase: enter" in rendered and "datastore-misuse" in rendered
    assert acquired == [1] and len(released) == 1


def _entering_scope(peer):
    """A scope in exactly the state R14 holds while entering `peer` on this thread."""
    from threading import get_ident
    from genia.lifecycle_runtime import GeniaLifecycleScope
    scope = GeniaLifecycleScope("root", None)
    scope.lifetime, scope.entering_peer, scope.entering_thread = "entering", peer, get_ident()
    return scope


@pytest.mark.parametrize("lifetime", ["created", "active", "exiting", "completed", "failed"])
def test_direct_enter_outside_entering_is_misuse(lifetime):
    """With every other entry condition met, only the lifetime refuses enter."""
    acquired = []
    peer = _public_peer(acquired)
    scope = _entering_scope(peer)
    scope.lifetime = lifetime
    with pytest.raises(TypeError, match="datastore-misuse"):
        peer.get("enter")(scope)
    with pytest.raises(TypeError, match="datastore-misuse"):
        peer.get("enter")("not a scope")
    assert acquired == []


@pytest.mark.parametrize("lifetime", ["created", "entering", "active", "completed", "failed"])
def test_direct_exit_outside_exiting_is_misuse(lifetime):
    """With a live session, only the lifetime refuses exit; an unentered scope is refused too."""
    from genia.lifecycle_runtime import GeniaLifecycleScope
    released = []
    peer = _public_peer(released=released)
    scope = _entering_scope(peer)
    assert peer.get("enter")(scope).value is not None
    scope.exiting_peer, scope.exiting_thread = peer, scope.entering_thread
    scope.lifetime = lifetime
    with pytest.raises(TypeError, match="datastore-misuse"):
        peer.get("exit")(scope, None)
    assert released == []
    scope.lifetime = "exiting"
    peer.get("exit")(scope, None)
    assert len(released) == 1
    stranger = GeniaLifecycleScope("root", None)
    stranger.lifetime = "exiting"
    stranger.exiting_peer, stranger.exiting_thread = peer, scope.entering_thread
    with pytest.raises(TypeError, match="datastore-misuse"):
        peer.get("exit")(stranger, None)
    assert len(released) == 1


def test_fixture_cleanup_failure_native(tmp_path):
    """A release fault is a primary exit failure on the native path too."""
    spec = _case(tmp_path, f"""p = {_peer_source()}
report = lifecycle_scope([p], (s) -> 1)
stats = datastore_fixture_stats(datastore_fixture_binding)
[report.status, report.phase, stats.provider_calls]""", {"fail_exit": True})
    result = execute_spec(spec)
    assert result.exit_code == 0, result.stderr
    assert result.stdout == "[error, exit, 1]\n"


def test_capability_values_are_truthful_for_acquisition_only():
    """§4/§5 closed maps report exactly what E32-1 implements: no operations, no admitted values."""
    from genia.datastore import capabilities
    from genia.lifecycle_runtime import run_lifecycle_scope
    from genia.values import symbol
    peer = _public_peer()
    report = run_lifecycle_scope(
        [peer], lambda s: format_debug(capabilities(s.context["db"])), lambda fn, args: fn(*args))
    assert format_debug(report.get("result").value) == (
        '"{provider: fixture, read: false, key_lookup: false, tabular_read: false, submit: false, '
        'atomic_submit: false, transaction: false, change_feed: false, resume: false, dialects: [], '
        'values: {nil: false, string: false, boolean: false, bytes: false, '
        'integer: none(\\"unsupported\\"), decimal: none(\\"unsupported\\"), rational: false, '
        'float64: false, list: false, map: false, map_keys: string}}"')
    assert report.get("status") == symbol("ok")
