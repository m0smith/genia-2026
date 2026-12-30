"""Run one shared case with hermetic configuration snapshots (C3 contract, F1-F7).

The case's `input.config_snapshot` seed replaces both snapshot callbacks of
`make_global_env`: the environment is exactly the seed's `environment`, and a
`.env` read looks its exact path up in `files` and `file_bytes`. The real
process environment and filesystem are never consulted
(`docs/design/c3-configuration-snapshot-conformance.md`).
"""

from __future__ import annotations

import json
import sys
from typing import Any, Callable, Mapping, Optional

from genia import interpreter as genia_interpreter
from genia.builtins import make_program_env
from genia.utf8 import format_debug
from tools.spec_runner.loader import validate_config_snapshot


def snapshot_callbacks(
    seed: dict[str, Any],
) -> tuple[Optional[Callable[[], Mapping[str, str]]], Optional[Callable[[str], bytes]]]:
    """The environment and dotenv callbacks a validated seed describes (F1-F4).

    A callback is None when its source is unavailable (F4). The dotenv callback
    raises FileNotFoundError for an absent path (F2) and a plain OSError for a
    path in read_fail (F3).
    """
    validate_config_snapshot(seed)
    environment = dict(seed.get("environment", {}))
    contents = {path: text.encode("utf-8") for path, text in seed.get("files", {}).items()}
    contents.update({path: bytes.fromhex(value) for path, value in seed.get("file_bytes", {}).items()})
    failing = set(seed.get("read_fail", []))

    def environment_snapshot() -> Mapping[str, str]:
        """F1: exactly the seed's environment; a fresh copy per acquisition."""
        return dict(environment)

    def dotenv_snapshot(path: str) -> bytes:
        """F2/F3: exact-path lookup; absent and failing paths are distinguished."""
        if path in failing:
            raise OSError("config_snapshot fixture read failure")
        if path in contents:
            return contents[path]
        raise FileNotFoundError(path)

    return (
        None if seed.get("environment_unavailable") else environment_snapshot,
        None if seed.get("dotenv_unavailable") else dotenv_snapshot,
    )


def fixture_env(seed: dict[str, Any]):
    """A program environment whose configuration snapshots come only from the seed."""
    environment, dotenv = snapshot_callbacks(seed)
    return make_program_env([], environment_snapshot_provider=environment, dotenv_snapshot_provider=dotenv)


def main() -> int:
    """Evaluate a single source and normalize errors at the command boundary."""
    args = sys.argv[1:]
    if len(args) != 2:
        raise SystemExit("expected source and config_snapshot seed")
    try:
        env = fixture_env(json.loads(args[1]))
    except ValueError as error:
        # F5a: a seed the fixture can't apply is a request error, not a program result.
        sys.stderr.write(f"config_snapshot fixture setup error: {error}\n")
        return 2
    try:
        result = genia_interpreter.run_source(args[0], env, filename="<config-snapshot-fixture>")
        if result is not None:
            sys.stdout.write(format_debug(result) + "\n")
        return 0
    except Exception as error:  # noqa: BLE001 - command boundary normalization
        sys.stderr.write(f"Error: {error}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
