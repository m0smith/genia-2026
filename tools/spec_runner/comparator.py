"""Compare a case's expected results with what a host produced, field by field."""

from __future__ import annotations

from dataclasses import dataclass

from .executor import ActualResult
from .loader import LoadedSpec


@dataclass(frozen=True)
class ComparisonFailure:
    field: str
    expected: object
    actual: object


_ABSENT = object()


def _compare_parse_diagnostic(
    expected: dict, diagnostic: object, result_message: object
) -> list[ComparisonFailure]:
    """R33 (design §8.1): `code`, then `expected`, `found` and `incomplete` when listed.

    The record's message must equal the result's. `incomplete` is in every parse record
    (C§4.2), so a case that lists it states the params in full: `expected` or `found` left out
    of such a case must be absent from the record.
    """
    if not isinstance(diagnostic, dict):
        return [ComparisonFailure("parse.diagnostic", expected["code"], None)]
    failures: list[ComparisonFailure] = []
    if diagnostic.get("code") != expected["code"]:
        failures.append(ComparisonFailure("parse.code", expected["code"], diagnostic.get("code")))
    if diagnostic.get("message") != result_message:
        failures.append(ComparisonFailure(
            "parse.diagnostic.message", result_message, diagnostic.get("message")))
    params = diagnostic.get("params") if isinstance(diagnostic.get("params"), dict) else {}
    for name in ("expected", "found", "incomplete"):
        if name not in expected:
            if "incomplete" in expected and name in params:
                failures.append(ComparisonFailure(f"parse.{name}", None, params[name]))
            continue
        actual_value = params.get(name, _ABSENT)
        mismatch = actual_value is _ABSENT or actual_value != expected[name] or (
            name == "incomplete" and type(actual_value) is not bool)
        if mismatch:
            failures.append(ComparisonFailure(
                f"parse.{name}", expected[name], None if actual_value is _ABSENT else actual_value))
    return failures


def compare_spec(spec: LoadedSpec, actual: ActualResult) -> list[ComparisonFailure]:
    """Return one failure per expected field `actual` does not match; empty when it passes.

    A parse error that names a diagnostic `code` is compared against the result's
    `diagnostic` record (R33 design §8.1); `type` is compared only when the case lists it.
    """
    failures: list[ComparisonFailure] = []
    if spec.category == "ir":
        if actual.ir != spec.expected_ir:
            failures.append(ComparisonFailure("ir", spec.expected_ir, actual.ir))
        return failures

    if spec.category == "parse":
        expected = spec.expected_parse
        actual_parse = actual.parse
        if expected["kind"] == "ok":
            if actual_parse["kind"] != "ok":
                failures.append(ComparisonFailure("parse.kind", "ok", actual_parse["kind"]))
            elif actual_parse["ast"] != expected["ast"]:
                failures.append(ComparisonFailure("parse.ast", expected["ast"], actual_parse["ast"]))
        else:
            if actual_parse["kind"] != "error":
                failures.append(ComparisonFailure("parse.kind", "error", actual_parse["kind"]))
            else:
                if "type" in expected and actual_parse["type"] != expected["type"]:
                    failures.append(ComparisonFailure("parse.type", expected["type"], actual_parse["type"]))
                if "code" in expected:
                    failures.extend(_compare_parse_diagnostic(
                        expected, actual_parse.get("diagnostic"), actual_parse.get("message")))
                if expected["message"] not in actual_parse["message"]:
                    failures.append(ComparisonFailure("parse.message", expected["message"], actual_parse["message"]))
        return failures

    if actual.stdout != spec.expected_stdout:
        failures.append(
            ComparisonFailure("stdout", spec.expected_stdout, actual.stdout)
        )
    if actual.stderr != spec.expected_stderr:
        failures.append(
            ComparisonFailure("stderr", spec.expected_stderr, actual.stderr)
        )
    if actual.exit_code != spec.expected_exit_code:
        failures.append(
            ComparisonFailure("exit_code", spec.expected_exit_code, actual.exit_code)
        )
    return failures
