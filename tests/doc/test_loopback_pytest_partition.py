"""Verify that socket-dependent tests stay in the loopback regression partition."""

from __future__ import annotations

import subprocess
import sys


EXPECTED_LOOPBACK_TESTS = {
    "tests/demo/test_ants_web_demo.py::test_ants_web_http_routes_serve_assets_and_state_updates",
    "tests/unit/test_e32s_detector_coverage.py::test_http_response_rejects_protected_inside_represented",
    "tests/unit/test_http_web.py::test_http_service_example_runs_health_endpoint",
    "tests/unit/test_http_web.py::test_serve_http_cors_preflight_then_json_request",
    "tests/unit/test_http_web.py::test_serve_http_emits_headers_composed_by_with_headers",
    "tests/unit/test_http_web.py::test_serve_http_invalid_handler_result_returns_500",
    "tests/unit/test_http_web.py::test_serve_http_json_body_parse_failure_stays_in_request_body_as_absence",
    "tests/unit/test_http_web.py::test_serve_http_json_response_and_request_body_parsing",
    "tests/unit/test_http_web.py::test_serve_http_plain_text_response",
    "tests/unit/test_http_web.py::test_serve_http_request_map_includes_client_and_raw_text_body",
    "tests/unit/test_http_web.py::test_serve_http_route_request_returns_not_found_response",
    "tests/unit/test_http_transport.py::test_send_http_request_returns_exact_status_headers_body_from_real_server",
    "tests/unit/test_http_transport.py::test_send_http_request_http_error_status_returns_ordinary_response_not_failure",
    "tests/unit/test_http_transport.py::test_send_http_request_does_not_follow_redirect",
    "tests/unit/test_http_transport.py::test_send_http_request_connect_refused_returns_connect_failure",
    "tests/unit/test_http_transport.py::test_send_http_request_timeout_against_slow_server_returns_timeout_failure",
    "tests/unit/test_http_send.py::test_http_send_via_genia_source_against_real_local_server",
    "tests/unit/test_http_server_client_composition.py::test_request_handler_outbound_call_success_and_server_stays_active",
    "tests/unit/test_http_server_client_composition.py::test_request_handler_outbound_call_failure_does_not_stop_server",
    "tests/unit/test_http_server_client_composition.py::test_request_handler_makes_two_sequential_outbound_calls",
    "tests/unit/test_http_server_client_composition.py::test_request_handler_using_send_annotated_composes_too",
    "tests/unit/test_model_b_slice_e2_4_host_local.py::test_l5_real_serve_http_request_cannot_use_provisional_callable",
    "tests/unit/test_r14_youversion_bible_proxy_proving_case_628.py::test_multiple_references_produce_structured_response_via_real_server",
    "tests/unit/test_r14_youversion_bible_proxy_proving_case_628.py::test_upstream_failure_produces_deterministic_error_without_killing_server",
    "tests/unit/test_r14_youversion_bible_proxy_proving_case_628.py::test_connect_refused_upstream_is_a_deterministic_error_not_a_crash",
    "tests/unit/test_r14_youversion_bible_proxy_proving_case_628.py::test_protected_credential_never_leaks_through_response_or_audit",
    "tests/unit/test_r14_cross_mode_hardening_696.py::test_serve_mode_annotation_registration_never_self_executes",
    "tests/unit/test_r14_cross_mode_hardening_696.py::test_combined_server_request_outbound_client_resilience_without_network",
    # Port allocator for the tests above (tests/fixtures/loopback.py); binds loopback sockets.
    "tests/unit/test_loopback_ports.py::test_ports_are_below_the_ephemeral_range",
    "tests/unit/test_loopback_ports.py::test_worker_blocks_are_disjoint_and_below_the_ephemeral_range",
    "tests/unit/test_loopback_ports.py::test_consecutive_ports_differ_so_a_test_can_take_several",
    "tests/unit/test_loopback_ports.py::test_a_port_held_by_another_socket_is_skipped",
    "tests/unit/test_loopback_ports.py::test_non_xdist_runs_use_the_first_block",
}


def _run_pytest(*args: str) -> str:
    result = subprocess.run(
        [sys.executable, "-m", "pytest", *args],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


def _collect(marker_expression: str | None = None) -> set[str]:
    args = ["--collect-only", "-q"]
    if marker_expression is not None:
        args.extend(["-m", marker_expression])
    output = _run_pytest(*args)
    return {line for line in output.splitlines() if line.startswith("tests/") and "::" in line}


def test_loopback_marker_is_registered():
    markers = _run_pytest("--markers")

    assert "@pytest.mark.loopback:" in markers
    assert "local loopback socket" in markers


def test_loopback_partition_has_exact_known_inventory():
    assert _collect("loopback") == EXPECTED_LOOPBACK_TESTS


def test_loopback_partitions_are_disjoint_and_complete():
    ordinary = _collect()
    sandbox_safe = _collect("not loopback")
    loopback = _collect("loopback")

    assert sandbox_safe.isdisjoint(loopback)
    assert sandbox_safe | loopback == ordinary
