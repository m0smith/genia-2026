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
