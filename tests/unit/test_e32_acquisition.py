"""E32-1 runner and acquisition boundaries with synthetic, case-local fixtures."""

import json
import pytest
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
    """Keep incomplete core work out of external support claims."""
    claims = _python_claimed_capabilities()
    assert claims["lifecycle"] == "supported"
    assert claims["datastore_core"] == "unsupported"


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
    assert "PRIVATE_MARKER" not in str(report)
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


@pytest.mark.parametrize("directive", ["fail_after", "sheet_row_limit", "fail_commit", "fail_rollback"])
def test_unimplemented_faults_are_rejected(tmp_path, directive):
    """Never imply an unimplemented fault was injected."""
    with pytest.raises(ValueError, match="datastore_seed"):
        _case(tmp_path, "1", {directive: 1 if directive in ("fail_after", "sheet_row_limit") else True})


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
