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
