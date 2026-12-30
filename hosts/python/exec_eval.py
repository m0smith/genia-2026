"""
Eval execution for Genia Python host adapter.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]


def run_eval_subprocess(
    source: str, stdin: str | None, fixtures: tuple[str, ...] = (),
    module_entry: str | None = None,
    module_files: tuple[tuple[str, str], ...] = (),
    datastore_seed: dict | None = None,
    config_snapshot: dict | None = None,
) -> dict[str, object]:
    """Execute one eval spec in an isolated interpreter subprocess."""

    interpreter_path = REPO_ROOT / "src" / "genia" / "interpreter.py"
    env = dict(os.environ)
    pythonpath = str(REPO_ROOT / "src")
    existing_pythonpath = env.get("PYTHONPATH")
    env["PYTHONPATH"] = (
        pythonpath if not existing_pythonpath else os.pathsep.join([pythonpath, existing_pythonpath])
    )
    command = [sys.executable, str(interpreter_path), "-c", source]
    if datastore_seed is not None and fixtures != ("r32_datastore",):
        raise ValueError("datastore_seed requires r32_datastore")
    if config_snapshot is not None and fixtures != ("config_snapshot",):
        raise ValueError("config_snapshot requires the config_snapshot fixture")
    if fixtures:
        fixture_modules = {
            ("r32_datastore",): "hosts.python.exec_datastore_fixture",
            ("r11_model",): "hosts.python.exec_model_fixture",
            ("r12_grounded",): "hosts.python.exec_r12_grounded_fixture",
            ("r25_concurrency",): "hosts.python.exec_r25_concurrency_fixture",
            ("config_snapshot",): "hosts.python.exec_config_snapshot_fixture",
        }
        if fixtures not in fixture_modules:
            raise ValueError(f"unsupported eval fixtures: {fixtures!r}")
        command = [sys.executable, "-m", fixture_modules[fixtures], source]
        if fixtures == ("r32_datastore",):
            command.append(json.dumps(datastore_seed if datastore_seed is not None else {}))
        if fixtures == ("config_snapshot",):
            command.append(json.dumps(config_snapshot if config_snapshot is not None else {}))
        env["PYTHONPATH"] = os.pathsep.join(
            [str(REPO_ROOT), env["PYTHONPATH"]]
        )
    if module_entry is not None:
        if fixtures:
            raise ValueError("module fixtures cannot be combined with injected fixtures")
        with tempfile.TemporaryDirectory(prefix="genia-spec-") as directory:
            root = Path(directory)
            for logical_path, contents in module_files:
                target = root / logical_path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(contents, encoding="utf-8")
            completed = subprocess.run(
                # The entry path is given relative to the temporary root (the working
                # directory), so the R33 location line names it as the case does. A name
                # starting with `-` gets `./` so the CLI cannot read it as an option.
                [sys.executable, str(interpreter_path),
                 f"./{module_entry}" if module_entry.startswith("-") else module_entry],
                cwd=str(root), input=stdin if stdin is not None else None,
                capture_output=True, text=True, encoding="utf-8", env=env,
            )
    else:
        completed = subprocess.run(
            command, cwd=str(REPO_ROOT), input=stdin if stdin is not None else None,
            capture_output=True, text=True, encoding="utf-8", env=env,
        )
    return {
        "stdout": completed.stdout,
        "stderr": completed.stderr,
        "exit_code": completed.returncode,
    }


def exec_eval(case) -> dict:
    if isinstance(case.input, str):
        source = case.input
    elif isinstance(case.input, dict):
        source = case.input.get("source")
        if not isinstance(source, str):
            raise TypeError("eval case input.source must be a string")
    else:
        raise TypeError("eval case input must be a string or mapping")
    stdin = case.stdin if isinstance(case.stdin, str) else None
    return run_eval_subprocess(source, stdin)
