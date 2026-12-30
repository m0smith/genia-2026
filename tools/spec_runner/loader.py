"""Load validated shared cases without invoking the target host."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json
import re
import subprocess
from typing import Any

try:
    import yaml
except ModuleNotFoundError:  # pragma: no cover - exercised in runtime environments
    yaml = None

from .capabilities import CapabilityDeclarationError, validate_case_requirements

REPO_ROOT = Path(__file__).resolve().parents[2]

# Only executable shared-spec categories belong here.
SPEC_CATEGORIES = ["eval", "cli", "ir", "flow", "error", "parse"]
SPEC_ROOTS = [REPO_ROOT / "spec" / cat for cat in SPEC_CATEGORIES]

# All categories use the same top-level envelope.
ALLOWED_TOP_LEVEL_KEYS = {
    "name",
    "id",
    "category",
    "description",
    "input",
    "expected",
    "notes",
    "requires",
}

ALLOWED_INPUT_KEYS_BY_CATEGORY = {
    "eval": {"source", "stdin", "fixtures", "modules", "datastore_seed", "config_snapshot"},
    "ir": {"source"},
    "cli": {"source", "file", "command", "test", "stdin", "argv", "debug_stdio", "fixtures"},
    "flow": {"source", "stdin", "fixtures"},
    "error": {"source", "stdin", "fixtures", "modules", "datastore_seed", "config_snapshot"},
    "parse": {"source"},
}

ALLOWED_EXPECTED_KEYS_BY_CATEGORY = {
    "eval": {"stdout", "stderr", "exit_code"},
    "ir": {"ir"},
    "cli": {"stdout", "stderr", "exit_code"},
    "flow": {"stdout", "stderr", "exit_code"},
    "error": {"stdout", "stderr", "exit_code"},
    "parse": {"parse"},
}

FLOW_TERMINAL_PATTERN = re.compile(r"\b(?:collect|run|reduce)\b")


@dataclass(frozen=True)
class LoadedSpec:
    """Normalized execution input and expected outcomes for one isolated case."""
    name: str
    category: str
    source: str
    stdin: str
    expected_stdout: str | None
    expected_stderr: str | None
    expected_exit_code: int | None
    expected_ir: Any | None
    path: Path
    description: str = ""
    file: str | None = None
    command: str | None = None
    test: str | None = None
    argv: list[str] | None = None
    debug_stdio: bool = False
    spec_id: str | None = None
    expected_parse: Any | None = None
    fixtures: tuple[str, ...] = ()
    datastore_seed: dict[str, Any] | None = None
    config_snapshot: dict[str, Any] | None = None
    requires: tuple[str, ...] = ()
    module_entry: str | None = None
    module_files: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class InvalidSpec:
    path: Path
    message: str



def _validate_parse_diagnostic_fields(parse_result: dict[str, Any]) -> None:
    """The optional R33 parse fields: `code` with `expected`, `found` and `incomplete`."""
    if "code" in parse_result and not isinstance(parse_result["code"], str):
        raise ValueError("expected.parse.code must be a string")
    for name in ("expected", "found", "incomplete"):
        if name in parse_result and "code" not in parse_result:
            raise ValueError(f"expected.parse.{name} requires expected.parse.code")
    if "expected" in parse_result and not (
        isinstance(parse_result["expected"], list)
        and all(isinstance(item, str) for item in parse_result["expected"])
    ):
        raise ValueError("expected.parse.expected must be a list of strings")
    if "found" in parse_result and not isinstance(parse_result["found"], str):
        raise ValueError("expected.parse.found must be a string")
    if "incomplete" in parse_result and type(parse_result["incomplete"]) is not bool:
        raise ValueError("expected.parse.incomplete must be a boolean")

def _validate_mapping(value: Any, *, field_name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"{field_name} must be a mapping")
    return value


def _validate_top_level(data: dict[str, Any], path: Path) -> None:
    unknown_top_level = set(data) - ALLOWED_TOP_LEVEL_KEYS
    if unknown_top_level:
        raise ValueError(f"unknown top-level fields: {sorted(unknown_top_level)}")

    for required_key in ("name", "category", "input", "expected"):
        if required_key not in data:
            raise ValueError(f"missing required field: {required_key}")

    if data["category"] not in SPEC_CATEGORIES:
        raise ValueError(f"unsupported category: {data['category']}")

    if not isinstance(data["name"], str) or not data["name"]:
        raise ValueError("name must be a non-empty string")

    if path.stem != data["name"]:
        raise ValueError(f"spec file stem must match name: {path.stem!r} != {data['name']!r}")

    if "id" in data and (not isinstance(data["id"], str) or not data["id"]):
        raise ValueError("id must be a non-empty string when present")

    if "description" in data and not isinstance(data["description"], str):
        raise ValueError("description must be a string when present")

    if "notes" in data and not isinstance(data["notes"], str):
        raise ValueError("notes must be a string when present")

    if "requires" in data:
        requires = data["requires"]
        if (
            not isinstance(requires, list)
            or not all(isinstance(item, str) and item for item in requires)
            or len(set(requires)) != len(requires)
        ):
            raise ValueError("requires must be a unique list of non-empty capability name strings")
        try:
            validate_case_requirements(tuple(requires))
        except CapabilityDeclarationError as exc:
            raise ValueError(str(exc)) from exc


_SEED_ADMISSIONS = {"nil", "string", "boolean", "bytes", "integer", "decimal", "rational", "float64", "list", "map",
                    "map_keys"}


def _seed_json_value(value: Any) -> bool:
    """Whether a seed value is plain JSON data with no floats (V1: no float substitution)."""
    if value is None or isinstance(value, (str, bool, int)):
        return True
    if isinstance(value, list):
        return all(_seed_json_value(item) for item in value)
    if isinstance(value, dict):
        return all(isinstance(key, str) and _seed_json_value(item) for key, item in value.items())
    return False


def _valid_bound(value: Any, fields: tuple[str, ...]) -> bool:
    """Whether an Integer or Decimal admission is a name or a bounds map with those Integer fields."""
    if value in ("unbounded", "unsupported"):
        return True
    return (isinstance(value, dict) and set(value) == set(fields)
            and all(type(value[field]) is int for field in fields))


def _valid_values(values: Any) -> bool:
    """Whether a seed `values` map can become the V2 admissions map."""
    if not isinstance(values, dict) or not set(values) <= _SEED_ADMISSIONS:
        return False
    for name, value in values.items():
        if name == "integer" and not _valid_bound(value, ("min", "max")):
            return False
        if name == "decimal" and not _valid_bound(value, ("digits",)):
            return False
        if name == "map_keys" and value not in ("string", "any"):
            return False
        if name not in ("integer", "decimal", "map_keys") and type(value) is not bool:
            return False
    return True


def _seed_key(value: Any) -> str:
    """A seed key's identity under R18 equality: JSON text with sorted object keys.

    Booleans, integers and strings stay distinct (`true`, `1`, `"1"`), and two objects
    with the same entries in a different order are the same key (e-2).
    """
    return json.dumps(value, sort_keys=True)


def _valid_collection(collection: Any) -> bool:
    """Whether one seed collection follows r-2, including the declared-column rule (§14)."""
    if not isinstance(collection, dict) or not set(collection) <= {"columns", "items", "generate"}:
        return False
    columns = collection.get("columns")
    if columns is not None and not (isinstance(columns, list) and columns
                                    and all(isinstance(name, str) for name in columns)):
        return False
    generate = collection.get("generate", 0)
    if type(generate) is not int or generate < 0:
        return False
    items = collection.get("items", [])
    if not isinstance(items, list):
        return False
    seen = {_seed_key(i) for i in range(1, generate + 1)}
    for item in items:
        if not (isinstance(item, dict) and set(item) == {"key", "value"} and _seed_json_value(item["key"])
                and _seed_json_value(item["value"])):
            return False
        if columns is not None and not (isinstance(item["value"], dict) and set(item["value"]) == set(columns)):
            return False
        key = _seed_key(item["key"])
        if key in seen:  # e-2: keys are distinct within a collection
            return False
        seen.add(key)
    return columns is None or generate == 0 or set(columns) == {"n"}


def validate_datastore_seed(seed: Any) -> None:
    """Reject malformed fixture seeds and fault controls before fixture execution (§14, r-2)."""
    if not isinstance(seed, dict):
        raise ValueError("datastore_seed must be a mapping")
    for name, value in seed.items():
        if name in ("fail_exit", "unavailable", "fail_commit", "fail_rollback", "fail_close") and type(value) is bool:
            continue
        if name in ("fail_after", "sheet_row_limit") and type(value) is int and value >= 0:
            continue
        if name == "values" and _valid_values(value):
            continue
        if name == "collections" and isinstance(value, dict) and all(
                isinstance(key, str) and _valid_collection(item) for key, item in value.items()):
            continue
        raise ValueError("invalid datastore_seed directive")


_CONFIG_SNAPSHOT_KEYS = {"environment", "files", "file_bytes", "read_fail", "environment_unavailable", "dotenv_unavailable"}
_LOWER_HEX = re.compile(r"(?:[0-9a-f]{2})*")


def _config_name_ok(value: Any) -> bool:
    """R10's key rule, also used for dotenv paths: a non-empty string without NUL."""
    return isinstance(value, str) and value != "" and "\0" not in value


def validate_config_snapshot(seed: Any) -> None:
    """Reject a malformed config_snapshot seed at case setup (C3 contract, F5)."""
    if not isinstance(seed, dict):
        raise ValueError("config_snapshot must be a mapping")
    unknown = set(seed) - _CONFIG_SNAPSHOT_KEYS
    if unknown:
        raise ValueError(f"config_snapshot has unknown keys: {sorted(unknown)}")
    for flag in ("environment_unavailable", "dotenv_unavailable"):
        if flag in seed and type(seed[flag]) is not bool:
            raise ValueError(f"config_snapshot.{flag} must be a boolean")
    environment = seed.get("environment", {})
    if not isinstance(environment, dict) or not all(
        _config_name_ok(key) and isinstance(value, str) for key, value in environment.items()
    ):
        raise ValueError("config_snapshot.environment must map non-empty NUL-free names to strings")
    if seed.get("environment_unavailable") and "environment" in seed:
        raise ValueError("config_snapshot.environment_unavailable cannot be combined with environment")
    paths: list[str] = []
    for name in ("files", "file_bytes"):
        mapping = seed.get(name, {})
        if not isinstance(mapping, dict) or not all(_config_name_ok(path) and isinstance(value, str) for path, value in mapping.items()):
            raise ValueError(f"config_snapshot.{name} must map non-empty NUL-free paths to strings")
        paths.extend(mapping)
    for path, value in seed.get("file_bytes", {}).items():
        if not _LOWER_HEX.fullmatch(value):
            raise ValueError("config_snapshot.file_bytes values must be lowercase hex of even length")
    read_fail = seed.get("read_fail", [])
    if not isinstance(read_fail, list) or not all(_config_name_ok(path) for path in read_fail):
        raise ValueError("config_snapshot.read_fail must be a list of non-empty NUL-free paths")
    paths.extend(read_fail)
    if len(set(paths)) != len(paths):
        raise ValueError("config_snapshot paths must be unique across files, file_bytes and read_fail")
    if seed.get("dotenv_unavailable") and any(name in seed for name in ("files", "file_bytes", "read_fail")):
        raise ValueError("config_snapshot.dotenv_unavailable cannot be combined with files, file_bytes or read_fail")


def _validate_input(category: str, input_data: dict[str, Any]) -> None:
    """Reject incompatible category fields and malformed fixture controls."""
    allowed_input_keys = ALLOWED_INPUT_KEYS_BY_CATEGORY[category]
    unknown_input = set(input_data) - allowed_input_keys
    if unknown_input:
        raise ValueError(f"unknown input fields: {sorted(unknown_input)}")

    has_source = "source" in input_data
    has_modules = "modules" in input_data
    if has_source == has_modules:
        raise ValueError("input.source and input.modules are mutually exclusive")
    if has_source and not isinstance(input_data["source"], str):
        raise ValueError("input.source must be a string")
    if has_modules:
        if category not in ("eval", "error"):
            raise ValueError("input.modules is supported only for eval and error cases")
        _normalize_modules(input_data["modules"])

    if category in ("eval", "error", "flow", "cli"):
        if "stdin" in input_data and not isinstance(input_data["stdin"], str):
            raise ValueError("input.stdin must be a string")
        fixtures = input_data.get("fixtures", [])
        if (
            not isinstance(fixtures, list)
            or not all(isinstance(item, str) for item in fixtures)
            or any(item not in {"r32_datastore", "r11_model", "r12_grounded", "r25_concurrency", "config_snapshot"} for item in fixtures)
            or len(set(fixtures)) != len(fixtures)
        ):
            raise ValueError(
                "input.fixtures must be a unique list containing only "
                "config_snapshot, r11_model, r12_grounded, r25_concurrency, or r32_datastore"
            )
        if "config_snapshot" in fixtures or "config_snapshot" in input_data:
            if category not in ("eval", "error") or fixtures != ["config_snapshot"] or "modules" in input_data:
                raise ValueError("config_snapshot requires the standalone config_snapshot eval fixture")
            validate_config_snapshot(input_data.get("config_snapshot", {}))
        if "r32_datastore" in fixtures or "datastore_seed" in input_data:
            if category not in ("eval", "error") or fixtures != ["r32_datastore"] or "modules" in input_data:
                raise ValueError("datastore_seed requires the standalone r32_datastore eval fixture")
            validate_datastore_seed(input_data.get("datastore_seed", {}))
        if category not in ("flow", "cli"):
            return

    if category in ("ir", "parse"):
        return

    if category == "flow":
        if not FLOW_TERMINAL_PATTERN.search(input_data["source"]):
            raise ValueError("flow spec input.source must explicitly consume the flow with collect or run")
        return

    # CLI validation
    if "stdin" not in input_data:
        raise ValueError("missing required field: input.stdin")
    if not isinstance(input_data["stdin"], str):
        raise ValueError("input.stdin must be a string")

    for optional_text_key in ("file", "command", "test", "stdin"):
        if optional_text_key in input_data:
            value = input_data[optional_text_key]
            if value is not None and not isinstance(value, str):
                raise ValueError(f"input.{optional_text_key} must be a string or null")

    if "argv" not in input_data:
        raise ValueError("missing required field: input.argv")
    if not isinstance(input_data["argv"], list) or not all(isinstance(x, str) for x in input_data["argv"]):
        raise ValueError("input.argv must be a list of strings")

    if "debug_stdio" in input_data and not isinstance(input_data["debug_stdio"], bool):
        raise ValueError("input.debug_stdio must be a boolean")

    file_value = input_data.get("file")
    command_value = input_data.get("command")
    test_value = input_data.get("test")
    stdin_value = input_data["stdin"]

    has_file = isinstance(file_value, str) and file_value != ""
    has_command = isinstance(command_value, str) and command_value != ""
    has_test = isinstance(test_value, str) and test_value != ""
    has_stdin = isinstance(stdin_value, str) and stdin_value != ""

    # Valid CLI modes:
    # - file mode: file only, stdin empty
    # - command mode: command only, stdin empty
    # - pipe mode: command required, stdin may be non-empty
    # - test mode: test only, stdin empty
    if has_test:
        if has_file or has_command or has_stdin or input_data["argv"]:
            raise ValueError("cli test mode requires input.test only; file/command/stdin/argv must be empty")
        if input_data["source"] != test_value:
            raise ValueError("cli test mode requires input.source to match input.test")
        return

    if has_file:
        if has_command or has_stdin:
            raise ValueError("cli file mode requires input.file only; command/stdin must be empty")
        if input_data["source"] != file_value:
            raise ValueError("cli file mode requires input.source to match input.file")
        return

    if has_command and not has_stdin:
        if input_data["source"] != command_value:
            raise ValueError("cli command mode requires input.source to match input.command")
        return  # command mode

    if has_command:
        if input_data["source"] != command_value:
            raise ValueError("cli pipe mode requires input.source to match input.command")
        return  # pipe mode (command + stdin); argv follows the stage (R33 design 8.3)

    if has_stdin:
        # REPL mode: no file/command/test selects a persistent-session
        # REPL invocation (docs/design/r26-cpp-repl-contract.md section 2);
        # input.stdin is the whole scripted session, input.source mirrors
        # it for consistency with the other mode-selecting fields.
        if input_data["argv"]:
            raise ValueError("cli repl mode requires input.argv to be empty")
        if input_data.get("debug_stdio", False):
            raise ValueError("cli repl mode requires input.debug_stdio to be false")
        if input_data["source"] != stdin_value:
            raise ValueError("cli repl mode requires input.source to match input.stdin")
        return  # repl mode

    raise ValueError("cli spec must provide input.file or input.command")


def _portable_module_path(value: Any) -> str:
    if not isinstance(value, str) or not value or "\\" in value or "\x00" in value:
        raise ValueError("module path must be a portable relative .genia path")
    parts = value.split("/")
    if value.startswith("/") or any(part in ("", ".", "..") for part in parts):
        raise ValueError("module path must be a portable relative .genia path")
    if ":" in parts[0] or not value.endswith(".genia"):
        raise ValueError("module path must be a portable relative .genia path")
    return value


def _normalize_modules(value: Any) -> tuple[str, tuple[tuple[str, str], ...]]:
    modules = _validate_mapping(value, field_name="input.modules")
    if set(modules) != {"entry", "files"}:
        raise ValueError("input.modules must contain exactly entry and files")
    entry = _portable_module_path(modules["entry"])
    files = modules["files"]
    if not isinstance(files, list):
        raise ValueError("input.modules.files must be a list")
    normalized: list[tuple[str, str]] = []
    for item in files:
        item = _validate_mapping(item, field_name="input.modules.files item")
        if set(item) != {"path", "source"}:
            raise ValueError("each module file must contain exactly path and source")
        path = _portable_module_path(item["path"])
        if not isinstance(item["source"], str):
            raise ValueError("module file source must be a string")
        normalized.append((path, item["source"]))
    paths = [path for path, _ in normalized]
    if len(paths) != len(set(paths)):
        raise ValueError("module file paths must be unique")
    if entry not in paths:
        raise ValueError("input.modules.entry must name exactly one module file")
    return entry, tuple(sorted(normalized))


def _validate_expected(category: str, expected_data: dict[str, Any]) -> None:
    """Reject unknown or ill-typed `expected` keys for `category`, raising ValueError."""
    allowed_expected_keys = ALLOWED_EXPECTED_KEYS_BY_CATEGORY[category]
    unknown_expected = set(expected_data) - allowed_expected_keys
    if unknown_expected:
        raise ValueError(f"unknown expected fields: {sorted(unknown_expected)}")

    if category == "ir":
        if "ir" not in expected_data:
            raise ValueError("missing required field: expected.ir")
        if expected_data["ir"] is None:
            raise ValueError("expected.ir must not be null")
        return

    if category == "parse":
        if "parse" not in expected_data:
            raise ValueError("missing required field: expected.parse")
        parse_result = expected_data["parse"]
        if not isinstance(parse_result, dict):
            raise ValueError("expected.parse must be a mapping")
        if "kind" not in parse_result:
            raise ValueError("expected.parse.kind is required")
        kind = parse_result["kind"]
        if kind not in ("ok", "error"):
            raise ValueError(f"expected.parse.kind must be 'ok' or 'error', got {kind!r}")
        if kind == "ok":
            if "ast" not in parse_result:
                raise ValueError("expected.parse.ast is required when kind is 'ok'")
        else:
            # R33 (design §8.1): an error names its host `type` or its diagnostic `code`.
            if "type" not in parse_result and "code" not in parse_result:
                raise ValueError("expected.parse.type or expected.parse.code is required when kind is 'error'")
            if "message" not in parse_result:
                raise ValueError("expected.parse.message is required when kind is 'error'")
            _validate_parse_diagnostic_fields(parse_result)
        return

    for required_key in ("stdout", "stderr", "exit_code"):
        if required_key not in expected_data:
            raise ValueError(f"missing required field: expected.{required_key}")

    if not isinstance(expected_data["stdout"], str):
        raise ValueError("expected.stdout must be a string")
    if not isinstance(expected_data["stderr"], str):
        raise ValueError("expected.stderr must be a string")
    if not isinstance(expected_data["exit_code"], int):
        raise ValueError("expected.exit_code must be an integer")


def load_spec(path: Path) -> LoadedSpec:
    """Parse and validate a case file, raising ValueError on invalid fields."""
    source_text = path.read_text(encoding="utf-8")
    if yaml is not None:
        raw = yaml.safe_load(source_text)
    else:
        raw = _safe_load_with_ruby(source_text)
    data = _validate_mapping(raw, field_name="spec")

    _validate_top_level(data, path)

    input_data = _validate_mapping(data["input"], field_name="input")
    expected_data = _validate_mapping(data["expected"], field_name="expected")

    category = data["category"]
    _validate_input(category, input_data)
    _validate_expected(category, expected_data)

    module_entry, module_files = (None, ())
    if "modules" in input_data:
        module_entry, module_files = _normalize_modules(input_data["modules"])
    source = input_data["source"] if "source" in input_data else dict(module_files)[module_entry]
    return LoadedSpec(
        name=data["name"],
        category=category,
        source=source,
        stdin=input_data.get("stdin", ""),
        expected_stdout=expected_data.get("stdout"),
        expected_stderr=expected_data.get("stderr"),
        expected_exit_code=expected_data.get("exit_code"),
        expected_ir=expected_data.get("ir"),
        path=path,
        description=data.get("description", ""),
        file=input_data.get("file"),
        command=input_data.get("command"),
        test=input_data.get("test"),
        argv=input_data.get("argv", []),
        debug_stdio=input_data.get("debug_stdio", False),
        spec_id=data.get("id"),
        expected_parse=expected_data.get("parse"),
        fixtures=tuple(input_data.get("fixtures", [])),
        datastore_seed=input_data.get("datastore_seed"),
        config_snapshot=input_data.get("config_snapshot"),
        requires=tuple(data.get("requires", [])),
        module_entry=module_entry,
        module_files=module_files,
    )


def _safe_load_with_ruby(source_text: str) -> Any:
    ruby_cmd = [
        "ruby",
        "-rjson",
        "-ryaml",
        "-e",
        (
            "src = STDIN.read\n"
            "obj = YAML.safe_load(src, permitted_classes: [], aliases: false)\n"
            "STDOUT.write(JSON.generate(obj))\n"
        ),
    ]
    try:
        proc = subprocess.run(
            ruby_cmd,
            input=source_text,
            text=True,
            capture_output=True,
            check=True,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "tools.spec_runner requires PyYAML, or a Ruby runtime with YAML support"
        ) from exc
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.strip() or exc.stdout.strip() or "unknown YAML parse error"
        raise ValueError(f"invalid YAML: {detail}") from exc

    try:
        import json

        return json.loads(proc.stdout)
    except Exception as exc:  # pragma: no cover - defensive parsing guard
        raise ValueError("invalid YAML: ruby conversion returned invalid JSON") from exc


def discover_specs() -> tuple[list[LoadedSpec], list[InvalidSpec]]:
    specs: list[LoadedSpec] = []
    invalid_specs: list[InvalidSpec] = []
    seen_names: set[str] = set()

    for root in SPEC_ROOTS:
        if not root.exists():
            continue
        for path in sorted(root.glob("*.yaml")):
            try:
                spec = load_spec(path)
            except Exception as exc:  # noqa: BLE001
                invalid_specs.append(InvalidSpec(path=path, message=str(exc)))
                continue
            if spec.name in seen_names:
                invalid_specs.append(InvalidSpec(path=path, message=f"duplicate spec name: {spec.name}"))
                continue
            seen_names.add(spec.name)
            specs.append(spec)

    return specs, invalid_specs
