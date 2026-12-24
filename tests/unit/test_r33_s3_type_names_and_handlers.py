"""R33 slice S3 RED: the `received` type-name helper and the `except TypeError` audit (#1279).

Design: docs/design/r33-structured-diagnostics-design.md §1 ("`except TypeError`"), §4.3 (DF5)
and §10 items 5 and 8.
"""

from __future__ import annotations

import ast
import importlib
import inspect
from collections import Counter
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]

# --- diagnostics.genia_type_name (DF5) -------------------------------------------------------

DF5_MODULES = (
    "genia.values", "genia.callable", "genia.retrieval", "genia.model", "genia.sheet",
    "genia.evaluator", "genia.lifecycle_runtime", "genia.process_capability",
    # Not in the design's list; added so the numeric classes stay covered (review of #1451).
    "genia.numeric_runtime",
)

# Every non-exception class those modules define, with the name `received` gives it. The ten
# DF5 rows are the classes that reach `_runtime_type_name`'s class-name fallback today; the rest
# keep the name `_runtime_type_name` already gives.
EXPECTED_NAMES = {
    "genia.values.GeniaBytes": "bytes",
    "genia.values.GeniaCell": "cell",
    "genia.values.GeniaConfigProvider": "config-provider",
    "genia.values.GeniaDeclassificationAuthority": "declassification-authority",
    "genia.values.GeniaFlow": "flow",
    "genia.values.GeniaFormat": "format",
    "genia.values.GeniaMap": "map",
    "genia.values.GeniaNamedPattern": "named-pattern",
    "genia.values.GeniaOptionErr": "err",
    "genia.values.GeniaOptionNone": "none",
    "genia.values.GeniaOutputSink": "sink",
    "genia.values.GeniaPair": "pair",
    "genia.values.GeniaProcess": "process",
    "genia.values.GeniaProtected": "protected",
    "genia.values.GeniaPythonHandle": "python_handle",
    "genia.values.GeniaRef": "ref",
    "genia.values.GeniaRepresented": "represented",
    "genia.values.GeniaRng": "rng",
    "genia.values.GeniaSeq": "seq",
    "genia.values.GeniaStdinSource": "stdin",
    "genia.values.GeniaSymbol": "symbol",
    "genia.values.GeniaZipEntry": "zip_entry",
    "genia.values.ModuleValue": "module",
    "genia.callable.GeniaClosedFunction": "function",
    "genia.callable.GeniaClosedFunctionRecord": "function",
    "genia.callable.GeniaFunction": "function",
    "genia.callable.GeniaFunctionGroup": "function",
    "genia.callable.GeniaLinkedOpenFunction": "function",
    "genia.callable.GeniaOpenContributionUnit": "open-contribution",
    "genia.callable.GeniaOpenFunction": "function",
    "genia.callable._FusedFlow": "flow",
    "genia.retrieval.GeniaEmbedProvider": "embed-provider",
    "genia.retrieval.GeniaEmbedder": "function",
    "genia.retrieval.GeniaIndexHandle": "index-handle",
    "genia.retrieval.GeniaIndexProvider": "index-provider",
    "genia.retrieval.GeniaIndexer": "function",
    "genia.retrieval.GeniaRerankProvider": "rerank-provider",
    "genia.retrieval.GeniaReranker": "function",
    "genia.retrieval.GeniaRetrieveProvider": "retrieve-provider",
    "genia.retrieval.GeniaRetriever": "function",
    "genia.model.GeniaModel": "function",
    "genia.model.GeniaModelProvider": "model-provider",
    "genia.sheet.GeniaSheet": "sheet",
    "genia.evaluator.GeniaMetaEnv": "meta_env",
    "genia.evaluator.GeniaPromise": "promise",
    "genia.evaluator._ComposedMatcher": "function",
    "genia.lifecycle_runtime.GeniaLifecycleScope": "lifecycle-scope",
    "genia.process_capability.GeniaProcessCapability": "process-capability",
    "genia.numeric_runtime.GeniaDecimal": "decimal",
    "genia.numeric_runtime.GeniaRational": "rational",
}

# Classes that never reach Genia code, so `value` is their correct answer. Each reason is checked
# by reading the class: a new class must be added to one table or the other.
HOST_ONLY = {
    "genia.callable.DebugHooks": "debugger hook interface, never a value",
    "genia.callable.OpenClauseRecord": "one clause inside an open function's dispatch table",
    "genia.callable.TailCall": "trampoline marker, consumed before a value is returned",
    "genia.callable._FilterStage": "a fused-flow stage description",
    "genia.callable._FusedStage": "a fused-flow stage description",
    "genia.callable._MapStage": "a fused-flow stage description",
    "genia.retrieval._FixtureIndexResult": "host-only observation wrapper (its docstring)",
    "genia.retrieval._FixtureRetrieveResult": "host-only observation wrapper (its docstring)",
    "genia.retrieval._FixtureRerankResult": "host-only observation wrapper (its docstring)",
    "genia.evaluator.Evaluator": "the evaluator itself",
    "genia.evaluator._QuasiquoteSplice": "a quasiquote splice marker inside evaluation",
}


# Named from its inner value (`some(cell)`); test_some_is_named_recursively_with_the_helper.
RECURSIVE = {"genia.values.GeniaOptionSome"}


def _defined_classes() -> dict[str, type]:
    """Every non-exception class the DF5 modules define, by qualified name."""
    found = {}
    for module_name in DF5_MODULES:
        module = importlib.import_module(module_name)
        for name, cls in inspect.getmembers(module, inspect.isclass):
            if cls.__module__ == module_name and not issubclass(cls, BaseException):
                found[f"{module_name}.{name}"] = cls
    return found


def _type_name():
    """`diagnostics.genia_type_name`, imported per test so RED fails test by test."""
    return importlib.import_module("genia.diagnostics").genia_type_name


def test_every_defined_class_is_classified():
    """A new class must be named or listed as host-only, so it never silently reaches `value`."""
    assert set(_defined_classes()) == set(EXPECTED_NAMES) | set(HOST_ONLY) | RECURSIVE
    assert not set(EXPECTED_NAMES) & set(HOST_ONLY)


@pytest.mark.parametrize("qualified", sorted(EXPECTED_NAMES))
def test_value_class_gets_its_genia_name(qualified):
    cls = _defined_classes()[qualified]
    instance = cls.__new__(cls)  # names depend on the class only
    assert _type_name()(instance) == EXPECTED_NAMES[qualified]


@pytest.mark.parametrize("qualified", sorted(HOST_ONLY))
def test_host_only_class_is_value(qualified):
    cls = _defined_classes()[qualified]
    assert _type_name()(cls.__new__(cls)) == "value"


@pytest.mark.parametrize(("value", "name"), [
    (1, "int"), ("a", "string"), ([1], "list"), (True, "bool"), ((1, 2), "value"),
    ({"a": 1}, "value"), (object(), "value"),
])
def test_plain_and_foreign_values(value, name):
    assert _type_name()(value) == name


def test_some_is_named_recursively_with_the_helper():
    from genia.values import GeniaCell, GeniaOptionSome

    inner = GeniaCell.__new__(GeniaCell)
    assert _type_name()(GeniaOptionSome(inner)) == "some(cell)"
    assert _type_name()(GeniaOptionSome(GeniaOptionSome(1))) == "some(some(int))"


# --- `except TypeError` audit (design §1) ----------------------------------------------------

# Every `except` clause under src/genia and hosts/python that names TypeError, counted by file and
# enclosing function. None can surround a call into Genia code, so none can see the class change
# of design §1 (an open-function no-match whose arguments cannot be rendered): each `try` body
# only validates metadata, runs Python arithmetic or comparisons on host values, converts JSON,
# calls `iter` on an already produced value, or calls a Python host function. The audit read
# every `try` body at the RED commit. This test only detects a clause added, moved to another
# function or removed; an edit inside an existing `try` body is not detected and needs review.
TYPE_ERROR_HANDLERS = Counter({
    ("src/genia/builtins.py", "json_encode_fn"): 1,  # strict JSON conversion of a value
    ("src/genia/builtins.py", "json_stringify_fn"): 1,  # JSON conversion of a value
    ("src/genia/evaluator.py", "_eval_impl"): 1,  # unary minus on a host value
    ("src/genia/evaluator.py", "eval_binary"): 9,  # Python operators on host values
    ("src/genia/gemini_rest.py", "_http_failure"): 1,  # int() of a header
    ("src/genia/gemini_rest.py", "_normalize_success"): 1,  # json.loads of a body
    ("src/genia/host_bridge.py", "wrapped"): 1,  # a Python host function; re-raises
    ("src/genia/model.py", "_validate_request"): 1,  # schema compilation
    ("src/genia/model.py", "_validate_response"): 3,  # response-shape validation
    ("src/genia/model.py", "_validate_usage"): 1,  # usage-map validation
    ("src/genia/numeric_runtime.py", "__ge__"): 2,  # numeric_order
    ("src/genia/numeric_runtime.py", "__gt__"): 2,
    ("src/genia/numeric_runtime.py", "__le__"): 2,
    ("src/genia/numeric_runtime.py", "__lt__"): 2,
    ("src/genia/numeric_runtime.py", "_rational_binop"): 1,  # exact-fraction conversion
    ("src/genia/numeric_runtime.py", "_rational_mul"): 1,
    ("src/genia/retrieval.py", "assemble_grounded_context"): 1,  # evidence validation
    ("src/genia/server_config_binding.py", "discover_server_config_binding"): 1,  # metadata
    ("src/genia/server_cors_binding.py", "discover_cors_binding"): 1,  # metadata
    ("src/genia/server_route_binding.py", "discover_route_bindings"): 1,  # metadata
    ("src/genia/sheet.py", "_freeze_column_name"): 1,  # canonical map key
    ("src/genia/sheet.py", "_join_keys"): 1,  # canonical map key
    ("src/genia/values.py", "consume"): 1,  # iter() of the factory's result
})


def _names_type_error(node: ast.expr | None) -> bool:
    """Whether an `except` clause's type expression names `TypeError`."""
    if isinstance(node, ast.Name):
        return node.id == "TypeError"
    if isinstance(node, ast.Tuple):
        return any(_names_type_error(item) for item in node.elts)
    return False


def _handlers() -> Counter:
    """Count `except` clauses naming `TypeError` by file and enclosing function."""
    found: Counter = Counter()
    for root in ("src/genia", "hosts/python"):
        for path in sorted((REPO_ROOT / root).rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            relative = path.relative_to(REPO_ROOT).as_posix()

            def visit(node: ast.AST, function: str) -> None:
                """Walk `node`, tracking the innermost enclosing function's name."""
                for child in ast.iter_child_nodes(node):
                    name = function
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        name = child.name
                    if isinstance(child, ast.ExceptHandler) and _names_type_error(child.type):
                        found[(relative, function)] += 1
                    visit(child, name)

            visit(tree, "<module>")
    return found


def test_type_error_handlers_match_the_audit():
    assert sum(TYPE_ERROR_HANDLERS.values()) == 37
    assert _handlers() == TYPE_ERROR_HANDLERS


# --- The S3 retagged cases (tests/r33_s3_locations.py) ---------------------------------------


def test_retagged_cases_are_listed_in_the_cpp_gap_and_carry_the_tag():
    """The fixed exemption list stays inside the gap list, and each case really has the tag."""
    import json

    from tests.r33_s3_locations import S3_RETAGGED
    from tools.spec_runner.loader import discover_specs

    gaps = json.loads((REPO_ROOT / "spec" / "known_host_gaps.json").read_text(encoding="utf-8"))
    listed = {name for gap in gaps["gaps"]
              if gap["capability"] == "diagnostic_locations" and gap["affected_host"] == "cpp"
              for name in gap["affected_tests"]}
    assert len(S3_RETAGGED) == 70
    assert S3_RETAGGED <= listed
    specs, invalid = discover_specs()
    assert not invalid
    tagged = {spec.name for spec in specs if "diagnostic_locations" in spec.requires}
    assert S3_RETAGGED <= tagged
