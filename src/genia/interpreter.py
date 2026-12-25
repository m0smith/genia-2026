#!/usr/bin/env python3
"""
CLI/REPL orchestration facade for the Genia Python reference host.

Entry points: run_source, _main, repl, run_debug_stdio.
Re-exports selected symbols from genia.builtins, genia.evaluator,
genia.callable, genia.values, genia.lexer, genia.parser, genia.lowering,
genia.optimizer, genia.ast_nodes, and genia.host_bridge for backward
compatibility with callers written before the module split (#210 series).
"""
from __future__ import annotations

import os
from pathlib import Path
import argparse
import re
import sys
from dataclasses import dataclass, field, fields, is_dataclass
from typing import Any, Callable, Optional

if __package__ in (None, ""):
    _src_root = Path(__file__).resolve().parents[1]
    if str(_src_root) not in sys.path:
        sys.path.insert(0, str(_src_root))
    from genia.utf8 import (
        format_debug,
    )
    from genia.lexer import GeniaSyntaxError, lex, span_in
    from genia import diagnostics
    from genia.parser import Parser
    from genia.environment import Env

    from genia.errors import GeniaQuietBrokenPipe, _format_pipe_mode_message
    from genia.ast_nodes import (
        Assign,
        Block,
        ExprStmt,
        Lambda,
        ListPattern,
        MapPattern,
        Node,
        NoneOption,
        RestPattern,
        SomePattern,
        TuplePattern,
        Var,
    )
    from genia.ir import (
        assert_portable_core_ir,
    )
    from genia.values import (
        _is_nil_none,
        _normalize_absence,
        GeniaOutputSink,
    )
    from genia.optimizer import (
        optimize_program as optimize_program,
    )
    from genia.lowering import (
        lower_program as lower_program,
    )
    from genia.closed_publication import _publication_barrier
    from genia.callable import (
        DebugHooks as DebugHooks,
        NOOP_DEBUG_HOOKS as NOOP_DEBUG_HOOKS,
        GeniaFunction as GeniaFunction,
        GeniaFunctionGroup as GeniaFunctionGroup,
        TailCall as TailCall,
        eval_with_tco as eval_with_tco,
    )
else:
    from .environment import Env
    from .errors import GeniaQuietBrokenPipe, _format_pipe_mode_message
    from .ast_nodes import (
        Assign,
        Block,
        ExprStmt,
        Lambda,
        ListPattern,
        MapPattern,
        Node,
        NoneOption,
        RestPattern,
        SomePattern,
        TuplePattern,
        Var,
    )
    from .ir import (
        assert_portable_core_ir,
    )
    from .utf8 import (
        format_debug,
    )
    from .values import (
        _is_nil_none,
        _normalize_absence,
        GeniaOutputSink,
    )
    from .lexer import GeniaSyntaxError, lex, span_in
    from . import diagnostics
    from .parser import Parser
    from .optimizer import (
        optimize_program as optimize_program,
    )
    from .lowering import (
        lower_program as lower_program,
    )
    from .closed_publication import _publication_barrier
    from .callable import (
        DebugHooks as DebugHooks,
        NOOP_DEBUG_HOOKS as NOOP_DEBUG_HOOKS,
        GeniaFunction as GeniaFunction,
        GeniaFunctionGroup as GeniaFunctionGroup,
        TailCall as TailCall,
        eval_with_tco as eval_with_tco,
    )

if __package__ in (None, ""):
    from genia.builtins import make_global_env, make_program_env
    from genia.evaluator import Evaluator, GeniaPromise, GeniaMetaEnv
    from genia.lexer import SourceSpan
    from genia.values import (
        OPTION_NONE,
        GeniaFlow,
        GeniaOptionNone,
        GeniaOptionSome,
        truthy,
    )
    from genia.host_bridge import (
        BASE_DIR,
        _load_source_from_path,
        _build_python_host_module,
        _genia_to_python_host,
        _python_host_to_genia,
        _resolve_packaged_module,
    )
else:
    from .builtins import make_global_env as make_global_env, make_program_env as make_program_env
    from .evaluator import Evaluator as Evaluator, GeniaPromise as GeniaPromise, GeniaMetaEnv as GeniaMetaEnv
    from .lexer import SourceSpan as SourceSpan
    from .values import (
        OPTION_NONE as OPTION_NONE,
        GeniaFlow as GeniaFlow,
        GeniaOptionNone as GeniaOptionNone,
        GeniaOptionSome as GeniaOptionSome,
        truthy as truthy,
    )
    from .host_bridge import (
        BASE_DIR as BASE_DIR,
        _load_source_from_path as _load_source_from_path,
        _build_python_host_module as _build_python_host_module,
        _genia_to_python_host as _genia_to_python_host,
        _python_host_to_genia as _python_host_to_genia,
        _resolve_packaged_module as _resolve_packaged_module,
    )

# ---------------------------------------------------------------------------
# CLI/REPL orchestration
# ---------------------------------------------------------------------------

def is_complete(source: str) -> bool:
    """Return whether REPL delimiters and trailing declaration/body introducers are complete."""
    brace = paren = bracket = 0
    in_str: Optional[str] = None
    esc = False
    for ch in source:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == in_str:
                in_str = None
            continue
        if ch in ('"', "'"):
            in_str = ch
        elif ch == '{':
            brace += 1
        elif ch == '}':
            brace -= 1
        elif ch == '(':
            paren += 1
        elif ch == ')':
            paren -= 1
        elif ch == '[':
            bracket += 1
        elif ch == ']':
            bracket -= 1
    if in_str or brace > 0 or paren > 0 or bracket > 0:
        return False
    # If the last nonblank line ends with =, |, -> or ?, keep reading.
    lines = [ln.rstrip() for ln in source.splitlines() if ln.strip()]
    if not lines:
        return True
    last = lines[-1].rstrip()
    return not (last.endswith("=") or last.endswith("=:") or last.endswith("|") or last.endswith("->") or last.endswith("?"))


def run_source(
    source: str,
    env: Env,
    *,
    filename: str = "<memory>",
    debug_hooks: DebugHooks | None = None,
    debug_mode: bool = False,
    internal_access: bool = False,
) -> Any:
    """Parse, lower and evaluate `source` in `env`, returning its normalized result.

    Debug hooks and mode default from the execution's debug-state scope (the runtime
    once an entry is registered, else `env`) and are stored back there, so stepping
    reaches module, prelude and higher-order frames. `internal_access` grants trusted
    prelude access for this run only. Raises the parse, lowering or evaluation error.
    """
    state = env.debug_state_scope()
    effective_hooks = debug_hooks or state.debug_hooks or NOOP_DEBUG_HOOKS
    effective_debug_mode = debug_mode or state.debug_mode
    try:
        tokens = lex(source)
        parser = Parser(tokens, source=source, filename=filename)
        ast_nodes = parser.parse_program()
    except Exception as exc:
        diagnostics.note_phase(exc, "parse")  # R33 design §2.4
        _note_syntax_span(exc, filename, source, env.source_units())
        raise
    try:
        ir_nodes = lower_program(ast_nodes)
    except GeniaSyntaxError as exc:
        # Lowering rejects source form too (annotation placement, glob patterns): parse phase.
        # Any other lowering failure keeps its own phase.
        diagnostics.note_phase(exc, "parse")
        _note_syntax_span(exc, filename, source, env.source_units())
        raise
    assert_portable_core_ir(ir_nodes)
    ir_nodes = optimize_program(ir_nodes, debug=os.getenv("GENIA_DEBUG_OPT", "") == "1")
    state.debug_hooks = effective_hooks
    state.debug_mode = effective_debug_mode
    previous_internal_access = env.internal_access
    env.internal_access = previous_internal_access or internal_access
    try:
        result = Evaluator(env, debug_hooks=effective_hooks, debug_mode=effective_debug_mode).eval_program(ir_nodes)
    except Exception as exc:
        diagnostics.note_phase(exc, "eval")  # R33 design §2.4
        raise
    finally:
        env.internal_access = previous_internal_access
    return _normalize_absence(result)


def _scan_pipe_mode_reserved_usage(node: Node, bound_names: set[str]) -> tuple[Any, Any]:
    """Find unbound `stdin`/`run` identifiers in a pipe stage expression.

    Returns a pair (stdin, run): each is the first offending `Var` (so its span can be
    reported, R33 design §4.3), or a falsy value when that name is not used unbound.
    """
    if isinstance(node, Var):
        # R33 (design §4.3): the offending Var itself, so its span can be reported.
        return (
            node if node.name == "stdin" and node.name not in bound_names else None,
            node if node.name == "run" and node.name not in bound_names else None,
        )

    if isinstance(node, Lambda):
        nested_bound = set(bound_names)
        if node.pattern is not None:
            nested_bound.update(_pattern_bound_names(node.pattern))
        else:
            nested_bound.update(node.params)
            if node.rest_param is not None:
                nested_bound.add(node.rest_param)
        return _scan_pipe_mode_reserved_usage(node.body, nested_bound)

    if isinstance(node, Block):
        local_bound = set(bound_names)
        saw_stdin = False
        saw_run = False
        for expr in node.exprs:
            uses_stdin, uses_run = _scan_pipe_mode_reserved_usage(expr, local_bound)
            saw_stdin = saw_stdin or uses_stdin
            saw_run = saw_run or uses_run
            if isinstance(expr, Assign):
                local_bound.add(expr.name)
            if saw_stdin and saw_run:
                break
        return saw_stdin, saw_run

    if not is_dataclass(node):
        return False, False

    saw_stdin = False
    saw_run = False
    for node_field in fields(node):
        if node_field.name == "span":
            continue
        uses_stdin, uses_run = _scan_pipe_mode_reserved_usage_value(getattr(node, node_field.name), bound_names)
        saw_stdin = saw_stdin or uses_stdin
        saw_run = saw_run or uses_run
        if saw_stdin and saw_run:
            break
    return saw_stdin, saw_run


def _pattern_bound_names(pattern: Node) -> set[str]:
    if isinstance(pattern, Var):
        return {pattern.name}
    if isinstance(pattern, RestPattern):
        return {pattern.name} if pattern.name is not None else set()
    if isinstance(pattern, SomePattern):
        return _pattern_bound_names(pattern.inner)
    if isinstance(pattern, NoneOption):
        names: set[str] = set()
        if pattern.reason is not None:
            names.update(_pattern_bound_names(pattern.reason))
        if pattern.context is not None:
            names.update(_pattern_bound_names(pattern.context))
        return names
    if isinstance(pattern, (TuplePattern, ListPattern)):
        names: set[str] = set()
        for item in pattern.items:
            names.update(_pattern_bound_names(item))
        return names
    if isinstance(pattern, MapPattern):
        names: set[str] = set()
        for _, value in pattern.items:
            names.update(_pattern_bound_names(value))
        return names
    return set()


def _scan_pipe_mode_reserved_usage_value(value: Any, bound_names: set[str]) -> tuple[Any, Any]:
    """`_scan_pipe_mode_reserved_usage` for a node field: a node, a sequence, or a leaf."""
    if isinstance(value, Node):
        return _scan_pipe_mode_reserved_usage(value, bound_names)
    if isinstance(value, (list, tuple)):
        saw_stdin = False
        saw_run = False
        for item in value:
            uses_stdin, uses_run = _scan_pipe_mode_reserved_usage_value(item, bound_names)
            saw_stdin = saw_stdin or uses_stdin
            saw_run = saw_run or uses_run
            if saw_stdin and saw_run:
                break
        return saw_stdin, saw_run
    return False, False


def _pipe_shape_error(message: str, node: Any, units: Any) -> ValueError:
    """A wrong-shaped `-p` text error: `genia.parse.unclassified`, with the node's span (R5)."""
    exc = ValueError(message)
    diagnostics.note_phase(exc, "parse")
    if units is not None and node is not None:
        diagnostics.note_span(exc, getattr(node, "span", None), units)
    return exc


def _note_syntax_span(exc: BaseException, filename: str, source: str, units: Any) -> None:
    """Attach a Genia syntax error's span in `filename`'s text (design §4.1).

    The lexer and parser know positions, not the file, so the span is made where the source is
    known. Other exceptions, and errors without a position, are left as they are.
    """
    if isinstance(exc, GeniaSyntaxError) and exc.start >= 0 and units is not None:
        diagnostics.note_span(exc, span_in(filename, source, exc.start, exc.end), units)


def _validate_pipe_mode_expr(source: str, units: Any = None) -> None:
    """Check that `-p` text is one stage expression without `stdin` or `run` (R5).

    Each shape error is parse-phase and, when `units` is given, carries the offending node's
    span in the user's text.
    """
    try:
        tokens = lex(source)
        parser = Parser(tokens, source=source, filename="<pipe>")
        ast_nodes = parser.parse_program()
    except Exception as exc:
        diagnostics.note_phase(exc, "parse")
        _note_syntax_span(exc, "<pipe>", source, units)
        raise
    if len(ast_nodes) != 1 or not isinstance(ast_nodes[0], ExprStmt):
        # No statement: no span. One non-expression statement: it. Two or more: the second.
        culprit = None if not ast_nodes else ast_nodes[0] if len(ast_nodes) == 1 else ast_nodes[1]
        raise _pipe_shape_error("-p/--pipe expects a single stage expression", culprit, units)

    stdin_node, run_node = _scan_pipe_mode_reserved_usage(ast_nodes[0].expr, set())
    if stdin_node:
        raise _pipe_shape_error(
            "-p/--pipe stage expression must omit stdin; it is added automatically", stdin_node, units)
    if run_node:
        raise _pipe_shape_error(
            "-p/--pipe stage expression must omit run; it is added automatically", run_node, units)


_PIPE_PREFIX = "stdin |> lines |> "


def _wrap_pipe_mode_expr(source: str, units: Any = None) -> str:
    """Validate `-p` text and wrap it as `stdin |> lines |> <text> |> _pipe_run`."""
    _validate_pipe_mode_expr(source, units)
    return f"{_PIPE_PREFIX}{source} |> _pipe_run"


def _read_entry_source(env: Env, program_path: str) -> tuple[str, str]:
    """Read the entry file, register it as a user unit and return its text and parser key.

    The unit's display name is the path as given (C§5); the key stays the resolved path. A
    failure to read the file is tagged `load` and has no span (C§5.1).
    """
    # Read first, then resolve, both inside the load boundary: a path that cannot be opened
    # or resolved (e.g. a symlink loop) is a load failure with the open's own error class.
    try:
        original = diagnostics.read_source(program_path)
        key = str(Path(program_path).resolve())
    except Exception as exc:
        diagnostics.note_phase(exc, "load")
        raise
    return env.source_units().register_file(key, original, display=program_path, user=True), key


def _split_pipe_mode_message(base: str, text: str) -> tuple[str, tuple[str, ...]]:
    """Split `-p` text into its message and the guidance lines it adds (`help`, R5).

    Guidance a branch puts on later lines becomes `help`; guidance on the same line stays in
    the message, so no line is split. The base message's own text is never split.
    """
    if text.startswith(base + "\n"):
        return base, tuple(text[len(base) + 1:].split("\n"))
    if text != base and "\n" in text and base not in text:
        first, rest = text.split("\n", 1)
        return first, tuple(rest.split("\n"))
    return text, ()


def _emit_result(env: Env, value: Any) -> None:
    sink = env.get("stdout")
    if not isinstance(sink, GeniaOutputSink):
        raise RuntimeError("stdout sink is not configured")
    sink.write_text(format_debug(value) + "\n")


def _emit_error(env: Env, message: str) -> None:
    """Report an error line on the runtime-owned stderr sink, else the process stream."""
    sink = env.runtime_scope().values.get("stderr")
    if isinstance(sink, GeniaOutputSink):
        sink.write_text(message + "\n")
    else:
        try:
            sys.stderr.write(message + "\n")
            sys.stderr.flush()
        except BrokenPipeError:
            return


def repl() -> None:
    """Evaluate persistent input and host colon commands until quit or EOF.

    :env renders the sorted inspection compatibility view (root during P1).
    Interactive stdin adds prompts/banner; scripted input keeps output clean.
    Evaluation errors are reported to stderr and permit subsequent input.
    """
    env = make_program_env([])
    # Banner and prompts are host-local terminal cosmetics (see
    # docs/design/r26-cpp-repl-contract.md section 3); a non-interactive
    # (piped/scripted) stdin must not have them mixed into the portable
    # stdout observation.
    interactive = sys.stdin.isatty()
    if interactive:
        try:
            env.get("_writeln")(env.get("stdout"), "Genia prototype REPL. Type :help for examples, :quit to exit.")
        except GeniaQuietBrokenPipe:
            return
    buf = ""
    while True:
        try:
            prompt = ("... " if buf else ">>> ") if interactive else ""
            line = input(prompt)
        except EOFError:
            if interactive:
                try:
                    env.get("_writeln")(env.get("stdout"), "")
                except GeniaQuietBrokenPipe:
                    return
            break
        if not buf and line.strip() == ":quit":
            break
        if not buf and line.strip() == ":help":
            env.get("help")()
            continue
        if not buf and line.strip() == ":env":
            try:
                inspection = env.inspection_globals_scope().inspection_bindings()
                for k in sorted(inspection):
                    env.get("_writeln")(env.get("stdout"), f"{k} = {format_debug(inspection[k])}")
            except GeniaQuietBrokenPipe:
                return
            except Exception as e:  # noqa: BLE001 - a failed :env must not end the session (#1418)
                _emit_error(env, f"Error: {e}")
            continue
        buf += line + "\n"
        if not is_complete(buf):
            continue
        source = buf
        buf = ""
        if not source.strip():
            continue
        try:
            result = run_source(source, env)
            if result is not None:
                _emit_result(env, result)
        except GeniaQuietBrokenPipe:
            return
        except Exception as e:  # noqa: BLE001
            _emit_error(env, f"Error: {e}")


def run_debug_stdio(
    program_path: str,
    *,
    command_stream: Any = None,
    event_stream: Any = None,
    error_stream: Any = None,
) -> int:
    """Run `program_path` under the stdio debugger and return the exit status.

    The runtime scope owns the debug hooks and output callbacks; the program is
    evaluated in the registered entry scope. Streams default to the process
    streams. Failures are reported through the session on `error_stream`.
    """
    from .debug_controller import StdioDebugSession

    command_stream = command_stream or sys.stdin
    event_stream = event_stream or sys.stdout
    error_stream = error_stream or sys.stderr
    resolved_path = str(Path(program_path).resolve())
    source = Path(program_path).read_text(encoding="utf-8")
    session = StdioDebugSession(command_stream, event_stream, filename=resolved_path)
    env = make_program_env(
        debug_hooks=session,
        debug_mode=True,
        output_handler=session.emit_stdout_output,
        stderr_stream=error_stream,
    )
    session.ensure_root_frame(env)
    return session.run(lambda: run_source(source, env, filename=resolved_path, debug_hooks=session, debug_mode=True), error_stream=error_stream)


@dataclass
class ExecutionMode:
    """The CLI mode `_main` selected, with its source, program path, arguments and error options."""

    kind: str
    source: str | None = None
    program_path: str | None = None
    script_args: list[str] = field(default_factory=list)
    # R33 (C§7.1, C§8): how file, -c and -p modes report errors.
    error_format: str = "human"
    related_limit: int = 16


# --- R33 diagnostic CLI options and usage errors (design §6) ---------------------------------

_DIAGNOSTIC_OPTIONS = ("--error-format", "--diagnostic-related-limit")
_RELATED_LIMIT_MAX = 256
_EXCLUDED_MODE_LABELS = {"repl": "the REPL", "test": "--test", "debug_stdio": "--debug-stdio"}


class _UsageError(Exception):
    """A usage error caught from argparse instead of exiting, so it can be reported as JSON."""

    def __init__(self, parser: argparse.ArgumentParser, message: str):
        """Record the parser whose usage line is printed and argparse's message."""
        super().__init__(message)
        self.parser = parser
        self.message = message


class _GeniaArgumentParser(argparse.ArgumentParser):
    """The main CLI parser: `error` raises `_UsageError` instead of printing and exiting."""

    def error(self, message: str):  # type: ignore[override]
        """Raise the usage error for `_main` to report in the selected format."""
        raise _UsageError(self, message)


def _report_usage_error(error: _UsageError, *, json_mode: bool) -> None:
    """Report a usage error (C§4.6) and exit 2: argparse's own bytes, or one JSON line."""
    if json_mode:
        line = diagnostics.render_json(
            diagnostics.make("genia.cli.usage", f"error: {error.message}", {}))
        try:
            diagnostics.write_json_line(sys.stderr, line, at_line_start=True)
        except BrokenPipeError:
            pass
        raise SystemExit(2)
    # argparse's own `error` body, so the bytes match whatever this Python's argparse prints.
    argparse.ArgumentParser.error(error.parser, error.message)


def _diagnostic_option_name(argument: str) -> str | None:
    """The diagnostic option `argument` spells exactly (`--x` or `--x=value`), or None."""
    for name in _DIAGNOSTIC_OPTIONS:
        if argument == name or argument.startswith(name + "="):
            return name
    return None


def _reject_diagnostic_options(subcommand: str, arguments: list[str]) -> None:
    """`serve` and `test` never accept the diagnostic options: a human usage error (P4, R8)."""
    for argument in arguments:
        name = _diagnostic_option_name(argument)
        if name is not None:
            parser = argparse.ArgumentParser(prog=f"genia {subcommand}")
            parser.add_argument("file")
            parser.error(f"{name} cannot be used with genia {subcommand}")


def _check_diagnostic_options(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    """Check the final option values (design §6.1, steps 1-2) and return the related limit."""
    error_format = args.error_format
    if error_format is not None and error_format not in ("human", "json"):
        raise _UsageError(
            parser,
            f"argument --error-format: invalid choice: '{error_format}' (choose from human, json)",
        )
    limit = args.diagnostic_related_limit
    if limit is None:
        return 16
    # Leading zeroes are stripped and the length bounded before int(), which refuses very
    # long digit strings (CPython's conversion limit).
    digits = limit.lstrip("0") or "0"
    if (re.fullmatch(r"[0-9]+", limit) is None or len(digits) > len(str(_RELATED_LIMIT_MAX))
            or int(digits) > _RELATED_LIMIT_MAX):
        raise _UsageError(
            parser,
            f"argument --diagnostic-related-limit: invalid value: '{limit}' "
            f"(expected an integer from 0 to {_RELATED_LIMIT_MAX})",
        )
    return int(digits)


def _check_mode_accepts_diagnostic_options(
    mode: "ExecutionMode", args: argparse.Namespace, parser: argparse.ArgumentParser
) -> None:
    """P4 (design §6.1, step 3): the REPL, --test and --debug-stdio reject both options."""
    label = _EXCLUDED_MODE_LABELS.get(mode.kind)
    if label is None:
        return
    for name, value in (("--error-format", args.error_format),
                        ("--diagnostic-related-limit", args.diagnostic_related_limit)):
        if value is not None:
            raise _UsageError(parser, f"{name} cannot be used with {label}")


def _report_error(env: "Env", exc: BaseException, mode: "ExecutionMode", *,
                  reword: Optional[Callable[[str], tuple[str, tuple[str, ...]]]] = None) -> None:
    """Report a program error from file, -c or -p mode in the selected format (design §6.3).

    The record is built once against the run's source units, so the exception is rendered
    once (A7). `reword`, when given, turns the record's message into the mode's own message
    and `help` lines (the `-p` guidance, R5).
    """
    from dataclasses import replace

    diag = diagnostics.build(exc, units=env.source_units(), related_limit=mode.related_limit)
    if reword is not None:
        message, help_lines = reword(diag.message)
        diag = replace(diag, message=message, help=tuple(help_lines))
    if mode.error_format != "json":
        _emit_error(env, "\n".join(diagnostics.render_human(diag)))
        return
    line = diagnostics.render_json(diag)
    sink = env.runtime_scope().values.get("stderr")
    if isinstance(sink, GeniaOutputSink):
        sink.write_diagnostic_line(line)
        return
    try:
        diagnostics.write_json_line(sys.stderr, line, at_line_start=True)
    except BrokenPipeError:
        return


def _select_execution_mode(
    args: argparse.Namespace,
    remaining_args: list[str],
    *,
    explicit_terminator_used: bool,
    terminator_index: int | None,
    parser: argparse.ArgumentParser,
) -> ExecutionMode:
    if (
        args.command is None
        and args.pipe is None
        and getattr(args, "test", None) is None
        and remaining_args
        and remaining_args[0].startswith("-")
    ):
        if not explicit_terminator_used and terminator_index is None:
            parser.error(
                "expected a source file path when not using -c/--command or -p/--pipe; "
                f"got option-like argument '{remaining_args[0]}'"
            )

    program_path: Optional[str] = None
    script_args: list[str] = []
    if args.command is not None or args.pipe is not None or getattr(args, "test", None) is not None:
        script_args = remaining_args
    elif remaining_args:
        program_path = remaining_args[0]
        script_args = remaining_args[1:]

    if args.debug_stdio:
        if getattr(args, "test", None) is not None:
            parser.error("--debug-stdio cannot be used with --test")
        if args.command is not None:
            parser.error("--debug-stdio cannot be used with --command")
        if args.pipe is not None:
            parser.error("--debug-stdio cannot be used with --pipe")
        if program_path is None:
            parser.error("--debug-stdio requires a program path")
        if script_args:
            parser.error("--debug-stdio accepts exactly one program path")
        if not Path(program_path).is_file():
            parser.error(f"--debug-stdio program path not found: {program_path}")
        return ExecutionMode(kind="debug_stdio", program_path=program_path)

    if getattr(args, "test", None) is not None:
        if remaining_args:
            parser.error("--test accepts exactly one program path")
        if not Path(args.test).is_file():
            parser.error(f"--test program path not found: {args.test}")
        return ExecutionMode(kind="test", program_path=args.test)

    if args.pipe is not None:
        return ExecutionMode(kind="pipe", source=args.pipe, script_args=script_args)
    if args.command is not None:
        return ExecutionMode(kind="command", source=args.command, script_args=script_args)
    if program_path is not None:
        return ExecutionMode(kind="file", program_path=program_path, script_args=script_args)
    return ExecutionMode(kind="repl")


def _resolve_program_result(run_result: Any, env: Env) -> Any:
    """Dispatch entry main/1 before main/0, preserving the source result if absent or not eligible."""
    env = env.entry_scope()
    owner = env.binding_owner("main")
    main_group = owner.values.get("main") if owner is not None else None
    if not isinstance(main_group, GeniaFunctionGroup) or not main_group.is_simple:
        # Entry selection runs `main` only when the whole group is plain identifier-header
        # clauses with distinct required arities; no pattern or guard is ever evaluated here.
        return run_result
    main_with_args = main_group.get(1)
    if main_with_args is not None:
        with _publication_barrier():
            cli_args = env.get("argv")()
            return _normalize_absence(main_with_args(cli_args))
    main_without_args = main_group.get(0)
    if main_without_args is not None:
        with _publication_barrier():
            return _normalize_absence(main_without_args())
    return run_result


def _activate_serve_application(config: Any, handler: Any, serve_http: Any) -> Any:
    return serve_http(config, handler)


def _format_serve_diagnostic(diagnostic: Any) -> str:
    location = getattr(diagnostic, "source_location", None)
    prefix = f"{location}: " if location is not None else ""
    return f"{prefix}{diagnostic.reason}"


def _run_serve_file(program_path: str) -> int:
    """Evaluate the file and discover descriptors in its P1 entry owner.

    Activate one assembled server without dispatching main; report startup or
    lifecycle failure as exit status 1. Entry still aliases root during P1.
    """
    from .server_config_binding import (
        discover_entry_file_server_config_binding,
    )
    from .server_cors_binding import bind_cors, discover_entry_file_cors_binding
    from .server_lifecycle import run_server_lifecycle
    from .server_route_binding import (
        assemble_route_handler,
        discover_entry_file_route_bindings,
    )

    resolved_path = str(Path(program_path).resolve())
    env = make_program_env()
    try:
        source = Path(program_path).read_text(encoding="utf-8")
        tokens = lex(source)
        ast_nodes = Parser(tokens, source=source, filename=resolved_path).parse_program()
        ir_nodes = optimize_program(lower_program(ast_nodes), debug=False)
        assert_portable_core_ir(ir_nodes)
        Evaluator(env).eval_program(ir_nodes)

        entry_env = env.entry_scope()
        server_result = discover_entry_file_server_config_binding(
            ir_nodes,
            entry_env,
            entry_source_identity=resolved_path,
        )
        route_result = discover_entry_file_route_bindings(
            ir_nodes,
            entry_env,
            entry_source_identity=resolved_path,
        )
        diagnostics = list(server_result.diagnostics)
        cors_result = None
        if server_result.binding is not None:
            cors_result = discover_entry_file_cors_binding(
                ir_nodes,
                entry_env,
                entry_source_identity=resolved_path,
                server_declaration_name=server_result.binding.declaration_name,
                server_source_index=server_result.binding.source_index,
            )
            diagnostics.extend(cors_result.diagnostics)
        diagnostics.extend(route_result.diagnostics)
        if diagnostics:
            reasons = "; ".join(_format_serve_diagnostic(item) for item in diagnostics)
            raise RuntimeError(reasons)

        web = env.get("web")
        handler = assemble_route_handler(
            route_result,
            route=web.get_export("route"),
            route_request=web.get_export("route_request"),
        )
        assert cors_result is not None
        handler = bind_cors(
            cors_result,
            handler,
            cors=web.get_export("cors"),
        )
        assert server_result.binding is not None
        serve_http = web.get_export("serve_http")
        lifecycle_result = run_server_lifecycle(
            {"config": server_result.binding.config, "handler": handler},
            [],
            activate=lambda application: _activate_serve_application(
                application["config"], application["handler"], serve_http
            ),
            request=lambda _owned, _request: None,
            close=lambda completed_server: completed_server,
        )
        if lifecycle_result.get("status") == "error":
            failure = lifecycle_result.get("primary_failure")
            reason = failure.get("reason")
            phase = failure.get("phase")
            scope = failure.get("scope")
            _emit_error(env, f"Error: serve {phase}/{scope}: {reason}")
            return 1
        return 0
    except GeniaQuietBrokenPipe:
        return 0
    except Exception as error:  # noqa: BLE001
        _emit_error(env, f"Error: serve startup/server: {error}")
        return 1


def _run_execution_mode(mode: ExecutionMode) -> int:
    """Run one selected CLI execution mode and return the process exit status.

    Program-evaluating modes (pipe, command, file) evaluate in a registered entry
    scope built by `make_program_env`; debug, test, serve and REPL modes delegate
    to their own drivers. Evaluation errors are reported on the runtime stderr
    sink and yield status 1; a quiet broken pipe yields 0.
    """
    if mode.kind == "debug_stdio":
        assert mode.program_path is not None
        return run_debug_stdio(mode.program_path)

    if mode.kind == "test":
        assert mode.program_path is not None
        from .test_cli import run_native_tests_from_file

        return run_native_tests_from_file(mode.program_path)

    if mode.kind == "serve":
        assert mode.program_path is not None
        return _run_serve_file(mode.program_path)

    if mode.kind == "pipe":
        assert mode.source is not None
        env = make_program_env(cli_args=mode.script_args)
        try:
            units = env.source_units()
            units.register_text("<pipe>", mode.source, display="<pipe>", user=True)
            wrapped_source = _wrap_pipe_mode_expr(mode.source, units)
            units.register_text(
                "<pipe>", mode.source, display="<pipe>", user=True, shift=len(_PIPE_PREFIX))
            run_source(wrapped_source, env, filename="<pipe>")
            return 0
        except GeniaQuietBrokenPipe:
            return 0
        except Exception as e:  # noqa: BLE001
            stage_expr = mode.source
            _report_error(
                env, e, mode,
                reword=lambda message: _split_pipe_mode_message(
                    message, _format_pipe_mode_message(message, stage_expr=stage_expr)),
            )
            return 1

    if mode.kind == "command":
        assert mode.source is not None
        env = make_program_env(cli_args=mode.script_args)
        try:
            env.source_units().register_text("<command>", mode.source, display="<command>", user=True)
            run_result = run_source(mode.source, env, filename="<command>")
            result = _resolve_program_result(run_result, env)
            if result is not None and not _is_nil_none(result):
                _emit_result(env, result)
            return 0
        except GeniaQuietBrokenPipe:
            return 0
        except Exception as e:  # noqa: BLE001
            _report_error(env, e, mode)
            return 1

    if mode.kind == "file":
        assert mode.program_path is not None
        env = make_program_env(cli_args=mode.script_args)
        try:
            source, key = _read_entry_source(env, mode.program_path)
            run_result = run_source(source, env, filename=key)
            result = _resolve_program_result(run_result, env)
            if result is not None and not _is_nil_none(result):
                _emit_result(env, result)
            return 0
        except GeniaQuietBrokenPipe:
            return 0
        except Exception as e:  # noqa: BLE001
            _report_error(env, e, mode)
            return 1

    if mode.kind == "repl":
        repl()
        return 0

    raise AssertionError(f"unknown execution mode: {mode.kind}")


def _main(argv: Optional[list[str]] = None) -> int:
    """Parse the CLI arguments, report usage errors (exit 2) and run the selected mode."""
    raw_argv = list(argv) if argv is not None else sys.argv[1:]
    if raw_argv and raw_argv[0] == "serve":
        _reject_diagnostic_options("serve", raw_argv[1:])
        parser = argparse.ArgumentParser(prog="genia serve")
        parser.add_argument("file")
        if len(raw_argv) != 2:
            parser.error("genia serve accepts exactly one file path")
        if not Path(raw_argv[1]).is_file():
            parser.error(f"genia serve program path not found: {raw_argv[1]}")
        return _run_execution_mode(
            ExecutionMode(kind="serve", program_path=raw_argv[1])
        )
    if raw_argv and raw_argv[0] == "test":
        _reject_diagnostic_options("test", raw_argv[1:])
        if len(raw_argv) != 2:
            parser = argparse.ArgumentParser(prog="genia test")
            parser.add_argument("file")
            parser.error("genia test accepts exactly one file path")
        from .test_cli import run_native_tests_from_file

        return run_native_tests_from_file(raw_argv[1])

    terminator_index: int | None = None
    try:
        terminator_index = raw_argv.index("--")
    except ValueError:
        terminator_index = None

    parser = _GeniaArgumentParser(
        prog="genia",
        usage="genia [-h] [-V] [-c COMMAND | -p PIPE] [--debug-stdio]",
        description="Genia CLI: serve, file, command (-c), pipe (-p), test, debug, or REPL mode.",
        epilog=(
            "Modes:\n"
            "  genia serve path/to/file.genia\n"
            "  genia path/to/file.genia [args ...]\n"
            "  genia -c 'source' [args ...]\n"
            "  genia -p 'stage_expr' [args ...]\n"
            "  genia\n\n"
            "Pipe mode wraps as: stdin |> lines |> <stage_expr> |> run\n"
            "Use -- to stop option parsing and pass dash-prefixed literals as args/paths."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("-V", "--version", action="store_true", help="Show Genia version and exit")
    command_group = parser.add_mutually_exclusive_group()
    command_group.add_argument("-c", "--command", help="Execute inline Genia source")
    command_group.add_argument("-p", "--pipe", help="Execute a pipe-mode stage expression")
    command_group.add_argument("--test", help="Run native tests from a Genia source file")
    parser.add_argument("--debug-stdio", action="store_true", help="Run debug adapter over stdio for a program file")
    # R33: no `choices`, so the last occurrence wins and is checked once afterwards (R8).
    parser.add_argument("--error-format", default=None, metavar="{human,json}",
                        help="Report file, -c and -p errors as human text (default) or JSON lines")
    parser.add_argument("--diagnostic-related-limit", default=None, metavar="N",
                        help="List at most N related failures in JSON diagnostics (0-256, default 16)")
    args = argparse.Namespace()
    try:
        args, remaining_args = parser.parse_known_args(raw_argv, namespace=args)
        related_limit = _check_diagnostic_options(args, parser)
    except _UsageError as error:
        # The format is what the parser had accepted when it stopped (R8); a bad value is human.
        _report_usage_error(error, json_mode=getattr(args, "error_format", None) == "json")
        raise AssertionError("unreachable") from None
    if getattr(args, "version", False):
        import importlib.metadata
        try:
            version = importlib.metadata.version("genia")
        except Exception:
            version = "unknown"
        print(f"genia {version}")
        return 0
    explicit_terminator_used = False
    if remaining_args and remaining_args[0] == "--":
        explicit_terminator_used = True
        remaining_args = remaining_args[1:]

    try:
        mode = _select_execution_mode(
            args,
            remaining_args,
            explicit_terminator_used=explicit_terminator_used,
            terminator_index=terminator_index,
            parser=parser,
        )
        _check_mode_accepts_diagnostic_options(mode, args, parser)
    except _UsageError as error:
        _report_usage_error(error, json_mode=args.error_format == "json")
        raise AssertionError("unreachable") from None
    mode.error_format = args.error_format or "human"
    mode.related_limit = related_limit
    return _run_execution_mode(mode)


if __name__ == "__main__":
    raise SystemExit(_main())
