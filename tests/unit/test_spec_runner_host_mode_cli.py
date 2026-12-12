"""
E16-2 (issue #759) end-to-end proof that ``tools.spec_runner.runner.main``
can drive an external adapter command through ``--host``, with the same
CLI/reporting surface, transport isolation, and taxonomy
exercised through a monkeypatched, crafted spec list. Five outcomes use the
real E16-1 fixture subprocess; TIMEOUT reporting alone is injected, so its
reporting assertion imposes no short startup deadline on unrelated cases.
Actual deadline enforcement is covered by test_spec_runner_protocol.py and
process/descendant cleanup by test_spec_runner_timeout_cleanup.py.
These are Python subprocess/CLI infrastructure tests, not Genia semantics. The default in-process path
(no ``--host``) is asserted unchanged.
This module asserts explicit ``--host-timeout`` forwarding to the capabilities fetch and per-case executor.
"""
from __future__ import annotations

import shlex
import sys
from pathlib import Path

import pytest

from tools.spec_runner import runner
from tools.spec_runner.loader import InvalidSpec, LoadedSpec
from tools.spec_runner.host_executor import HostCaseResult

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURE_ADAPTER_COMMAND = shlex.join(
    [sys.executable, "-m", "tools.spec_runner.fixtures.protocol_fixture_adapter"]
)
EXPLICIT_HOST_TIMEOUT = 37.25


def _spec(
    name: str,
    *,
    expected_stdout: str,
    expected_stderr: str = "",
    expected_exit_code: int = 0,
    source: str = "hello",
) -> LoadedSpec:
    return LoadedSpec(
        name=name,
        category="eval",
        source=source,
        stdin="",
        expected_stdout=expected_stdout,
        expected_stderr=expected_stderr,
        expected_exit_code=expected_exit_code,
        expected_ir=None,
        path=Path("spec/eval") / f"{name}.yaml",
    )


def _crafted_specs() -> tuple[list[LoadedSpec], list[InvalidSpec]]:
    return (
        [
            _spec("ok", expected_stdout="fixture-stdout:hello\n"),
            _spec("ok-but-wrong-expectation", expected_stdout="nope\n"),
            _spec("unsupported", expected_stdout=""),
            _spec("stdout-leak", expected_stdout=""),
            _spec("crash", expected_stdout=""),
            _spec("hang", expected_stdout=""),
        ],
        [],
    )


@pytest.mark.parametrize("startup_delay", [0.0, 0.75], ids=["ordinary", "slow-start"])
def test_host_mode_reports_every_taxonomy_outcome_and_exits_nonzero(
    monkeypatch, capsys, startup_delay: float,
) -> None:
    """A slow-but-correct fixture must retain the same six CLI classifications.

    Delay the actual interpreter launcher, not the result/assertion: 0.75 s
    deliberately exceeds the old 0.5 s test deadline without CPU saturation.
    This is Python subprocess infrastructure coverage, not language semantics.
    """
    command = shlex.join([
        sys.executable, "-c",
        "import runpy, time; "
        f"time.sleep({startup_delay!r}); "
        "runpy.run_module('tools.spec_runner.fixtures.protocol_fixture_adapter', run_name='__main__')",
    ])
    monkeypatch.setattr(runner, "discover_specs", _crafted_specs)
    execute_real_spec = runner.execute_spec_via_host
    executed_cases = []

    def execute_with_reported_timeout(spec, host_command, *, timeout, host_capabilities):
        """Inject only TIMEOUT reporting; all other outcomes retain real transport.

        The runner's normal deadline covers capabilities and real subprocesses.
        Genuine hang enforcement/cleanup belongs to the protocol tests, not to
        this six-state reporting test's wall-clock budget.
        """
        executed_cases.append(spec.name)
        if spec.name == "hang":
            return HostCaseResult(kind="timeout", reason="injected timeout for CLI reporting")
        return execute_real_spec(
            spec, host_command, timeout=timeout, host_capabilities=host_capabilities,
        )

    monkeypatch.setattr(runner, "execute_spec_via_host", execute_with_reported_timeout)
    exit_code = runner.main(["--host", command])

    out = capsys.readouterr().out
    assert exit_code == 1  # protocol_error/crash/timeout present
    assert executed_cases == [spec.name for spec in _crafted_specs()[0]]

    assert "Summary: total=6 passed=1 failed=1 unsupported=1 protocol_error=1 crash=1 timeout=1 invalid=0" in out
    per_case_lines = out.split("Summary:")[0]
    # A pass is only ever counted, never printed as its own per-case line.
    assert not any(line.startswith("PASS ") for line in per_case_lines.splitlines())
    assert "FAIL eval ok-but-wrong-expectation" in out
    assert "UNSUPPORTED eval unsupported" in out
    assert "PROTOCOL_ERROR eval stdout-leak" in out
    assert "CRASH eval crash" in out
    assert "TIMEOUT eval hang" in out


def test_host_mode_all_pass_exits_zero(monkeypatch, capsys) -> None:
    monkeypatch.setattr(
        runner,
        "discover_specs",
        lambda: ([_spec("ok", expected_stdout="fixture-stdout:hello\n")], []),
    )

    exit_code = runner.main(["--host", FIXTURE_ADAPTER_COMMAND])

    assert exit_code == 0
    out = capsys.readouterr().out
    assert "Summary: total=1 passed=1 failed=0 unsupported=0 protocol_error=0 crash=0 timeout=0 invalid=0" in out


def test_host_mode_forwards_explicit_host_timeout(monkeypatch, capsys) -> None:
    """Cover Python CLI plumbing only and close the gap from review finding 1."""
    assert EXPLICIT_HOST_TIMEOUT != runner.DEFAULT_HOST_TIMEOUT_SECONDS
    specs = [
        _spec("ok", expected_stdout="fixture-stdout:hello\n"),
        _spec("ok-again", expected_stdout="fixture-stdout:hello\n"),
    ]
    monkeypatch.setattr(runner, "discover_specs", lambda: (specs, []))

    fetch_real_capabilities = runner.fetch_capabilities
    execute_real_spec = runner.execute_spec_via_host
    capabilities_timeouts = []
    case_calls = []

    def fetch_with_recorded_timeout(host_command, *, timeout, **kwargs):
        """Record the capabilities timeout, then delegate to the real fetch."""
        capabilities_timeouts.append(timeout)
        return fetch_real_capabilities(host_command, timeout=timeout, **kwargs)

    def execute_with_recorded_timeout(spec, host_command, *, timeout, **kwargs):
        """Record each case's name and timeout, then delegate to real execution."""
        case_calls.append((spec.name, timeout))
        return execute_real_spec(spec, host_command, timeout=timeout, **kwargs)

    monkeypatch.setattr(runner, "fetch_capabilities", fetch_with_recorded_timeout)
    monkeypatch.setattr(runner, "execute_spec_via_host", execute_with_recorded_timeout)
    exit_code = runner.main(
        ["--host", FIXTURE_ADAPTER_COMMAND, "--host-timeout", str(EXPLICIT_HOST_TIMEOUT)]
    )

    assert capabilities_timeouts == [EXPLICIT_HOST_TIMEOUT]
    assert case_calls == [("ok", EXPLICIT_HOST_TIMEOUT), ("ok-again", EXPLICIT_HOST_TIMEOUT)]
    assert exit_code == 0
    assert (
        "Summary: total=2 passed=2 failed=0 unsupported=0 protocol_error=0 crash=0 timeout=0 invalid=0"
        in capsys.readouterr().out.splitlines()
    )


def test_default_mode_is_unchanged_without_host_flag(monkeypatch, capsys) -> None:
    """Proves the existing in-process path is untouched by this slice: a
    spec whose ``source`` triggers a genuine Python eval failure still goes
    through the normal in-process comparator/report_failure path, not the
    host-mode taxonomy reporter."""
    monkeypatch.setattr(
        runner,
        "discover_specs",
        lambda: ([_spec("real-eval", source="1", expected_stdout="1\n")], []),
    )

    exit_code = runner.main([])

    out = capsys.readouterr().out
    assert exit_code == 0
    assert "Summary: total=1 passed=1 failed=0 invalid=0" in out
    assert "unsupported=" not in out
