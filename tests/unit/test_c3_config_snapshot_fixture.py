"""C3 config_snapshot fixture: seed validation, loader rules and hermetic callbacks.

Contract: docs/design/c3-configuration-snapshot-conformance.md (F1-F7).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from hosts.python.exec_config_snapshot_fixture import snapshot_callbacks
from tools.spec_runner.loader import _validate_input, validate_config_snapshot


@pytest.mark.parametrize(
    "seed",
    [
        {},
        {"environment": {"A": "", "lower key": "v"}},
        {"files": {".env": "A=1\n"}, "file_bytes": {"b.env": "41ff"}, "read_fail": ["c.env"]},
        {"environment_unavailable": True, "files": {".env": ""}},
        {"dotenv_unavailable": True, "environment": {}},
        {"environment_unavailable": False, "environment": {"A": "1"}},
    ],
)
def test_valid_seeds_are_accepted(seed):
    validate_config_snapshot(seed)


@pytest.mark.parametrize(
    "seed",
    [
        [],
        {"bogus": 1},
        {"environment": {"": "v"}},
        {"environment": {"A\0": "v"}},
        {"environment": {"A": 1}},
        {"environment": ["A"]},
        {"environment_unavailable": "yes"},
        {"environment_unavailable": True, "environment": {}},
        {"files": {"": "x"}},
        {"files": {"a\0b": "x"}},
        {"files": {"a": 1}},
        {"file_bytes": {"a": "4"}},
        {"file_bytes": {"a": "4G"}},
        {"file_bytes": {"a": "4A"}},
        {"read_fail": "a"},
        {"read_fail": [""]},
        {"files": {"a": "x"}, "read_fail": ["a"]},
        {"files": {"a": "x"}, "file_bytes": {"a": "41"}},
        {"dotenv_unavailable": True, "read_fail": ["a"]},
        {"dotenv_unavailable": True, "files": {}, "file_bytes": {"a": ""}},
        {"dotenv_unavailable": True, "files": {}},
        {"dotenv_unavailable": True, "read_fail": []},
    ],
)
def test_malformed_seeds_are_setup_errors(seed):
    with pytest.raises(ValueError):
        validate_config_snapshot(seed)


def test_loader_requires_the_standalone_eval_fixture():
    good = {"source": "1", "fixtures": ["config_snapshot"], "config_snapshot": {}}
    _validate_input("eval", good)
    _validate_input("error", good)
    for category, data in [
        ("eval", {"source": "1", "config_snapshot": {}}),
        ("eval", {"source": "1", "fixtures": ["config_snapshot", "r11_model"], "config_snapshot": {}}),
        ("flow", {"source": "1 |> collect", "fixtures": ["config_snapshot"]}),
        ("eval", {"source": "1", "fixtures": ["config_snapshot"], "config_snapshot": {"bogus": 1}}),
    ]:
        with pytest.raises(ValueError):
            _validate_input(category, data)


def test_callbacks_are_hermetic_and_distinguish_absent_failing_and_unavailable(monkeypatch):
    monkeypatch.setenv("C3_REAL_ONLY", "real")
    environment, dotenv = snapshot_callbacks(
        {"environment": {"A": "1"}, "files": {".env": "é"}, "file_bytes": {"b.env": "ff00"}, "read_fail": ["c.env"]}
    )
    snap = environment()
    assert snap == {"A": "1"} and "C3_REAL_ONLY" not in snap
    snap["A"] = "mutated"
    assert environment() == {"A": "1"}, "each acquisition is a fresh copy"
    assert dotenv(".env") == "é".encode("utf-8")
    assert dotenv("b.env") == b"\xff\x00"
    with pytest.raises(FileNotFoundError):
        dotenv("./.env")  # exact path: no normalization (F2)
    with pytest.raises(OSError) as failure:
        dotenv("c.env")
    assert not isinstance(failure.value, FileNotFoundError)
    assert snapshot_callbacks({"environment_unavailable": True, "dotenv_unavailable": True}) == (None, None)


def test_fixture_module_runs_a_case_end_to_end():
    from hosts.python.exec_eval import run_eval_subprocess

    result = run_eval_subprocess(
        'config_provider([{kind: quote(environment)}]) |> map_some((p) -> config_get(p, "A"))',
        None, ("config_snapshot",), config_snapshot={"environment": {"A": "x"}},
    )
    assert result["stdout"] == 'some(some("x"))\n', json.dumps(result)
    with pytest.raises(ValueError):
        run_eval_subprocess("1", None, ("r11_model",), config_snapshot={})


def test_fixture_without_a_seed_means_an_empty_seed():
    from hosts.python.exec_eval import run_eval_subprocess

    result = run_eval_subprocess(
        'config_provider([{kind: quote(environment)}]) |> map_some((p) -> config_get(p, "PATH"))',
        None, ("config_snapshot",),
    )
    assert result["stdout"] == 'some(none("config-missing"))\n', json.dumps(result)


def test_fixture_refuses_a_bad_seed_as_a_setup_error():
    import subprocess
    import sys

    root = Path(__file__).resolve().parents[2]
    done = subprocess.run(
        [sys.executable, "-m", "hosts.python.exec_config_snapshot_fixture", "1", json.dumps({"bogus": 1})],
        cwd=root, capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": os.pathsep.join([str(root), str(root / "src")])},
    )
    assert done.returncode == 2 and done.stdout == ""
    assert done.stderr.startswith("config_snapshot fixture setup error:")


def test_host_request_forwards_the_seed_unchanged_or_omits_it():
    from tools.spec_runner.host_executor import build_host_request
    from tools.spec_runner.loader import load_spec

    root = Path(__file__).resolve().parents[2]
    spec = load_spec(root / "spec" / "eval" / "c3-config-dotenv-decode-surrogate.yaml")
    request = build_host_request(spec)
    assert request["input"]["fixtures"] == ["config_snapshot"]
    assert request["input"]["config_snapshot"] == {"file_bytes": {".env": "413deda0800a"}}
    plain = load_spec(root / "spec" / "eval" / "config-standard-composition.yaml")
    assert "config_snapshot" not in build_host_request(plain)["input"]


def test_protocol_adapter_refuses_a_bad_seed_as_a_request_error():
    from hosts.python.protocol_adapter import _spec_for_operation

    ok = _spec_for_operation("eval", {"source": "1", "fixtures": ["config_snapshot"], "config_snapshot": {"environment": {"A": "1"}}})
    assert ok.config_snapshot == {"environment": {"A": "1"}}
    for payload in (
        {"source": "1", "fixtures": ["config_snapshot"], "config_snapshot": {"bogus": 1}},
        {"source": "1", "config_snapshot": {}},
        {"source": "1", "fixtures": ["config_snapshot", "r11_model"], "config_snapshot": {}},
    ):
        with pytest.raises(ValueError):
            _spec_for_operation("eval", payload)
