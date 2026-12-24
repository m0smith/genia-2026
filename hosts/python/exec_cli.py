"""
CLI simulation execution for Genia Python host adapter.
"""

import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def exec_cli(spec) -> dict:
    """Run one CLI spec case as a subprocess and return its stdout, stderr and exit code."""
    env = dict(os.environ)
    pythonpath = str(REPO_ROOT / "src")
    existing_pythonpath = env.get("PYTHONPATH")
    env["PYTHONPATH"] = (
        pythonpath if not existing_pythonpath else os.pathsep.join([pythonpath, existing_pythonpath])
    )

    file = getattr(spec, "file", None)
    command = getattr(spec, "command", None)
    test = getattr(spec, "test", None)
    stdin_text = getattr(spec, "stdin", "")
    debug_stdio = getattr(spec, "debug_stdio", False)
    trailing_args = getattr(spec, "argv", [])
    fixtures = getattr(spec, "fixtures", ())

    if fixtures:
        fixture_modules = {
            ("r11_model",): "hosts.python.exec_model_fixture",
            ("r12_grounded",): "hosts.python.exec_r12_grounded_fixture",
        }
        if fixtures not in fixture_modules:
            raise ValueError(f"unsupported CLI fixtures: {fixtures!r}")
        if trailing_args:
            # The fixture helpers take no program arguments; reject instead of dropping them.
            raise ValueError("CLI fixtures do not support input.argv")
        argv = [
            sys.executable,
            "-m",
            fixture_modules[fixtures],
        ]
        if file:
            argv.extend(["--file", file])
            stdin = None
        elif command and stdin_text == "":
            argv.extend(["--command", command])
            stdin = None
        elif command:
            argv.extend(["--pipe", command])
            stdin = stdin_text
        else:
            raise ValueError("CLI fixture supports file, command, or pipe mode")
        env["PYTHONPATH"] = os.pathsep.join([str(REPO_ROOT), env["PYTHONPATH"]])
    else:
        argv = [
            sys.executable,
            "-c",
            "from genia.interpreter import _main; raise SystemExit(_main())",
        ]
        if debug_stdio:
            argv.append("--debug-stdio")

    if fixtures:
        pass
    elif test and not file and not command and stdin_text == "" and not trailing_args:
        argv.extend(["--test", test])
        stdin = None

    elif file and not command and not test:
        argv.append(file)
        if trailing_args:
            argv.extend(trailing_args)
        stdin = None

    elif command and not file and not test and stdin_text == "":
        argv.extend(["-c", command])
        if trailing_args:
            argv.extend(trailing_args)
        stdin = None

    elif command and not file and not test:
        argv.extend(["-p", command])
        if trailing_args:
            argv.extend(trailing_args)
        stdin = stdin_text

    elif not file and not command and not test and stdin_text != "":
        # REPL mode: bare invocation with no mode flags; stdin is the
        # whole scripted session (docs/design/r26-cpp-repl-contract.md).
        stdin = stdin_text

    else:
        raise ValueError(
            "Invalid CLI spec: file mode requires file only; "
            "command mode requires command with stdin unset; "
            "pipe mode requires command and may include stdin; "
            "test mode requires test only."
        )

    child_stdin = subprocess.DEVNULL if command and stdin_text == "" else None
    completed = subprocess.run(
        argv,
        cwd=str(REPO_ROOT),
        stdin=child_stdin,
        input=stdin if stdin is not None else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )
    return {
        "stdout": completed.stdout,
        "stderr": completed.stderr,
        "exit_code": completed.returncode,
    }
