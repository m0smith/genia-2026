"""E32-S (#1389, #1343): protected and authority detection through Represented and Pair.

Accepted R32 E32-0 contract, section 15 item 1. contains_protected must traverse
Represented values, and the declassification-authority detector must traverse
Pair and Represented values. derive and collect_sheet must reject authority as
sheet and with_column already do. The consumer tests cover every caller named
in contract E3. Fixtures are synthetic and host-injected; diagnostics must
never reveal the payload, key or purpose sentinels.
"""

from __future__ import annotations

import io
import threading
import time
import socket
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import pytest

from genia import make_global_env, run_source
from genia.configuration import (
    contains_declassification_authority,
    contains_protected,
    create_declassification_authority,
)
from genia.host_bridge import _wrap_python_host_callable
from genia.model import _validate_request
from genia.retrieval import (
    _validate_embedding_input,
    _validate_grounded_context,
    _validate_index_corpus,
    _validate_query_embedding,
    _validate_retrieved_chunks,
    assemble_grounded_context,
)
from genia.utf8 import format_debug
from genia.values import (
    GeniaFlow,
    GeniaMap,
    GeniaOptionErr,
    GeniaOptionNone,
    GeniaOptionSome,
    GeniaPair,
    GeniaRepresented,
    symbol,
)
from hosts.python import mcp_worker
from tests.fixtures.execution_process_helpers import (
    make_capability,
    make_request,
    refusing_launcher,
)
from tests.fixtures.loopback import free_port

PAYLOAD = "E32S_PROTECTED_PAYLOAD_SENTINEL_1389"
KEY = "E32S_PROTECTED_KEY_SENTINEL_1389"
PURPOSE = "e32s_purpose_sentinel_1389"
SHEET_AUTHORITY = "^declassification authority cannot be stored in a Sheet$"


def _env(*, stdout=None, stderr=None):
    """Return a runtime with synthetic protected and authority fixtures injected.

    The protected value comes from an explicit literal provider; the authority is
    minted by the privileged host factory with a no-op recorder. Both are
    entry-only host values; nothing external is acquired.
    """
    env = make_global_env([], stdout_stream=stdout, stderr_stream=stderr)
    provider = run_source(
        "provider = config_provider([{kind: quote(values), values: {"
        f'{KEY}: "{PAYLOAD}"'
        "}}]) |> unwrap_or(none)\nprovider",
        env,
    )
    protected = run_source(
        f'secret_get(provider, "{KEY}", quote({PURPOSE})) |> unwrap_or(none)', env
    )
    authority = create_declassification_authority(
        provider, [symbol(PURPOSE)], lambda event: None
    )
    env.set_host("protected_fixture", protected, visibility="entry-only")
    env.set_host("authority_fixture", authority, visibility="entry-only")
    return env, protected, authority


def _assert_no_sentinel(text):
    """Check that rendered output exposes none of the synthetic protected markers."""
    rendered = str(text)
    assert PAYLOAD not in rendered
    assert KEY not in rendered
    assert PURPOSE not in rendered


# --- Detectors -------------------------------------------------------------


@pytest.mark.parametrize(
    "wrap",
    [
        lambda leaf: GeniaRepresented("note", leaf),
        lambda leaf: [GeniaRepresented("note", leaf)],
        lambda leaf: GeniaMap().put("nested", GeniaRepresented("note", leaf)),
        lambda leaf: GeniaPair(GeniaRepresented("note", leaf), None),
        lambda leaf: GeniaOptionSome(GeniaRepresented("note", leaf)),
        lambda leaf: GeniaRepresented("outer", GeniaRepresented("inner", leaf)),
        lambda leaf: GeniaRepresented("json", leaf),
    ],
    ids=["bare", "in-list", "in-map", "in-pair", "in-some", "nested", "json-facet"],
)
def test_contains_protected_traverses_represented(wrap):
    _, protected, _ = _env()
    assert contains_protected(wrap(protected)) is True


@pytest.mark.parametrize(
    "wrap",
    [
        lambda leaf: GeniaPair(leaf, None),
        lambda leaf: GeniaPair(None, GeniaPair(None, leaf)),
        lambda leaf: GeniaRepresented("note", leaf),
        lambda leaf: [GeniaRepresented("note", GeniaPair(1, leaf))],
        lambda leaf: GeniaMap().put("nested", GeniaPair(leaf, None)),
        lambda leaf: GeniaOptionErr("reason", GeniaMap().put("ctx", GeniaPair(leaf, None))),
    ],
    ids=["pair-head", "pair-tail", "represented", "list-represented-pair", "map-pair", "err-context-pair"],
)
def test_authority_detector_traverses_pair_and_represented(wrap):
    _, _, authority = _env()
    assert contains_declassification_authority(wrap(authority)) is True


@pytest.mark.parametrize(
    "value",
    [
        GeniaRepresented("note", "plain"),
        GeniaPair(1, GeniaPair(2, None)),
        GeniaRepresented("note", GeniaPair("a", [GeniaMap().put("k", 1)])),
    ],
    ids=["represented", "pair-chain", "mixed"],
)
def test_detectors_still_report_ordinary_values_as_clean(value):
    assert contains_protected(value) is False
    assert contains_declassification_authority(value) is False


def test_detectors_terminate_on_a_cycle_through_represented():
    cycle: list = []
    cycle.append(GeniaRepresented("note", cycle))
    assert contains_protected(cycle) is False
    assert contains_declassification_authority(cycle) is False


# --- Sheet constructors (authority) ----------------------------------------


@pytest.mark.parametrize(
    "source",
    [
        'sheet([["c", [cons(authority_fixture, nil)]]])',
        'sheet([["c", [represent("note", authority_fixture)]]])',
        's = sheet([["c", [1]]])\nwith_column("d", [cons(1, authority_fixture)], s)',
        's = sheet([["c", [1]]])\nwith_column("d", [represent("note", authority_fixture)], s)',
    ],
    ids=["sheet-pair", "sheet-represented", "with-column-pair", "with-column-represented"],
)
def test_existing_sheet_constructors_reject_nested_authority(source):
    env, _, _ = _env()
    with pytest.raises(TypeError, match=SHEET_AUTHORITY) as excinfo:
        run_source(source, env)
    _assert_no_sentinel(excinfo.value)


@pytest.mark.parametrize(
    "result",
    ["authority_fixture", "[authority_fixture]", "cons(authority_fixture, nil)", 'represent("note", authority_fixture)'],
    ids=["bare", "in-list", "in-pair", "in-represented"],
)
def test_derive_rejects_authority_returned_by_the_callback(result):
    env, _, _ = _env()
    with pytest.raises(TypeError, match=SHEET_AUTHORITY) as excinfo:
        run_source(f's = sheet([["c", [1, 2]]])\nderive("d", (row) -> {result}, s)', env)
    _assert_no_sentinel(excinfo.value)


@pytest.mark.parametrize(
    "records",
    [
        "[{a: authority_fixture}]",
        "[{a: 1}, {a: some(authority_fixture)}]",
        "[{a: cons(authority_fixture, nil)}]",
        '[{a: represent("note", authority_fixture)}]',
    ],
    ids=["bare", "second-record-some", "in-pair", "in-represented"],
)
def test_collect_sheet_rejects_authority_in_records(records):
    env, _, _ = _env()
    with pytest.raises(TypeError, match=SHEET_AUTHORITY) as excinfo:
        run_source(f"collect_sheet({records})", env)
    _assert_no_sentinel(excinfo.value)


def test_collect_sheet_rejects_authority_from_a_flow():
    env, _, authority = _env()
    records = [GeniaMap().put("a", 1), GeniaMap().put("a", GeniaPair(authority, None))]
    env.set_host("record_flow", GeniaFlow(lambda: iter(records), label="records"), visibility="entry-only")
    with pytest.raises(TypeError, match=SHEET_AUTHORITY) as excinfo:
        run_source("collect_sheet(record_flow)", env)
    _assert_no_sentinel(excinfo.value)


def test_derive_and_collect_sheet_still_accept_ordinary_and_protected_cells():
    env, protected, _ = _env()
    derived = run_source(
        's = sheet([["c", [1]]])\n'
        'derive("d", (row) -> [cons(1, 2), represent("note", protected_fixture)], s)',
        env,
    )
    collected = run_source(
        '[{a: cons(1, 2), b: represent("note", 3), c: protected_fixture}] |> collect_sheet',
        env,
    )
    assert derived.columns[1][1][0][1].value is protected
    assert collected.columns[2][1][0] is protected
    assert collected.row_count == 1


# --- Consumers named in contract E3 (protected inside Represented) ---------


@pytest.mark.parametrize(
    "source",
    [
        'print(represent("note", protected_fixture))',
        'log({nested: [represent("note", protected_fixture)]})',
        'inspect(represent("note", protected_fixture))',
        'trace("label", represent("note", protected_fixture))',
        'write(stdout, represent("note", protected_fixture))',
        'writeln(stderr, {nested: represent("note", protected_fixture)})',
        'print(cons(1, represent("note", protected_fixture)))',
    ],
    ids=["print", "log", "inspect", "trace", "write", "writeln", "print-pair"],
)
def test_output_sinks_reject_protected_inside_represented(source):
    stdout, stderr = io.StringIO(), io.StringIO()
    env, _, _ = _env(stdout=stdout, stderr=stderr)
    with pytest.raises(TypeError, match="protected-value") as excinfo:
        run_source(source, env)
    assert stdout.getvalue() == ""
    assert stderr.getvalue() == ""
    _assert_no_sentinel(excinfo.value)


@pytest.mark.parametrize(
    "source",
    [
        "print(cons(authority_fixture, nil))",
        'print(represent("note", authority_fixture))',
        'log({nested: cons(1, authority_fixture)})',
    ],
    ids=["print-pair", "print-represented", "log-pair"],
)
def test_output_sinks_reject_authority_inside_pair_or_represented(source):
    stdout, stderr = io.StringIO(), io.StringIO()
    env, _, _ = _env(stdout=stdout, stderr=stderr)
    with pytest.raises(TypeError, match="^declassification-authority: (print|log): a declassification authority cannot cross this sink$") as excinfo:
        run_source(source, env)
    _assert_no_sentinel(excinfo.value)
    assert stdout.getvalue() == ""
    assert stderr.getvalue() == ""


def test_ordinary_represented_values_still_print():
    stdout = io.StringIO()
    env, _, _ = _env(stdout=stdout)
    run_source('print(represent("note", "plain"))', env)
    assert stdout.getvalue() == "<represented>\n"


def test_format_rejects_protected_inside_represented():
    env, _, _ = _env()
    with pytest.raises(TypeError, match="protected-value") as excinfo:
        run_source('format("t={t}", {t: represent("note", protected_fixture)})', env)
    _assert_no_sentinel(excinfo.value)


def test_render_grid_rejects_protected_inside_represented():
    env, _, _ = _env()
    with pytest.raises(TypeError, match="^protected-value: render-grid$"):
        run_source('render_grid([[represent("note", protected_fixture)]])', env)


def test_json_boundaries_reject_protected_inside_represented():
    env, _, _ = _env()
    encoded = run_source('json_encode({nested: [represent("note", protected_fixture)]})', env)
    assert isinstance(encoded, GeniaOptionErr)
    assert str(encoded.reason) == "protected-value"
    assert list(encoded.context.items()) == [["operation", "json-encode"]]
    stringified = run_source('json_stringify({nested: represent("note", protected_fixture)})', env)
    assert isinstance(stringified, GeniaOptionNone)
    assert stringified.reason == "protected-value"
    _assert_no_sentinel(format_debug(encoded))
    _assert_no_sentinel(format_debug(stringified))


def test_json_encode_rejects_authority_inside_pair_as_authority():
    env, _, _ = _env()
    encoded = run_source("json_encode({nested: cons(authority_fixture, nil)})", env)
    assert isinstance(encoded, GeniaOptionErr)
    assert encoded.context.get("value_type") == "declassification-authority"


def test_render_csv_rejects_protected_inside_represented_with_position_only():
    env, _, _ = _env()
    with pytest.raises(TypeError, match=r"^protected-value: render-csv .*row 0, column 0") as excinfo:
        run_source('render_csv(sheet([["c", [represent("note", protected_fixture)]]]))', env)
    _assert_no_sentinel(excinfo.value)


def test_inner_join_key_rejection_through_represented_is_unchanged():
    env, _, _ = _env()
    with pytest.raises(TypeError, match=r"^protected-value: inner-join key at left row 0$"):
        run_source(
            'left = sheet([["k", [represent("note", protected_fixture)]]])\n'
            'right = sheet([["k", [1]]])\n'
            'inner_join("k", "k", right, left)',
            env,
        )


@pytest.mark.parametrize(
    ("value", "reason"),
    [
        ('represent("note", protected_fixture)', "protected-value"),
        ('cons(authority_fixture, nil)', "authority-value"),
    ],
    ids=["protected-represented", "authority-pair"],
)
def test_resource_write_rejects_before_creating_the_file(tmp_path, value, reason):
    target = tmp_path / "out.txt"
    env, _, _ = _env()
    env.set_host("target_path", str(target), visibility="entry-only")
    result = run_source(
        f"import resource as res\nres.write_text(res.resource_ref(target_path), {value})",
        env,
    )
    assert isinstance(result, GeniaOptionNone)
    assert result.reason == reason
    assert not target.exists()
    _assert_no_sentinel(format_debug(result))


def test_host_call_rejects_protected_inside_represented_without_calling():
    _, protected, _ = _env()
    calls = []
    wrapped = _wrap_python_host_callable("fixture", "capture", lambda v: calls.append(v) or v)
    with pytest.raises(TypeError, match="protected-value") as excinfo:
        wrapped([GeniaMap().put("nested", GeniaRepresented("note", protected))])
    assert calls == []
    _assert_no_sentinel(excinfo.value)


def test_host_call_rejects_authority_inside_pair_without_calling():
    _, _, authority = _env()
    calls = []
    wrapped = _wrap_python_host_callable("fixture", "capture", lambda v: calls.append(v) or v)
    with pytest.raises(TypeError, match="^declassification-authority: host-call: a declassification authority cannot cross this sink$") as excinfo:
        wrapped([GeniaPair(authority, None)])
    _assert_no_sentinel(excinfo.value)
    assert calls == []


def test_model_request_rejects_protected_inside_represented():
    _, protected, _ = _env()
    message = GeniaMap().put("role", symbol("user")).put("content", GeniaRepresented("note", protected))
    request = GeniaMap().put("messages", [message]).put("output", symbol("text"))
    with pytest.raises(TypeError, match="^protected-value: model-request$"):
        _validate_request(request, lambda schema: schema, lambda value: False)


@pytest.mark.parametrize(
    ("call", "label"),
    [
        (lambda v: _validate_embedding_input(v), "embed-input"),
        (lambda v: _validate_index_corpus([v]), "index-input"),
        (lambda v: _validate_query_embedding(v), "retrieve-input"),
        (lambda v: _validate_retrieved_chunks([v]), "rerank-input"),
        (lambda v: assemble_grounded_context("question", v, []), "grounding-input"),
        (lambda v: _validate_grounded_context(GeniaMap().put("question", v)), "grounding-input"),
    ],
    ids=["embed", "index", "retrieve", "rerank", "assemble", "grounded-context"],
)
def test_retrieval_inputs_reject_protected_inside_represented(call, label):
    _, protected, _ = _env()
    with pytest.raises(TypeError, match=f"^protected-value: {label}$"):
        call(GeniaRepresented("note", protected))


def test_process_execution_rejects_protected_inside_represented_before_launch():
    from tests.fixtures.execution_process_helpers import process_execution_module

    _, protected, _ = _env()
    capability = make_capability(launcher=refusing_launcher())
    request = make_request(
        executable=symbol("fixture_target"),
        args=["safe", GeniaRepresented("note", protected)],
        timeout_ms=1000,
    )
    with pytest.raises(TypeError, match="^protected-value: execution.process$") as excinfo:
        process_execution_module().perform_process_execution(capability, request)
    _assert_no_sentinel(excinfo.value)


def test_mcp_worker_reply_denies_protected_inside_represented():
    _, protected, _ = _env()
    reply = mcp_worker.build_reply([GeniaRepresented("note", protected)], "", "")
    assert reply == {"status": "policy_denied"}


def _request(url: str):
    """Send one GET, retrying until the server accepts connections."""
    last_error = None
    for _ in range(60):
        try:
            with urlopen(Request(url, method="GET"), timeout=2) as response:
                return response.status, response.read().decode("utf-8")
        except HTTPError as exc:
            return exc.code, exc.read().decode("utf-8")
        except (URLError, socket.timeout, ConnectionError) as exc:
            last_error = exc
            time.sleep(0.02)
    raise last_error  # type: ignore[misc]


@pytest.mark.loopback
def test_http_response_rejects_protected_inside_represented():
    port = free_port()
    stderr = io.StringIO()
    env, _, _ = _env(stderr=stderr)
    env.set_host("port", port, visibility="entry-only")
    outcome: dict[str, object] = {}

    def target():
        """Serve one loopback request and capture the result or exception for the test thread."""
        try:
            outcome["result"] = run_source(
                'import web\nweb.serve_http({host: "127.0.0.1", port: port, max_requests: 1}, '
                '(_) -> {status: 200, headers: {}, body: represent("note", protected_fixture)})',
                env,
                filename="<e32s-http>",
            )
        except BaseException as exc:  # pragma: no cover - surfaced below
            outcome["error"] = exc

    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    status, body = _request(f"http://127.0.0.1:{port}/")
    thread.join(timeout=3)
    assert not thread.is_alive()
    assert "error" not in outcome
    assert status == 500
    assert "protected-value: http-response" in stderr.getvalue()
    _assert_no_sentinel(body)
    _assert_no_sentinel(stderr.getvalue())


# --- Review corrections (M1, m1, m2): depth parity and process send --------

DEEP = 5000
DEEP_CHAIN = (
    "build(0, acc) = acc\n"
    "build(n, acc) = build(n - 1, cons(n, acc))\n"
    f"deep = build({DEEP}, 0)\n"
)


@pytest.mark.parametrize(
    ("source", "shape"),
    [
        ('sheet([["c", [deep]]]) |> shape', [["rows", 1], ["columns", 1]]),
        ('s = sheet([["c", [1]]])\nwith_column("d", [deep], s) |> shape', [["rows", 1], ["columns", 2]]),
        ('s = sheet([["c", [1]]])\nderive("d", (row) -> deep, s) |> shape', [["rows", 1], ["columns", 2]]),
        ("collect_sheet([{a: deep}]) |> shape", [["rows", 1], ["columns", 1]]),
    ],
    ids=["sheet", "with-column", "derive", "collect-sheet"],
)
def test_sheet_constructors_accept_a_deep_ordinary_cons_chain(source, shape):
    env, _, _ = _env()
    result = run_source(DEEP_CHAIN + source, env)
    assert [[str(name), count] for name, count in result] == shape


def test_authority_at_the_end_of_a_deep_cons_chain_is_detected():
    _, _, authority = _env()
    chain = authority
    for index in range(DEEP):
        chain = GeniaPair(index, chain)
    assert contains_declassification_authority(chain) is True
    assert contains_declassification_authority(GeniaRepresented("note", [chain])) is True


def test_process_send_accepts_a_deep_cons_chain():
    env, _, _ = _env()
    run_source(DEEP_CHAIN + "p = spawn((message) -> nil)\nsend(p, deep)", env)


@pytest.mark.parametrize(
    "message",
    ["cons(authority_fixture, nil)", 'represent("note", authority_fixture)'],
    ids=["pair", "represented"],
)
def test_process_send_rejects_authority_inside_pair_or_represented(message):
    env, _, _ = _env()
    with pytest.raises(TypeError, match="^declassification authority cannot be sent to a process$") as excinfo:
        run_source(f"p = spawn((message) -> nil)\nsend(p, {message})", env)
    _assert_no_sentinel(excinfo.value)
