"""Builtin environment registration for Genia.

Issue #217: make_global_env() and all its inner closure helpers.
Registers ~75 builtins and ~190 prelude autoloads.
"""
from __future__ import annotations

import contextvars
import json
import math
import os
import io
import re
import shutil
import sys
import random
import time
import uuid
import zipfile
from collections import deque
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qsl, urlsplit
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, Mapping, Optional


_JSON_SAFE_INTEGER = 9_007_199_254_740_991
_JSON_MAX_NESTING = 128


def _read_dotenv_snapshot(path: str) -> bytes:
    return Path(path).read_bytes()


class _JsonBoundaryFailure(Exception):
    def __init__(self, reason: str, **context: Any):
        super().__init__(reason)
        self.reason = reason
        self.context = context

if __package__ in (None, ""):
    _src_root = Path(__file__).resolve().parents[1]
    if str(_src_root) not in sys.path:
        sys.path.insert(0, str(_src_root))
    from genia.host_bridge import (
        _mark_handles_none,
        _mark_handles_some,
    )
    from genia.configuration import (
        construct_config_view,
        construct_provider,
        construct_secret_view,
        contains_protected,
        contains_declassification_authority,
        declassify,
        get_configuration,
        get_secret_configuration,
        normalize_config_args,
        protect_secret_default,
        reject_protected,
        reject_declassification_authority,
    )
    from genia.lifecycle_runtime import (
        lookup_lifecycle_context,
        require_lifecycle_result,
        run_lifecycle_child,
        run_lifecycle_element,
        run_lifecycle_scope,
    )
    from genia.http_operation import construct_http_operation
    from genia.http_client import perform_http_send
    from genia.http_annotation_binding import perform_send_annotated
    from genia.process_execution import perform_process_execution
    from genia.model import construct_model
    from genia.retrieval import assemble_grounded_answer, assemble_grounded_context, construct_chunks, construct_embed, construct_index, construct_rerank, construct_retrieve
    from genia.evaluator import Evaluator, GeniaPromise, GeniaMetaEnv, _syntax_tagged_list, _syntax_pair_nth
    from genia.closed_publication import _publication_barrier
    from genia.callable import (
        DebugHooks,
        NOOP_DEBUG_HOOKS,
        GeniaFunction,
        GeniaFunctionGroup, GeniaClosedFunction,
        GeniaLinkedOpenFunction,
        GeniaOpenFunction,
        _is_ordinary_callee,
    )
    from genia.environment import Env
    from genia.utf8 import (
        format_debug,
        format_display,
        utf8_byte_length,
    )
    from genia._format_engine import (
        apply_format_spec,
        parse_format_template,
        render_format_value,
        resolve_format_placeholder,
        TemplateLiteral,
    )
    from genia.docstrings import render_markdown_docstring
    from genia.host_builtin_docs import host_builtin_docs
    from genia.cors_policy import resolve_cors_policy
    from genia.lexer import SourceSpan
    from genia.pattern_match import (
        IrPatBind,
        IrPatGlob,
        IrPatList,
        IrPatLiteral,
        IrPatMap,
        IrPatNone,
        IrPatRest,
        IrPatSome,
        IrPatTuple,
        IrPatWildcard,
        IrPattern,
        compile_glob_pattern,
    )
    from genia.sheet import (
        collect_sheet_records,
        make_sheet,
        render_sheet_csv,
        row_get_value,
        sheet_columns,
        sheet_derive,
        sheet_inner_join,
        sheet_records,
        sheet_column,
        sheet_with_column,
        sheet_rows,
        sheet_sort_rows,
        sheet_select,
        sheet_shape,
        sheet_where,
    )
    from genia.equality import genia_equal
    from genia.numeric_runtime import (
        GeniaDecimal,
        GeniaRational,
        NumericResourceLimitError,
        exact as _numeric_exact,
        check_integer_text,
        format_integer,
        float64_finite_canonical_text,
        rational_from_integers,
        rational_terminating_decimal,
        stable_json_decimal,
        to_float64,
    )
    from genia.test_kernel import NativeTestFailure
    from genia.values import (
        OPTION_NONE,
        _RNG_INCREMENT,
        _RNG_MODULUS,
        _RNG_MULTIPLIER,
        _UNSET,
        _is_nil_none,
        _runtime_type_name,
        _stage_cell_action,
        GeniaBytes,
        GeniaCell,
        GeniaConfigProvider,
        GeniaFlow,
        GeniaFormat,
        GeniaOptionErr,
        GeniaMap,
        GeniaOptionNone,
        GeniaOptionSome,
        GeniaOutputSink,
        GeniaPair,
        GeniaProcess,
        GeniaProtected,
        GeniaRepresented,
        GeniaRef,
        GeniaRng,
        GeniaStdinSource,
        GeniaSymbol,
        GeniaZipEntry,
        is_none,
        make_none,
        symbol,
        truthy,
    )
else:
    from .host_bridge import (
        _mark_handles_none,
        _mark_handles_some,
    )
    from .configuration import (
        construct_config_view,
        construct_provider,
        construct_secret_view,
        contains_protected,
        contains_declassification_authority,
        declassify,
        get_configuration,
        get_secret_configuration,
        normalize_config_args,
        protect_secret_default,
        reject_protected,
        reject_declassification_authority,
    )
    from .lifecycle_runtime import (
        lookup_lifecycle_context,
        require_lifecycle_result,
        run_lifecycle_child,
        run_lifecycle_element,
        run_lifecycle_scope,
    )
    from .http_operation import construct_http_operation
    from .http_client import perform_http_send
    from .http_annotation_binding import perform_send_annotated
    from .process_execution import perform_process_execution
    from .model import construct_model
    from .retrieval import assemble_grounded_answer, assemble_grounded_context, construct_chunks, construct_embed, construct_index, construct_rerank, construct_retrieve
    from .evaluator import Evaluator, GeniaPromise, GeniaMetaEnv, _syntax_tagged_list, _syntax_pair_nth
    from .closed_publication import _publication_barrier
    from .callable import (
        DebugHooks,
        NOOP_DEBUG_HOOKS,
        GeniaFunction,
        GeniaFunctionGroup, GeniaClosedFunction,
        GeniaLinkedOpenFunction,
        GeniaOpenFunction,
        _is_ordinary_callee,
    )
    from .environment import Env
    from .utf8 import (
        format_debug,
        format_display,
        utf8_byte_length,
    )
    from ._format_engine import (
        apply_format_spec,
        parse_format_template,
        render_format_value,
        resolve_format_placeholder,
        TemplateLiteral,
    )
    from .docstrings import render_markdown_docstring
    from .host_builtin_docs import host_builtin_docs
    from .cors_policy import resolve_cors_policy
    from .lexer import SourceSpan
    from .pattern_match import (
        IrPatBind,
        IrPatGlob,
        IrPatList,
        IrPatLiteral,
        IrPatMap,
        IrPatNone,
        IrPatRest,
        IrPatSome,
        IrPatTuple,
        IrPatWildcard,
        IrPattern,
        compile_glob_pattern,
    )
    from .sheet import (
        collect_sheet_records,
        make_sheet,
        render_sheet_csv,
        row_get_value,
        sheet_columns,
        sheet_derive,
        sheet_inner_join,
        sheet_records,
        sheet_column,
        sheet_with_column,
        sheet_rows,
        sheet_sort_rows,
        sheet_select,
        sheet_shape,
        sheet_where,
    )
    from .equality import genia_equal
    from .numeric_runtime import (
        GeniaDecimal,
        GeniaRational,
        NumericResourceLimitError,
        exact as _numeric_exact,
        check_integer_text,
        format_integer,
        float64_finite_canonical_text,
        rational_from_integers,
        rational_terminating_decimal,
        stable_json_decimal,
        to_float64,
    )
    from .test_kernel import NativeTestFailure
    from .values import (
        OPTION_NONE,
        _RNG_INCREMENT,
        _RNG_MODULUS,
        _RNG_MULTIPLIER,
        _UNSET,
        _is_nil_none,
        _runtime_type_name,
        _stage_cell_action,
        GeniaBytes,
        GeniaCell,
        GeniaConfigProvider,
        GeniaFlow,
        GeniaFormat,
        GeniaOptionErr,
        GeniaMap,
        GeniaOptionNone,
        GeniaOptionSome,
        GeniaOutputSink,
        GeniaPair,
        GeniaProcess,
        GeniaProtected,
        GeniaRepresented,
        GeniaRef,
        GeniaRng,
        GeniaStdinSource,
        GeniaSymbol,
        GeniaZipEntry,
        is_none,
        make_none,
        symbol,
        truthy,
    )


def make_global_env(
    stdin_data: Optional[list[str]] = None,
    stdin_provider: Optional[Callable[[], Iterable[str]]] = None,
    cli_args: Optional[list[str]] = None,
    debug_hooks: DebugHooks | None = None,
    debug_mode: bool = False,
    stdout_stream: Any = None,
    stderr_stream: Any = None,
    output_handler: Optional[Callable[[str], None]] = None,
    stdin_keys_provider: Optional[Callable[[], Iterable[str]]] = None,
    environment_snapshot_provider: Optional[Callable[[], Mapping[str, str]]] = os.environ.copy,
    dotenv_snapshot_provider: Optional[Callable[[str], bytes]] = _read_dotenv_snapshot,
) -> Env:
    """Build the Python host's global Genia environment and builtin table."""

    env = Env()
    env.debug_hooks = debug_hooks or NOOP_DEBUG_HOOKS
    env.debug_mode = debug_mode

    stdout_sink = GeniaOutputSink(
        "stdout",
        stream=stdout_stream if stdout_stream is not None else sys.stdout,
        writer=output_handler,
    )
    stderr_sink = GeniaOutputSink(
        "stderr",
        stream=stderr_stream if stderr_stream is not None else sys.stderr,
        swallow_broken_pipe=True,
    )

    def _ensure_sink(value: Any, name: str) -> GeniaOutputSink:
        if not isinstance(value, GeniaOutputSink):
            raise TypeError(f"{name} expected a sink")
        return value

    def _ensure_meta_env(value: Any, name: str) -> GeniaMetaEnv:
        if not isinstance(value, GeniaMetaEnv):
            raise TypeError(f"{name} expected a metacircular environment")
        return value

    def _meta_symbol_name(value: Any, name: str) -> str:
        if isinstance(value, GeniaSymbol):
            return value.name
        if isinstance(value, str):
            return value
        raise TypeError(f"{name} expected a symbol or string name")

    def _meta_operator_add(left: Any, right: Any) -> Any:
        return left + right

    def _meta_operator_sub(*args: Any) -> Any:
        if len(args) == 1:
            return -args[0]
        if len(args) == 2:
            return args[0] - args[1]
        raise TypeError(f"- expected 1 or 2 args, got {len(args)}")

    def _meta_operator_mul(left: Any, right: Any) -> Any:
        return left * right

    def _meta_operator_div(left: Any, right: Any) -> Any:
        return left / right

    def _meta_operator_mod(left: Any, right: Any) -> Any:
        return left % right

    def _meta_operator_lt(left: Any, right: Any) -> Any:
        return left < right

    def _meta_operator_le(left: Any, right: Any) -> Any:
        return left <= right

    def _meta_operator_gt(left: Any, right: Any) -> Any:
        return left > right

    def _meta_operator_ge(left: Any, right: Any) -> Any:
        return left >= right

    # R18 (#794): the meta-circular evaluator's `==` and `!=` denote the same
    # relation as the language's own, so an expression evaluated through the
    # meta-evaluator agrees with the same expression evaluated directly. The
    # relational and arithmetic meta-operators are deliberately unchanged: R18
    # defines no ordering.
    def _meta_operator_eq(left: Any, right: Any) -> Any:
        return genia_equal(left, right)

    def _meta_operator_ne(left: Any, right: Any) -> Any:
        return not genia_equal(left, right)

    def _meta_operator_not(value: Any) -> Any:
        return not value

    def _make_meta_env() -> GeniaMetaEnv:
        """Return a fresh metacircular scope over the root, without internal access."""
        base = Env(env, rebind_parent=False, internal_access=False)
        for name, operator in {
            "+": _meta_operator_add,
            "-": _meta_operator_sub,
            "*": _meta_operator_mul,
            "/": _meta_operator_div,
            "%": _meta_operator_mod,
            "<": _meta_operator_lt,
            "<=": _meta_operator_le,
            ">": _meta_operator_gt,
            ">=": _meta_operator_ge,
            "==": _meta_operator_eq,
            "!=": _meta_operator_ne,
            "!": _meta_operator_not,
        }.items():
            base.set(name, operator, assignable=False)
        return GeniaMetaEnv(base)

    def _sink_write_display(sink: GeniaOutputSink, value: Any, *, newline: bool) -> Any:
        reject_declassification_authority(value, "output")
        reject_protected(value, "output")
        text = format_display(value)
        if newline:
            text += "\n"
        sink.write_text(text)
        return value

    def write_fn(sink_value: Any, value: Any) -> Any:
        sink = _ensure_sink(sink_value, "write")
        return _sink_write_display(sink, value, newline=False)

    def writeln_fn(sink_value: Any, value: Any) -> Any:
        sink = _ensure_sink(sink_value, "writeln")
        return _sink_write_display(sink, value, newline=True)

    def flush_fn(sink_value: Any) -> None:
        sink = _ensure_sink(sink_value, "flush")
        sink.flush()
        return None

    def _enable_virtual_terminal_processing_if_needed(sink: GeniaOutputSink) -> None:
        """Enable ANSI escape handling for Windows console sinks when possible."""

        if os.name != "nt":
            return
        stream = getattr(sink, "_stream", None)
        if stream is None or not hasattr(stream, "isatty") or not stream.isatty():
            return
        fileno_fn = getattr(stream, "fileno", None)
        if not callable(fileno_fn):
            return
        try:
            fileno = fileno_fn()
        except (OSError, io.UnsupportedOperation, ValueError):
            return
        std_handle_map = {1: -11, 2: -12}
        std_handle = std_handle_map.get(fileno)
        if std_handle is None:
            return
        try:
            import ctypes

            kernel32 = ctypes.windll.kernel32
            handle = kernel32.GetStdHandle(std_handle)
            if handle in (0, -1):
                return
            mode = ctypes.c_uint32()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)) == 0:
                return
            enable_virtual_terminal_processing = 0x0004
            if mode.value & enable_virtual_terminal_processing:
                return
            kernel32.SetConsoleMode(handle, mode.value | enable_virtual_terminal_processing)
        except Exception:
            return

    def _ensure_positive_int(value: Any, name: str) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{name} expected an integer, received {_runtime_type_name(value)}")
        if value < 1:
            raise ValueError(f"{name} expected a positive integer")
        return value

    def clear_screen_fn() -> None:
        _enable_virtual_terminal_processing_if_needed(stdout_sink)
        stdout_sink.write_text("\x1b[2J\x1b[H")
        stdout_sink.flush()
        return None

    def move_cursor_fn(x_value: Any, y_value: Any) -> None:
        """Move the terminal cursor to 1-based column `x` and row `y`; both must be positive Integers."""
        x = _ensure_positive_int(x_value, "move_cursor")
        y = _ensure_positive_int(y_value, "move_cursor")
        _enable_virtual_terminal_processing_if_needed(stdout_sink)
        stdout_sink.write_text(f"\x1b[{format_integer(y)};{format_integer(x)}H")
        return None

    def render_grid_fn(grid_value: Any) -> Any:
        reject_protected(grid_value, "render-grid")
        if not isinstance(grid_value, list):
            raise TypeError(f"render_grid expected a list, received {_runtime_type_name(grid_value)}")
        lines: list[str] = []
        for index, row in enumerate(grid_value):
            if isinstance(row, str):
                lines.append(row)
                continue
            if isinstance(row, list):
                lines.append("".join(format_display(cell) for cell in row))
                continue
            raise TypeError(
                "render_grid expected each row to be a string or list, "
                f"row {index} was {_runtime_type_name(row)}"
            )
        stdout_sink.write_text("\n".join(lines))
        return grid_value

    def meta_empty_env_fn() -> GeniaMetaEnv:
        return _make_meta_env()

    def meta_lookup_fn(meta_env_value: Any, name_value: Any) -> Any:
        meta_env = _ensure_meta_env(meta_env_value, "lookup")
        return meta_env.lookup(_meta_symbol_name(name_value, "lookup"))

    def meta_define_fn(meta_env_value: Any, name_value: Any, value: Any) -> GeniaMetaEnv:
        meta_env = _ensure_meta_env(meta_env_value, "define")
        meta_env.define(_meta_symbol_name(name_value, "define"), value)
        return meta_env

    def meta_set_fn(meta_env_value: Any, name_value: Any, value: Any) -> Any:
        meta_env = _ensure_meta_env(meta_env_value, "set")
        return meta_env.assign(_meta_symbol_name(name_value, "set"), value)

    def meta_extend_fn(meta_env_value: Any, params: Any, args: Any) -> GeniaMetaEnv:
        meta_env = _ensure_meta_env(meta_env_value, "extend")
        if not isinstance(args, list):
            raise TypeError("extend expected a list of argument values")
        return meta_env.extend(params, args)

    def meta_host_apply_fn(proc: Any, args: Any) -> Any:
        if not isinstance(args, list):
            raise TypeError("apply expected a list of positional arguments")
        return Evaluator(env, env.debug_hooks, env.debug_mode).invoke_callable(
            proc,
            args,
            tail_position=False,
            callee_node=None,
        )

    def meta_eval_error_fn(expr: Any) -> Any:
        raise RuntimeError(f"metacircular eval does not support expression: {format_debug(expr)}")

    def _meta_lower_quoted_pattern(pattern: Any) -> IrPattern:
        if pattern is None or isinstance(pattern, (bool, int, float, str)):
            return IrPatLiteral(pattern)
        if isinstance(pattern, GeniaOptionNone):
            reason = _meta_lower_quoted_pattern(pattern.reason) if pattern.reason is not None else None
            context = _meta_lower_quoted_pattern(pattern.context) if pattern.context is not None else None
            return IrPatNone(reason, context)
        if isinstance(pattern, GeniaSymbol):
            if pattern.name == "_":
                return IrPatWildcard()
            return IrPatBind(pattern.name)
        if isinstance(pattern, GeniaMap):
            items: list[tuple[str, IrPattern]] = []
            for _, (original_key, original_value) in pattern._entries.items():
                if not isinstance(original_key, str):
                    raise TypeError("metacircular quoted map patterns require string keys")
                items.append((original_key, _meta_lower_quoted_pattern(original_value)))
            return IrPatMap(items)
        if isinstance(pattern, GeniaPair):
            if _syntax_tagged_list(pattern, symbol("rest")):
                if _is_nil_none(pattern.tail):
                    return IrPatRest(None)
                rest_name = _syntax_pair_nth(pattern, 1, "_meta_match_pattern_env")
                if not isinstance(rest_name, GeniaSymbol):
                    raise TypeError("metacircular rest patterns require a symbol name")
                if not _is_nil_none(pattern.tail.tail):
                    raise TypeError("metacircular rest patterns accept at most one symbol name")
                return IrPatRest(rest_name.name)
            if _syntax_tagged_list(pattern, symbol("tuple")):
                items: list[IrPattern] = []
                current = pattern.tail
                while not _is_nil_none(current):
                    if not isinstance(current, GeniaPair):
                        raise TypeError("metacircular tuple patterns must be proper lists")
                    items.append(_meta_lower_quoted_pattern(current.head))
                    current = current.tail
                return IrPatTuple(items)
            if _syntax_tagged_list(pattern, symbol("glob")):
                glob_text = _syntax_pair_nth(pattern, 1, "_meta_match_pattern_env")
                if not isinstance(glob_text, str):
                    raise TypeError("metacircular glob patterns require a string")
                if not _is_nil_none(pattern.tail.tail):
                    raise TypeError("metacircular glob patterns accept exactly one string")
                return IrPatGlob(compile_glob_pattern(glob_text))
            if _syntax_tagged_list(pattern, symbol("some")):
                if _is_nil_none(pattern.tail) or not isinstance(pattern.tail, GeniaPair):
                    raise TypeError("metacircular some patterns require an inner pattern")
                if not _is_nil_none(pattern.tail.tail):
                    raise TypeError("metacircular some patterns accept exactly one inner pattern")
                return IrPatSome(_meta_lower_quoted_pattern(pattern.tail.head))
            items: list[IrPattern] = []
            current = pattern
            while not _is_nil_none(current):
                if not isinstance(current, GeniaPair):
                    raise TypeError("metacircular list patterns must be proper lists")
                items.append(_meta_lower_quoted_pattern(current.head))
                current = current.tail
            return IrPatList(items)
        raise TypeError(f"metacircular quoted match pattern is unsupported: {format_debug(pattern)}")

    def meta_match_pattern_env_fn(meta_env_value: Any, pattern: Any, args: Any) -> Any:
        meta_env = _ensure_meta_env(meta_env_value, "_meta_match_pattern_env")
        if not isinstance(args, list):
            raise TypeError("_meta_match_pattern_env expected a list of argument values")
        bindings = Evaluator(meta_env.env, env.debug_hooks, env.debug_mode).match_pattern(
            _meta_lower_quoted_pattern(pattern),
            tuple(args),
        )
        if bindings is None:
            return OPTION_NONE
        child = Env(meta_env.env)
        for name, value in bindings.items():
            child.set(name, value)
        return GeniaOptionSome(GeniaMetaEnv(child))

    def meta_match_error_fn(expr: Any, args: Any) -> Any:
        raise RuntimeError(
            f"metacircular match failed for {format_debug(expr)} with args {format_debug(args)}"
        )

    def log(*args: Any) -> Any:
        reject_declassification_authority(args, "log")
        reject_protected(args, "log")
        output = " ".join(format_display(arg) for arg in args)
        stderr_sink.write_text(output + "\n")
        return args[-1] if args else None

    def print_fn(*args: Any) -> Any:
        reject_declassification_authority(args, "print")
        reject_protected(args, "print")
        output = " ".join(format_display(arg) for arg in args)
        stdout_sink.write_text(output + "\n")
        return args[-1] if args else None

    def display_fn(value: Any) -> str:
        return format_display(value)

    def debug_repr_fn(value: Any) -> str:
        return format_debug(value)

    def config_provider_fn(sources: Any) -> Any:
        return construct_provider(
            sources, environment_snapshot_provider, dotenv_snapshot_provider
        )

    def config_args_fn(args: Any) -> Any:
        return normalize_config_args(args)

    def _config_standard(
        overrides: Any, args: Any, dotenv_path: Any, required: bool
    ) -> Any:
        if not isinstance(overrides, GeniaMap):
            raise TypeError(
                "config_standard expected an overrides map, "
                f"received {_runtime_type_name(overrides)}"
            )
        for key, value in overrides.items():
            if (
                not isinstance(key, str)
                or key == ""
                or "\0" in key
                or not isinstance(value, str)
            ):
                raise TypeError(
                    "config_standard expected valid string keys and string values "
                    "in overrides"
                )
        if not isinstance(args, list):
            raise TypeError(
                "config_standard expected an argument list of strings, "
                f"received {_runtime_type_name(args)}"
            )
        if any(not isinstance(arg, str) for arg in args):
            raise TypeError("config_standard expected an argument list containing only strings")
        if (
            not isinstance(dotenv_path, str)
            or dotenv_path == ""
            or "\0" in dotenv_path
        ):
            raise TypeError(
                "config_standard expected a non-empty dotenv path string without NUL"
            )

        normalized = normalize_config_args(args)
        if isinstance(normalized, GeniaOptionErr):
            return normalized
        sources = [
            GeniaMap()
            .put("kind", GeniaSymbol("values"))
            .put("values", overrides),
            normalized.value,
            GeniaMap().put("kind", GeniaSymbol("environment")),
            GeniaMap()
            .put("kind", GeniaSymbol("dotenv"))
            .put("path", dotenv_path)
            .put("required", required),
        ]
        return construct_provider(
            sources, environment_snapshot_provider, dotenv_snapshot_provider
        )

    def config_standard_default_fn(overrides: Any, args: Any) -> Any:
        return _config_standard(overrides, args, ".env", False)

    def config_standard_path_fn(overrides: Any, args: Any, dotenv_path: Any) -> Any:
        return _config_standard(overrides, args, dotenv_path, True)

    def config_get_fn(provider: Any, key: Any) -> Any:
        return get_configuration(provider, key)

    def config_get_or_fn(provider: Any, key: Any, default: Any) -> Any:
        result = get_configuration(provider, key)
        if not isinstance(result, GeniaOptionNone) or result.reason != "config-missing":
            return result
        fallback = _invoke_raw_from_builtin(default, [])
        if isinstance(fallback, (GeniaOptionSome, GeniaOptionNone, GeniaOptionErr)):
            return fallback
        return GeniaOptionSome(fallback)

    def config_view_fn(provider: Any, prefix: Any) -> Any:
        return construct_config_view(provider, prefix)

    def secret_get_fn(provider: Any, key: Any, purpose: Any) -> Any:
        return get_secret_configuration(provider, key, purpose)

    def secret_get_or_fn(provider: Any, key: Any, purpose: Any, default: Any) -> Any:
        result = get_secret_configuration(provider, key, purpose)
        if not isinstance(result, GeniaOptionNone) or result.reason != "config-missing":
            return result
        fallback = _invoke_raw_from_builtin(default, [])
        return protect_secret_default(provider, purpose, fallback)

    def secret_view_fn(provider: Any, prefix: Any, purpose: Any) -> Any:
        return construct_secret_view(provider, prefix, purpose)

    def lifecycle_scope_fn(peers: Any, work: Any) -> Any:
        """Run a root lifecycle scope through the shared runtime algorithm."""

        return run_lifecycle_scope(peers, work, _invoke_raw_from_builtin)

    def lifecycle_child_fn(scope_handle: Any, peers: Any, work: Any) -> Any:
        """Run a child lifecycle scope under an active parent handle."""

        return run_lifecycle_child(scope_handle, peers, work, _invoke_raw_from_builtin)

    def lifecycle_context_fn(scope_handle: Any, name: Any) -> Any:
        """Look up lifecycle context by name from a live scope handle."""

        return lookup_lifecycle_context(scope_handle, name)

    def lifecycle_require_fn(result: Any) -> Any:
        """Return a completed scope's value, or fail the enclosing scope."""

        return require_lifecycle_result(result)

    # A direct call must refuse `none` instead of returning it, or a skipped
    # inner scope would look like success.
    lifecycle_require_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]

    def lifecycle_config_fn(provider: Any) -> Any:
        """Build a lifecycle peer that exposes a configuration provider."""

        if not isinstance(provider, GeniaConfigProvider):
            raise TypeError(
                f"lifecycle_config expected a configuration provider, "
                f"received {_runtime_type_name(provider)}"
            )

        def enter(scope_handle: Any) -> Any:
            """Expose the provider as this peer's lifecycle context value."""

            return GeniaOptionSome(provider)

        def exit_(scope_handle: Any, primary_summary: Any) -> Any:
            """Complete configuration peer cleanup without changing failures."""

            return GeniaOptionSome("nil")

        return GeniaMap().put("name", symbol("config")).put("enter", enter).put("exit", exit_)

    def http_operation_fn(
        method: Any, base_url: Any, path: Any, headers: Any, query: Any, body: Any
    ) -> Any:
        return construct_http_operation(method, base_url, path, headers, query, body, json_encode_fn)

    http_operation_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]

    def http_send_fn(operation: Any, authority: Any, timeout_ms: Any) -> Any:
        return perform_http_send(
            operation,
            authority,
            timeout_ms,
            json_encode=json_encode_fn,
            invoke=_invoke_raw_from_builtin,
        )

    http_send_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]

    def execution_process_fn(capability: Any, request: Any) -> Any:
        """Expose the governed process execution boundary as a builtin."""

        return perform_process_execution(capability, request)

    def send_annotated_fn(fn: Any, base_url: Any, authority: Any, timeout_ms: Any) -> Any:
        return perform_send_annotated(
            fn,
            base_url,
            authority,
            timeout_ms,
            json_encode=json_encode_fn,
            invoke=_invoke_raw_from_builtin,
        )

    send_annotated_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]

    def lifecycle_repeat_fn(peers: Any, source: Any, element_work: Any) -> Any:
        """Run element-scoped lifecycle work over a list or lazy Flow source."""

        ensure_seq_compatible_fn("lifecycle_repeat", source)
        if isinstance(source, list):
            return [
                run_lifecycle_element(peers, item, idx, element_work, _invoke_raw_from_builtin)
                for idx, item in enumerate(source, start=1)
            ]

        upstream = source

        def iterator() -> Iterable[Any]:
            """Yield lifecycle results lazily while finalizing the upstream flow."""

            items = iter(upstream.consume())
            idx = 0
            primary_error = False
            try:
                for item in items:
                    idx += 1
                    yield run_lifecycle_element(
                        peers, item, idx, element_work, _invoke_raw_from_builtin
                    )
            except Exception:
                primary_error = True
                raise
            finally:
                if upstream.close_on_early_termination:
                    _finalize_iterable(items, primary_error=primary_error)

        return GeniaFlow(
            iterator,
            label="lifecycle_repeat",
            close_on_early_termination=upstream.close_on_early_termination,
        )

    display_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]
    debug_repr_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]

    def _representation_facet(value: Any, operation: str) -> str:
        if not isinstance(value, str):
            raise TypeError(
                f"{operation} expected a non-empty facet string, "
                f"received {_runtime_type_name(value)}"
            )
        if value == "":
            raise ValueError(f"{operation} expected a non-empty facet string")
        return value

    def represent_fn(facet_value: Any, value: Any) -> GeniaRepresented:
        facet = _representation_facet(facet_value, "represent")
        if facet == "secret":
            raise TypeError('represent cannot use reserved protected facet "secret"')
        return GeniaRepresented(facet, value)

    def representation_match_fn(facet_value: Any, value: Any) -> Any:
        facet = _representation_facet(facet_value, "representation_match")
        if facet == "secret":
            raise TypeError(
                'representation_match cannot use reserved protected facet "secret"'
            )
        if not isinstance(value, GeniaRepresented) or value.facet != facet:
            return make_none("representation-mismatch")
        return GeniaOptionSome(value.value)

    def protected_match_fn(facet_value: Any, value: Any) -> Any:
        facet = _representation_facet(facet_value, "protected_match")
        if facet != "secret":
            raise TypeError('protected_match expected reserved protected facet "secret"')
        if not isinstance(value, GeniaProtected):
            return make_none("representation-mismatch")
        return GeniaOptionSome(value)

    def _template_callable(value: Any) -> bool:
        return Evaluator(env, env.debug_hooks, env.debug_mode).is_matcher_callable(value)

    def refinement_match_fn(predicate: Any, value: Any) -> Any:
        if not _template_callable(predicate):
            raise TypeError(
                "refinement_match expected predicate function, "
                f"received {_runtime_type_name(predicate)}"
            )
        result = _invoke_raw_from_builtin(predicate, [value])
        if not isinstance(result, bool):
            raise TypeError(
                "refinement_match predicate must return bool, "
                f"received {_runtime_type_name(result)}"
            )
        if result:
            return GeniaOptionSome(value)
        return make_none("refinement-mismatch")

    def open_shape_match_fn(fields: Any, value: Any) -> Any:
        if not isinstance(fields, GeniaMap):
            raise TypeError(
                "open_shape_match expected field Templates map, "
                f"received {_runtime_type_name(fields)}"
            )

        for field, template in fields.items():
            if not isinstance(field, str):
                raise TypeError(
                    "open_shape_match expected string field name, "
                    f"received {_runtime_type_name(field)}"
                )
            if not _template_callable(template):
                raise TypeError(
                    f"open_shape_match field {field} expected Template function, "
                    f"received {_runtime_type_name(template)}"
                )

        if not isinstance(value, GeniaMap):
            return make_none("open-shape-mismatch")

        for field, template in fields.items():
            if not value.has(field):
                return make_none(
                    "open-shape-missing-field",
                    GeniaMap().put("field", field),
                )
            result = _invoke_raw_from_builtin(template, [value.get(field)])
            if not isinstance(result, (GeniaOptionSome, GeniaOptionNone, GeniaOptionErr)):
                raise TypeError(
                    f"open_shape_match field {field} Template must return Outcome, "
                    f"received {_runtime_type_name(result)}"
                )
            if isinstance(result, (GeniaOptionNone, GeniaOptionErr)):
                return result

        return GeniaOptionSome(value)

    def exact_shape_match_fn(fields: Any, value: Any) -> Any:
        if not isinstance(fields, GeniaMap):
            raise TypeError(
                "exact_shape_match expected field Templates map, "
                f"received {_runtime_type_name(fields)}"
            )

        for field, template in fields.items():
            if not isinstance(field, str):
                raise TypeError(
                    "exact_shape_match expected string field name, "
                    f"received {_runtime_type_name(field)}"
                )
            if not _template_callable(template):
                raise TypeError(
                    f"exact_shape_match field {field} expected Template function, "
                    f"received {_runtime_type_name(template)}"
                )

        if not isinstance(value, GeniaMap):
            return make_none("exact-shape-mismatch")

        for field, _template in fields.items():
            if not value.has(field):
                return make_none(
                    "exact-shape-missing-field",
                    GeniaMap().put("field", field),
                )

        for field, _field_value in value.items():
            if not fields.has(field):
                return make_none(
                    "exact-shape-extra-field",
                    GeniaMap().put("field", field),
                )

        for field, template in fields.items():
            result = _invoke_raw_from_builtin(template, [value.get(field)])
            if not isinstance(result, (GeniaOptionSome, GeniaOptionNone, GeniaOptionErr)):
                raise TypeError(
                    f"exact_shape_match field {field} Template must return Outcome, "
                    f"received {_runtime_type_name(result)}"
                )
            if isinstance(result, (GeniaOptionNone, GeniaOptionErr)):
                return result

        return GeniaOptionSome(value)

    def _describe_field_template(template: Any) -> Any:
        description = getattr(template, "__genia_template_description__", None)
        if description is None:
            return symbol("opaque")
        return description

    def _validate_shape_fields(fields: Any, operation: str) -> None:
        if not isinstance(fields, GeniaMap):
            raise TypeError(
                f"{operation} expected field Templates map, "
                f"received {_runtime_type_name(fields)}"
            )
        for field, template in fields.items():
            if not isinstance(field, str):
                raise TypeError(
                    f"{operation} expected string field name, "
                    f"received {_runtime_type_name(field)}"
                )
            if not _template_callable(template):
                raise TypeError(
                    f"{operation} field {field} expected Template function, "
                    f"received {_runtime_type_name(template)}"
                )

    def refinement_fn(predicate: Any) -> Any:
        if not _template_callable(predicate):
            raise TypeError(
                "refinement expected predicate function, "
                f"received {_runtime_type_name(predicate)}"
            )

        def template(value: Any) -> Any:
            return refinement_match_fn(predicate, value)

        template.__genia_handles_none__ = True  # type: ignore[attr-defined]
        template.__genia_template_description__ = (  # type: ignore[attr-defined]
            GeniaMap().put("kind", symbol("refinement"))
        )
        return template

    def default_field_fn(default_value: Any, template: Any) -> Any:
        if not _template_callable(template):
            raise TypeError(
                "default_field expected Template function, "
                f"received {_runtime_type_name(template)}"
            )

        def field_template(value: Any) -> Any:
            return _invoke_raw_from_builtin(template, [value])

        field_template.__genia_handles_none__ = True  # type: ignore[attr-defined]
        field_template.__genia_field_default__ = (  # type: ignore[attr-defined]
            default_value,
            template,
        )
        field_template.__genia_template_description__ = (  # type: ignore[attr-defined]
            GeniaMap()
            .put("kind", symbol("field_default"))
            .put("has_default", True)
            .put("template", _describe_field_template(template))
        )
        return field_template

    def _discriminator_string(value: Any) -> bool:
        return isinstance(value, str) and not isinstance(value, GeniaSymbol)

    def alternatives_fn(discriminator_field: Any, branches: Any) -> Any:
        if not _discriminator_string(discriminator_field) or discriminator_field == "":
            raise TypeError(
                "alternatives expected non-empty discriminator field string, "
                f"received {_runtime_type_name(discriminator_field)}"
            )
        if not isinstance(branches, GeniaMap):
            raise TypeError(
                "alternatives expected branches Templates map, "
                f"received {_runtime_type_name(branches)}"
            )
        for tag, branch_template in branches.items():
            if not _discriminator_string(tag) or tag == "":
                raise TypeError(
                    "alternatives expected non-empty string discriminator value, "
                    f"received {_runtime_type_name(tag)}"
                )
            if not _template_callable(branch_template):
                raise TypeError(
                    f"alternatives branch {tag} expected Template function, "
                    f"received {_runtime_type_name(branch_template)}"
                )

        def template(value: Any) -> Any:
            if not isinstance(value, GeniaMap):
                return make_none("alternative-mismatch")
            if not value.has(discriminator_field):
                return make_none(
                    "alternative-missing-discriminator",
                    GeniaMap().put("field", discriminator_field),
                )
            discriminator_value = value.get(discriminator_field)
            if not _discriminator_string(discriminator_value):
                return make_none(
                    "alternative-invalid-discriminator",
                    GeniaMap().put("field", discriminator_field),
                )
            if not branches.has(discriminator_value):
                return make_none(
                    "alternative-unknown-discriminator",
                    GeniaMap()
                    .put("field", discriminator_field)
                    .put("value", discriminator_value),
                )
            branch_template = branches.get(discriminator_value)
            return _invoke_raw_from_builtin(branch_template, [value])

        branch_descriptions = GeniaMap()
        for tag, branch_template in branches.items():
            branch_descriptions = branch_descriptions.put(
                tag, _describe_field_template(branch_template)
            )

        template.__genia_handles_none__ = True  # type: ignore[attr-defined]
        template.__genia_alternatives__ = (  # type: ignore[attr-defined]
            discriminator_field,
            branches,
        )
        template.__genia_template_description__ = (  # type: ignore[attr-defined]
            GeniaMap()
            .put("kind", symbol("alternatives"))
            .put("discriminator", discriminator_field)
            .put("branches", branch_descriptions)
        )
        return template

    _RECURSIVE_TEMPLATE_MAX_DEPTH_CEILING = 100

    def recursive_template_fn(name: Any, build_fn: Any, max_depth: Any) -> Any:
        """Build a bounded self-referential template without recursive host stack growth."""

        if not _discriminator_string(name) or name == "":
            raise TypeError(
                "recursive_template expected non-empty reference name string, "
                f"received {_runtime_type_name(name)}"
            )
        if not _template_callable(build_fn):
            raise TypeError(
                "recursive_template expected callable builder, "
                f"received {_runtime_type_name(build_fn)}"
            )
        if (
            isinstance(max_depth, bool)
            or not isinstance(max_depth, int)
            or max_depth < 1
            or max_depth > _RECURSIVE_TEMPLATE_MAX_DEPTH_CEILING
        ):
            raise TypeError(
                "recursive_template expected a positive integer max_depth of at most "
                f"{_RECURSIVE_TEMPLATE_MAX_DEPTH_CEILING}, "
                f"received {_runtime_type_name(max_depth)}"
            )

        depth_var: contextvars.ContextVar[int] = contextvars.ContextVar(
            f"genia_recursive_template_depth_{name}"
        )
        holder: dict[str, Any] = {}

        def self_ref(value: Any) -> Any:
            # Fallback path only: reached when a self-reference is invoked
            # from outside the iterative walker below (for example, buried
            # inside an opaque Template the walker cannot introspect). Still
            # fully correct and bounded, just not O(1) Python stack in that
            # unusual case, since the recursive_template idiom -- a self
            # reference reachable through alternatives/open_shape/exact_shape
            # composition, as in every documented example -- is handled
            # iteratively by _recursive_template_walk instead of by this
            # function recursing through the Python call stack.
            depth = depth_var.get(0)
            if depth >= max_depth:
                return GeniaOptionErr(
                    "recursive-template-depth-exceeded",
                    GeniaMap().put("limit", max_depth),
                )
            token = depth_var.set(depth + 1)
            try:
                return _invoke_raw_from_builtin(holder["template"], [value])
            finally:
                depth_var.reset(token)

        self_ref.__genia_handles_none__ = True  # type: ignore[attr-defined]

        def _recursive_template_process_field(
            fields_items: list[tuple[Any, Any]],
            index: int,
            original_value: Any,
            is_exact: bool,
        ) -> tuple[str, Any]:
            """Prepare the next recursive-template field step or immediate failure."""

            field, field_template = fields_items[index]
            if original_value.has(field):
                return ("descend", field, field_template, original_value.get(field), False)
            marker = getattr(field_template, "__genia_field_default__", None)
            if marker is None:
                reason = "exact-shape-missing-field" if is_exact else "open-shape-missing-field"
                return ("immediate", make_none(reason, GeniaMap().put("field", field)))
            default_value, inner_template = marker
            return ("descend", field, inner_template, default_value, True)

        def _recursive_template_walk(root_template: Any, root_value: Any) -> Any:
            # Explicit-stack traversal: Python's own call stack stays O(1)
            # regardless of the logical tree depth reached, since alternatives
            # dispatch is a pure tail substitution (no frame pushed) and each
            # shape field's descent pushes one lightweight frame that is
            # popped again before the next field is considered -- frames
            # never accumulate along the self-reference spine.
            stack: list[tuple[Any, ...]] = []
            cur_template = root_template
            cur_value = root_value
            cur_depth = depth_var.get(0)
            pending: Any = None
            have_pending = False

            while True:
                if have_pending:
                    if not stack:
                        return pending
                    (
                        _kind,
                        fields_items,
                        index,
                        original_value,
                        result_map,
                        is_exact,
                        node_depth,
                        field_name,
                        is_default,
                        default_value,
                    ) = stack.pop()
                    outcome = pending
                    have_pending = False
                    if not isinstance(outcome, GeniaOptionSome):
                        pending = outcome
                        have_pending = True
                        continue
                    if is_default:
                        result_map = result_map.put(field_name, default_value)
                    next_index = index + 1
                    if next_index >= len(fields_items):
                        pending = GeniaOptionSome(result_map)
                        have_pending = True
                        continue
                    step = _recursive_template_process_field(
                        fields_items, next_index, original_value, is_exact
                    )
                    if step[0] == "immediate":
                        pending = step[1]
                        have_pending = True
                        continue
                    _, next_field_name, needs_template, needs_value, next_is_default = step
                    stack.append(
                        (
                            "shape_field",
                            fields_items,
                            next_index,
                            original_value,
                            result_map,
                            is_exact,
                            node_depth,
                            next_field_name,
                            next_is_default,
                            needs_value if next_is_default else None,
                        )
                    )
                    cur_template, cur_value, cur_depth = needs_template, needs_value, node_depth
                    continue

                if cur_template is self_ref:
                    if cur_depth >= max_depth:
                        pending = GeniaOptionErr(
                            "recursive-template-depth-exceeded",
                            GeniaMap().put("limit", max_depth),
                        )
                        have_pending = True
                    else:
                        cur_template = holder["template"]
                        cur_depth += 1
                    continue

                alternatives = getattr(cur_template, "__genia_alternatives__", None)
                if alternatives is not None:
                    discriminator_field, branches = alternatives
                    if not isinstance(cur_value, GeniaMap):
                        pending = make_none("alternative-mismatch")
                        have_pending = True
                    elif not cur_value.has(discriminator_field):
                        pending = make_none(
                            "alternative-missing-discriminator",
                            GeniaMap().put("field", discriminator_field),
                        )
                        have_pending = True
                    else:
                        discriminator_value = cur_value.get(discriminator_field)
                        if not _discriminator_string(discriminator_value):
                            pending = make_none(
                                "alternative-invalid-discriminator",
                                GeniaMap().put("field", discriminator_field),
                            )
                            have_pending = True
                        elif not branches.has(discriminator_value):
                            pending = make_none(
                                "alternative-unknown-discriminator",
                                GeniaMap()
                                .put("field", discriminator_field)
                                .put("value", discriminator_value),
                            )
                            have_pending = True
                        else:
                            cur_template = branches.get(discriminator_value)
                    continue

                fields = getattr(cur_template, "__genia_shape_fields__", None)
                if fields is not None:
                    is_exact = getattr(cur_template, "__genia_shape_exact__", False)
                    if not isinstance(cur_value, GeniaMap):
                        pending = make_none(
                            "exact-shape-mismatch" if is_exact else "open-shape-mismatch"
                        )
                        have_pending = True
                        continue
                    fields_items = list(fields.items())
                    if is_exact:
                        missing_field = None
                        for field, field_template in fields_items:
                            if cur_value.has(field):
                                continue
                            if getattr(field_template, "__genia_field_default__", None) is None:
                                missing_field = field
                                break
                        if missing_field is not None:
                            pending = make_none(
                                "exact-shape-missing-field", GeniaMap().put("field", missing_field)
                            )
                            have_pending = True
                            continue
                        extra_field = None
                        for field, _value in cur_value.items():
                            if not fields.has(field):
                                extra_field = field
                                break
                        if extra_field is not None:
                            pending = make_none(
                                "exact-shape-extra-field", GeniaMap().put("field", extra_field)
                            )
                            have_pending = True
                            continue
                    if not fields_items:
                        pending = GeniaOptionSome(cur_value)
                        have_pending = True
                        continue
                    step = _recursive_template_process_field(fields_items, 0, cur_value, is_exact)
                    if step[0] == "immediate":
                        pending = step[1]
                        have_pending = True
                        continue
                    _, field_name, needs_template, needs_value, is_default = step
                    stack.append(
                        (
                            "shape_field",
                            fields_items,
                            0,
                            cur_value,
                            cur_value,
                            is_exact,
                            cur_depth,
                            field_name,
                            is_default,
                            needs_value if is_default else None,
                        )
                    )
                    cur_template, cur_value = needs_template, needs_value
                    continue

                # Leaf/opaque Template: a bare refinement, a default_field
                # wrapping one, an independent recursive_template instance,
                # or any other arbitrary callable. Bounded by construction --
                # it cannot recurse back into this instance's self_ref -- so
                # ordinary invocation is safe. depth_var is kept in sync so
                # that a self-reference hidden behind such an opaque wrapper
                # still resolves correctly through self_ref's own fallback.
                token = depth_var.set(cur_depth)
                try:
                    pending = _invoke_raw_from_builtin(cur_template, [cur_value])
                finally:
                    depth_var.reset(token)
                have_pending = True

        def ref(requested_name: Any) -> Any:
            if not _discriminator_string(requested_name):
                raise TypeError(
                    "recursive_template reference expected string name, "
                    f"received {_runtime_type_name(requested_name)}"
                )
            if requested_name == name:
                return self_ref

            def unresolved(_value: Any) -> Any:
                return GeniaOptionErr(
                    "recursive-template-unresolved-reference",
                    GeniaMap().put("name", requested_name),
                )

            unresolved.__genia_handles_none__ = True  # type: ignore[attr-defined]
            return unresolved

        actual_template = _invoke_raw_from_builtin(build_fn, [ref])
        if not _template_callable(actual_template):
            raise TypeError(
                "recursive_template builder must return a Template, "
                f"received {_runtime_type_name(actual_template)}"
            )
        holder["template"] = actual_template

        def template(value: Any) -> Any:
            token = depth_var.set(0)
            try:
                return _recursive_template_walk(actual_template, value)
            finally:
                depth_var.reset(token)

        template.__genia_handles_none__ = True  # type: ignore[attr-defined]
        template.__genia_template_description__ = (  # type: ignore[attr-defined]
            GeniaMap()
            .put("kind", symbol("recursive_template"))
            .put("name", name)
            .put("max_depth", max_depth)
            .put("template", _describe_field_template(actual_template))
        )
        return template

    def _open_shape_with_defaults(fields: Any, value: Any) -> Any:
        if not isinstance(value, GeniaMap):
            return make_none("open-shape-mismatch")

        result = value
        for field, template in fields.items():
            if value.has(field):
                outcome = _invoke_raw_from_builtin(template, [value.get(field)])
            else:
                marker = getattr(template, "__genia_field_default__", None)
                if marker is None:
                    return make_none(
                        "open-shape-missing-field", GeniaMap().put("field", field)
                    )
                default_value, inner_template = marker
                outcome = _invoke_raw_from_builtin(inner_template, [default_value])
                if isinstance(outcome, GeniaOptionSome):
                    result = result.put(field, default_value)
            if not isinstance(outcome, (GeniaOptionSome, GeniaOptionNone, GeniaOptionErr)):
                raise TypeError(
                    f"open_shape field {field} Template must return Outcome, "
                    f"received {_runtime_type_name(outcome)}"
                )
            if isinstance(outcome, (GeniaOptionNone, GeniaOptionErr)):
                return outcome

        return GeniaOptionSome(result)

    def _exact_shape_with_defaults(fields: Any, value: Any) -> Any:
        if not isinstance(value, GeniaMap):
            return make_none("exact-shape-mismatch")

        for field, template in fields.items():
            if value.has(field):
                continue
            if getattr(template, "__genia_field_default__", None) is None:
                return make_none(
                    "exact-shape-missing-field", GeniaMap().put("field", field)
                )

        for field, _field_value in value.items():
            if not fields.has(field):
                return make_none(
                    "exact-shape-extra-field", GeniaMap().put("field", field)
                )

        result = value
        for field, template in fields.items():
            if value.has(field):
                outcome = _invoke_raw_from_builtin(template, [value.get(field)])
            else:
                default_value, inner_template = getattr(template, "__genia_field_default__")
                outcome = _invoke_raw_from_builtin(inner_template, [default_value])
                if isinstance(outcome, GeniaOptionSome):
                    result = result.put(field, default_value)
            if not isinstance(outcome, (GeniaOptionSome, GeniaOptionNone, GeniaOptionErr)):
                raise TypeError(
                    f"exact_shape field {field} Template must return Outcome, "
                    f"received {_runtime_type_name(outcome)}"
                )
            if isinstance(outcome, (GeniaOptionNone, GeniaOptionErr)):
                return outcome

        return GeniaOptionSome(result)

    def open_shape_fn(fields: Any) -> Any:
        _validate_shape_fields(fields, "open_shape")

        def template(value: Any) -> Any:
            return _open_shape_with_defaults(fields, value)

        field_descriptions = GeniaMap()
        for field, field_template in fields.items():
            field_descriptions = field_descriptions.put(
                field, _describe_field_template(field_template)
            )

        template.__genia_handles_none__ = True  # type: ignore[attr-defined]
        template.__genia_template_description__ = (  # type: ignore[attr-defined]
            GeniaMap()
            .put("kind", symbol("open_shape"))
            .put("fields", field_descriptions)
        )
        template.__genia_shape_fields__ = fields  # type: ignore[attr-defined]
        template.__genia_shape_exact__ = False  # type: ignore[attr-defined]
        return template

    def exact_shape_fn(fields: Any) -> Any:
        _validate_shape_fields(fields, "exact_shape")

        def template(value: Any) -> Any:
            return _exact_shape_with_defaults(fields, value)

        field_descriptions = GeniaMap()
        for field, field_template in fields.items():
            field_descriptions = field_descriptions.put(
                field, _describe_field_template(field_template)
            )

        template.__genia_handles_none__ = True  # type: ignore[attr-defined]
        template.__genia_template_description__ = (  # type: ignore[attr-defined]
            GeniaMap()
            .put("kind", symbol("exact_shape"))
            .put("fields", field_descriptions)
        )
        template.__genia_shape_fields__ = fields  # type: ignore[attr-defined]
        template.__genia_shape_exact__ = True  # type: ignore[attr-defined]
        return template

    def template_description_fn(template: Any) -> Any:
        if not _template_callable(template):
            raise TypeError(
                "template_description expected callable Template, "
                f"received {_runtime_type_name(template)}"
            )
        description = getattr(template, "__genia_template_description__", None)
        if description is None:
            return make_none("opaque-template")
        return GeniaOptionSome(description)

    def _accumulate_diagnostic(path: list[Any], kind: str, reason: Any) -> Any:
        return (
            GeniaMap()
            .put("path", list(path))
            .put("kind", symbol(kind))
            .put("reason", reason)
        )

    def _accumulate_field(template: Any, value: Any, path: list[Any], diagnostics: list[Any]) -> None:
        marker = getattr(template, "__genia_field_default__", None)
        if marker is not None:
            _default_value, template = marker
        _accumulate_walk(template, value, path, diagnostics)

    def _accumulate_open_shape(fields: Any, value: Any, path: list[Any], diagnostics: list[Any]) -> None:
        if not isinstance(value, GeniaMap):
            diagnostics.append(_accumulate_diagnostic(path, "mismatch", "accumulate-not-a-map"))
            return

        for field, field_template in fields.items():
            child_path = path + [field]
            if value.has(field):
                _accumulate_field(field_template, value.get(field), child_path, diagnostics)
                continue
            marker = getattr(field_template, "__genia_field_default__", None)
            if marker is None:
                diagnostics.append(
                    _accumulate_diagnostic(child_path, "mismatch", "accumulate-missing-field")
                )
            else:
                default_value, inner_template = marker
                _accumulate_walk(inner_template, default_value, child_path, diagnostics)

    def _accumulate_exact_shape(fields: Any, value: Any, path: list[Any], diagnostics: list[Any]) -> None:
        if not isinstance(value, GeniaMap):
            diagnostics.append(_accumulate_diagnostic(path, "mismatch", "accumulate-not-a-map"))
            return

        for field, field_template in fields.items():
            if value.has(field):
                continue
            if getattr(field_template, "__genia_field_default__", None) is None:
                diagnostics.append(
                    _accumulate_diagnostic(path + [field], "mismatch", "accumulate-missing-field")
                )

        for field, _field_value in value.items():
            if not fields.has(field):
                diagnostics.append(
                    _accumulate_diagnostic(path + [field], "mismatch", "accumulate-extra-field")
                )

        for field, field_template in fields.items():
            child_path = path + [field]
            if value.has(field):
                _accumulate_field(field_template, value.get(field), child_path, diagnostics)
                continue
            marker = getattr(field_template, "__genia_field_default__", None)
            if marker is not None:
                default_value, inner_template = marker
                _accumulate_walk(inner_template, default_value, child_path, diagnostics)

    def _accumulate_walk(template: Any, value: Any, path: list[Any], diagnostics: list[Any]) -> None:
        fields = getattr(template, "__genia_shape_fields__", None)
        if fields is not None:
            if getattr(template, "__genia_shape_exact__", False):
                _accumulate_exact_shape(fields, value, path, diagnostics)
            else:
                _accumulate_open_shape(fields, value, path, diagnostics)
            return

        alternatives = getattr(template, "__genia_alternatives__", None)
        if alternatives is not None:
            discriminator_field, branches = alternatives
            if not isinstance(value, GeniaMap):
                diagnostics.append(_accumulate_diagnostic(path, "mismatch", "accumulate-not-a-map"))
                return
            discriminator_path = path + [discriminator_field]
            if not value.has(discriminator_field):
                diagnostics.append(
                    _accumulate_diagnostic(
                        discriminator_path, "mismatch", "alternative-missing-discriminator"
                    )
                )
                return
            discriminator_value = value.get(discriminator_field)
            if not _discriminator_string(discriminator_value):
                diagnostics.append(
                    _accumulate_diagnostic(
                        discriminator_path, "mismatch", "alternative-invalid-discriminator"
                    )
                )
                return
            if not branches.has(discriminator_value):
                diagnostics.append(
                    _accumulate_diagnostic(
                        discriminator_path, "mismatch", "alternative-unknown-discriminator"
                    )
                )
                return
            branch_template = branches.get(discriminator_value)
            _accumulate_walk(branch_template, value, path, diagnostics)
            return

        outcome = _invoke_raw_from_builtin(template, [value])
        if isinstance(outcome, GeniaOptionNone):
            diagnostics.append(_accumulate_diagnostic(path, "mismatch", outcome.reason))
        elif isinstance(outcome, GeniaOptionErr):
            diagnostics.append(_accumulate_diagnostic(path, "error", outcome.reason))
        elif not isinstance(outcome, GeniaOptionSome):
            raise TypeError(
                "accumulate expected Template to return Outcome, "
                f"received {_runtime_type_name(outcome)}"
            )

    def accumulate_fn(template: Any, value: Any) -> Any:
        if not _template_callable(template):
            raise TypeError(
                "accumulate expected callable Template, "
                f"received {_runtime_type_name(template)}"
            )
        entry_template = template
        marker = getattr(entry_template, "__genia_field_default__", None)
        if marker is not None:
            _default_value, entry_template = marker
        if (
            getattr(entry_template, "__genia_shape_fields__", None) is None
            and getattr(entry_template, "__genia_template_description__", None) is None
        ):
            raise TypeError(
                "accumulate expected inspectable Template, received opaque Template"
            )

        diagnostics: list[Any] = []
        _accumulate_walk(entry_template, value, [], diagnostics)

        if not diagnostics:
            return _invoke_raw_from_builtin(template, [value])

        return GeniaOptionErr(
            symbol("accumulated-validation-failed"),
            GeniaMap().put("diagnostics", diagnostics),
        )

    def _unsupported_template_schema(path: list[Any], kind: str) -> GeniaOptionErr:
        return GeniaOptionErr(
            symbol("unsupported-template"),
            GeniaMap().put("path", list(path)).put("kind", symbol(kind)),
        )

    def _schema_from_description(description: Any, path: list[Any]) -> Any:
        kind = description.get("kind") if isinstance(description, GeniaMap) else None
        kind_name = kind.name if isinstance(kind, GeniaSymbol) else None

        if kind_name == "json_schema_scalar":
            type_symbol = description.get("type")
            return GeniaOptionSome(GeniaMap().put("type", type_symbol.name))

        if kind_name == "json_schema_array":
            inner = _schema_from_description(description.get("items"), path + ["items"])
            if isinstance(inner, GeniaOptionErr):
                return inner
            return GeniaOptionSome(
                GeniaMap().put("type", "array").put("items", inner.value)
            )

        if kind_name == "json_schema_object":
            properties = GeniaMap()
            for name, property_description in description.get("properties").items():
                inner = _schema_from_description(property_description, path + [name])
                if isinstance(inner, GeniaOptionErr):
                    return inner
                properties = properties.put(name, inner.value)
            return GeniaOptionSome(
                GeniaMap()
                .put("type", "object")
                .put("properties", properties)
                .put("required", list(description.get("required")))
                .put("additionalProperties", description.get("additional"))
            )

        if kind_name in ("open_shape", "exact_shape"):
            fields_description = description.get("fields")
            properties = GeniaMap()
            required: list[Any] = []
            for name, field_description in fields_description.items():
                child_path = path + [name]
                if isinstance(field_description, GeniaSymbol) and field_description.name == "opaque":
                    return _unsupported_template_schema(child_path, "opaque")
                field_kind = (
                    field_description.get("kind")
                    if isinstance(field_description, GeniaMap)
                    else None
                )
                field_kind_name = field_kind.name if isinstance(field_kind, GeniaSymbol) else None
                if field_kind_name == "field_default":
                    return _unsupported_template_schema(child_path, "default_field")
                if field_kind_name == "refinement":
                    return _unsupported_template_schema(child_path, "refinement")
                inner = _schema_from_description(field_description, child_path)
                if isinstance(inner, GeniaOptionErr):
                    return inner
                properties = properties.put(name, inner.value)
                required.append(name)
            return GeniaOptionSome(
                GeniaMap()
                .put("type", "object")
                .put("properties", properties)
                .put("required", required)
                .put("additionalProperties", kind_name == "open_shape")
            )

        if kind_name == "refinement":
            return _unsupported_template_schema(path, "refinement")

        if kind_name == "field_default":
            return _unsupported_template_schema(path, "default_field")

        if kind_name == "alternatives":
            return _unsupported_template_schema(path, "alternatives")

        if kind_name == "recursive_template":
            return _unsupported_template_schema(path, "recursive_template")

        return _unsupported_template_schema(path, "unsupported_kind")

    def template_schema_fn(template: Any) -> Any:
        if not _template_callable(template):
            raise TypeError(
                "template_schema expected callable Template, "
                f"received {_runtime_type_name(template)}"
            )
        description = getattr(template, "__genia_template_description__", None)
        if description is None:
            return _unsupported_template_schema([], "opaque")

        result = _schema_from_description(description, [])
        if isinstance(result, GeniaOptionErr):
            return result

        context = (
            GeniaMap()
            .put("kind", symbol("template_schema"))
            .put("operation", symbol("generate"))
            .put("status", symbol("generated"))
            .put("reason", symbol("generated"))
        )
        return GeniaOptionSome(GeniaRepresented("json", result.value), context)

    refinement_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]
    open_shape_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]
    exact_shape_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]
    default_field_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]
    alternatives_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]
    recursive_template_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]
    template_description_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]
    accumulate_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]
    template_schema_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]

    def strip_representation_fn(facet_value: Any, value: Any) -> Any:
        facet = _representation_facet(facet_value, "strip_representation")
        if facet == "secret":
            raise TypeError(
                'strip_representation cannot use reserved protected facet "secret"'
            )
        if not isinstance(value, GeniaRepresented):
            raise TypeError(
                "strip_representation expected represented value, "
                f"received {_runtime_type_name(value)}"
            )
        if value.facet != facet:
            raise ValueError(
                f"strip_representation expected outer facet {facet}, "
                f"received {value.facet}"
            )
        return value.value

    represent_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]
    representation_match_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]
    protected_match_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]
    refinement_match_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]
    open_shape_match_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]
    exact_shape_match_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]
    strip_representation_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]

    def assert_true_fn(value: Any) -> Any:
        if not truthy(value):
            raise NativeTestFailure("assert_true failed")
        return OPTION_NONE

    def assert_eq_fn(actual: Any, expected: Any) -> Any:
        # R18 (#794): assert_eq succeeds exactly when `actual == expected` under
        # the one Genia relation. The failure shape is unchanged.
        if not genia_equal(actual, expected):
            raise NativeTestFailure("assert_eq failed", expected=expected, actual=actual)
        return OPTION_NONE

    assert_true_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]
    assert_eq_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]

    def format_constructor(*args: Any) -> GeniaFormat:
        if len(args) not in (1, 2):
            raise TypeError(f"Format expected 1 or 2 args, got {len(args)}")
        template = args[0]
        if not isinstance(template, str):
            raise TypeError(
                f"Format expected template string, received {_runtime_type_name(template)}"
            )
        tag = None
        if len(args) == 2:
            tag = args[1]
            if not isinstance(tag, str):
                raise TypeError(f"Format expected tag string, received {_runtime_type_name(tag)}")
            if tag == "":
                raise TypeError("Format expected non-empty tag string")
        return GeniaFormat(template, tag)

    def format_template_fn(fmt: Any) -> str:
        if not isinstance(fmt, GeniaFormat):
            raise TypeError(
                f"format_template expected a format, received {_runtime_type_name(fmt)}"
            )
        if fmt.template is None:
            raise TypeError("format_template expected an atomic Format value")
        return fmt.template

    def format_tag_fn(*args: Any) -> GeniaOptionSome | GeniaOptionNone:
        if len(args) != 1:
            raise TypeError(f"format_tag expected 1 arg, got {len(args)}")
        fmt = args[0]
        if not isinstance(fmt, GeniaFormat):
            raise TypeError(
                f"format_tag expected a format value, received {_runtime_type_name(fmt)}"
            )
        if fmt.tag is None:
            return make_none("missing-format-tag")
        return GeniaOptionSome(fmt.tag)

    def _ensure_string(value: Any, name: str) -> str:
        if not isinstance(value, str):
            raise TypeError(f"{name} expected a string, received {_runtime_type_name(value)}")
        return value

    def _ensure_bytes(value: Any, name: str) -> GeniaBytes:
        if not isinstance(value, GeniaBytes):
            raise TypeError(f"{name} expected bytes, received {_runtime_type_name(value)}")
        return value

    def _ensure_port_int(value: Any, name: str) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{name} expected an integer, received {_runtime_type_name(value)}")
        if value < 0 or value > 65535:
            raise ValueError(f"{name} expected an integer in [0, 65535]")
        return value

    def _ensure_optional_request_limit(value: Any, name: str) -> int | None:
        if value is _UNSET or value is None or _is_nil_none(value):
            return None
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{name} expected a positive integer, received {_runtime_type_name(value)}")
        if value < 1:
            raise ValueError(f"{name} expected a positive integer")
        return value

    def _ensure_zip_entry(value: Any, name: str) -> GeniaZipEntry:
        if not isinstance(value, GeniaZipEntry):
            raise TypeError(f"{name} expected a zip entry, received {_runtime_type_name(value)}")
        return value

    def _json_number_sentinel(
        canonical_text: str, decimal_sentinels: dict[str, str]
    ) -> str:
        """Shared sentinel-substitution helper (R23 contract sections 4.2-
        4.4, reused unchanged from E23-3/E23-4's strict encode machinery
        for E23-5's compatibility encode): stands in a unique ASCII
        sentinel string for `json.dumps` to place as an ordinary,
        correctly-escaped JSON string literal, to later be substituted for
        `canonical_text` as a raw JSON number token once `json.dumps` has
        produced the full document text. See `_strict_json_from_runtime`
        for the original rationale (no host JSON encoder can natively emit
        arbitrary-precision numeric tokens for a custom Python type).
        """
        sentinel = f"__genia_decimal_sentinel_{uuid.uuid4().hex}__"
        decimal_sentinels[sentinel] = canonical_text
        return sentinel

    def _json_from_runtime(
        value: Any, decimal_sentinels: dict[str, str] | None = None
    ) -> Any:
        """Compatibility `json_stringify` runtime -> JSON-serializable
        conversion (R23 contract section 6). Numeric kinds reuse the same
        canonical-text computations and sentinel-substitution mechanism
        E23-3/E23-4 built for strict `json_encode`
        (`_strict_json_from_runtime`) rather than a second implementation --
        the difference from strict encode is deliberate permissiveness, not
        a different numeric model: compatibility encode never enforces
        `stable_json_decimal` (a `GeniaDecimal`/terminating `GeniaRational`
        always encodes its exact canonical decimal text, whatever its
        precision), matching decode's `_compat_json_decimal` permissiveness
        above. A non-terminating `GeniaRational` and a non-finite Float64
        still cannot be represented as a JSON number at all and raise, the
        same as before this slice.
        """
        if decimal_sentinels is None:
            decimal_sentinels = {}
        if value is None or isinstance(value, bool):
            return value
        if isinstance(value, int):
            check_integer_text(value)  # raise the Genia limit before json.dumps can (#1418)
            return value
        if isinstance(value, GeniaDecimal):
            return _json_number_sentinel(repr(value), decimal_sentinels)
        if isinstance(value, GeniaRational):
            decimal_equivalent = rational_terminating_decimal(value)
            if decimal_equivalent is None:
                raise TypeError(
                    "json_stringify cannot represent a non-terminating "
                    "rational as a JSON number"
                )
            return _json_number_sentinel(repr(decimal_equivalent), decimal_sentinels)
        if isinstance(value, float):
            # R23 contract section 6: compatibility JSON must not preserve
            # a second contradictory host-float numeric model, so a
            # Float64 value renders through the same
            # `float64_finite_canonical_text` computation strict
            # `json_encode` uses, never `json.dumps`'s own
            # `float.__repr__`-derived digits.
            if not math.isfinite(value):
                raise ValueError("json_stringify expected a finite float")
            return _json_number_sentinel(
                float64_finite_canonical_text(value), decimal_sentinels
            )
        if isinstance(value, str):
            return value
        if is_none(value):
            return None
        if isinstance(value, list):
            return [_json_from_runtime(item, decimal_sentinels) for item in value]
        if isinstance(value, GeniaMap):
            data: dict[str, Any] = {}
            for _, (original_key, original_value) in value._entries.items():
                if not isinstance(original_key, str):
                    raise TypeError("json_stringify expected object keys to be strings")
                data[original_key] = _json_from_runtime(original_value, decimal_sentinels)
            return data
        # E23-6 diagnostics sweep (issue #925): use the portable
        # `_runtime_type_name` table, not a raw Python `type(...).__name__`
        # -- the latter would leak an internal host class name (e.g. a
        # Python implementation class) across this failure's portable
        # boundary, exactly the class of leak R19/E19-3 already normalized
        # for the rest of the "expected X, received Y" diagnostic family.
        raise TypeError(
            f"json_stringify expected a JSON-compatible value, got {_runtime_type_name(value)}"
        )

    def _json_to_runtime(value: Any) -> Any:
        if value is None:
            return OPTION_NONE
        if isinstance(value, GeniaDecimal):
            # R23 contract section 6: a fraction/exponent JSON number token
            # decodes to an exact GeniaDecimal (via `_compat_json_decimal`
            # above), never a raw Python float -- reached here once the
            # scanner hook has already converted it.
            return value
        if isinstance(value, (bool, int, float, str)):
            return value
        if isinstance(value, list):
            return [_json_to_runtime(item) for item in value]
        if isinstance(value, dict):
            result = GeniaMap()
            for k, v in value.items():
                result = result.put(k, _json_to_runtime(v))
            return result
        raise TypeError(f"json_parse produced unsupported host value: {type(value).__name__}")

    def _json_boundary_context(operation: str, status: str, reason: str) -> GeniaMap:
        return (
            GeniaMap()
            .put("kind", symbol("json"))
            .put("operation", symbol(operation))
            .put("status", symbol(status))
            .put("reason", symbol(reason))
        )

    def _json_boundary_err(operation: str, failure: _JsonBoundaryFailure) -> GeniaOptionErr:
        context = _json_boundary_context(operation, "error", failure.reason)
        for key, value in failure.context.items():
            context = context.put(key, value)
        return GeniaOptionErr(symbol(failure.reason), context)

    def _validate_json_string(value: str) -> None:
        if any(0xD800 <= ord(char) <= 0xDFFF for char in value):
            raise _JsonBoundaryFailure("invalid_json_unicode")

    def _strict_json_int(text: str) -> int:
        value = int(text)
        if not -_JSON_SAFE_INTEGER <= value <= _JSON_SAFE_INTEGER:
            # E23-6 diagnostics sweep (issue #925): `cause` is an additive
            # context field distinguishing this reason's several distinct
            # underlying causes for a diagnostic consumer, without renaming
            # the `json_number_out_of_range` reason symbol itself -- see the
            # sweep's ratified-reuse decision in
            # docs/analysis/issue-925-e23-6-diagnostics-sweep-docs-sync-preflight.md.
            raise _JsonBoundaryFailure(
                "json_number_out_of_range", cause="integer_out_of_range"
            )
        return value

    _JSON_NUMBER_TOKEN_RE = re.compile(
        r"^(?P<sign>-)?(?P<int>\d+)(?:\.(?P<frac>\d+))?(?:[eE](?P<exp>[+-]?\d+))?$"
    )

    def _parse_json_decimal_token(text: str) -> "GeniaDecimal":
        """Shared lexical fraction/exponent JSON number-token -> exact
        `GeniaDecimal` conversion (R23 contract section 5 / section 6).

        Builds an exact `GeniaDecimal` directly from the raw JSON
        fraction/exponent number token text, never calling `float(...)`
        anywhere in this path -- `text` is already the exact lexical
        substring the scanner matched, so coefficient/exponent are derived
        by plain integer parsing of its digit groups. This is the single
        lexical parser both the strict (`json_decode`) and compatibility
        (`json_parse`/`parse_jsonl_record`) `parse_float` scanner hooks
        reuse -- contract section 6 requires reusing common lexical numeric
        conversion machinery rather than duplicating competing parsers, so
        no second regex/parser exists anywhere in this file.
        """
        match = _JSON_NUMBER_TOKEN_RE.match(text)
        if match is None:  # pragma: no cover - json's scanner already guarantees this shape
            raise _JsonBoundaryFailure("json_number_out_of_range")
        sign = match.group("sign") or ""
        int_part = match.group("int")
        frac_part = match.group("frac") or ""
        exp_part = match.group("exp")
        exponent = (int(exp_part) if exp_part else 0) - len(frac_part)
        coefficient = int(sign + int_part + frac_part)
        return GeniaDecimal(coefficient, exponent)

    def _strict_json_decimal(text: str) -> "GeniaDecimal":
        """`parse_float` hook for the strict JSON scanner (R23 contract
        section 5): reuses `_parse_json_decimal_token` and additionally
        enforces the `stable_json_decimal` predicate -- strict JSON decode
        rejects a fraction/exponent token whose exact value would not
        round-trip stably through binary64.
        """
        value = _parse_json_decimal_token(text)
        if not stable_json_decimal(value):
            raise _JsonBoundaryFailure(
                "json_number_out_of_range", cause="decimal_unstable"
            )
        return value

    def _compat_json_decimal(text: str) -> "GeniaDecimal":
        """`parse_float` hook for the compatibility JSON scanner
        (`json_parse`/`parse_jsonl_record`, R23 contract section 6):
        reuses the same `_parse_json_decimal_token` lexical parser as
        strict decode, but deliberately does not enforce
        `stable_json_decimal`. Compatibility JSON's contract is graceful
        legacy tolerance (it never rejects a syntactically valid document,
        only reports `none(...)` for outright parse failures), not R23's
        strict numeric-stability validation -- so an exact `GeniaDecimal`
        is always produced for a fraction/exponent token, never a raw
        Python `float`, and never a rejection based on precision.
        """
        return _parse_json_decimal_token(text)

    def _reject_json_constant(_text: str) -> Any:
        raise _JsonBoundaryFailure(
            "json_number_out_of_range", cause="non_finite_constant"
        )

    def _strict_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise _JsonBoundaryFailure("duplicate_json_key", key=key)
            result[key] = value
        return result

    def _strict_json_to_runtime(value: Any, depth: int = 0) -> Any:
        if value is None:
            return OPTION_NONE
        if isinstance(value, bool):
            return value
        if isinstance(value, int):
            if not -_JSON_SAFE_INTEGER <= value <= _JSON_SAFE_INTEGER:
                raise _JsonBoundaryFailure(
                    "json_number_out_of_range", cause="integer_out_of_range"
                )
            return value
        if isinstance(value, GeniaDecimal):
            # Already validated (stability + lexical parse) by
            # `_strict_json_decimal` at scan time; nothing further to check.
            return value
        if isinstance(value, float):
            # R23 contract section 5: JSON decode never produces a Float64
            # (or a Rational -- Rational has no decode grammar at all).
            # This branch is unreachable in practice: `json_decode_fn`
            # registers `parse_float=_strict_json_decimal` (every
            # fraction/exponent token becomes an exact `GeniaDecimal`
            # before `json.loads` would ever build a raw Python float) and
            # `parse_constant=_reject_json_constant` (nan/Infinity/
            # -Infinity tokens are rejected outright, never reaching this
            # function). Kept as a defensive guard against a future
            # scanner-hook change silently reintroducing a host-float
            # decode path, per contract section 5's "must not parse a JSON
            # fraction/exponent token to host binary floating point first".
            raise AssertionError(
                "unreachable: strict JSON decode never produces a raw float"
            )
        if isinstance(value, str):
            _validate_json_string(value)
            return value
        if isinstance(value, list):
            next_depth = depth + 1
            if next_depth > _JSON_MAX_NESTING:
                raise _JsonBoundaryFailure("json_nesting_too_deep")
            return [_strict_json_to_runtime(item, next_depth) for item in value]
        if isinstance(value, dict):
            next_depth = depth + 1
            if next_depth > _JSON_MAX_NESTING:
                raise _JsonBoundaryFailure("json_nesting_too_deep")
            result = GeniaMap()
            for key, item in value.items():
                _validate_json_string(key)
                result = result.put(key, _strict_json_to_runtime(item, next_depth))
            return result
        raise _JsonBoundaryFailure("invalid_json")

    def _strict_json_from_runtime(
        value: Any, depth: int = 0, decimal_sentinels: dict[str, str] | None = None
    ) -> Any:
        if decimal_sentinels is None:
            decimal_sentinels = {}
        if _is_nil_none(value):
            return None
        if isinstance(value, bool):
            return value
        if isinstance(value, int):
            if not -_JSON_SAFE_INTEGER <= value <= _JSON_SAFE_INTEGER:
                raise _JsonBoundaryFailure(
                    "json_number_out_of_range", cause="integer_out_of_range"
                )
            return value
        if isinstance(value, GeniaDecimal):
            if not stable_json_decimal(value):
                raise _JsonBoundaryFailure(
                    "json_number_out_of_range", cause="decimal_unstable"
                )
            # `json.dumps` cannot emit a raw arbitrary-precision numeric
            # token for a custom type (it binds `float.__repr__`/
            # `int.__repr__` directly, and `decimal.Decimal` is not
            # natively serializable either). Stand in a unique ASCII
            # sentinel here -- the encoder places it as an ordinary,
            # correctly-escaped JSON string literal -- and have the caller
            # substitute each quoted sentinel for its exact canonical
            # Decimal text (E23-1's `repr(GeniaDecimal)`) once `json.dumps`
            # has produced the full document text. This never rounds the
            # emitted value and never changes output for any other kind.
            sentinel = f"__genia_decimal_sentinel_{uuid.uuid4().hex}__"
            decimal_sentinels[sentinel] = repr(value)
            return sentinel
        if isinstance(value, GeniaRational):
            # R23 contract section 4.3: encodable only when the exact
            # ratio has a finite base-10 Decimal representation and that
            # Decimal is itself `stable_json_decimal`. A non-terminating
            # ratio (e.g. 1/3) cannot be represented as a JSON number at
            # all, so it is `unsupported_json_value` -- the same reason
            # any other non-numeric-JSON kind gets, not a range/precision
            # complaint. A terminating ratio whose exact Decimal
            # equivalent fails the stability predicate (loses information
            # round-tripping through binary64) is `json_number_out_of_range`,
            # matching Decimal's own rejection for the identical predicate
            # failure just above.
            decimal_equivalent = rational_terminating_decimal(value)
            if decimal_equivalent is None:
                raise _JsonBoundaryFailure(
                    "unsupported_json_value", value_type="rational"
                )
            if not stable_json_decimal(decimal_equivalent):
                raise _JsonBoundaryFailure(
                    "json_number_out_of_range", cause="rational_unstable"
                )
            sentinel = f"__genia_decimal_sentinel_{uuid.uuid4().hex}__"
            decimal_sentinels[sentinel] = repr(decimal_equivalent)
            return sentinel
        if isinstance(value, float):
            # R23 contract section 4.4: finite Float64 values encode using
            # their canonical shortest-roundtrip decimal spelling as a
            # bare JSON number token (never the `float64(...)` display
            # atom -- that atom is a Genia source/debug convention, not a
            # JSON number). Routed through the same sentinel-substitution
            # mechanism as Decimal/Rational above so `json.dumps` -- which
            # would otherwise re-derive digits from its own
            # `float.__repr__` binding and could disagree with the
            # canonical spelling's fixed/scientific notation rule -- never
            # gets a chance to re-render this value itself.
            if not math.isfinite(value):
                raise _JsonBoundaryFailure(
                    "json_number_out_of_range", cause="float_non_finite"
                )
            sentinel = f"__genia_decimal_sentinel_{uuid.uuid4().hex}__"
            decimal_sentinels[sentinel] = float64_finite_canonical_text(value)
            return sentinel
        if isinstance(value, str) and not isinstance(value, GeniaSymbol):
            _validate_json_string(value)
            return value
        if isinstance(value, list):
            next_depth = depth + 1
            if next_depth > _JSON_MAX_NESTING:
                raise _JsonBoundaryFailure("json_nesting_too_deep")
            return [
                _strict_json_from_runtime(item, next_depth, decimal_sentinels)
                for item in value
            ]
        if isinstance(value, GeniaMap):
            next_depth = depth + 1
            if next_depth > _JSON_MAX_NESTING:
                raise _JsonBoundaryFailure("json_nesting_too_deep")
            result: dict[str, Any] = {}
            for key, item in value.items():
                if not isinstance(key, str) or isinstance(key, GeniaSymbol):
                    raise _JsonBoundaryFailure(
                        "unsupported_json_value", value_type="map-key"
                    )
                _validate_json_string(key)
                result[key] = _strict_json_from_runtime(item, next_depth, decimal_sentinels)
            return result
        raise _JsonBoundaryFailure(
            "unsupported_json_value", value_type=_runtime_type_name(value)
        )

    def byte_length_fn(value: Any) -> int:
        return utf8_byte_length(_ensure_string(value, "byte_length"))

    def is_empty_fn(value: Any) -> bool:
        return _ensure_string(value, "is_empty") == ""

    def concat_fn(left: Any, right: Any) -> str:
        return _ensure_string(left, "concat") + _ensure_string(right, "concat")

    def contains_fn(haystack: Any, needle: Any) -> bool:
        return _ensure_string(needle, "contains") in _ensure_string(haystack, "contains")

    def starts_with_fn(value: Any, prefix: Any) -> bool:
        return _ensure_string(value, "starts_with").startswith(_ensure_string(prefix, "starts_with"))

    def ends_with_fn(value: Any, suffix: Any) -> bool:
        return _ensure_string(value, "ends_with").endswith(_ensure_string(suffix, "ends_with"))

    def find_fn(value: Any, needle: Any) -> Any:
        safe_value = _ensure_string(value, "find")
        safe_needle = _ensure_string(needle, "find")
        idx = safe_value.find(safe_needle)
        if idx < 0:
            return make_none("not-found", GeniaMap().put("needle", safe_needle))
        return GeniaOptionSome(idx)

    def split_fn(value: Any, sep: Any) -> list[str]:
        parts = _ensure_string(value, "split").split(_ensure_string(sep, "split"))
        if parts and parts[0] == "":
            parts = parts[1:]
        if parts and parts[-1] == "":
            parts = parts[:-1]
        return parts

    def split_whitespace_fn(value: Any) -> list[str]:
        return _ensure_string(value, "split_whitespace").split()

    def join_fn(sep: Any, xs: Any) -> str:
        separator = _ensure_string(sep, "join")
        if not isinstance(xs, list):
            raise TypeError(f"join expected a list as second argument, received {_runtime_type_name(xs)}")
        if not all(isinstance(item, str) for item in xs):
            raise TypeError("join expected a list of strings, received list")
        return separator.join(xs)

    def _render_format_piece(piece: Any, values: Any) -> str:
        if isinstance(piece, GeniaFormat):
            if piece.pieces is not None:
                return "".join(_render_format_piece(part, values) for part in piece.pieces)
            piece = piece.template
        if not isinstance(piece, str):
            raise TypeError(
                f"format expected a string template or Format value, received {_runtime_type_name(piece)}"
            )

        parts = parse_format_template(piece)
        pieces: list[str] = []
        for part in parts:
            if isinstance(part, TemplateLiteral):
                pieces.append(part.text)
            else:
                resolved = resolve_format_placeholder(values, part.field)
                reject_declassification_authority(resolved, "format")
                reject_protected(resolved, "format")
                if part.spec is not None:
                    pieces.append(apply_format_spec(resolved, part.spec))
                else:
                    pieces.append(render_format_value(resolved))
        return "".join(pieces)

    def format_fn(template: Any, values: Any) -> str:
        return _render_format_piece(template, values)

    def format_compose_fn(parts: Any) -> GeniaFormat:
        if not isinstance(parts, list):
            raise TypeError(
                f"format_compose expected list of format pieces, received {_runtime_type_name(parts)}"
            )
        for index, part in enumerate(parts):
            if not isinstance(part, (str, GeniaFormat)):
                raise TypeError(
                    "format_compose expected string or Format "
                    f"at index {index}, received {_runtime_type_name(part)}"
                )
        return GeniaFormat(pieces=tuple(parts))

    def trim_fn(value: Any) -> str:
        return _ensure_string(value, "trim").strip()

    def trim_start_fn(value: Any) -> str:
        return _ensure_string(value, "trim_start").lstrip()

    def trim_end_fn(value: Any) -> str:
        return _ensure_string(value, "trim_end").rstrip()

    def lower_fn(value: Any) -> str:
        return _ensure_string(value, "lower").lower()

    def upper_fn(value: Any) -> str:
        return _ensure_string(value, "upper").upper()

    def parse_int_fn(*args: Any) -> Any:
        if len(args) not in (1, 2):
            raise TypeError(f"parse_int expected 1 or 2 args, got {len(args)}")
        text = _ensure_string(args[0], "parse_int")
        base = 10
        if len(args) == 2:
            base = args[1]
            if not isinstance(base, int) or isinstance(base, bool):
                raise TypeError("parse_int expected an integer base")
            if base < 2 or base > 36:
                raise ValueError("parse_int expected base in 2..36")

        stripped = text.strip()
        if stripped == "":
            return make_none(
                "parse-error",
                GeniaMap()
                .put("source", "parse_int")
                .put("expected", "integer_string")
                .put("received", text)
                .put("base", base),
            )
        try:
            return GeniaOptionSome(int(stripped, base))
        except ValueError:
            return make_none(
                "parse-error",
                GeniaMap()
                .put("source", "parse_int")
                .put("expected", "integer_string")
                .put("received", text)
                .put("base", base),
            )

    def input_fn(prompt: str = "") -> str:
        return input(prompt)

    argv_cache = list(cli_args or [])

    def stdin_iterable() -> Iterable[str]:
        if stdin_provider is not None:
            return stdin_provider()
        if stdin_data is not None:
            return iter(stdin_data)

        def host_stdin_lines() -> Iterable[str]:
            for line in sys.stdin:
                yield line

        return host_stdin_lines()

    stdin_source = GeniaStdinSource(stdin_iterable)
    setattr(stdin_source, "_genia_stdin_source", True)

    def stdin_keys_iterable() -> Iterable[str]:
        if stdin_keys_provider is not None:
            return stdin_keys_provider()

        def host_stdin_keys() -> Iterable[str]:
            if os.name == "nt":
                try:
                    import msvcrt
                except ImportError:
                    pass
                else:
                    while True:
                        key = msvcrt.getwch()
                        if key in ("\x00", "\xe0"):
                            key += msvcrt.getwch()
                        if key == "\r":
                            yield "\n"
                        else:
                            yield key
                    return

            stdin_stream = sys.stdin
            if not getattr(stdin_stream, "isatty", lambda: False)():
                while True:
                    chunk = stdin_stream.read(1)
                    if chunk == "":
                        return
                    yield chunk
                return

            try:
                import termios
                import tty
            except ImportError:
                while True:
                    chunk = stdin_stream.read(1)
                    if chunk == "":
                        return
                    yield chunk
                return

            try:
                fd = stdin_stream.fileno()
            except (AttributeError, io.UnsupportedOperation):
                while True:
                    chunk = stdin_stream.read(1)
                    if chunk == "":
                        return
                    yield chunk
                return

            import codecs

            previous_attrs = termios.tcgetattr(fd)
            decoder = codecs.getincrementaldecoder("utf-8")()
            try:
                tty.setraw(fd)
                while True:
                    raw_chunk = os.read(fd, 1)
                    if raw_chunk == b"":
                        remainder = decoder.decode(b"", final=True)
                        if remainder != "":
                            for ch in remainder:
                                yield ch
                        return
                    text = decoder.decode(raw_chunk, final=False)
                    if text != "":
                        for ch in text:
                            yield ch
            finally:
                termios.tcsetattr(fd, termios.TCSADRAIN, previous_attrs)

        return host_stdin_keys()

    stdin_keys_flow = GeniaFlow(stdin_keys_iterable, label="stdin_keys", close_on_early_termination=True)

    def argv_fn() -> list[str]:
        return list(argv_cache)

    def _ensure_flow(value: Any, name: str) -> GeniaFlow:
        if not isinstance(value, GeniaFlow):
            raise TypeError(f"{name} expected a flow, received {_runtime_type_name(value)}")
        return value

    def _seq_compatible_error(name: str, value: Any) -> None:
        type_name = _runtime_type_name(value)
        msg = f"{name} expected a Seq-compatible value (list or Flow); received {type_name}."
        if isinstance(value, GeniaStdinSource):
            msg += " Use stdin |> lines to adapt stdin into a Flow."
        raise TypeError(msg)

    def ensure_seq_compatible_fn(name: Any, source: Any) -> Any:
        if isinstance(source, list) or isinstance(source, GeniaFlow):
            return source
        _seq_compatible_error(str(name), source)

    def as_seq_fn(value: Any) -> list[Any]:
        if isinstance(value, list):
            return value
        if isinstance(value, str):
            return list(value)
        raise TypeError(f"as_seq expected a list or string, received {_runtime_type_name(value)}.")

    def flow_predicate_fn(value: Any) -> bool:
        return isinstance(value, GeniaFlow)

    def _ensure_callable(value: Any, name: str) -> Callable[..., Any]:
        if not callable(value):
            raise TypeError(f"{name} expected a function, received {_runtime_type_name(value)}")
        return value

    def _maybe_close_iterable(iterable: Any) -> None:
        close = getattr(iterable, "close", None)
        if callable(close):
            close()

    def _finalize_iterable(iterable: Any, *, primary_error: bool) -> None:
        if primary_error:
            try:
                _maybe_close_iterable(iterable)
            except Exception:
                pass
            return
        _maybe_close_iterable(iterable)

    class _FlowTeeState:
        def __init__(self, upstream: GeniaFlow):
            self._upstream = upstream
            self._iterator: Iterator[Any] | None = None
            self._upstream_done = False
            self._buffers = [deque(), deque()]
            self._closed_branches: set[int] = set()

        def _ensure_iterator(self) -> Iterator[Any] | None:
            if self._upstream_done:
                return None
            if self._iterator is None:
                self._iterator = iter(self._upstream.consume())
            return self._iterator

        def _fill_once(self) -> bool:
            iterator = self._ensure_iterator()
            if iterator is None:
                return False
            try:
                item = next(iterator)
            except StopIteration:
                self._upstream_done = True
                return False

            self._buffers[0].append(item)
            self._buffers[1].append(item)
            return True

        def next_item(self, branch_index: int) -> Any:
            while not self._buffers[branch_index]:
                if not self._fill_once():
                    raise StopIteration
            return self._buffers[branch_index].popleft()

        def close_branch(self, branch_index: int) -> None:
            self._closed_branches.add(branch_index)
            if len(self._closed_branches) != 2:
                return
            if self._iterator is not None and self._upstream.close_on_early_termination:
                _maybe_close_iterable(self._iterator)

    def lines_fn(source: Any) -> GeniaFlow:
        if isinstance(source, GeniaFlow):
            upstream = _ensure_flow(source, "lines")

            def iterator() -> Iterable[Any]:
                items = upstream.consume()
                try:
                    for item in items:
                        if not isinstance(item, str):
                            raise TypeError("lines expected string input items")
                        yield item
                finally:
                    if upstream.close_on_early_termination:
                        _maybe_close_iterable(items)

            return GeniaFlow(iterator, label="lines", close_on_early_termination=upstream.close_on_early_termination)

        if isinstance(source, GeniaStdinSource):
            return GeniaFlow(source.iter_lines, label="lines", close_on_early_termination=False)

        if callable(source):
            raw_lines = source()
        else:
            raw_lines = source

        if not isinstance(raw_lines, list):
            raise TypeError("lines expected stdin source, flow, or list of strings")
        if not all(isinstance(item, str) for item in raw_lines):
            raise TypeError("lines expected a list of strings")

        def iterator() -> Iterable[str]:
            for item in raw_lines:
                yield item

        return GeniaFlow(iterator, label="lines")

    def tick_fn(*args: Any) -> GeniaFlow:
        if len(args) != 2:
            raise TypeError(f"evolve expected 2 args, got {len(args)}")

        init_value, step_value = args
        if not callable(step_value):
            raise TypeError(f"evolve expected callable step function, received {_runtime_type_name(step_value)}")

        def iterator() -> Iterable[Any]:
            current = init_value
            yield current
            while True:
                current = _invoke_from_builtin(step_value, [current])
                yield current

        return GeniaFlow(iterator, label="evolve")

    def tee_fn(source: Any) -> list[GeniaFlow]:
        upstream = _ensure_flow(source, "tee")
        state = _FlowTeeState(upstream)

        def branch_flow(branch_index: int) -> GeniaFlow:
            def iterator() -> Iterable[Any]:
                try:
                    while True:
                        try:
                            yield state.next_item(branch_index)
                        except StopIteration:
                            return
                finally:
                    state.close_branch(branch_index)

            return GeniaFlow(iterator, label=f"tee/{branch_index + 1}")

        return [branch_flow(0), branch_flow(1)]

    def _split_flow_pair(value: Any, name: str) -> tuple[GeniaFlow, GeniaFlow]:
        if isinstance(value, (tuple, list)) and len(value) == 2:
            left = _ensure_flow(value[0], name)
            right = _ensure_flow(value[1], name)
            return left, right
        raise TypeError(f"{name} expected (flow1, flow2) pair or two flow arguments")

    def merge_flow_fn(*args: Any) -> GeniaFlow:
        if len(args) == 1:
            first_flow, second_flow = _split_flow_pair(args[0], "merge")
        elif len(args) == 2:
            first_flow = _ensure_flow(args[0], "merge")
            second_flow = _ensure_flow(args[1], "merge")
        else:
            raise TypeError(f"merge expected 1 or 2 args, got {len(args)}")

        def iterator() -> Iterable[Any]:
            first_items = iter(first_flow.consume())
            second_items: Iterator[Any] | None = None
            try:
                for item in first_items:
                    yield item

                second_items = iter(second_flow.consume())
                for item in second_items:
                    yield item
            finally:
                if first_flow.close_on_early_termination:
                    _maybe_close_iterable(first_items)
                if second_items is not None and second_flow.close_on_early_termination:
                    _maybe_close_iterable(second_items)

        return GeniaFlow(
            iterator,
            label="merge",
            close_on_early_termination=(
                first_flow.close_on_early_termination or second_flow.close_on_early_termination
            ),
        )

    def zip_flow_fn(*args: Any) -> GeniaFlow:
        if len(args) == 1:
            first_flow, second_flow = _split_flow_pair(args[0], "zip")
        elif len(args) == 2:
            first_flow = _ensure_flow(args[0], "zip")
            second_flow = _ensure_flow(args[1], "zip")
        else:
            raise TypeError(f"zip expected 1 or 2 args, got {len(args)}")

        def iterator() -> Iterable[Any]:
            first_items = iter(first_flow.consume())
            second_items = iter(second_flow.consume())
            try:
                while True:
                    try:
                        left = next(first_items)
                        right = next(second_items)
                    except StopIteration:
                        return
                    yield [left, right]
            finally:
                if first_flow.close_on_early_termination:
                    _maybe_close_iterable(first_items)
                if second_flow.close_on_early_termination:
                    _maybe_close_iterable(second_items)

        return GeniaFlow(
            iterator,
            label="zip",
            close_on_early_termination=(
                first_flow.close_on_early_termination or second_flow.close_on_early_termination
            ),
        )

    def _seq_transform_error(detail: str) -> None:
        raise RuntimeError(f"invalid-seq-transform-result: {detail}")

    def _seq_transform_result(result: Any, current_state: Any) -> tuple[Any, list[Any], bool]:
        if not isinstance(result, GeniaMap):
            _seq_transform_error(
                f"expected step(state, item) to return a map, received {_runtime_type_name(result)}"
            )

        next_state = result.get("state") if result.has("state") else current_state

        emitted = result.get("emit") if result.has("emit") else []
        if not isinstance(emitted, list):
            _seq_transform_error(f"expected emit to be a list, received {_runtime_type_name(emitted)}")

        halt = result.get("halt") if result.has("halt") else False
        if not isinstance(halt, bool):
            _seq_transform_error(f"expected halt to be a boolean, received {_runtime_type_name(halt)}")

        return next_state, emitted, halt

    def seq_transform_fn(initial_state: Any, step_value: Any, source: Any) -> Any:
        step = _ensure_callable(step_value, "_seq_transform")

        if isinstance(source, list):
            state = initial_state
            output: list[Any] = []
            for item in source:
                result = _invoke_raw_from_builtin(step, [state, item])
                state, emitted, halt = _seq_transform_result(result, state)
                output.extend(emitted)
                if halt:
                    break
            return output

        if isinstance(source, GeniaFlow):
            upstream = source

            def iterator() -> Iterable[Any]:
                state = initial_state
                items = upstream.consume()
                primary_error = False
                try:
                    for item in items:
                        result = _invoke_raw_from_builtin(step, [state, item])
                        state, emitted, halt = _seq_transform_result(result, state)
                        for emitted_item in emitted:
                            yield emitted_item
                        if halt:
                            return
                except Exception:
                    primary_error = True
                    raise
                finally:
                    if upstream.close_on_early_termination:
                        _finalize_iterable(items, primary_error=primary_error)

            return GeniaFlow(
                iterator,
                label="_seq_transform",
                close_on_early_termination=upstream.close_on_early_termination,
            )

        raise TypeError(
            f"_seq_transform expected list or flow as third argument, received {_runtime_type_name(source)}"
        )

    def map_flow_fn(fn_value: Any, source: Any) -> Any:
        mapper = _ensure_callable(fn_value, "map")
        if isinstance(source, GeniaFlow):
            upstream = source

            def iterator() -> Iterable[Any]:
                items = upstream.consume()
                primary_error = False
                try:
                    for item in items:
                        yield mapper(item)
                except Exception:
                    primary_error = True
                    raise
                finally:
                    if upstream.close_on_early_termination:
                        _finalize_iterable(items, primary_error=primary_error)

            return GeniaFlow(iterator, label="map", close_on_early_termination=upstream.close_on_early_termination)
        if not isinstance(source, list):
            raise TypeError("map expected a flow or list")
        return [mapper(item) for item in source]

    def filter_flow_fn(predicate_value: Any, source: Any) -> Any:
        predicate = _ensure_callable(predicate_value, "filter")
        if isinstance(source, GeniaFlow):
            upstream = source

            def iterator() -> Iterable[Any]:
                items = upstream.consume()
                primary_error = False
                try:
                    for item in items:
                        if truthy(predicate(item)):
                            yield item
                except Exception:
                    primary_error = True
                    raise
                finally:
                    if upstream.close_on_early_termination:
                        _finalize_iterable(items, primary_error=primary_error)

            return GeniaFlow(iterator, label="filter", close_on_early_termination=upstream.close_on_early_termination)
        if not isinstance(source, list):
            raise TypeError("filter expected a flow or list")
        return [item for item in source if predicate(item)]

    def take_fn(n: Any, source: Any) -> GeniaFlow:
        if not isinstance(n, int) or isinstance(n, bool):
            raise TypeError("take expected an integer count as first argument")
        upstream = _ensure_flow(source, "take")

        def iterator() -> Iterable[Any]:
            items = iter(upstream.consume())
            if n <= 0:
                if upstream.close_on_early_termination:
                    _finalize_iterable(items, primary_error=False)
                return
            remaining = n
            primary_error = False
            try:
                while remaining > 0:
                    try:
                        item = next(items)
                    except StopIteration:
                        return
                    yield item
                    remaining -= 1
            except Exception:
                primary_error = True
                raise
            finally:
                if upstream.close_on_early_termination:
                    _finalize_iterable(items, primary_error=primary_error)

        return GeniaFlow(iterator, label="take", close_on_early_termination=upstream.close_on_early_termination)

    def head_fn(*args: Any) -> GeniaFlow:
        if len(args) == 1:
            return take_fn(1, args[0])
        if len(args) == 2:
            return take_fn(args[0], args[1])
        raise TypeError(f"head expected 1 or 2 args, got {len(args)}")

    def scan_fn(step_value: Any, initial_state: Any, source: Any) -> Any:
        step = _ensure_callable(step_value, "scan")
        if isinstance(source, list):
            state = initial_state
            result = []
            for item in source:
                step_result = _invoke_from_builtin(step, [state, item])
                if not isinstance(step_result, list) or len(step_result) != 2:
                    raise TypeError(
                        "scan expected step(state, item) to return [next_state, output], "
                        f"received {_runtime_type_name(step_result)}"
                    )
                state = step_result[0]
                result.append(step_result[1])
            return result
        if not isinstance(source, GeniaFlow):
            _seq_compatible_error("scan", source)
        upstream = source

        def iterator() -> Iterable[Any]:
            state = initial_state
            items = upstream.consume()
            primary_error = False
            try:
                for item in items:
                    result = _invoke_from_builtin(step, [state, item])
                    if not isinstance(result, list) or len(result) != 2:
                        raise TypeError(
                            "scan expected step(state, item) to return [next_state, output], "
                            f"received {_runtime_type_name(result)}"
                        )
                    state = result[0]
                    yield result[1]
            except Exception:
                primary_error = True
                raise
            finally:
                if upstream.close_on_early_termination:
                    _finalize_iterable(items, primary_error=primary_error)

        return GeniaFlow(iterator, label="scan", close_on_early_termination=upstream.close_on_early_termination)

    def seq_type_error_fn(name: Any, value: Any) -> None:
        _seq_compatible_error(str(name), value)

    def _ensure_rule_values(rule_values: list[Any]) -> list[Any]:
        for index, rule_value in enumerate(rule_values, start=1):
            if not callable(rule_value):
                raise TypeError(f"rules expected rule {index} to be a function")
        return rule_values

    def rules_prepare_fn(rule_values: Any) -> list[Any]:
        if not isinstance(rule_values, list):
            raise TypeError("rules expected an internal list of rule functions")
        return list(_ensure_rule_values(list(rule_values)))

    def rules_error_fn(rule_index: Any, detail: Any) -> Any:
        if not isinstance(rule_index, int) or isinstance(rule_index, bool):
            raise TypeError("_rules_error expected an integer rule index")
        raise RuntimeError(f"invalid-rules-result: rule {rule_index} {_ensure_string(detail, '_rules_error')}")

    def flow_debug_fn(value: Any) -> str:
        return format_debug(value)

    def rules_kernel_fn(step_value: Any, source: Any) -> GeniaFlow:
        step = _ensure_callable(step_value, "rules")
        upstream = _ensure_flow(source, "rules")

        def iterator() -> Iterable[Any]:
            current_ctx: Any = GeniaMap()
            items = upstream.consume()
            try:
                for item in items:
                    result = _invoke_from_builtin(step, [item, current_ctx])
                    if not isinstance(result, GeniaMap):
                        raise RuntimeError("_rules_kernel expected a map result")

                    if not result.has("emit"):
                        raise RuntimeError("_rules_kernel expected emit to be present")
                    emitted = result.get("emit")
                    if not isinstance(emitted, list):
                        raise RuntimeError("_rules_kernel expected emit to be a list")

                    if not result.has("ctx"):
                        raise RuntimeError("_rules_kernel expected ctx to be present")
                    current_ctx = result.get("ctx")

                    for value in emitted:
                        yield value
            finally:
                if upstream.close_on_early_termination:
                    _maybe_close_iterable(items)

        return GeniaFlow(iterator, label="rules", close_on_early_termination=upstream.close_on_early_termination)

    def keep_some_else_fn(stage_value: Any, dead_value: Any, source: Any, name: str = "keep_some_else") -> GeniaFlow:
        """Keep stage results that are `some`, sending `none` items to `dead_value`.

        `name` is the public function reported when a stage returns anything
        else: `keep_some(stage, flow)` passes its own name.
        """
        stage = _ensure_callable(stage_value, name)
        dead_handler = _ensure_callable(dead_value, name)
        upstream = _ensure_flow(source, name)

        def iterator() -> Iterable[Any]:
            """Yield each `some` value, routing `none` items and raising on anything else."""
            items = upstream.consume()
            try:
                for item in items:
                    result = _invoke_from_builtin(stage, [item])
                    if isinstance(result, GeniaOptionSome):
                        yield result.value
                        continue
                    if isinstance(result, GeniaOptionNone):
                        _invoke_from_builtin(dead_handler, [item])
                        continue
                    raise TypeError(
                        f"{name} expected stage(item) to return some(...) or none(...), "
                        f"received {_runtime_type_name(result)}"
                    )
            finally:
                if upstream.close_on_early_termination:
                    _maybe_close_iterable(items)

        return GeniaFlow(iterator, label="keep_some_else", close_on_early_termination=upstream.close_on_early_termination)

    def keep_some_fn(source: Any) -> GeniaFlow:
        upstream = _ensure_flow(source, "keep_some")

        def iterator() -> Iterable[Any]:
            items = upstream.consume()
            try:
                for item in items:
                    if isinstance(item, GeniaOptionSome):
                        yield item.value
                        continue
                    if isinstance(item, GeniaOptionNone):
                        continue
                    raise TypeError(
                        "keep_some expected items to be some(...) or none(...), "
                        f"received {_runtime_type_name(item)}"
                    )
            finally:
                if upstream.close_on_early_termination:
                    _maybe_close_iterable(items)

        return GeniaFlow(iterator, label="keep_some", close_on_early_termination=upstream.close_on_early_termination)

    def each_fn(fn_value: Any, source: Any) -> Any:
        effect = _ensure_callable(fn_value, "each")
        if isinstance(source, list):
            items = list(source)

            def iterator() -> Iterable[Any]:
                for item in items:
                    effect(item)
                    yield item

            return GeniaFlow(iterator, label="each")

        if not isinstance(source, GeniaFlow):
            _seq_compatible_error("each", source)

        upstream = source

        def iterator() -> Iterable[Any]:
            items = upstream.consume()
            primary_error = False
            try:
                for item in items:
                    effect(item)
                    yield item
            except Exception:
                primary_error = True
                raise
            finally:
                if upstream.close_on_early_termination:
                    _finalize_iterable(items, primary_error=primary_error)

        return GeniaFlow(iterator, label="each", close_on_early_termination=upstream.close_on_early_termination)

    def collect_fn(source: Any) -> list[Any]:
        if isinstance(source, list):
            return list(source)
        if not isinstance(source, GeniaFlow):
            _seq_compatible_error("collect", source)

        flow = source
        items = flow.consume()
        primary_error = False
        try:
            return list(items)
        except Exception:
            primary_error = True
            raise
        finally:
            if flow.close_on_early_termination:
                _finalize_iterable(items, primary_error=primary_error)

    def collect_validated_fn(source: Any) -> GeniaMap:
        clean: list[Any] = []
        diagnostics: list[Any] = []

        if isinstance(source, list):
            items: Iterable[Any] = source
            close_source: Any = None
        elif isinstance(source, GeniaFlow):
            items = source.consume()
            close_source = source
        else:
            _seq_compatible_error("collect_validated", source)

        primary_error = False
        try:
            for index, item in enumerate(items):
                if isinstance(item, GeniaOptionSome):
                    clean.append(item.value)
                    continue

                if isinstance(item, GeniaOptionNone):
                    diagnostics.append(
                        GeniaMap()
                        .put("index", index)
                        .put("kind", symbol("skipped"))
                        .put("reason", item.reason)
                        .put("context", GeniaOptionSome(item.context) if item.context is not None else OPTION_NONE)
                    )
                    continue

                if isinstance(item, GeniaOptionErr):
                    diagnostics.append(
                        GeniaMap()
                        .put("index", index)
                        .put("kind", symbol("error"))
                        .put("reason", item.reason)
                        .put("context", GeniaOptionSome(item.context) if item.context is not None else OPTION_NONE)
                    )
                    continue

                raise TypeError(
                    "collect_validated expected Outcome items, "
                    f"received {_runtime_type_name(item)} at index {index}"
                )
        except Exception:
            primary_error = True
            raise
        finally:
            if isinstance(close_source, GeniaFlow) and close_source.close_on_early_termination:
                _finalize_iterable(items, primary_error=primary_error)

        return GeniaMap().put("clean", clean).put("diagnostics", diagnostics)

    def collect_sheet_fn(source: Any) -> Any:
        if isinstance(source, list):
            items: Iterable[Any] = source
            close_source: Any = None
        elif isinstance(source, GeniaFlow):
            items = source.consume()
            close_source = source
        else:
            _seq_compatible_error("collect_sheet", source)

        primary_error = False
        try:
            records = list(items)
        except Exception:
            primary_error = True
            raise
        finally:
            if isinstance(close_source, GeniaFlow) and close_source.close_on_early_termination:
                _finalize_iterable(items, primary_error=primary_error)

        return collect_sheet_records(records)

    def run_fn(source: Any) -> None:
        if isinstance(source, list):
            for _ in source:
                pass
            return None
        if not isinstance(source, GeniaFlow):
            _seq_compatible_error("run", source)

        flow = source
        items = flow.consume()
        primary_error = False
        try:
            for _ in items:
                pass
        except Exception:
            primary_error = True
            raise
        finally:
            if flow.close_on_early_termination:
                _finalize_iterable(items, primary_error=primary_error)
        return None

    def _seq_reduce_fn(f: Any, acc: Any, source: Any) -> Any:
        if isinstance(source, list):
            for item in source:
                acc = _invoke_raw_from_builtin(f, [acc, item])
            return acc
        if not isinstance(source, GeniaFlow):
            _seq_compatible_error("reduce", source)
        flow = source
        items = flow.consume()
        primary_error = False
        try:
            for item in items:
                acc = _invoke_raw_from_builtin(f, [acc, item])
        except Exception:
            primary_error = True
            raise
        finally:
            if flow.close_on_early_termination:
                _finalize_iterable(items, primary_error=primary_error)
        return acc

    _seq_reduce_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]

    def _emit_help(text: str) -> None:
        stdout_sink.write_text(text + "\n")

    def _format_span(span: SourceSpan | None) -> str | None:
        if span is None:
            return None
        return f"{span.filename}:{span.line}"

    def _format_function_shapes(group: GeniaFunctionGroup) -> str:
        """Render the distinct clause shapes ascending by arity (`1, 2, 3+`) or `unknown` when none."""
        shapes = [f"{count}{'+' if kind == 'varargs' else ''}" for kind, count in group.shapes()]
        shapes.sort(key=lambda text: (int(text.rstrip("+")), text.endswith("+")))
        return ", ".join(shapes) if shapes else "unknown"

    def _group_span(group: GeniaFunctionGroup) -> SourceSpan | None:
        """Earliest recorded declaration span among the group's records, else None."""
        spans = [fn.span for fn in group.records if isinstance(fn, GeniaFunction) and fn.span is not None]
        if not spans:
            return None
        return min(spans, key=lambda s: (s.line, s.column, s.end_line, s.end_column))

    def _metadata_doc(metadata: GeniaMap) -> str | None:
        doc_value = metadata.get("doc")
        return doc_value if isinstance(doc_value, str) else None

    def _metadata_summary_lines(metadata: GeniaMap) -> list[str]:
        labels = (
            ("category", "Category"),
            ("stability", "Stability"),
            ("since", "Since"),
            ("deprecated", "Deprecated"),
        )
        lines: list[str] = []
        for key, label in labels:
            value = metadata.get(key)
            if isinstance(value, str):
                lines.append(f"{label}: {value}")
        return lines

    def _describe_function_group(group: GeniaFunctionGroup) -> str:
        """Describe ordinary metadata/shape after checking private closed-value state."""
        if isinstance(group, GeniaClosedFunction):
            group._check_use()
        shapes = _format_function_shapes(group)
        lines = [f"{group.name}/{shapes}"]
        span_text = _format_span(_group_span(group))
        if span_text is not None:
            lines.append(f"Defined at {span_text}")
        lines.append("")
        metadata_doc = _metadata_doc(group.metadata)
        effective_doc = metadata_doc if metadata_doc is not None else group.docstring
        if effective_doc is not None:
            lines.append(render_markdown_docstring(effective_doc))
        else:
            lines.append("No documentation available.")
        metadata_lines = _metadata_summary_lines(group.metadata)
        if metadata_lines:
            lines.append("")
            lines.extend(metadata_lines)
        return "\n".join(lines)

    def _describe_ordinary_view(target: "GeniaLinkedOpenFunction") -> str:
        """Render frozen help-channel facts and canonical clause provenance, without paths."""
        from genia.callable import _format_open_span

        base = target.base
        projection = base.projection
        lines = [f"{base.name} (linked ordinary function view)", ""]
        lines.append(render_markdown_docstring(projection.help_doc)
                     if projection.help_doc is not None else "No documentation available.")
        lines.extend(_metadata_summary_lines(projection.help_metadata))
        for label, module_id, records in [("base", base.module_id, base.clauses),
                *(("contribution", unit.declaring_module_id, unit.clauses) for unit in target.units)]:
            lines.extend(["", f"{label} ({module_id}):"])
            for ordinal, record in enumerate(records, start=1):
                lines.append(f"  {ordinal}. {_format_open_span(record.span, record.closure.module_identity())}")
        return "\n".join(lines)

    def _describe_open_function(target: "GeniaOpenFunction | GeniaLinkedOpenFunction") -> str:
        """R20 help/introspection (contract §7.3): interface name, callable
        shapes, effective documentation, declaration location, and every
        participating unit's clause provenance in deterministic order — base
        first, then contribution units ordered by declaring module identity,
        clauses within each unit by lexical ordinal. No host object address
        or provider-specific representation is exposed."""
        from genia.function_linking import FrozenOrdinaryBase
        if isinstance(target, GeniaLinkedOpenFunction) and isinstance(target.base, FrozenOrdinaryBase):
            return _describe_ordinary_view(target)
        if isinstance(target, GeniaLinkedOpenFunction):
            open_fn = target.base
            units = target.units
        else:
            open_fn = target
            units = ()
        lines = [f"{open_fn.name} (R20 open function)"]
        span_text = _format_span(open_fn.span)
        if span_text is not None:
            lines.append(f"Defined at {span_text}")
        lines.append("")
        interface_doc = _metadata_doc(open_fn.metadata)
        if interface_doc is None:
            interface_doc = open_fn.docstring
        if interface_doc is not None:
            lines.append(render_markdown_docstring(interface_doc))
        else:
            lines.append("No documentation available.")
        metadata_lines = _metadata_summary_lines(open_fn.metadata)
        if metadata_lines:
            lines.append("")
            lines.extend(metadata_lines)
        lines.append("")
        lines.append(f"base ({open_fn.module_id}):")
        for ordinal, record in enumerate(open_fn.clauses, start=1):
            record_span = _format_span(record.span)
            lines.append(f"  {ordinal}. {record_span if record_span is not None else '<no span>'}")
        for unit in sorted(units, key=lambda u: u.declaring_module_id):
            lines.append(f"contribution ({unit.declaring_module_id}):")
            for ordinal, record in enumerate(unit.clauses, start=1):
                record_span = _format_span(record.span)
                lines.append(f"  {ordinal}. {record_span if record_span is not None else '<no span>'}")
        return "\n".join(lines)

    def _describe_runtime_name(name: str, value: Any, metadata: GeniaMap | None = None) -> str:
        kind = "host-backed runtime function" if callable(value) else "named value"
        lines = [name]
        documented = metadata is not None and _metadata_doc(metadata) is not None
        if not callable(value) or not documented:
            lines.extend(["", f"{name} is a {kind} in this phase."])
        if metadata is not None:
            doc_text = _metadata_doc(metadata)
            if doc_text is not None:
                lines.extend(["", render_markdown_docstring(doc_text)])
            metadata_lines = _metadata_summary_lines(metadata)
            if metadata_lines:
                lines.extend(["", *metadata_lines])
        if metadata is None or _metadata_doc(metadata) is None:
            lines.extend(
                [
                    "",
                    "No canonical documentation is registered for this runtime name.",
                    "Use `help()` for the public surface overview.",
                ]
            )
        return "\n".join(lines)

    def _public_autoload_paths() -> list[str]:
        """Return the distinct prelude files in the runtime catalogue, in registration order."""
        paths: list[str] = []
        seen: set[str] = set()
        for _, path in env.runtime_scope().autoloads.items():
            if not path.startswith("std/prelude/") or path in seen:
                continue
            seen.add(path)
            paths.append(path)
        return paths

    def _prelude_family_label(path: str) -> str:
        filename = path.rsplit("/", 1)[-1]
        basename = filename[:-6] if filename.endswith(".genia") else filename
        labels = {
            "actor": "Actor",
            "awk": "AWK",
            "cell": "Cell",
            "cli": "CLI",
            "eval": "Eval",
            "file": "File / zip",
            "flow": "Flow",
            "fn": "Function helpers",
            "io": "I/O",
            "json": "JSON",
            "list": "List",
            "map": "Map",
            "math": "Math",
            "option": "Option",
            "process": "Process",
            "random": "Random",
            "ref": "Ref",
            "stream": "Stream",
            "string": "String",
            "syntax": "Syntax",
            "web": "Web",
        }
        return labels.get(basename, basename)

    def _discover_public_family_names(path: str) -> list[str]:
        """Return the distinct registered names the runtime catalogue maps to prelude file `path`."""
        names: list[str] = []
        seen: set[str] = set()
        for (name, _), candidate_path in env.runtime_scope().autoloads.items():
            if candidate_path != path or name in seen:
                continue
            seen.add(name)
            names.append(name)
        return names

    def _help_public_families() -> list[tuple[str, list[str]]]:
        families: list[tuple[str, list[str]]] = []
        for path in _public_autoload_paths():
            names = _discover_public_family_names(path)
            if names:
                families.append((_prelude_family_label(path), names))
        return families

    def _describe_help_overview() -> str:
        lines = [
            "Genia prototype help",
            "--------------------",
            "Examples:",
            "  1 + 2 * 3",
            '  person = { name: "Maya" }',
            '  unwrap_or("unknown", person |> get("name"))',
            "  [1, 2, 3] |> map((x) -> x + 1)",
            '  unwrap_or(0, "42" |> parse_int)',
            "  quote([a, b, c])",
            '  help("get")',
            '  help("map_put")',
            '  help("spawn")',
            '  help("eval")',
            "",
            "Commands:",
            "  :quit   exit",
            "  :env    show defined names",
            "  :help   show this help",
            "  help(name)   show docs for a public helper or a note for a runtime name",
            "",
            "Public stdlib model:",
            "  Most user-facing helpers live in autoloaded prelude modules.",
            '  `help("name")` autoloads a documented public helper and renders its Markdown docstring.',
            "  Public family names below are derived from registered prelude autoloads.",
            '  Example: `unwrap_or("?", record |> get("user") |> get("name"))` is preferred over helper-heavy safe-chaining and legacy lookup forms.',
            "",
            "Public prelude families discovered from autoload registrations:",
        ]
        for label, names in _help_public_families():
            lines.append(f"  {label}:")
            lines.append(f"    {', '.join(names)}")
        lines.extend(
            [
                "",
                "Intentional host bridge:",
                "  Raw host-backed names stay small and capability-oriented.",
                "  `argv()` and values such as `stdin`, `stdin_keys`, `stdout`, `stderr`, `print`, `log`, `input`, `none`, `force`,",
                "  pair helpers, simulation primitives, and utf8/json/zip bridges remain host-backed in this phase.",
                '  `help("print")` and similar raw bridge names show a generic note instead of a second host-side docs registry.',
            ]
        )
        return "\n".join(lines)

    def _describe_missing_help_name(name: str) -> str:
        return "\n".join(
            [
                f"No public helper or runtime name found: {name}",
                "",
                "Use `help()` for the public surface overview.",
                '`doc("name")` returns none("missing-doc", {name: name}) when a bound name has no doc metadata.',
            ]
        )

    def _help_in_scope(lookup_env: Env, *args: Any) -> None:
        """Render help using explicit lexical lookup while retaining captured runtime catalogue and output sink.

        Accepts zero or one target; string lookup may autoload. Private closed
        values reject noncommitted use before description. Function and
        runtime-name rendering and misuse errors retain the public help contract.
        """
        if len(args) > 1:
            raise TypeError(f"help expected 0 or 1 args, got {len(args)}")
        if len(args) == 1:
            target = args[0]
            original_name: str | None = target if isinstance(target, str) else None
            if isinstance(target, str):
                try:
                    target = lookup_env.get(target)
                except NameError:
                    if lookup_env.try_autoload(target, 0):
                        target = lookup_env.get(target)
                    else:
                        _emit_help(_describe_missing_help_name(target))
                        return
            if isinstance(target, GeniaClosedFunction):
                target._check_use()
            if isinstance(target, (GeniaOpenFunction, GeniaLinkedOpenFunction)):
                _emit_help(_describe_open_function(target))
                return
            if isinstance(target, GeniaFunctionGroup):
                _emit_help(_describe_function_group(target))
                return
            if isinstance(target, GeniaFunction):
                singleton = GeniaFunctionGroup(
                    target.name,
                    functions={target.arity: target},
                    docstring=target.docstring,
                    metadata=lookup_env.get_metadata(target.name),
                )
                _emit_help(_describe_function_group(singleton))
                return
            if original_name is not None:
                _emit_help(_describe_runtime_name(original_name, target, lookup_env.get_metadata(original_name)))
                return
            raise TypeError("help expected a function name or named function")

        _emit_help(_describe_help_overview())

    def help_fn(*args: Any) -> None:
        """Render help through the legacy root-bound callable and captured output sink."""
        return _help_in_scope(env, *args)

    def _doc_in_scope(lookup_env: Env, *args: Any) -> Any:
        """Resolve documentation in the supplied lexical Env, including autoload.

        Private closed values must be committed, even with binding-owned docs.
        Ordinary views use frozen projected doc before alias metadata. Otherwise
        binding metadata precedes legacy docs; explicit interfaces own their docs.
        Missing documentation returns the existing Outcome; invalid
        argument count or non-string names raise TypeError.
        """
        if len(args) != 1:
            raise TypeError(f"doc expected 1 arg, got {len(args)}")
        name = args[0]
        if not isinstance(name, str):
            raise TypeError(f"doc expected a string name, received {_runtime_type_name(name)}")
        try:
            lookup_env.get(name)
        except NameError:
            if lookup_env.try_autoload(name, 0):
                lookup_env.get(name)
            else:
                return make_none("missing-doc", GeniaMap().put("name", name))
        from genia.function_linking import FrozenOrdinaryBase
        target = lookup_env.get(name)
        if isinstance(target, GeniaClosedFunction):
            target._check_use()
        if isinstance(target, GeniaLinkedOpenFunction) and isinstance(target.base, FrozenOrdinaryBase):
            projected = target.base.projection.projected_doc
            return projected if projected is not None else make_none("missing-doc", GeniaMap().put("name", name))
        metadata = lookup_env.get_metadata(name)
        doc_text = _metadata_doc(metadata)
        if doc_text is not None:
            return doc_text
        target = lookup_env.get(name)
        if isinstance(target, GeniaFunctionGroup) and target.docstring is not None:
            return target.docstring
        if isinstance(target, (GeniaOpenFunction, GeniaLinkedOpenFunction)):
            # R20 contract 7.2.1: the interface is the single owner of its
            # documentation; a linked view reports the base's.
            owner = target.base if isinstance(target, GeniaLinkedOpenFunction) else target
            owner_doc = _metadata_doc(owner.metadata)
            if owner_doc is not None:
                return owner_doc
            if owner.docstring is not None:
                return owner.docstring
        return make_none("missing-doc", GeniaMap().put("name", name))

    def doc_fn(*args: Any) -> Any:
        """`doc(name)`: the documentation string for the bound name, or `none("missing-doc")`.

        Precedence is `@doc` binding metadata, then a function group's legacy
        docstring; an R20 open interface or linked view reports the interface's
        own `@doc` (an explicit view reports its base's). Ordinary views instead
        return their frozen projected-doc channel, ignoring alias overlays.
        Raises TypeError for a wrong
        argument count or a non-string name. Autoloads a prelude name once.
        """
        return _doc_in_scope(env, *args)

    def _meta_in_scope(lookup_env: Env, *args: Any) -> Any:
        """Resolve metadata in the supplied lexical Env, including autoload.

        Private closed values must be committed before any metadata is read.
        Ordinary views return frozen defining-slot metadata, ignoring alias
        overlays; explicit views retain interface-owned metadata. Missing names return the
        existing Outcome; invalid argument count or names raise TypeError.
        """
        if len(args) != 1:
            raise TypeError(f"meta expected 1 arg, got {len(args)}")
        name = args[0]
        if not isinstance(name, str):
            raise TypeError(f"meta expected a string name, received {_runtime_type_name(name)}")
        try:
            lookup_env.get(name)
        except NameError:
            if lookup_env.try_autoload(name, 0):
                lookup_env.get(name)
            else:
                return make_none("missing-meta", GeniaMap().put("name", name))
        target = lookup_env.get(name)
        if isinstance(target, GeniaClosedFunction):
            target._check_use()
        from genia.function_linking import FrozenOrdinaryBase
        if isinstance(target, GeniaLinkedOpenFunction) and isinstance(target.base, FrozenOrdinaryBase):
            return target.base.projection.binding_metadata
        if isinstance(target, (GeniaOpenFunction, GeniaLinkedOpenFunction)):
            # R20 contract 7.2.1: interface metadata is owned by the interface.
            return (target.base if isinstance(target, GeniaLinkedOpenFunction) else target).metadata
        return lookup_env.get_metadata(name)

    def meta_fn(*args: Any) -> Any:
        """`meta(name)`: the metadata map attached to the bound name, or `none("missing-meta")`.

        An R20 open interface or linked view returns the interface's own
        metadata map (an explicit view returns its base's); ordinary views return
        their frozen defining-slot channel. Other names return their binding
        metadata. Raises TypeError for a wrong argument count or a
        non-string name. Autoloads a prelude name once.
        """
        return _meta_in_scope(env, *args)

    def _scope_binder(target: Callable[..., Any], in_scope: Callable[..., Any]) -> Callable[[Env], Callable[..., Any]]:
        """Return the builder of `target` bound to a lexical scope (F2/P2-D, contract 16.2).

        The bound callable resolves names through `in_scope(lookup_env, ...)` where
        `lookup_env` is the scope in which the reflective identifier was evaluated.
        It is not itself bindable, so aliases, parameters and higher-order passing
        keep the scope of the original evaluation (an explicit grant).
        """

        def bind(lookup_env: Env) -> Callable[..., Any]:
            """Build the callable of `target` that resolves names in `lookup_env`."""

            def bound(*args: Any) -> Any:
                """Run the reflective operation with this callable's captured lookup scope."""
                return in_scope(lookup_env, *args)

            bound.__name__ = target.__name__
            bound.__doc__ = target.__doc__
            return bound

        return bind

    for _reflective, _in_scope in ((help_fn, _help_in_scope), (doc_fn, _doc_in_scope), (meta_fn, _meta_in_scope)):
        # Value-based marking: only these original runtime targets are bindable; a
        # user rebinding the same names keeps an ordinary, unmarked value.
        setattr(_reflective, Env.SCOPE_BINDER_ATTR, _scope_binder(_reflective, _in_scope))

    def ref_fn(*args: Any) -> GeniaRef:
        if len(args) == 0:
            return GeniaRef()
        if len(args) == 1:
            return GeniaRef(args[0])
        raise TypeError(f"ref expected 0 or 1 args, got {len(args)}")

    def force_fn(value: Any) -> Any:
        if isinstance(value, GeniaPromise):
            return value.force()
        return value

    def syntax_self_evaluating_fn(expr: Any) -> bool:
        if expr is None or isinstance(expr, GeniaOptionNone):
            return True
        if isinstance(expr, bool):
            return True
        if isinstance(expr, (int, float)) and not isinstance(expr, bool):
            return True
        if isinstance(expr, (GeniaDecimal, GeniaRational)):
            return True
        if isinstance(expr, str):
            return True
        return False

    def syntax_symbol_expr_fn(expr: Any) -> bool:
        return isinstance(expr, GeniaSymbol)

    def syntax_error_fn(message: Any) -> Any:
        raise TypeError(_ensure_string(message, "_syntax_error"))

    def cons_fn(head: Any, tail: Any) -> GeniaPair:
        return GeniaPair(head, tail)

    def car_fn(value: Any) -> Any:
        if not isinstance(value, GeniaPair):
            raise TypeError("car expected a pair")
        return value.head

    def cdr_fn(value: Any) -> Any:
        if _is_nil_none(value) or value is None:
            return OPTION_NONE
        if not isinstance(value, GeniaPair):
            raise TypeError("cdr expected a pair")
        return value.tail

    def pair_fn(value: Any) -> bool:
        return isinstance(value, GeniaPair)

    def null_fn(value: Any) -> bool:
        return value is None or _is_nil_none(value)

    def ref_get_fn(ref_value: Any) -> Any:
        if not isinstance(ref_value, GeniaRef):
            raise TypeError("ref_get expected a ref")
        return ref_value.get()

    def ref_set_fn(ref_value: Any, value: Any) -> Any:
        if not isinstance(ref_value, GeniaRef):
            raise TypeError("ref_set expected a ref as first argument")
        return ref_value.set(value)

    def ref_is_set_fn(ref_value: Any) -> bool:
        if not isinstance(ref_value, GeniaRef):
            raise TypeError("ref_is_set expected a ref")
        return ref_value.is_set()

    def ref_update_fn(ref_value: Any, updater: Any) -> Any:
        if not isinstance(ref_value, GeniaRef):
            raise TypeError("ref_update expected a ref as first argument")
        if not callable(updater):
            raise TypeError("ref_update expected a function as second argument")
        return ref_value.update(updater)

    def _ensure_cell(cell_value: Any, name: str) -> GeniaCell:
        if not isinstance(cell_value, GeniaCell):
            raise TypeError(f"{name} expected a cell as first argument")
        return cell_value

    def cell_new_fn(initial: Any) -> GeniaCell:
        return GeniaCell(GeniaRef(initial))

    def cell_with_state_fn(state_ref: Any) -> GeniaCell:
        if not isinstance(state_ref, GeniaRef):
            raise TypeError("cell_with_state expected a ref")
        return GeniaCell(state_ref)

    def cell_send_fn(cell_value: Any, update_fn: Any) -> None:
        cell = _ensure_cell(cell_value, "cell_send")
        if not callable(update_fn):
            raise TypeError("cell_send expected a function as second argument")
        if _stage_cell_action("cell_send", cell, update_fn):
            return None
        cell.send(update_fn)
        return None

    def cell_get_fn(cell_value: Any) -> Any:
        cell = _ensure_cell(cell_value, "cell_get")
        return cell.get()

    def cell_failed_fn(cell_value: Any) -> bool:
        cell = _ensure_cell(cell_value, "cell_failed?")
        return cell.failed()

    def cell_error_fn(cell_value: Any) -> Any:
        cell = _ensure_cell(cell_value, "cell_error")
        return cell.error_option()

    def restart_cell_fn(cell_value: Any, new_state: Any) -> Any:
        cell = _ensure_cell(cell_value, "restart_cell")
        return cell.restart(new_state)

    def cell_status_fn(cell_value: Any) -> str:
        cell = _ensure_cell(cell_value, "cell_status")
        return cell.status()

    def cell_alive_fn(cell_value: Any) -> bool:
        cell = _ensure_cell(cell_value, "cell_alive?")
        return cell.is_alive()

    def cell_stop_fn(cell_value: Any) -> None:
        cell = _ensure_cell(cell_value, "cell_stop")
        cell.stop()
        return None

    def spawn_fn(handler: Any) -> GeniaProcess:
        if not callable(handler):
            raise TypeError("spawn expected a function")
        return GeniaProcess(handler)

    def send_fn(process: Any, message: Any) -> None:
        if not isinstance(process, GeniaProcess):
            raise TypeError("send expected a process as first argument")
        if _stage_cell_action("process_send", process, message):
            return None
        process.send(message)
        return None

    def process_alive_fn(process: Any) -> bool:
        """Implement `process_alive?` with process-handle type checking."""

        if not isinstance(process, GeniaProcess):
            raise TypeError("process_alive? expected a process")
        return process.is_alive()

    def process_failed_fn(process: Any) -> bool:
        """Implement `process_failed?` with process-handle type checking."""

        if not isinstance(process, GeniaProcess):
            raise TypeError("process_failed? expected a process")
        return process.failed()

    def process_error_fn(process: Any) -> Any:
        """Return `some(error)` for failed processes, otherwise `none`."""

        if not isinstance(process, GeniaProcess):
            raise TypeError("process_error expected a process")
        err = process.error()
        if err is not None:
            return GeniaOptionSome(err)
        return OPTION_NONE

    _ACTOR_EFFECT_ERROR = (
        'actor handler must return ["ok", new_state], '
        '["reply", new_state, response], or ["stop", reason, new_state], '
        "got: {value}"
    )

    def actor_validate_effect_fn(result: Any, cell: Any) -> Any:
        if isinstance(result, list):
            if len(result) == 2 and result[0] == "ok":
                return result[1]
            if len(result) == 3 and result[0] == "reply":
                return result[1]  # discard response for fire-and-forget
            if len(result) == 3 and result[0] == "stop":
                _stage_cell_action("cell_stop", cell, None)
                return result[2]
        raise TypeError(
            _ACTOR_EFFECT_ERROR.format(value=format_debug(result))
        )

    def actor_call_update_fn(handler: Any, msg: Any, reply_ref: Any, state: Any, cell: Any) -> Any:
        if not isinstance(reply_ref, GeniaRef):
            raise TypeError("_actor_call_update expected a ref for reply")
        try:
            ctx = GeniaMap({"reply_to": reply_ref})
            result = handler(state, msg, ctx)
            if isinstance(result, list):
                if len(result) == 3 and result[0] == "reply":
                    reply_ref.set(result[2])
                    return result[1]
                if len(result) == 2 and result[0] == "ok":
                    reply_ref.set(result[1])
                    return result[1]
                if len(result) == 3 and result[0] == "stop":
                    reply_ref.set(make_none("actor-stopped"))
                    _stage_cell_action("cell_stop", cell, None)
                    return result[2]
            raise TypeError(
                _ACTOR_EFFECT_ERROR.format(value=format_debug(result))
            )
        except BaseException:
            if not reply_ref.is_set():
                reply_ref.set(make_none("actor-error"))
            raise

    def _ensure_map(value: Any, name: str) -> GeniaMap:
        if not isinstance(value, GeniaMap):
            raise TypeError(f"{name} expected a map as first argument, received {_runtime_type_name(value)}")
        return value

    def _ensure_list_of_strings(value: Any, name: str) -> list[str]:
        if not isinstance(value, list):
            raise TypeError(f"{name} expected a list of strings, received {_runtime_type_name(value)}")
        if not all(isinstance(item, str) for item in value):
            raise TypeError(f"{name} expected a list of strings, received list")
        return value

    def _map_from_string_names(names: list[str]) -> GeniaMap:
        result = GeniaMap()
        for name in names:
            result = result.put(name, True)
        return result

    def cli_spec_fn(spec: Any) -> GeniaMap:
        if spec is None or _is_nil_none(spec):
            flags = GeniaMap()
            options = GeniaMap()
            aliases = GeniaMap()
        else:
            if not isinstance(spec, GeniaMap):
                raise TypeError("cli_parse expected spec to be a map")

            flags_raw = spec.get("flags", None)
            options_raw = spec.get("options", None)
            aliases_raw = spec.get("aliases", None)

            flags_list = _ensure_list_of_strings(flags_raw, "cli_parse spec.flags") if flags_raw is not None else []
            options_list = _ensure_list_of_strings(options_raw, "cli_parse spec.options") if options_raw is not None else []
            flags = _map_from_string_names(flags_list)
            options = _map_from_string_names(options_list)
            aliases = GeniaMap()

            if aliases_raw is not None:
                if not isinstance(aliases_raw, GeniaMap):
                    raise TypeError("cli_parse spec.aliases expected a map")
                for _, (raw_key, raw_value) in aliases_raw._entries.items():
                    if not isinstance(raw_key, str) or not isinstance(raw_value, str):
                        raise TypeError("cli_parse spec.aliases expected string keys and values")
                    aliases = aliases.put(raw_key, raw_value)

        return GeniaMap().put("flags", flags).put("options", options).put("aliases", aliases)

    def cli_chars_fn(value: Any) -> list[str]:
        if not isinstance(value, str):
            raise TypeError("cli_parse expected a list of strings")
        return list(value)

    def cli_type_error_fn(message: Any) -> Any:
        raise TypeError(_ensure_string(message, "cli_parse"))

    def cli_value_error_fn(message: Any) -> Any:
        raise ValueError(_ensure_string(message, "cli_parse"))

    def cli_flag_fn(opts: Any, name: Any) -> bool:
        genia_map = _ensure_map(opts, "cli_flag?")
        key = _ensure_string(name, "cli_flag?")
        return bool(genia_map.get(key, False))

    def cli_option_fn(opts: Any, name: Any) -> Any:
        genia_map = _ensure_map(opts, "cli_option")
        key = _ensure_string(name, "cli_option")
        return genia_map.get(key)

    def cli_option_or_fn(opts: Any, name: Any, default: Any) -> Any:
        genia_map = _ensure_map(opts, "cli_option_or")
        key = _ensure_string(name, "cli_option_or")
        value = genia_map.get(key, _UNSET)
        return default if value is _UNSET else value

    def map_new_fn(*args: Any) -> GeniaMap:
        if len(args) != 0:
            raise TypeError(f"map_new expected 0 args, got {len(args)}")
        return GeniaMap()

    def map_get_fn(map_value: Any, key: Any) -> Any:
        genia_map = _ensure_map(map_value, "map_get")
        return genia_map.get(key)

    def map_put_fn(map_value: Any, key: Any, value: Any) -> GeniaMap:
        genia_map = _ensure_map(map_value, "map_put")
        return genia_map.put(key, value)

    def map_has_fn(map_value: Any, key: Any) -> bool:
        genia_map = _ensure_map(map_value, "map_has?")
        return genia_map.has(key)

    def map_remove_fn(map_value: Any, key: Any) -> GeniaMap:
        genia_map = _ensure_map(map_value, "map_remove")
        return genia_map.remove(key)

    def map_count_fn(map_value: Any) -> int:
        genia_map = _ensure_map(map_value, "map_count")
        return genia_map.count()

    def map_items_fn(map_value: Any) -> int:
        genia_map = _ensure_map(map_value, "map_items")
        return genia_map.items()

    def pairs_error_fn(position: Any, value: Any) -> Any:
        if position == "first":
            raise TypeError(f"pairs expected a list as first argument, received {_runtime_type_name(value)}")
        if position == "second":
            raise TypeError(f"pairs expected a list as second argument, received {_runtime_type_name(value)}")
        raise TypeError("pairs internal error expected argument position 'first' or 'second'")

    def _validate_record_map(record: Any, name: str) -> GeniaMap:
        if not isinstance(record, GeniaMap):
            raise TypeError(f"{name} expected a record map, received {_runtime_type_name(record)}")
        return record

    def _validation_path_segments(field: Any) -> list[str] | None:
        if not isinstance(field, str) or "." not in field:
            return None
        segments = field.split(".")
        if any(segment == "" for segment in segments):
            return None
        return segments

    def _validation_field_lookup(record: GeniaMap, field: Any) -> tuple[bool, Any]:
        if record.has(field):
            return True, record.get(field)

        segments = _validation_path_segments(field)
        if segments is None:
            return False, None

        current: Any = record
        for segment in segments:
            if not isinstance(current, GeniaMap) or not current.has(segment):
                return False, None
            current = current.get(segment)
        return True, current

    def _validation_join_path(prefix: Any, field: Any) -> Any:
        if not isinstance(prefix, str) or not isinstance(field, str):
            return field
        if prefix == field or prefix.endswith(f".{field}"):
            return prefix
        return f"{prefix}.{field}"

    def _validation_prefix_diagnostic_field(result: Any, field: Any) -> Any:
        if not isinstance(result, GeniaOptionErr):
            return result
        context = result.context
        if not isinstance(context, GeniaMap) or not context.has("field"):
            return result
        diagnostic_field = context.get("field")
        prefixed_field = _validation_join_path(field, diagnostic_field)
        if prefixed_field == diagnostic_field:
            return result
        return GeniaOptionErr(result.reason, context.put("field", prefixed_field))

    def _validate_diagnostic_context(record: GeniaMap, field: Any, reason: str) -> GeniaMap:
        context = GeniaMap()
        if record.has("row"):
            context = context.put("row", record.get("row"))
        return context.put("field", field).put("reason", reason)

    def validate_required_fn(field: Any, record: Any) -> Any:
        record_map = _validate_record_map(record, "validate_required")
        found, _ = _validation_field_lookup(record_map, field)
        if found:
            return GeniaOptionSome(record_map)
        context = _validate_diagnostic_context(record_map, field, "missing required field")
        return GeniaOptionErr("missing required field", context)

    def _is_validation_callable(value: Any) -> bool:
        return isinstance(value, (GeniaFunctionGroup, GeniaMap, str)) or callable(value)

    def validate_optional_fn(*args: Any) -> Any:
        if len(args) not in (2, 3):
            raise TypeError(f"validate_optional expected 2 or 3 arguments, got {len(args)}")

        field, record = args[0], args[1]
        validator = args[2] if len(args) == 3 else _UNSET

        record_map = _validate_record_map(record, "validate_optional")
        if validator is not _UNSET and not _is_validation_callable(validator):
            raise TypeError("validate_optional expected validator to be callable")

        found, value = _validation_field_lookup(record_map, field)
        if not found:
            reason = GeniaMap().put("field", field).put("reason", symbol("missing_optional_field"))
            return GeniaOptionNone(reason)

        if validator is _UNSET:
            return GeniaOptionSome(value, GeniaMap().put("field", field))

        result = _invoke_raw_from_builtin(validator, [value])
        if isinstance(result, GeniaOptionSome):
            return result
        if isinstance(result, GeniaOptionErr):
            return _validation_prefix_diagnostic_field(result, field)
        if isinstance(result, GeniaOptionNone):
            context = GeniaMap().put("field", field).put("validator_result", result)
            return GeniaOptionErr(symbol("optional_field_validator_returned_none"), context)
        raise TypeError(
            "validate_optional validator must return an Outcome, "
            f"received {_runtime_type_name(result)}"
        )

    def validate_field_fn(field: Any, predicate: Any, expected: Any, record: Any) -> Any:
        if not _is_validation_callable(predicate):
            raise TypeError("validate_field expected predicate to be callable")

        record_map = _validate_record_map(record, "validate_field")
        found, actual = _validation_field_lookup(record_map, field)
        if not found:
            context = _validate_diagnostic_context(record_map, field, "missing required field")
            return GeniaOptionErr("missing required field", context)

        if _invoke_raw_from_builtin(predicate, [actual]) == True:  # noqa: E712
            return GeniaOptionSome(record_map)

        context = GeniaMap()
        if record_map.has("row"):
            context = context.put("row", record_map.get("row"))
        context = (
            context.put("field", field)
            .put("expected", expected)
            .put("actual", actual)
            .put("reason", "invalid field")
        )
        return GeniaOptionErr("invalid field", context)

    def _validate_record_context(context: Any, diagnostics: list[Any]) -> GeniaMap:
        if isinstance(context, GeniaMap):
            record_context = context
        elif context is _UNSET:
            record_context = GeniaMap()
        else:
            record_context = GeniaMap().put("context", context)
        return record_context.put("diagnostics", diagnostics)

    def _is_validation_outcome(value: Any) -> bool:
        return isinstance(value, (GeniaOptionSome, GeniaOptionNone, GeniaOptionErr))

    def validate_each_fn(source: Any, validator: Any) -> Any:
        if not isinstance(source, (list, GeniaFlow)):
            raise TypeError(
                "validate_each expected a list or Flow source, "
                f"received {_runtime_type_name(source)}"
            )
        if not _is_validation_callable(validator):
            raise TypeError("validate_each expected validator to be callable")

        def validate_one(item: Any, index: int) -> Any:
            if isinstance(item, (GeniaOptionErr, GeniaOptionNone)):
                return item
            target = item.value if isinstance(item, GeniaOptionSome) else item
            result = _invoke_raw_from_builtin(validator, [target])
            if _is_validation_outcome(result):
                return result
            raise TypeError(
                "validate_each expected validator to return an Outcome, "
                f"received {_runtime_type_name(result)} at index {index}"
            )

        if isinstance(source, GeniaFlow):
            upstream = source

            def iterator() -> Iterable[Any]:
                items = upstream.consume()
                primary_error = False
                try:
                    for index, item in enumerate(items):
                        yield validate_one(item, index)
                except Exception:
                    primary_error = True
                    raise
                finally:
                    if upstream.close_on_early_termination:
                        _finalize_iterable(items, primary_error=primary_error)

            return GeniaFlow(
                iterator,
                label="validate_each",
                close_on_early_termination=upstream.close_on_early_termination,
            )

        outcomes: list[Any] = []
        for index, item in enumerate(source):
            outcomes.append(validate_one(item, index))
        return outcomes

    def validate_record_fn(*args: Any) -> Any:
        if len(args) not in (2, 3):
            raise TypeError(f"validate_record expected 2 or 3 arguments, got {len(args)}")

        record_map = _validate_record_map(args[0], "validate_record")
        validators = args[1]
        context = args[2] if len(args) == 3 else _UNSET
        if not isinstance(validators, GeniaMap):
            raise TypeError(
                "validate_record expected validators to be a map, "
                f"received {_runtime_type_name(validators)}"
            )

        clean = GeniaMap()
        diagnostics: list[Any] = []
        for field, validator in validators.items():
            if not _is_validation_callable(validator):
                raise TypeError(
                    "validate_record expected validator for field "
                    f"{format_debug(field)} to be callable"
                )

            result = _invoke_raw_from_builtin(validator, [record_map])
            if isinstance(result, GeniaOptionSome):
                value = result.value
                if value is record_map:
                    found, field_value = _validation_field_lookup(record_map, field)
                    if found:
                        value = field_value
                clean = clean.put(field, value)
                continue
            if isinstance(result, GeniaOptionNone):
                continue  # successful absence: do not contribute to clean_record
            if isinstance(result, GeniaOptionErr):
                diagnostic_context = result.context if result.context is not None else OPTION_NONE
                diagnostics.append(
                    GeniaMap()
                    .put("field", field)
                    .put("status", symbol("error"))
                    .put("reason", result.reason)
                    .put("context", diagnostic_context)
                )
                continue
            raise TypeError(
                "validate_record validator for field "
                f"{format_debug(field)} must return an Outcome, "
                f"received {_runtime_type_name(result)}"
            )

        if diagnostics:
            return GeniaOptionErr(
                symbol("record_validation_failed"),
                _validate_record_context(context, diagnostics),
            )
        if context is _UNSET:
            return GeniaOptionSome(clean)
        return GeniaOptionSome(clean, context)

    def diagnostic_error_fn(index: Any, field: Any, reason: Any, context: Any) -> GeniaMap:
        return (
            GeniaMap()
            .put("index", index)
            .put("field", field)
            .put("kind", symbol("error"))
            .put("reason", reason)
            .put("context", context)
        )

    diagnostic_error_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]

    def diagnostic_skipped_fn(index: Any, field: Any, reason: Any, context: Any) -> GeniaMap:
        return (
            GeniaMap()
            .put("index", index)
            .put("field", field)
            .put("kind", symbol("skipped"))
            .put("reason", reason)
            .put("context", context)
        )

    diagnostic_skipped_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]

    def some_fn(*args: Any) -> GeniaOptionSome:
        if len(args) not in (1, 2):
            raise TypeError("some(...) expects 1 or 2 arguments")
        context = args[1] if len(args) == 2 else None
        return GeniaOptionSome(args[0], context)

    def err_fn(*args: Any) -> GeniaOptionErr:
        if len(args) not in (1, 2):
            raise TypeError("err(...) expects 1 or 2 arguments")
        context = args[1] if len(args) == 2 else None
        return GeniaOptionErr(args[0], context)

    def is_some_fn(value: Any) -> bool:
        return isinstance(value, GeniaOptionSome)

    def is_none_fn(value: Any) -> bool:
        return isinstance(value, GeniaOptionNone)

    def unwrap_or_fn(default: Any, opt: Any) -> Any:
        if isinstance(opt, GeniaOptionSome):
            return opt.value
        if isinstance(opt, GeniaOptionNone):
            return default
        raise TypeError(f"unwrap_or expected an option value, received {_runtime_type_name(opt)}")

    def some_predicate_fn(value: Any) -> bool:
        return is_some_fn(value)

    def none_predicate_fn(value: Any) -> bool:
        return is_none_fn(value)

    def _resolve_option_and_other(first: Any, second: Any) -> tuple[Any, Any]:
        if isinstance(first, (GeniaOptionSome, GeniaOptionNone)):
            return first, second
        if isinstance(second, (GeniaOptionSome, GeniaOptionNone)):
            return second, first
        return first, second

    def or_else_fn(first: Any, second: Any) -> Any:
        opt, fallback = _resolve_option_and_other(first, second)
        if isinstance(opt, GeniaOptionSome):
            return opt.value
        if isinstance(opt, GeniaOptionNone):
            return fallback
        raise TypeError(f"or_else expected an option value, received {_runtime_type_name(opt)}")

    def absence_reason_fn(value: Any) -> Any:
        if not isinstance(value, GeniaOptionNone):
            raise TypeError("absence_reason expected a none value")
        return GeniaOptionSome(value.reason)

    def absence_context_fn(value: Any) -> Any:
        if not isinstance(value, GeniaOptionNone):
            raise TypeError("absence_context expected a none value")
        if value.context is None:
            return OPTION_NONE
        return GeniaOptionSome(value.context)

    def absence_meta_fn(value: Any) -> Any:
        if not isinstance(value, GeniaOptionNone):
            raise TypeError("absence_meta expected a none value")
        return GeniaOptionSome(value.meta)

    def _invoke_from_builtin(proc: Any, args: list[Any]) -> Any:
        return Evaluator(env, env.debug_hooks, env.debug_mode).invoke_callable(
            proc,
            args,
            tail_position=False,
            callee_node=None,
        )

    def _invoke_raw_from_builtin(proc: Any, args: list[Any]) -> Any:
        """Like _invoke_from_builtin but skips none-propagation.
        Used by host-backed HOFs (map/filter/reduce) processing list elements."""
        return Evaluator(env, env.debug_hooks, env.debug_mode).invoke_callable(
            proc,
            args,
            tail_position=False,
            callee_node=None,
            skip_none_propagation=True,
        )

    def map2_fn(function: Any, xs: Any, ys: Any) -> list[Any]:
        """Apply an ordinary callee once per pair of equal-length Lists in order.

        Validate category, List types and lengths before calls. Pass exact elements
        through raw invocation and retain results, including Outcomes. Callback
        errors propagate immediately with earlier effects retained.
        """
        if not _is_ordinary_callee(function):
            raise TypeError("map2 expected a function")
        if not isinstance(xs, list) or not isinstance(ys, list):
            raise TypeError("map2 expected two Lists")
        if len(xs) != len(ys):
            raise TypeError(f"map2 expected equal lengths; received {len(xs)} and {len(ys)}")
        return [_invoke_raw_from_builtin(function, [x, y]) for x, y in zip(xs, ys)]

    def sort_rows_fn(before: Any, sheet_value: Any) -> Any:
        """Order Sheet rows with the ordinary raw comparator call path."""
        return sheet_sort_rows(before, sheet_value, _invoke_raw_from_builtin)

    def where_fn(predicate: Any, sheet_value: Any) -> Any:
        return sheet_where(predicate, sheet_value, _invoke_raw_from_builtin)

    def derive_fn(name: Any, function: Any, sheet_value: Any) -> Any:
        return sheet_derive(name, function, sheet_value, _invoke_raw_from_builtin)

    class _HostFunction:
        def __init__(self, name: str, arity: int, fn: Callable[..., Any]):
            self.name = name
            self.params = [f"arg{i}" for i in range(arity)]
            self.rest_param = None
            self.docstring = None
            self.arity = arity
            self._fn = fn
            if getattr(fn, "__genia_handles_none__", False):
                self.__genia_handles_none__ = True
            if getattr(fn, "__genia_handles_some__", False):
                self.__genia_handles_some__ = True

        def __call__(self, *args: Any) -> Any:
            return self._fn(*args)

    def _host_function_group(name: str, arity: int, fn: Callable[..., Any]) -> GeniaFunctionGroup:
        group = GeniaFunctionGroup(name)
        group.add_clause(_HostFunction(name, arity, fn))
        return group

    def apply_raw_fn(proc: Any, args: Any) -> Any:
        if not isinstance(args, list):
            raise TypeError(
                f"apply_raw expected a list as second argument, received {_runtime_type_name(args)}"
            )
        return Evaluator(env, env.debug_hooks, env.debug_mode).invoke_callable(
            proc,
            args,
            tail_position=False,
            callee_node=None,
            skip_none_propagation=True,
        )

    def _get_option_impl(name: str, key: Any, target: Any) -> Any:
        if isinstance(target, GeniaOptionNone):
            return target
        if isinstance(target, GeniaOptionSome):
            return _get_option_impl(name, key, target.value)
        if isinstance(target, GeniaMap):
            if target.has(key):
                return GeniaOptionSome(target.get(key))
            context = GeniaMap().put("key", key)
            return make_none("missing-key", context)
        raise TypeError(f"{name} expected a map, some(map), or none target; received {_runtime_type_name(target)}")

    def get_fn(key: Any, target: Any) -> Any:
        return _get_option_impl("get", key, target)

    def get_option_fn(key: Any, target: Any) -> Any:
        return _get_option_impl("get?", key, target)

    def map_some_fn(proc: Any, opt: Any) -> Any:
        if isinstance(opt, GeniaOptionSome):
            return GeniaOptionSome(_invoke_from_builtin(proc, [opt.value]))
        if isinstance(opt, GeniaOptionNone):
            return opt
        raise TypeError(f"map_some expected an option value, received {_runtime_type_name(opt)}")

    def flat_map_some_fn(proc: Any, opt: Any) -> Any:
        if isinstance(opt, GeniaOptionSome):
            result = _invoke_from_builtin(proc, [opt.value])
            if isinstance(result, (GeniaOptionSome, GeniaOptionNone)):
                return result
            raise TypeError(
                "flat_map_some expected function to return an option value, "
                f"received {_runtime_type_name(result)}"
            )
        if isinstance(opt, GeniaOptionNone):
            return opt
        raise TypeError(f"flat_map_some expected an option value, received {_runtime_type_name(opt)}")

    def _looks_like_get_target(value: Any) -> bool:
        return isinstance(value, (GeniaOptionSome, GeniaOptionNone, GeniaMap))

    def _looks_like_list_target(value: Any) -> bool:
        return isinstance(value, (GeniaOptionSome, GeniaOptionNone, list))

    def _looks_like_find_target(value: Any) -> bool:
        return isinstance(value, (GeniaOptionSome, GeniaOptionNone, str))

    def _resolve_chain_binary_args(
        name: str,
        first: Any,
        second: Any,
        target_predicate: Callable[[Any], bool],
    ) -> tuple[Any, Any]:
        first_is_target = target_predicate(first)
        second_is_target = target_predicate(second)
        if first_is_target and not second_is_target:
            return first, second
        if second_is_target and not first_is_target:
            return second, first
        return second, first

    def then_get_fn(first: Any, second: Any) -> Any:
        target, key = _resolve_chain_binary_args("then_get", first, second, _looks_like_get_target)
        return _get_option_impl("then_get", key, target)

    def _first_option_impl(target: Any) -> Any:
        if isinstance(target, GeniaOptionNone):
            return target
        if isinstance(target, GeniaOptionSome):
            return _first_option_impl(target.value)
        if isinstance(target, list):
            if len(target) == 0:
                return make_none("empty-list")
            return GeniaOptionSome(target[0])
        raise TypeError(f"then_first expected a list, some(list), or none target; received {_runtime_type_name(target)}")

    def then_first_fn(target: Any) -> Any:
        return _first_option_impl(target)

    def _nth_option_impl(index: Any, target: Any) -> Any:
        if not isinstance(index, int) or isinstance(index, bool):
            raise TypeError("then_nth expected an integer index")
        if isinstance(target, GeniaOptionNone):
            return target
        if isinstance(target, GeniaOptionSome):
            return _nth_option_impl(index, target.value)
        if isinstance(target, list):
            size = len(target)
            if index < 0 or index >= size:
                context = GeniaMap().put("index", index).put("length", size)
                return make_none("index-out-of-bounds", context)
            return GeniaOptionSome(target[index])
        raise TypeError(f"then_nth expected a list, some(list), or none target; received {_runtime_type_name(target)}")

    def then_nth_fn(first: Any, second: Any) -> Any:
        target, index = _resolve_chain_binary_args("then_nth", first, second, _looks_like_list_target)
        return _nth_option_impl(index, target)

    def _find_option_impl(needle: Any, target: Any) -> Any:
        safe_needle = _ensure_string(needle, "then_find")
        if isinstance(target, GeniaOptionNone):
            return target
        if isinstance(target, GeniaOptionSome):
            return _find_option_impl(safe_needle, target.value)
        if isinstance(target, str):
            idx = target.find(safe_needle)
            if idx < 0:
                return make_none("not-found", GeniaMap().put("needle", safe_needle))
            return GeniaOptionSome(idx)
        raise TypeError(f"then_find expected a string, some(string), or none target; received {_runtime_type_name(target)}")

    def then_find_fn(first: Any, second: Any) -> Any:
        if isinstance(first, (GeniaOptionSome, GeniaOptionNone)):
            target, needle = first, second
        elif isinstance(second, (GeniaOptionSome, GeniaOptionNone)):
            target, needle = second, first
        elif isinstance(second, str):
            target, needle = second, first
        else:
            target, needle = first, second
        return _find_option_impl(needle, target)

    def or_else_with_fn(first: Any, second: Any) -> Any:
        opt, thunk = _resolve_option_and_other(first, second)
        if isinstance(opt, GeniaOptionSome):
            return opt.value
        if isinstance(opt, GeniaOptionNone):
            return _invoke_from_builtin(thunk, [])
        raise TypeError(f"or_else_with expected an option value, received {_runtime_type_name(opt)}")

    def reduce_error_fn(xs: Any) -> Any:
        raise TypeError(f"reduce expected a list as third argument, received {_runtime_type_name(xs)}")

    def sum_fn(xs: Any) -> Any:
        if not isinstance(xs, list):
            raise TypeError(f"sum expected a list, received {_runtime_type_name(xs)}")
        total: int | float = 0
        for index, item in enumerate(xs, start=1):
            if not isinstance(item, (int, float)) or isinstance(item, bool):
                raise TypeError(
                    "sum expected a list of numbers; "
                    f"item {index} received {_runtime_type_name(item)}. "
                    "Use keep_some(...), keep_some_else(...), flat_map_some(...), or unwrap_or(...) before sum."
                )
            total += item
        return total

    for fn in (
        write_fn,
        writeln_fn,
        flush_fn,
        cli_spec_fn,
        some_fn,
        err_fn,
        is_some_fn,
        is_none_fn,
        some_predicate_fn,
        none_predicate_fn,
        unwrap_or_fn,
        or_else_fn,
        or_else_with_fn,
        absence_reason_fn,
        absence_context_fn,
        absence_meta_fn,
        map_some_fn,
        flat_map_some_fn,
        cli_option_or_fn,
        map_put_fn,
        cons_fn,
        car_fn,
        cdr_fn,
        pair_fn,
        null_fn,
        meta_lookup_fn,
        meta_define_fn,
        meta_set_fn,
        meta_extend_fn,
        meta_host_apply_fn,
        meta_eval_error_fn,
        meta_match_pattern_env_fn,
        meta_match_error_fn,
        syntax_error_fn,
        syntax_self_evaluating_fn,
        syntax_symbol_expr_fn,
    ):
        _mark_handles_none(fn)
        _mark_handles_some(fn)

    def rand_fn(*args: Any) -> float:
        if len(args) != 0:
            raise TypeError(f"rand expected 0 args, got {len(args)}")
        return random.random()

    def rng_fn(seed: Any) -> GeniaRng:
        if not isinstance(seed, int) or isinstance(seed, bool):
            raise TypeError("rng expected an integer seed")
        if seed < 0:
            raise ValueError("rng expected seed >= 0")
        return GeniaRng(seed % _RNG_MODULUS)

    def _ensure_rng(value: Any, name: str) -> GeniaRng:
        if not isinstance(value, GeniaRng):
            raise TypeError(f"{name} expected an rng state")
        return value

    def _ensure_rand_int_bound(n: Any) -> int:
        if not isinstance(n, int) or isinstance(n, bool):
            raise TypeError("rand_int expected a positive integer")
        if n <= 0:
            raise ValueError("rand_int expected n > 0")
        return n

    def _rng_next_state(state: int) -> int:
        return (_RNG_MULTIPLIER * state + _RNG_INCREMENT) % _RNG_MODULUS

    def seeded_rand_fn(rng_value: Any) -> list[Any]:
        rng_state = _ensure_rng(rng_value, "rand")
        next_state = _rng_next_state(rng_state.state)
        return [GeniaRng(next_state), next_state / _RNG_MODULUS]

    def rand_int_fn(n: Any) -> int:
        upper = _ensure_rand_int_bound(n)
        return random.randrange(upper)

    def seeded_rand_int_fn(rng_value: Any, n: Any) -> list[Any]:
        rng_state = _ensure_rng(rng_value, "rand_int")
        upper = _ensure_rand_int_bound(n)
        next_state = _rng_next_state(rng_state.state)
        return [GeniaRng(next_state), next_state % upper]

    def sleep_fn(ms: Any) -> None:
        if not isinstance(ms, (int, float)) or isinstance(ms, bool):
            raise TypeError("sleep expected a non-negative number")
        if ms < 0:
            raise ValueError("sleep expected ms >= 0")
        time.sleep(ms / 1000.0)
        return None

    def utf8_encode_fn(value: Any) -> GeniaBytes:
        text = _ensure_string(value, "utf8_encode")
        return GeniaBytes(text.encode("utf-8"))

    def utf8_decode_fn(value: Any) -> str:
        encoded = _ensure_bytes(value, "utf8_decode")
        try:
            return encoded.value.decode("utf-8")
        except UnicodeDecodeError as exc:
            # R19 U2: fail deterministically without leaking raw host
            # decoder wording across the portable boundary. `exc.start` is
            # a portable integer fact (the byte offset of the first invalid
            # byte), not host-specific text.
            raise ValueError(
                f"utf8_decode invalid UTF-8 at byte offset {exc.start}"
            ) from exc

    def json_parse_fn(value: Any) -> Any:
        if not isinstance(value, str):
            context = (
                GeniaMap()
                .put("source", "json_parse")
                .put("expected", "string")
                .put("received", _runtime_type_name(value))
            )
            return make_none("json-parse-error", context)

        text = value
        try:
            # R23 contract section 6: reuse the same lexical fraction/
            # exponent-token parser strict `json_decode` uses
            # (`_parse_json_decimal_token`, via the permissive
            # `_compat_json_decimal` hook) so compatibility `json_parse`
            # never silently materializes a JSON number token as a raw
            # host Python float.
            parsed = json.loads(text, parse_float=_compat_json_decimal)
            # R26-2 E26-0 defect repair: this conversion recurses per
            # container level with no depth limit of its own -- it must
            # stay inside this same try so the RecursionError handler
            # below also covers it, not just the `json.loads` call above.
            return _json_to_runtime(parsed)
        except json.JSONDecodeError as exc:
            context = (
                GeniaMap()
                .put("source", "json_parse")
                .put("message", exc.msg)
                .put("line", exc.lineno)
                .put("column", exc.colno)
            )
            return make_none("json-parse-error", context)
        except _JsonBoundaryFailure:  # pragma: no cover - defensive, see _parse_json_decimal_token
            context = (
                GeniaMap()
                .put("source", "json_parse")
                .put("message", "invalid numeric token")
            )
            return make_none("json-parse-error", context)
        except RecursionError:
            # `json.loads` and `_json_to_runtime` both recurse per
            # container level with no depth limit of their own; deeply
            # nested untrusted input previously raised a raw Python
            # RecursionError ("maximum recursion depth exceeded") straight
            # through this boundary instead of the project's own clean,
            # deterministic diagnostic shape every other json_parse
            # failure already uses. Deliberately minimal work in this
            # handler (a fixed literal message, no further traversal of
            # `value`): Python's recursion-depth check leaves only a
            # small usable-stack buffer once it has already fired once.
            context = (
                GeniaMap()
                .put("source", "json_parse")
                .put("message", "maximum nesting depth exceeded")
            )
            return make_none("json-parse-error", context)

    def json_decode_fn(value: Any) -> Any:
        if isinstance(value, GeniaBytes):
            try:
                text = value.value.decode("utf-8")
            except UnicodeDecodeError:
                return _json_boundary_err(
                    "decode", _JsonBoundaryFailure("invalid_json_utf8")
                )
        elif isinstance(value, str) and not isinstance(value, GeniaSymbol):
            text = value
        else:
            raise TypeError(
                "json_decode expected string or bytes, "
                f"received {_runtime_type_name(value)}"
            )

        try:
            parsed = json.loads(
                text,
                object_pairs_hook=_strict_json_object,
                parse_int=_strict_json_int,
                parse_float=_strict_json_decimal,
                parse_constant=_reject_json_constant,
            )
            runtime_value = _strict_json_to_runtime(parsed)
        except _JsonBoundaryFailure as failure:
            return _json_boundary_err("decode", failure)
        except json.JSONDecodeError as exc:
            return _json_boundary_err(
                "decode",
                _JsonBoundaryFailure("invalid_json", line=exc.lineno, column=exc.colno),
            )
        except RecursionError:
            return _json_boundary_err(
                "decode", _JsonBoundaryFailure("json_nesting_too_deep")
            )

        context = _json_boundary_context("decode", "decoded", "decoded")
        return GeniaOptionSome(GeniaRepresented("json", runtime_value), context)

    _JSON_SCHEMA_KEYWORDS = frozenset(
        {"type", "properties", "required", "items", "additionalProperties"}
    )
    _JSON_SCHEMA_TYPES = frozenset(
        {"object", "array", "string", "number", "integer", "boolean", "null"}
    )

    def _json_schema_context(
        reason: str,
        schema_path: list[Any],
        **details: Any,
    ) -> GeniaMap:
        context = (
            GeniaMap()
            .put("kind", symbol("json_schema"))
            .put("operation", symbol("compile"))
            .put("status", symbol("error"))
            .put("reason", symbol(reason))
            .put("schema_path", list(schema_path))
        )
        for key, value in details.items():
            context = context.put(key, value)
        return context

    def _json_schema_invalid(
        schema_path: list[Any],
        detail: str,
        **details: Any,
    ) -> GeniaOptionErr:
        return GeniaOptionErr(
            symbol("invalid_json_schema"),
            _json_schema_context(
                "invalid_json_schema",
                schema_path,
                detail=symbol(detail),
                **details,
            ),
        )

    def _json_schema_unsupported(
        schema_path: list[Any], keyword: Any
    ) -> GeniaOptionErr:
        return GeniaOptionErr(
            symbol("unsupported_json_schema_keyword"),
            _json_schema_context(
                "unsupported_json_schema_keyword",
                schema_path,
                keyword=keyword,
            ),
        )

    def _compile_json_schema_node(schema: Any, schema_path: list[Any]) -> Any:
        if not isinstance(schema, GeniaMap):
            return _json_schema_invalid(schema_path, "invalid_property_schema")

        for keyword, _value in schema.items():
            if not isinstance(keyword, str) or isinstance(keyword, GeniaSymbol):
                return _json_schema_unsupported(schema_path, keyword)
            if keyword not in _JSON_SCHEMA_KEYWORDS:
                return _json_schema_unsupported(schema_path, keyword)

        if not schema.has("type"):
            return _json_schema_invalid(schema_path, "missing_type")
        type_name = schema.get("type")
        if not isinstance(type_name, str) or isinstance(type_name, GeniaSymbol):
            return _json_schema_invalid(schema_path + ["type"], "invalid_type_keyword")
        if type_name not in _JSON_SCHEMA_TYPES:
            return _json_schema_invalid(
                schema_path + ["type"], "unsupported_type", type=type_name
            )

        allowed = {"type"}
        if type_name == "object":
            allowed.update({"properties", "required", "additionalProperties"})
        elif type_name == "array":
            allowed.add("items")
        for keyword, _value in schema.items():
            if keyword not in allowed:
                return _json_schema_invalid(
                    schema_path + [keyword], "keyword_not_allowed_for_type"
                )

        if type_name == "object":
            properties = schema.get("properties") if schema.has("properties") else GeniaMap()
            if not isinstance(properties, GeniaMap):
                return _json_schema_invalid(
                    schema_path + ["properties"], "invalid_properties"
                )

            required = schema.get("required") if schema.has("required") else []
            if not isinstance(required, list):
                return _json_schema_invalid(schema_path + ["required"], "invalid_required")
            seen_required: set[str] = set()
            normalized_required: list[str] = []
            for index, property_name in enumerate(required):
                required_path = schema_path + ["required", index]
                if not isinstance(property_name, str) or isinstance(property_name, GeniaSymbol):
                    return _json_schema_invalid(
                        required_path, "invalid_required_name"
                    )
                if property_name in seen_required:
                    return _json_schema_invalid(
                        required_path,
                        "duplicate_required_name",
                        property=property_name,
                    )
                if not properties.has(property_name):
                    return _json_schema_invalid(
                        required_path,
                        "undeclared_required_property",
                        property=property_name,
                    )
                seen_required.add(property_name)
                normalized_required.append(property_name)

            additional = (
                schema.get("additionalProperties")
                if schema.has("additionalProperties")
                else True
            )
            if not isinstance(additional, bool):
                return _json_schema_invalid(
                    schema_path + ["additionalProperties"],
                    "invalid_additional_properties",
                )

            compiled_properties: list[tuple[str, Any]] = []
            for property_name, property_schema in properties.items():
                property_path = schema_path + ["properties", property_name]
                if not isinstance(property_name, str) or isinstance(property_name, GeniaSymbol):
                    return _json_schema_invalid(
                        property_path, "invalid_property_schema"
                    )
                if not isinstance(property_schema, GeniaMap):
                    return _json_schema_invalid(
                        property_path, "invalid_property_schema"
                    )
                compiled = _compile_json_schema_node(property_schema, property_path)
                if isinstance(compiled, GeniaOptionErr):
                    return compiled
                compiled_properties.append((property_name, compiled))

            return {
                "type": type_name,
                "properties": compiled_properties,
                "property_names": frozenset(name for name, _ in compiled_properties),
                "required": normalized_required,
                "additional": additional,
            }

        if type_name == "array":
            if not schema.has("items"):
                return _json_schema_invalid(schema_path + ["items"], "missing_items")
            items = schema.get("items")
            if not isinstance(items, GeniaMap):
                return _json_schema_invalid(schema_path + ["items"], "invalid_items")
            compiled_items = _compile_json_schema_node(items, schema_path + ["items"])
            if isinstance(compiled_items, GeniaOptionErr):
                return compiled_items
            return {"type": type_name, "items": compiled_items}

        return {"type": type_name}

    def _json_schema_actual_type(value: Any) -> str:
        if _is_nil_none(value):
            return "null"
        if isinstance(value, bool):
            return "boolean"
        if isinstance(value, int):
            return "integer"
        if isinstance(value, (float, GeniaDecimal)):
            return "number"
        if isinstance(value, GeniaSymbol):
            return "symbol"
        if isinstance(value, str):
            return "string"
        if isinstance(value, GeniaMap):
            return "object"
        if isinstance(value, list):
            return "array"
        if isinstance(value, GeniaRepresented):
            return "represented"
        if callable(value):
            return "function"
        return "other"

    def _json_schema_type_matches(type_name: str, value: Any) -> bool:
        if type_name == "null":
            return _is_nil_none(value)
        if type_name == "boolean":
            return isinstance(value, bool)
        if type_name == "integer":
            return isinstance(value, int) and not isinstance(value, bool)
        if type_name == "number":
            return (
                isinstance(value, (int, float, GeniaDecimal))
                and not isinstance(value, bool)
                and (not isinstance(value, float) or math.isfinite(value))
            )
        if type_name == "string":
            return isinstance(value, str) and not isinstance(value, GeniaSymbol)
        if type_name == "object":
            return isinstance(value, GeniaMap)
        if type_name == "array":
            return isinstance(value, list)
        return False

    def _match_json_schema_node(compiled: Any, value: Any, path: list[Any]) -> Any:
        type_name = compiled["type"]
        if not _json_schema_type_matches(type_name, value):
            context = (
                GeniaMap()
                .put("path", list(path))
                .put("expected", symbol(type_name))
                .put("actual", symbol(_json_schema_actual_type(value)))
            )
            return make_none("json-schema-type-mismatch", context)

        if type_name == "object":
            for property_name in compiled["required"]:
                if not value.has(property_name):
                    return make_none(
                        "json-schema-required-property",
                        GeniaMap()
                        .put("path", list(path))
                        .put("property", property_name),
                    )
            if not compiled["additional"]:
                for property_name, _property_value in value.items():
                    if property_name not in compiled["property_names"]:
                        return make_none(
                            "json-schema-additional-property",
                            GeniaMap()
                            .put("path", list(path))
                            .put("property", property_name),
                        )
            for property_name, property_schema in compiled["properties"]:
                if not value.has(property_name):
                    continue
                result = _match_json_schema_node(
                    property_schema,
                    value.get(property_name),
                    path + [property_name],
                )
                if isinstance(result, GeniaOptionNone):
                    return result

        if type_name == "array":
            for index, item in enumerate(value):
                result = _match_json_schema_node(compiled["items"], item, path + [index])
                if isinstance(result, GeniaOptionNone):
                    return result

        return GeniaOptionSome(value)

    def _json_schema_node_description(compiled: Any) -> Any:
        type_name = compiled["type"]
        if type_name == "object":
            properties = GeniaMap()
            for property_name, property_node in compiled["properties"]:
                properties = properties.put(
                    property_name, _json_schema_node_description(property_node)
                )
            return (
                GeniaMap()
                .put("kind", symbol("json_schema_object"))
                .put("properties", properties)
                .put("required", list(compiled["required"]))
                .put("additional", compiled["additional"])
            )
        if type_name == "array":
            return (
                GeniaMap()
                .put("kind", symbol("json_schema_array"))
                .put("items", _json_schema_node_description(compiled["items"]))
            )
        return (
            GeniaMap()
            .put("kind", symbol("json_schema_scalar"))
            .put("type", symbol(type_name))
        )

    def json_schema_fn(value: Any) -> Any:
        if not isinstance(value, GeniaRepresented):
            raise TypeError(
                "json_schema expected json-represented schema, "
                f"received {_runtime_type_name(value)}"
            )
        if value.facet != "json":
            raise ValueError(
                "json_schema expected outer json representation, "
                f"received {value.facet}"
            )
        if not isinstance(value.value, GeniaMap):
            raise TypeError(
                "json_schema expected represented schema map, "
                f"received {_runtime_type_name(value.value)}"
            )

        compiled = _compile_json_schema_node(value.value, [])
        if isinstance(compiled, GeniaOptionErr):
            return compiled

        def template(subject: Any) -> Any:
            return _match_json_schema_node(compiled, subject, [])

        template.__genia_handles_none__ = True  # type: ignore[attr-defined]
        template.__genia_template_description__ = (  # type: ignore[attr-defined]
            _json_schema_node_description(compiled)
        )
        context = (
            GeniaMap()
            .put("kind", symbol("json_schema"))
            .put("operation", symbol("compile"))
            .put("status", symbol("compiled"))
            .put("reason", symbol("compiled"))
        )
        return GeniaOptionSome(template, context)

    json_schema_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]

    def _jsonl_context(status: str, reason: str, line: str) -> GeniaMap:
        return (
            GeniaMap()
            .put("kind", symbol("jsonl_record"))
            .put("status", symbol(status))
            .put("reason", symbol(reason))
            .put("line", line)
        )

    def _csv_context(status: str, reason: str, line: str) -> GeniaMap:
        return (
            GeniaMap()
            .put("kind", symbol("csv_row"))
            .put("status", symbol(status))
            .put("reason", symbol(reason))
            .put("line", line)
        )

    def _parse_csv_fields(line: str) -> list[str] | str:
        fields: list[str] = []
        field: list[str] = []
        in_quotes = False
        after_quote = False
        field_started_quoted = False

        for ch in line:
            if ch in "\r\n":
                return "embedded newline in CSV row"

            if in_quotes:
                if ch == '"':
                    in_quotes = False
                    after_quote = True
                else:
                    field.append(ch)
                continue

            if after_quote:
                if ch == '"':
                    field.append('"')
                    in_quotes = True
                    after_quote = False
                elif ch == ",":
                    fields.append("".join(field))
                    field = []
                    after_quote = False
                    field_started_quoted = False
                else:
                    return "unexpected character after closing quote"
                continue

            if ch == ",":
                fields.append("".join(field))
                field = []
                field_started_quoted = False
                continue

            if ch == '"':
                if field or field_started_quoted:
                    return "quote in unquoted field"
                in_quotes = True
                field_started_quoted = True
                continue

            field.append(ch)

        if in_quotes:
            return "unterminated quoted field"

        fields.append("".join(field))
        return fields

    def _csv_parsed_context(line: str, field_count: int, header_count: int | None = None) -> GeniaMap:
        context = _csv_context("parsed", "parsed", line).put("field_count", field_count)
        if header_count is not None:
            context = context.put("header_count", header_count)
        return context

    def _csv_malformed(line: str, message: str) -> GeniaOptionErr:
        context = _csv_context("error", "invalid_csv_row", line).put("message", message)
        return GeniaOptionErr(symbol("invalid_csv_row"), context)

    def _ensure_csv_line(value: Any) -> str:
        if not isinstance(value, str):
            raise TypeError(
                f"parse_csv_row expected line to be string, received {_runtime_type_name(value)}"
            )
        return value

    def _ensure_csv_headers(value: Any) -> list[str]:
        if not isinstance(value, list):
            raise TypeError(
                f"parse_csv_row expected headers to be a list, received {_runtime_type_name(value)}"
            )

        headers: list[str] = []
        seen: set[str] = set()
        for index, header in enumerate(value):
            if not isinstance(header, str):
                raise TypeError(
                    "parse_csv_row expected header at index "
                    f"{index} to be string, received {_runtime_type_name(header)}"
                )
            if header == "":
                raise ValueError(f"parse_csv_row expected header at index {index} to be non-empty")
            if header in seen:
                raise ValueError(f"parse_csv_row duplicate header: {header}")
            seen.add(header)
            headers.append(header)
        return headers

    def parse_csv_row_fn(*args: Any) -> Any:
        if len(args) == 1:
            line = _ensure_csv_line(args[0])
            if line.strip() == "":
                return make_none("blank_line", _csv_context("skipped", "blank_line", line))

            parsed = _parse_csv_fields(line)
            if isinstance(parsed, str):
                return _csv_malformed(line, parsed)
            return GeniaOptionSome(parsed, _csv_parsed_context(line, len(parsed)))

        if len(args) == 2:
            headers = _ensure_csv_headers(args[0])
            line = _ensure_csv_line(args[1])
            if line.strip() == "":
                return make_none("blank_line", _csv_context("skipped", "blank_line", line))

            parsed = _parse_csv_fields(line)
            if isinstance(parsed, str):
                return _csv_malformed(line, parsed)
            if len(headers) != len(parsed):
                context = (
                    _csv_context("error", "csv_header_mismatch", line)
                    .put("field_count", len(parsed))
                    .put("header_count", len(headers))
                )
                return GeniaOptionErr(symbol("csv_header_mismatch"), context)

            record = GeniaMap()
            for header, field in zip(headers, parsed):
                record = record.put(header, field)
            return GeniaOptionSome(record, _csv_parsed_context(line, len(parsed), len(headers)))

        raise TypeError(f"parse_csv_row expected 1 or 2 args, got {len(args)}")

    def _jsonl_value_type(value: Any) -> GeniaSymbol:
        if value is None:
            return symbol("null")
        if isinstance(value, bool):
            return symbol("bool")
        if isinstance(value, (int, float, GeniaDecimal)):
            return symbol("number")
        if isinstance(value, str):
            return symbol("string")
        if isinstance(value, list):
            return symbol("list")
        if isinstance(value, dict):
            return symbol("object")
        return symbol("unknown")

    def parse_jsonl_record_fn(value: Any) -> Any:
        text = _ensure_string(value, "parse_jsonl_record")
        if text.strip() == "":
            return make_none("blank_line", _jsonl_context("skipped", "blank_line", text))

        try:
            # R23 contract section 6: same permissive lexical decimal
            # decode hook as `json_parse` above -- shared machinery, not a
            # second parser.
            parsed = json.loads(text, parse_float=_compat_json_decimal)
            # R26-2 E26-0 defect repair: this conversion recurses per
            # container level with no depth limit of its own -- it must
            # stay inside this same try so the RecursionError handler
            # below also covers it, not just the `json.loads` call above.
            runtime_value = _json_to_runtime(parsed)
            if not isinstance(runtime_value, GeniaMap):
                context = _jsonl_context("error", "jsonl_record_not_object", text).put(
                    "value_type", _jsonl_value_type(parsed)
                )
                return GeniaOptionErr(symbol("jsonl_record_not_object"), context)
            return GeniaOptionSome(runtime_value, _jsonl_context("parsed", "parsed", text))
        except json.JSONDecodeError as exc:
            context = (
                _jsonl_context("error", "invalid_jsonl_record", text)
                .put("message", exc.msg)
                .put("column", exc.colno)
            )
            return GeniaOptionErr(symbol("invalid_jsonl_record"), context)
        except _JsonBoundaryFailure:  # pragma: no cover - defensive, see _parse_json_decimal_token
            context = (
                _jsonl_context("error", "invalid_jsonl_record", text)
                .put("message", "invalid numeric token")
            )
            return GeniaOptionErr(symbol("invalid_jsonl_record"), context)
        except RecursionError:
            # Same class of leak as json_parse's RecursionError above --
            # `parse_jsonl_record` shares the same unbounded-recursion
            # `json.loads`/`_json_to_runtime` scan. Deliberately minimal
            # work in this handler; see the matching comment in
            # json_parse_fn.
            context = (
                _jsonl_context("error", "invalid_jsonl_record", text)
                .put("message", "maximum nesting depth exceeded")
            )
            return GeniaOptionErr(symbol("invalid_jsonl_record"), context)

    def json_stringify_fn(value: Any) -> Any:
        """Render a value as pretty compatibility JSON text, or none on failure.

        Return none("protected-value", {operation}) before any rendering when the
        value holds a protected leaf. Unsupported values and nesting too deep to
        render return none("json-stringify-error", context); they never raise.
        """
        try:
            # R26-2 E26-0 defect repair: `contains_protected` recurses per
            # container level with no depth limit of its own, exactly
            # like `_json_from_runtime` below -- it previously ran
            # *before* this try block, so a deeply nested Genia value
            # raised a raw Python RecursionError before this function
            # even reached its own recursion handling. Moving it inside
            # the same try/except closes that gap without changing its
            # protected-value detection at all.
            if contains_protected(value):
                return make_none(
                    "protected-value", GeniaMap().put("operation", "json-stringify")
                )
            decimal_sentinels: dict[str, str] = {}
            serializable = _json_from_runtime(value, decimal_sentinels)
            text = json.dumps(
                serializable, indent=2, ensure_ascii=False, sort_keys=True
            )
            for sentinel, canonical_text in decimal_sentinels.items():
                text = text.replace(f'"{sentinel}"', canonical_text)
            return text
        except NumericResourceLimitError:
            context = (
                GeniaMap()
                .put("source", "json_stringify")
                .put("message", "numeric-resource-limit")
                .put("received", _runtime_type_name(value))
            )
            return make_none("json-stringify-error", context)
        except (TypeError, ValueError) as exc:
            context = (
                GeniaMap()
                .put("source", "json_stringify")
                .put("message", str(exc))
                .put("received", _runtime_type_name(value))
            )
            return make_none("json-stringify-error", context)
        except RecursionError:
            # Deliberately minimal work here: Python's recursion-depth
            # check leaves only a small buffer of usable stack once it
            # has already fired once, so this handler must not itself
            # call back into a value-shaped traversal (including
            # `_runtime_type_name`, which is a flat isinstance chain but
            # still a real call) -- a fixed literal message is enough,
            # and matches the fixed "json_nesting_too_deep" reason strict
            # decode/encode already use for the identical failure class.
            context = GeniaMap().put("source", "json_stringify").put(
                "message", "maximum nesting depth exceeded"
            )
            return make_none("json-stringify-error", context)

    def json_encode_fn(value: Any) -> Any:
        try:
            if isinstance(value, GeniaRepresented):
                if value.facet != "json":
                    return _json_boundary_err(
                        "encode",
                        _JsonBoundaryFailure(
                            "unsupported_json_value", value_type="represented"
                        ),
                    )
                value = value.value

            # R26-2 E26-0 defect repair: see the matching comment in
            # json_stringify_fn above -- these two checks previously ran
            # before this try block and so bypassed its RecursionError
            # handling entirely for a deeply nested encode input.
            if contains_declassification_authority(value):
                return _json_boundary_err(
                    "encode",
                    _JsonBoundaryFailure(
                        "unsupported_json_value", value_type="declassification-authority"
                    ),
                )

            if contains_protected(value):
                return GeniaOptionErr(
                    "protected-value", GeniaMap().put("operation", "json-encode")
                )

            decimal_sentinels: dict[str, str] = {}
            serializable = _strict_json_from_runtime(value, decimal_sentinels=decimal_sentinels)
            text = json.dumps(
                serializable,
                indent=2,
                ensure_ascii=False,
                sort_keys=True,
                allow_nan=False,
            )
            for sentinel, canonical_text in decimal_sentinels.items():
                text = text.replace(f'"{sentinel}"', canonical_text)
        except _JsonBoundaryFailure as failure:
            return _json_boundary_err("encode", failure)
        except (TypeError, ValueError):
            return _json_boundary_err(
                "encode", _JsonBoundaryFailure("unsupported_json_value", value_type="unknown")
            )
        except RecursionError:
            return _json_boundary_err(
                "encode", _JsonBoundaryFailure("json_nesting_too_deep")
            )

        context = _json_boundary_context("encode", "encoded", "encoded")
        return GeniaOptionSome(text, context)

    json_decode_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]
    json_encode_fn.__genia_handles_none__ = True  # type: ignore[attr-defined]

    def _http_headers_to_runtime(headers: Iterable[tuple[str, str]]) -> GeniaMap:
        result = GeniaMap()
        for key, value in headers:
            result = result.put(key.lower(), value)
        return result

    def _http_query_to_runtime(query_text: str) -> GeniaMap:
        result = GeniaMap()
        for key, value in parse_qsl(query_text, keep_blank_values=True):
            result = result.put(key, value)
        return result

    def _http_request_map(request: BaseHTTPRequestHandler) -> GeniaMap:
        parsed_path = urlsplit(request.path)
        raw_body_bytes = b""
        content_length_text = request.headers.get("Content-Length")
        if content_length_text is not None:
            try:
                content_length = max(0, int(content_length_text))
            except ValueError:
                content_length = 0
            if content_length > 0:
                raw_body_bytes = request.rfile.read(content_length)

        raw_body = raw_body_bytes.decode("utf-8", errors="replace")
        content_type = request.headers.get("Content-Type", "")
        body: Any = raw_body
        if content_type.lower().startswith("application/json"):
            body = json_parse_fn(raw_body)

        client_host, client_port = request.client_address[:2]
        return (
            GeniaMap()
            .put("method", request.command.upper())
            .put("path", parsed_path.path or "/")
            .put("query", _http_query_to_runtime(parsed_path.query))
            .put("headers", _http_headers_to_runtime(request.headers.items()))
            .put("body", body)
            .put("raw_body", raw_body)
            .put("client", GeniaMap().put("host", client_host).put("port", client_port))
        )

    def _http_response_headers(value: Any) -> dict[str, str]:
        if value is None or _is_nil_none(value):
            return {}
        if not isinstance(value, GeniaMap):
            raise TypeError(
                "serve_http handler response.headers expected a map, "
                f"received {_runtime_type_name(value)}"
            )

        headers: dict[str, str] = {}
        for _, (raw_key, raw_value) in value._entries.items():
            if not isinstance(raw_key, str) or not isinstance(raw_value, str):
                raise TypeError("serve_http handler response.headers expected string keys and values")
            headers[raw_key] = raw_value
        return headers

    def _http_response_triplet(value: Any) -> tuple[int, dict[str, str], bytes]:
        reject_declassification_authority(value, "http-response")
        reject_protected(value, "http-response")
        if not isinstance(value, GeniaMap):
            raise TypeError(
                "serve_http handler must return a response map with status, headers, and body fields"
            )

        status = value.get("status", 200)
        if isinstance(status, bool) or not isinstance(status, int):
            raise TypeError(
                "serve_http handler response.status expected an integer, "
                f"received {_runtime_type_name(status)}"
            )
        if status < 100 or status > 999:
            raise ValueError("serve_http handler response.status expected an integer in [100, 999]")

        headers = _http_response_headers(value.get("headers", GeniaMap()))
        header_names = {name.lower() for name in headers}
        body = value.get("body", "")

        if body is None or is_none(body):
            payload = b""
            if "content-type" not in header_names:
                headers["content-type"] = "text/plain; charset=utf-8"
        elif isinstance(body, str):
            payload = body.encode("utf-8")
            if "content-type" not in header_names:
                headers["content-type"] = "text/plain; charset=utf-8"
        elif isinstance(body, GeniaBytes):
            payload = body.value
            if "content-type" not in header_names:
                headers["content-type"] = "application/octet-stream"
        else:
            raise TypeError(
                "serve_http handler response.body expected a string, bytes, or none, "
                f"received {_runtime_type_name(body)}"
            )

        if "content-length" not in header_names:
            headers["content-length"] = str(len(payload))
        return status, headers, payload

    def with_headers_fn(headers_value: Any, response_value: Any) -> GeniaMap:
        if not isinstance(headers_value, GeniaMap):
            raise TypeError("with_headers expected headers to be a map")
        if not isinstance(response_value, GeniaMap):
            raise TypeError("with_headers expected response to be a map")

        for field in ("status", "headers", "body"):
            if not response_value.has(field):
                raise TypeError(f"with_headers expected response.{field} field")

        response_headers = response_value.get("headers")
        if not isinstance(response_headers, GeniaMap):
            raise TypeError("with_headers expected response.headers to be a map")

        merged = GeniaMap()
        for source_name, source_headers in (
            ("response", response_headers),
            ("supplied", headers_value),
        ):
            for index, (header_name, header_value) in enumerate(source_headers.items()):
                if not isinstance(header_name, str):
                    raise TypeError(
                        f"with_headers expected {source_name} header name "
                        f"at index {index} to be a string"
                    )
                if not isinstance(header_value, str):
                    raise TypeError(
                        f"with_headers expected {source_name} header value "
                        f"at index {index} to be a string"
                    )
                merged = merged.put(header_name.lower(), header_value)

        return response_value.put("headers", merged)

    def cors_fn(policy_value: Any, handler: Any) -> Callable[[Any], GeniaMap]:
        origin, methods, headers = resolve_cors_policy(policy_value)

        if not callable(handler):
            raise TypeError("cors expected handler to be callable")

        cors_headers = GeniaMap()
        cors_headers = cors_headers.put("access-control-allow-origin", origin)
        cors_headers = cors_headers.put("access-control-allow-methods", ", ".join(methods))
        cors_headers = cors_headers.put("access-control-allow-headers", ", ".join(headers))

        def cors_handler(request_value: Any) -> GeniaMap:
            request_method = request_value.get("method", "")
            request_headers = request_value.get("headers", GeniaMap())
            is_preflight = (
                request_method == "OPTIONS"
                and isinstance(request_headers, GeniaMap)
                and request_headers.has("origin")
                and request_headers.has("access-control-request-method")
            )
            if is_preflight:
                return GeniaMap().put("status", 204).put("headers", cors_headers).put("body", OPTION_NONE)

            response_value = _invoke_from_builtin(handler, [request_value])
            return with_headers_fn(cors_headers, response_value)

        return cors_handler

    def serve_http_fn(config_value: Any, handler: Any) -> GeniaMap:
        """Serve requests synchronously until max_requests, closing the socket on exit.

        Validate map/host/port/limit and callable before binding. Each request
        invokes the handler behind a publication-lineage barrier; handler or
        response errors are logged and normalized to HTTP 500. Return bound
        host/port and handled count. Request effects are not rolled back.
        """
        if not isinstance(config_value, GeniaMap):
            raise TypeError("serve_http expected config to be a map")
        if not callable(handler):
            raise TypeError("serve_http expected a handler function")

        host_value = config_value.get("host", "127.0.0.1")
        if not isinstance(host_value, str):
            raise TypeError(f"serve_http expected config.host to be a string, received {_runtime_type_name(host_value)}")

        port = _ensure_port_int(config_value.get("port", 8000), "serve_http config.port")
        max_requests = _ensure_optional_request_limit(
            config_value.get("max_requests", _UNSET),
            "serve_http config.max_requests",
        )

        class _GeniaHTTPServer(HTTPServer):
            allow_reuse_address = True

        class _GeniaRequestHandler(BaseHTTPRequestHandler):
            """Convert HTTP requests/results, isolating requester invocation authority."""
            def _serve(self) -> None:
                """Dispatch behind a barrier; restore lineage before sending or logging."""
                try:
                    request_value = _http_request_map(self)
                    with _publication_barrier():
                        response_value = _invoke_from_builtin(handler, [request_value])
                    status, headers, payload = _http_response_triplet(response_value)
                except Exception as exc:  # pragma: no cover - exercised through HTTP 500 behavior
                    stderr_sink.write_text(f"serve_http handler error: {exc}\n")
                    status = 500
                    headers = {
                        "content-type": "text/plain; charset=utf-8",
                        "content-length": str(len(b"internal server error")),
                    }
                    payload = b"internal server error"

                self.send_response(status)
                for header_name, header_value in headers.items():
                    self.send_header(header_name, header_value)
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(payload)

            def do_GET(self) -> None:
                self._serve()

            def do_POST(self) -> None:
                self._serve()

            def do_PUT(self) -> None:
                self._serve()

            def do_DELETE(self) -> None:
                self._serve()

            def do_PATCH(self) -> None:
                self._serve()

            def do_OPTIONS(self) -> None:
                self._serve()

            def do_HEAD(self) -> None:
                self._serve()

            def log_message(self, format: str, *args: Any) -> None:
                return

        server = _GeniaHTTPServer((host_value, port), _GeniaRequestHandler)
        handled_requests = 0
        try:
            while max_requests is None or handled_requests < max_requests:
                server.handle_request()
                handled_requests += 1
        finally:
            server.server_close()

        bound_host, bound_port = server.server_address[:2]
        return GeniaMap().put("host", bound_host).put("port", bound_port).put("handled_requests", handled_requests)

    def read_file_fn(path: Any) -> Any:
        if not isinstance(path, str):
            context = (
                GeniaMap()
                .put("source", "read_file")
                .put("expected", "string_path")
                .put("received", _runtime_type_name(path))
            )
            return make_none("file-read-error", context)
        try:
            return Path(path).read_text(encoding="utf-8")
        except FileNotFoundError:
            context = GeniaMap().put("source", "read_file").put("path", path)
            return make_none("file-not-found", context)
        except OSError as exc:
            context = GeniaMap().put("source", "read_file").put("path", path).put("message", str(exc))
            return make_none("file-read-error", context)

    def write_file_fn(path: Any, text: Any) -> Any:
        if not isinstance(path, str):
            context = (
                GeniaMap()
                .put("source", "write_file")
                .put("expected", "string_path")
                .put("received", _runtime_type_name(path))
            )
            return make_none("file-write-error", context)
        if not isinstance(text, str):
            context = (
                GeniaMap()
                .put("source", "write_file")
                .put("path", path)
                .put("expected", "string_content")
                .put("received", _runtime_type_name(text))
            )
            return make_none("file-write-error", context)
        try:
            Path(path).write_text(text, encoding="utf-8")
            return path
        except OSError as exc:
            context = GeniaMap().put("source", "write_file").put("path", path).put("message", str(exc))
            return make_none("file-write-error", context)

    def _validate_resource_ref(val: Any, operation: str) -> Any:
        if not isinstance(val, GeniaMap):
            ctx = GeniaMap().put("received", _runtime_type_name(val)).put("operation", operation)
            return make_none("resource-malformed-ref", ctx)
        uri = val.get("uri", None)
        backend = val.get("backend", None)
        if not isinstance(uri, str):
            ctx = GeniaMap().put("received", "map-missing-uri").put("operation", operation)
            return make_none("resource-malformed-ref", ctx)
        if not isinstance(backend, str):
            ctx = GeniaMap().put("received", "map-missing-backend").put("operation", operation)
            return make_none("resource-malformed-ref", ctx)
        if backend != "fs":
            ctx = GeniaMap().put("backend", backend).put("operation", operation)
            return make_none("resource-unsupported", ctx)
        return (uri, backend)

    def resource_discover_fn(root_map: Any) -> Any:
        validated = _validate_resource_ref(root_map, "discover")
        if is_none(validated):
            return validated
        uri, backend = validated
        if not os.path.isdir(uri):
            ctx = GeniaMap().put("uri", uri).put("backend", backend)
            return make_none("resource-not-found", ctx)

        def iterator() -> Iterable[Any]:
            for dirpath, _dirnames, filenames in os.walk(uri):
                for fname in filenames:
                    fpath = os.path.join(dirpath, fname)
                    yield GeniaMap().put("uri", fpath).put("backend", "fs")

        return GeniaFlow(iterator, label="resource_discover")

    def resource_read_text_fn(ref_map: Any) -> Any:
        validated = _validate_resource_ref(ref_map, "read_text")
        if is_none(validated):
            return validated
        uri, backend = validated
        try:
            return Path(uri).read_text(encoding="utf-8")
        except FileNotFoundError:
            ctx = GeniaMap().put("uri", uri).put("backend", backend)
            return make_none("resource-not-found", ctx)
        except OSError as exc:
            ctx = GeniaMap().put("uri", uri).put("backend", backend).put("detail", str(exc))
            return make_none("resource-read-error", ctx)

    def resource_read_bytes_fn(ref_map: Any) -> Any:
        validated = _validate_resource_ref(ref_map, "read_bytes")
        if is_none(validated):
            return validated
        uri, backend = validated
        try:
            return GeniaBytes(Path(uri).read_bytes())
        except FileNotFoundError:
            ctx = GeniaMap().put("uri", uri).put("backend", backend)
            return make_none("resource-not-found", ctx)
        except OSError as exc:
            ctx = GeniaMap().put("uri", uri).put("backend", backend).put("detail", str(exc))
            return make_none("resource-read-error", ctx)

    def resource_write_text_fn(ref_map: Any, text: Any) -> Any:
        if contains_declassification_authority((ref_map, text)):
            return make_none(
                "authority-value", GeniaMap().put("operation", "resource-write-text")
            )
        if contains_protected((ref_map, text)):
            return make_none(
                "protected-value", GeniaMap().put("operation", "resource-write-text")
            )
        validated = _validate_resource_ref(ref_map, "write_text")
        if is_none(validated):
            return validated
        uri, backend = validated
        if not isinstance(text, str):
            ctx = GeniaMap().put("uri", uri).put("backend", backend).put("detail", "text must be a string")
            return make_none("resource-write-error", ctx)
        try:
            Path(uri).write_text(text, encoding="utf-8")
            return ref_map
        except OSError as exc:
            ctx = GeniaMap().put("uri", uri).put("backend", backend).put("detail", str(exc))
            return make_none("resource-write-error", ctx)

    def resource_write_bytes_fn(ref_map: Any, bytes_val: Any) -> Any:
        if contains_declassification_authority((ref_map, bytes_val)):
            return make_none(
                "authority-value", GeniaMap().put("operation", "resource-write-bytes")
            )
        if contains_protected((ref_map, bytes_val)):
            return make_none(
                "protected-value", GeniaMap().put("operation", "resource-write-bytes")
            )
        validated = _validate_resource_ref(ref_map, "write_bytes")
        if is_none(validated):
            return validated
        uri, backend = validated
        if not isinstance(bytes_val, GeniaBytes):
            ctx = GeniaMap().put("uri", uri).put("backend", backend).put("detail", "bytes must be a GeniaBytes value")
            return make_none("resource-write-error", ctx)
        try:
            Path(uri).write_bytes(bytes_val.value)
            return ref_map
        except OSError as exc:
            ctx = GeniaMap().put("uri", uri).put("backend", backend).put("detail", str(exc))
            return make_none("resource-write-error", ctx)

    def resource_delete_fn(ref_map: Any) -> Any:
        validated = _validate_resource_ref(ref_map, "delete")
        if is_none(validated):
            return validated
        uri, backend = validated
        try:
            Path(uri).unlink()
            return make_none("nil")
        except FileNotFoundError:
            return make_none("nil")
        except OSError as exc:
            ctx = GeniaMap().put("uri", uri).put("backend", backend).put("detail", str(exc))
            return make_none("resource-delete-error", ctx)

    def resource_copy_fn(from_map: Any, to_map: Any) -> Any:
        from_validated = _validate_resource_ref(from_map, "copy")
        if is_none(from_validated):
            return from_validated
        to_validated = _validate_resource_ref(to_map, "copy")
        if is_none(to_validated):
            return to_validated
        from_uri, from_backend = from_validated
        to_uri, _to_backend = to_validated
        try:
            shutil.copy2(from_uri, to_uri)
            return to_map
        except FileNotFoundError:
            ctx = GeniaMap().put("uri", from_uri).put("backend", from_backend)
            return make_none("resource-not-found", ctx)
        except OSError as exc:
            ctx = GeniaMap().put("from_uri", from_uri).put("to_uri", to_uri).put("backend", from_backend).put("detail", str(exc))
            return make_none("resource-copy-error", ctx)

    def resource_meta_fn(ref_map: Any) -> Any:
        validated = _validate_resource_ref(ref_map, "resource_meta")
        if is_none(validated):
            return validated
        uri, backend = validated
        path = Path(uri)
        if not path.exists():
            return GeniaMap().put("exists", False).put("backend", backend)
        try:
            stat = path.stat()
            return GeniaMap().put("exists", True).put("size", stat.st_size).put("backend", backend)
        except OSError as exc:
            ctx = GeniaMap().put("uri", uri).put("backend", backend).put("detail", str(exc))
            return make_none("resource-meta-error", ctx)

    def resource_capabilities_fn() -> Any:
        return (
            GeniaMap()
            .put("backends", ["fs"])
            .put("supports_discover", True)
            .put("supports_delete", True)
            .put("supports_copy", True)
            .put("supports_meta", True)
            .put("supports_bytes", True)
        )

    def zip_read_fn(path: Any) -> Any:
        if not isinstance(path, str):
            context = (
                GeniaMap()
                .put("source", "zip_read")
                .put("expected", "string_path")
                .put("received", _runtime_type_name(path))
            )
            return make_none("zip-read-error", context)
        if not Path(path).exists():
            context = GeniaMap().put("source", "zip_read").put("path", path)
            return make_none("file-not-found", context)

        def iterator() -> Iterable[Any]:
            with zipfile.ZipFile(path, "r") as archive:
                for info in archive.infolist():
                    if info.is_dir():
                        continue
                    yield [info.filename, GeniaBytes(archive.read(info.filename))]

        try:
            with zipfile.ZipFile(path, "r"):
                pass
        except zipfile.BadZipFile:
            context = GeniaMap().put("source", "zip_read").put("path", path)
            return make_none("zip-read-error", context)
        except OSError as exc:
            context = GeniaMap().put("source", "zip_read").put("path", path).put("message", str(exc))
            return make_none("zip-read-error", context)

        return GeniaFlow(iterator, label="zip_read")

    def _zip_item_to_entry(item: Any, index: int) -> Any:
        if isinstance(item, GeniaZipEntry):
            return item
        if not isinstance(item, list) or len(item) != 2:
            context = (
                GeniaMap()
                .put("source", "zip_write")
                .put("index", index)
                .put("expected", "[filename, content]")
                .put("received", _runtime_type_name(item))
            )
            return make_none("zip-write-error", context)

        name = item[0]
        content = item[1]
        if not isinstance(name, str):
            context = (
                GeniaMap()
                .put("source", "zip_write")
                .put("index", index)
                .put("expected", "string_filename")
                .put("received", _runtime_type_name(name))
            )
            return make_none("zip-write-error", context)
        if isinstance(content, str):
            content_bytes = GeniaBytes(content.encode("utf-8"))
        elif isinstance(content, GeniaBytes):
            content_bytes = content
        else:
            context = (
                GeniaMap()
                .put("source", "zip_write")
                .put("index", index)
                .put("filename", name)
                .put("expected", "bytes_or_string_content")
                .put("received", _runtime_type_name(content))
            )
            return make_none("zip-write-error", context)
        return GeniaZipEntry(name, content_bytes)

    def zip_write_flow_fn(path: Any, source: Any) -> Any:
        if not isinstance(path, str):
            context = (
                GeniaMap()
                .put("source", "zip_write")
                .put("expected", "string_path")
                .put("received", _runtime_type_name(path))
            )
            return make_none("zip-write-error", context)

        if isinstance(source, GeniaFlow):
            items = source.consume()
            close_items = source.close_on_early_termination
        elif isinstance(source, list):
            items = iter(source)
            close_items = False
        else:
            context = (
                GeniaMap()
                .put("source", "zip_write")
                .put("path", path)
                .put("expected", "flow_or_list")
                .put("received", _runtime_type_name(source))
            )
            return make_none("zip-write-error", context)

        try:
            try:
                with zipfile.ZipFile(path, "w") as archive:
                    for index, item in enumerate(items, start=1):
                        entry = _zip_item_to_entry(item, index)
                        if isinstance(entry, GeniaOptionNone):
                            return entry
                        archive.writestr(entry.name, entry.data.value)
                return path
            finally:
                if close_items:
                    _maybe_close_iterable(items)
        except OSError as exc:
            context = GeniaMap().put("source", "zip_write").put("path", path).put("message", str(exc))
            return make_none("zip-write-error", context)

    def zip_entries_fn(path: Any) -> list[GeniaZipEntry]:
        zip_path = _ensure_string(path, "zip_entries")
        try:
            with zipfile.ZipFile(zip_path, "r") as archive:
                entries: list[GeniaZipEntry] = []
                for info in archive.infolist():
                    if info.is_dir():
                        continue
                    entries.append(GeniaZipEntry(info.filename, GeniaBytes(archive.read(info.filename))))
                return entries
        except FileNotFoundError as exc:
            raise FileNotFoundError(f"zip_entries could not read zip file: {zip_path}") from exc
        except zipfile.BadZipFile as exc:
            raise ValueError(f"zip_entries invalid zip archive: {zip_path}") from exc
        except OSError as exc:
            raise OSError(f"zip_entries could not read zip file: {zip_path}") from exc

    def entry_name_fn(entry: Any) -> str:
        return _ensure_zip_entry(entry, "entry_name").name

    def entry_bytes_fn(entry: Any) -> GeniaBytes:
        return _ensure_zip_entry(entry, "entry_bytes").data

    def set_entry_bytes_fn(entry: Any, new_bytes: Any) -> GeniaZipEntry:
        zip_entry = _ensure_zip_entry(entry, "set_entry_bytes")
        data = _ensure_bytes(new_bytes, "set_entry_bytes")
        return GeniaZipEntry(zip_entry.name, data)

    def update_entry_bytes_fn(entry: Any, updater: Any) -> GeniaZipEntry:
        zip_entry = _ensure_zip_entry(entry, "update_entry_bytes")
        if not callable(updater):
            raise TypeError("update_entry_bytes expected a function as second argument")
        next_data = updater(zip_entry.data)
        if not isinstance(next_data, GeniaBytes):
            raise TypeError("update_entry_bytes updater must return bytes")
        return GeniaZipEntry(zip_entry.name, next_data)

    def entry_json_fn(entry: Any) -> bool:
        zip_entry = _ensure_zip_entry(entry, "entry_json")
        return zip_entry.name.lower().endswith(".json")

    def zip_write_fn(first: Any, second: Any) -> str:
        if isinstance(first, str) and isinstance(second, list):
            out_path = first
            entries = second
        elif isinstance(first, list) and isinstance(second, str):
            entries = first
            out_path = second
        else:
            raise TypeError("zip_write expected (entries, path) or (path, entries)")

        for item in entries:
            if not isinstance(item, GeniaZipEntry):
                raise TypeError("zip_write expected a list of zip entries")

        try:
            with zipfile.ZipFile(out_path, "w") as archive:
                for item in entries:
                    archive.writestr(item.name, item.data.value)
        except OSError as exc:
            raise OSError(f"zip_write could not write zip file: {out_path}") from exc
        return out_path

    env.set_host("stdout", stdout_sink, visibility="runtime-public")
    env.set_host("stderr", stderr_sink, visibility="runtime-public")
    env.set_host("_write", write_fn, visibility="runtime-public")
    env.set_host("_writeln", writeln_fn, visibility="runtime-public")
    env.set_host("_flush", flush_fn, visibility="runtime-public")
    env.set_host("_clear_screen", clear_screen_fn, visibility="runtime-public")
    env.set_host("_move_cursor", move_cursor_fn, visibility="runtime-public")
    env.set_host("_render_grid", render_grid_fn, visibility="runtime-public")
    env.set_host("log", log, visibility="runtime-public")
    env.set_host("print", print_fn, visibility="runtime-public")
    env.set_host("display", display_fn, visibility="runtime-public")
    env.set_host("debug_repr", debug_repr_fn, visibility="runtime-public")
    env.set_host("config_provider", _host_function_group("config_provider", 1, config_provider_fn), visibility="runtime-public")
    env.set_host("config_args", _host_function_group("config_args", 1, config_args_fn), visibility="runtime-public")
    config_standard_group = _host_function_group(
        "config_standard", 2, config_standard_default_fn
    )
    config_standard_group.add_clause(
        _HostFunction("config_standard", 3, config_standard_path_fn)
    )
    env.set_host("config_standard", config_standard_group, visibility="runtime-public")
    env.set_host("config_get", _host_function_group("config_get", 2, config_get_fn), visibility="runtime-public")
    env.set_host("config_get_or", _host_function_group("config_get_or", 3, config_get_or_fn), visibility="runtime-public")
    env.set_host("config_view", _host_function_group("config_view", 2, config_view_fn), visibility="runtime-public")
    env.set_host("secret_get", _host_function_group("secret_get", 3, secret_get_fn), visibility="runtime-public")
    env.set_host("secret_get_or", _host_function_group("secret_get_or", 4, secret_get_or_fn), visibility="runtime-public")
    env.set_host("secret_view", _host_function_group("secret_view", 3, secret_view_fn), visibility="runtime-public")
    from genia.datastore import (
        capabilities as datastore_capabilities, datastore_get, datastore_peer, datastore_read, datastore_read_sheet,
        datastore_request, datastore_submit, datastore_transaction_peer,
    )
    env.set_host("datastore_peer", _host_function_group("datastore_peer", 4, datastore_peer), visibility="runtime-public")
    env.set_host("datastore_capabilities", _host_function_group("datastore_capabilities", 1, datastore_capabilities), visibility="runtime-public")
    env.set_host("datastore_request", _host_function_group("datastore_request", 3, datastore_request), visibility="runtime-public")
    env.set_host("datastore_read", _host_function_group("datastore_read", 2, datastore_read), visibility="runtime-public")
    env.set_host("datastore_get", _host_function_group("datastore_get", 2, datastore_get), visibility="runtime-public")
    env.set_host("datastore_read_sheet", _host_function_group("datastore_read_sheet", 2, datastore_read_sheet), visibility="runtime-public")
    env.set_host("datastore_submit", _host_function_group("datastore_submit", 2, datastore_submit), visibility="runtime-public")
    env.set_host("datastore_transaction_peer", _host_function_group("datastore_transaction_peer", 2, datastore_transaction_peer), visibility="runtime-public")
    env.set_host("lifecycle_scope", _host_function_group("lifecycle_scope", 2, lifecycle_scope_fn), visibility="runtime-public")
    env.set_host("lifecycle_child", _host_function_group("lifecycle_child", 3, lifecycle_child_fn), visibility="runtime-public")
    env.set_host(
        "lifecycle_context", _host_function_group("lifecycle_context", 2, lifecycle_context_fn),
        visibility="runtime-public",
    )
    env.set_host(
        "lifecycle_require", _host_function_group("lifecycle_require", 1, lifecycle_require_fn),
        visibility="runtime-public",
    )
    env.set_host(
        "lifecycle_repeat", _host_function_group("lifecycle_repeat", 3, lifecycle_repeat_fn),
        visibility="runtime-public",
    )
    env.set_host(
        "lifecycle_config", _host_function_group("lifecycle_config", 1, lifecycle_config_fn),
        visibility="runtime-public",
    )
    env.set_host(
        "http_operation", _host_function_group("http_operation", 6, http_operation_fn),
        visibility="runtime-public",
    )
    env.set_host("represent", _host_function_group("represent", 2, represent_fn), visibility="runtime-public")
    env.set_host(
        "representation_match",
        _host_function_group("representation_match", 2, representation_match_fn),
        visibility="runtime-public",
    )
    env.set_host("protected_match", _host_function_group("protected_match", 2, protected_match_fn), visibility="runtime-public")
    env.set_host("declassify", _host_function_group("declassify", 2, declassify), visibility="runtime-public")

    def model_fn(provider: Any, config: Any, credential: Any, authority: Any) -> Any:
        evaluator = Evaluator(env, env.debug_hooks, env.debug_mode)
        return construct_model(
            provider,
            config,
            credential,
            authority,
            compile_json_schema=json_schema_fn,
            json_decode=json_decode_fn,
            is_template_callable=evaluator.is_matcher_callable,
            invoke_template=lambda template, value: _invoke_raw_from_builtin(
                template, [value]
            ),
        )

    env.set_host("model", _host_function_group("model", 4, model_fn), visibility="runtime-public")
    env.set_host("embed", _host_function_group("embed", 4, construct_embed), visibility="runtime-public")
    env.set_host("index", _host_function_group("index", 4, construct_index), visibility="runtime-public")
    env.set_host("retrieve", _host_function_group("retrieve", 4, construct_retrieve), visibility="runtime-public")
    env.set_host("rerank", _host_function_group("rerank", 4, construct_rerank), visibility="runtime-public")
    env.set_host(
        "_assemble_grounded_context",
        _host_function_group("_assemble_grounded_context", 3, assemble_grounded_context),
        visibility="runtime-public",
    )
    env.set_host(
        "_assemble_grounded_answer",
        _host_function_group("_assemble_grounded_answer", 2, assemble_grounded_answer),
        visibility="runtime-public",
    )

    def chunk_fn(chunker: Any, document: Any) -> Any:
        evaluator = Evaluator(env, env.debug_hooks, env.debug_mode)
        return construct_chunks(
            chunker,
            document,
            is_callable=evaluator.is_matcher_callable,
            invoke=lambda callback, args: _invoke_raw_from_builtin(callback, args),
        )

    env.set_host("chunk", _host_function_group("chunk", 2, chunk_fn), visibility="runtime-public")

    def rational_fn(numerator: Any, denominator: Any) -> Any:
        """R22 E22-2: exact Rational runtime value constructor.

        docs/design/r22-exact-numeric-runtime-contract.md section 3. Both
        arguments must be Integer (Python int, never bool, never
        GeniaDecimal/GeniaRational/float). Zero denominator and non-Integer
        arguments are deterministic numeric misuse (TypeError).
        """
        if isinstance(numerator, bool) or not isinstance(numerator, int):
            raise TypeError(
                f"rational expected an Integer numerator, received {_runtime_type_name(numerator)}"
            )
        if isinstance(denominator, bool) or not isinstance(denominator, int):
            raise TypeError(
                f"rational expected an Integer denominator, received {_runtime_type_name(denominator)}"
            )
        if denominator == 0:
            raise TypeError("rational expected a nonzero denominator")
        return rational_from_integers(numerator, denominator)

    env.set_host("rational", _host_function_group("rational", 2, rational_fn), visibility="runtime-public")

    def float64_fn(value: Any) -> Any:
        """R22 E22-5: explicit Float64 conversion.

        docs/design/r22-exact-numeric-runtime-contract.md section 4.
        """
        return to_float64(value)

    env.set_host("float64", _host_function_group("float64", 1, float64_fn), visibility="runtime-public")

    def exact_fn(value: Any) -> Any:
        """R22 E22-5: Float64-to-exact conversion.

        docs/design/r22-exact-numeric-runtime-contract.md section 5.
        """
        return _numeric_exact(value)

    env.set_host("exact", _host_function_group("exact", 1, exact_fn), visibility="runtime-public")
    env.set_host(
        "refinement_match",
        _host_function_group("refinement_match", 2, refinement_match_fn),
        visibility="runtime-public",
    )
    env.set_host(
        "open_shape_match",
        _host_function_group("open_shape_match", 2, open_shape_match_fn),
        visibility="runtime-public",
    )
    env.set_host(
        "exact_shape_match",
        _host_function_group("exact_shape_match", 2, exact_shape_match_fn),
        visibility="runtime-public",
    )
    env.set_host("refinement", _host_function_group("refinement", 1, refinement_fn), visibility="runtime-public")
    env.set_host("open_shape", _host_function_group("open_shape", 1, open_shape_fn), visibility="runtime-public")
    env.set_host("exact_shape", _host_function_group("exact_shape", 1, exact_shape_fn), visibility="runtime-public")
    env.set_host(
        "default_field",
        _host_function_group("default_field", 2, default_field_fn),
        visibility="runtime-public",
    )
    env.set_host(
        "alternatives",
        _host_function_group("alternatives", 2, alternatives_fn),
        visibility="runtime-public",
    )
    env.set_host(
        "recursive_template",
        _host_function_group("recursive_template", 3, recursive_template_fn),
        visibility="runtime-public",
    )
    env.set_host(
        "template_description",
        _host_function_group("template_description", 1, template_description_fn),
        visibility="runtime-public",
    )
    env.set_host(
        "accumulate",
        _host_function_group("accumulate", 2, accumulate_fn),
        visibility="runtime-public",
    )
    env.set_host(
        "template_schema",
        _host_function_group("template_schema", 1, template_schema_fn),
        visibility="runtime-public",
    )
    env.set_host(
        "strip_representation",
        _host_function_group("strip_representation", 2, strip_representation_fn),
        visibility="runtime-public",
    )
    env.set_host("assert_true", _host_function_group("assert_true", 1, assert_true_fn), visibility="runtime-public")
    env.set_host("assert_eq", _host_function_group("assert_eq", 2, assert_eq_fn), visibility="runtime-public")
    env.set_host("Format", format_constructor, visibility="runtime-public")
    env.set_host("format_template", format_template_fn, visibility="runtime-public")
    env.set_host("format_tag", format_tag_fn, visibility="runtime-public")
    env.set_host("input", input_fn, visibility="runtime-public")
    env.set_host("stdin", stdin_source, visibility="runtime-public")
    env.set_host("stdin_keys", stdin_keys_flow, visibility="runtime-public")
    env.set_host("_flow?", flow_predicate_fn, visibility="runtime-public")
    env.set_host("_lines", lines_fn, visibility="runtime-public")
    env.set_host_internal("_evolve", tick_fn, visibility="runtime-public")
    env.set_host("_tee", tee_fn, visibility="runtime-public")
    env.set_host("_merge", merge_flow_fn, visibility="runtime-public")
    env.set_host("_zip", zip_flow_fn, visibility="runtime-public")
    env.set_host_internal("_as_seq", as_seq_fn, visibility="runtime-public")
    env.set_host_internal("_seq_transform", seq_transform_fn, visibility="runtime-public")
    env.set_host_internal("_ensure_seq_compatible", ensure_seq_compatible_fn, visibility="runtime-public")
    env.set_host_internal("_seq_reduce", _seq_reduce_fn, visibility="runtime-public")
    env.set_host_internal("_scan", scan_fn, visibility="runtime-public")
    env.set_host("_seq_type_error", seq_type_error_fn, visibility="runtime-public")
    env.set_host("_keep_some", keep_some_fn, visibility="runtime-public")
    env.set_host("_keep_some_else", keep_some_else_fn, visibility="runtime-public")
    env.set_host_internal("_each", each_fn, visibility="runtime-public")
    env.set_host("_rules_prepare", rules_prepare_fn, visibility="runtime-public")
    env.set_host("_rules_kernel", rules_kernel_fn, visibility="runtime-public")
    env.set_host("_rules_error", rules_error_fn, visibility="runtime-public")
    env.set_host("_flow_debug", flow_debug_fn, visibility="runtime-public")
    env.set_host_internal("_run", run_fn, visibility="runtime-public")
    env.set_host("_pipe_run", lambda source: run_fn(_ensure_flow(source, "run")), visibility="runtime-public")
    env.set_host_internal("_collect", collect_fn, visibility="runtime-public")
    env.set_host("collect_validated", _host_function_group("collect_validated", 1, collect_validated_fn), visibility="runtime-public")
    env.set_host("collect_sheet", _host_function_group("collect_sheet", 1, collect_sheet_fn), visibility="runtime-public")
    env.set_host("argv", argv_fn, visibility="runtime-public")
    env.set_host("help", help_fn, visibility="runtime-public")
    env.set_host("doc", doc_fn, visibility="runtime-public")
    env.set_host("meta", meta_fn, visibility="runtime-public")
    env.set_host("sheet", _host_function_group("sheet", 1, make_sheet), visibility="runtime-public")
    env.set_host("shape", _host_function_group("shape", 1, sheet_shape), visibility="runtime-public")
    env.set_host("columns", _host_function_group("columns", 1, sheet_columns), visibility="runtime-public")
    env.set_host("select", _host_function_group("select", 2, sheet_select), visibility="runtime-public")
    env.set_host("where", _host_function_group("where", 2, where_fn), visibility="runtime-public")
    env.set_host("derive", _host_function_group("derive", 3, derive_fn), visibility="runtime-public")
    env.set_host("sort_rows", _host_function_group("sort_rows", 2, sort_rows_fn), visibility="runtime-public")
    env.set_host("inner_join", _host_function_group("inner_join", 4, sheet_inner_join), visibility="runtime-public")
    env.set_host("rows", _host_function_group("rows", 1, sheet_rows), visibility="runtime-public")
    env.set_host("column", _host_function_group("column", 2, sheet_column), visibility="runtime-public")
    env.set_host("with_column", _host_function_group("with_column", 3, sheet_with_column), visibility="runtime-public")
    env.set_host("map2", _host_function_group("map2", 3, map2_fn), visibility="runtime-public")
    env.set_host("sheet_records", _host_function_group("sheet_records", 1, sheet_records), visibility="runtime-public")
    env.set_host("row_get", _host_function_group("row_get", 2, row_get_value), visibility="runtime-public")
    env.set_host("render_csv", _host_function_group("render_csv", 1, render_sheet_csv), visibility="runtime-public")
    env.set_host("pi", math.pi, visibility="runtime-public")
    env.set_host("e", math.e, visibility="runtime-public")
    # R18 conformance test seam only (docs/design/r18-portable-value-equality-contract.md
    # "Failure boundary": NaN/legal-key rejection). Not part of the public R22
    # numeric surface: R22 exposes no direct public NaN/infinity/raw-bit
    # constructor (docs/design/r22-exact-numeric-runtime-contract.md section 4).
    # Before R22 E22-1, R18's NaN-rejection specs reached a host float NaN as
    # an accidental byproduct of Decimal literals materializing as host float;
    # E22-1 retires that shim (Decimal is now exact and never overflows), which
    # closed the only prior Genia-source path to NaN. This seam exists solely so
    # R18's already-approved "NaN is not a legal map key" conformance evidence
    # (issue #792) stays testable; it must never become documented public
    # Genia semantics or be relied on by ordinary Genia source.
    env.set_host("__r18_conformance_test_only_nan", math.nan, visibility="runtime-public")
    env.set_host("true", True, visibility="runtime-public")
    env.set_host("false", False, visibility="runtime-public")
    env.set_host("nil", OPTION_NONE, visibility="runtime-public")
    env.set_host("none", OPTION_NONE, visibility="runtime-public")
    env.set_host("_some", some_fn, visibility="runtime-public")
    env.set_host("_err", err_fn, visibility="runtime-public")
    env.set_host("_none?", none_predicate_fn, visibility="runtime-public")
    env.set_host("_some?", some_predicate_fn, visibility="runtime-public")
    env.set_host("_get", get_fn, visibility="runtime-public")
    env.set_host("_get?", get_option_fn, visibility="runtime-public")
    env.set_host("_map_some", map_some_fn, visibility="runtime-public")
    env.set_host("_flat_map_some", flat_map_some_fn, visibility="runtime-public")
    env.set_host("_then_get", then_get_fn, visibility="runtime-public")
    env.set_host("_then_first", then_first_fn, visibility="runtime-public")
    env.set_host("_then_nth", then_nth_fn, visibility="runtime-public")
    env.set_host("_then_find", then_find_fn, visibility="runtime-public")
    env.set_host("_or_else", or_else_fn, visibility="runtime-public")
    env.set_host("_or_else_with", or_else_with_fn, visibility="runtime-public")
    env.set_host("_unwrap_or", unwrap_or_fn, visibility="runtime-public")
    env.set_host("_absence_reason", absence_reason_fn, visibility="runtime-public")
    env.set_host("_absence_context", absence_context_fn, visibility="runtime-public")
    env.set_host("_absence_meta", absence_meta_fn, visibility="runtime-public")
    env.set_host("_is_some?", is_some_fn, visibility="runtime-public")
    env.set_host("_is_none?", is_none_fn, visibility="runtime-public")
    env.set_host("force", force_fn, visibility="runtime-public")
    env.set_host("_meta_empty_env", meta_empty_env_fn, visibility="runtime-public")
    env.set_host("_meta_lookup", meta_lookup_fn, visibility="runtime-public")
    env.set_host("_meta_define", meta_define_fn, visibility="runtime-public")
    env.set_host("_meta_set", meta_set_fn, visibility="runtime-public")
    env.set_host("_meta_extend", meta_extend_fn, visibility="runtime-public")
    env.set_host("_meta_host_apply", meta_host_apply_fn, visibility="runtime-public")
    env.set_host("_meta_eval_error", meta_eval_error_fn, visibility="runtime-public")
    env.set_host("_meta_match_pattern_env", meta_match_pattern_env_fn, visibility="runtime-public")
    env.set_host("_meta_match_error", meta_match_error_fn, visibility="runtime-public")
    env.set_host("_syntax_error", syntax_error_fn, visibility="runtime-public")
    env.set_host("_syntax_self_evaluating", syntax_self_evaluating_fn, visibility="runtime-public")
    env.set_host("_syntax_symbol_expr", syntax_symbol_expr_fn, visibility="runtime-public")
    env.set_host("cons", cons_fn, visibility="runtime-public")
    env.set_host("car", car_fn, visibility="runtime-public")
    env.set_host("cdr", cdr_fn, visibility="runtime-public")
    env.set_host("pair?", pair_fn, visibility="runtime-public")
    env.set_host("null?", null_fn, visibility="runtime-public")
    env.set_host("_ref", ref_fn, visibility="runtime-public")
    env.set_host("_ref_get", ref_get_fn, visibility="runtime-public")
    env.set_host("_ref_set", ref_set_fn, visibility="runtime-public")
    env.set_host("_ref_is_set", ref_is_set_fn, visibility="runtime-public")
    env.set_host("_ref_update", ref_update_fn, visibility="runtime-public")
    env.set_host("_cell_new", cell_new_fn, visibility="runtime-public")
    env.set_host("_cell_with_state", cell_with_state_fn, visibility="runtime-public")
    env.set_host("_cell_send", cell_send_fn, visibility="runtime-public")
    env.set_host("_cell_get", cell_get_fn, visibility="runtime-public")
    env.set_host("_cell_failed?", cell_failed_fn, visibility="runtime-public")
    env.set_host("_cell_error", cell_error_fn, visibility="runtime-public")
    env.set_host("_restart_cell", restart_cell_fn, visibility="runtime-public")
    env.set_host("_cell_status", cell_status_fn, visibility="runtime-public")
    env.set_host("_cell_alive?", cell_alive_fn, visibility="runtime-public")
    env.set_host("_cell_stop", cell_stop_fn, visibility="runtime-public")
    env.set_host("_spawn", spawn_fn, visibility="runtime-public")
    env.set_host("_send", send_fn, visibility="runtime-public")
    env.set_host("_process_alive?", process_alive_fn, visibility="runtime-public")
    env.set_host("_process_failed?", process_failed_fn, visibility="runtime-public")
    env.set_host("_process_error", process_error_fn, visibility="runtime-public")
    env.set_host("_actor_validate_effect", actor_validate_effect_fn, visibility="runtime-public")
    env.set_host("_actor_call_update", actor_call_update_fn, visibility="runtime-public")
    env.set_host("_map_new", map_new_fn, visibility="runtime-public")
    env.set_host("_map_get", map_get_fn, visibility="runtime-public")
    env.set_host("_map_put", map_put_fn, visibility="runtime-public")
    env.set_host("_map_has?", map_has_fn, visibility="runtime-public")
    env.set_host("_map_remove", map_remove_fn, visibility="runtime-public")
    env.set_host("_map_count", map_count_fn, visibility="runtime-public")
    env.set_host("_map_items", map_items_fn, visibility="runtime-public")
    env.set_host("_pairs_error", pairs_error_fn, visibility="runtime-public")
    env.set_host("_validate_required", validate_required_fn, visibility="runtime-public")
    env.set_host("_validate_optional", validate_optional_fn, visibility="runtime-public")
    env.set_host("_validate_field", validate_field_fn, visibility="runtime-public")
    env.set_host("_validate_each", validate_each_fn, visibility="runtime-public")
    env.set_host("_validate_record", validate_record_fn, visibility="runtime-public")
    env.set_host("_diagnostic_error", _host_function_group("_diagnostic_error", 4, diagnostic_error_fn), visibility="runtime-public")
    env.set_host(
        "_diagnostic_skipped",
        _host_function_group("_diagnostic_skipped", 4, diagnostic_skipped_fn),
        visibility="runtime-public",
    )
    env.set_host("_rng", rng_fn, visibility="runtime-public")
    env.set_host("_rand", rand_fn, visibility="runtime-public")
    env.set_host("_rand_seeded", seeded_rand_fn, visibility="runtime-public")
    env.set_host("_rand_int", rand_int_fn, visibility="runtime-public")
    env.set_host("_rand_int_seeded", seeded_rand_int_fn, visibility="runtime-public")
    env.set_host("sleep", sleep_fn, visibility="runtime-public")
    env.set_host("_byte_length", byte_length_fn, visibility="runtime-public")
    env.set_host("_is_empty", is_empty_fn, visibility="runtime-public")
    env.set_host("_concat", concat_fn, visibility="runtime-public")
    env.set_host("_contains", contains_fn, visibility="runtime-public")
    env.set_host("_starts_with", starts_with_fn, visibility="runtime-public")
    env.set_host("_ends_with", ends_with_fn, visibility="runtime-public")
    env.set_host("_find", find_fn, visibility="runtime-public")
    env.set_host("_split", split_fn, visibility="runtime-public")
    env.set_host("_split_whitespace", split_whitespace_fn, visibility="runtime-public")
    env.set_host("_join", join_fn, visibility="runtime-public")
    env.set_host("_format", format_fn, visibility="runtime-public")
    env.set_host("_format_compose", format_compose_fn, visibility="runtime-public")
    env.set_host("_trim", trim_fn, visibility="runtime-public")
    env.set_host("_trim_start", trim_start_fn, visibility="runtime-public")
    env.set_host("_trim_end", trim_end_fn, visibility="runtime-public")
    env.set_host("_lower", lower_fn, visibility="runtime-public")
    env.set_host("_upper", upper_fn, visibility="runtime-public")
    env.set_host("_parse_int", parse_int_fn, visibility="runtime-public")
    env.set_host("utf8_decode", utf8_decode_fn, visibility="runtime-public")
    env.set_host("utf8_encode", utf8_encode_fn, visibility="runtime-public")
    env.set_host("_read_file", read_file_fn, visibility="runtime-public")
    env.set_host("_write_file", write_file_fn, visibility="runtime-public")
    env.set_host("_resource_discover", resource_discover_fn, visibility="runtime-public")
    env.set_host("_resource_read_text", resource_read_text_fn, visibility="runtime-public")
    env.set_host("_resource_read_bytes", resource_read_bytes_fn, visibility="runtime-public")
    env.set_host("_resource_write_text", resource_write_text_fn, visibility="runtime-public")
    env.set_host("_resource_write_bytes", resource_write_bytes_fn, visibility="runtime-public")
    env.set_host("_resource_delete", resource_delete_fn, visibility="runtime-public")
    env.set_host("_resource_copy", resource_copy_fn, visibility="runtime-public")
    env.set_host("_resource_meta", resource_meta_fn, visibility="runtime-public")
    env.set_host("_resource_capabilities", resource_capabilities_fn, visibility="runtime-public")
    env.set_host("_json_parse", json_parse_fn, visibility="runtime-public")
    env.set_host("_json_decode", json_decode_fn, visibility="runtime-public")
    env.set_host("_json_schema", json_schema_fn, visibility="runtime-public")
    env.set_host("_parse_jsonl_record", parse_jsonl_record_fn, visibility="runtime-public")
    env.set_host("_parse_csv_row", parse_csv_row_fn, visibility="runtime-public")
    env.set_host("_json_stringify", json_stringify_fn, visibility="runtime-public")
    env.set_host("_json_encode", json_encode_fn, visibility="runtime-public")
    env.set_host("_serve_http", serve_http_fn, visibility="runtime-public")
    env.set_host("_with_headers", with_headers_fn, visibility="runtime-public")
    env.set_host("_cors", cors_fn, visibility="runtime-public")
    env.set_host("_http_send", http_send_fn, visibility="runtime-public")
    env.set_host("_execution_process", execution_process_fn, visibility="runtime-public")
    env.set_host("_send_annotated", send_annotated_fn, visibility="runtime-public")
    env.set_host("_zip_read", zip_read_fn, visibility="runtime-public")
    env.set_host("_zip_write", zip_write_flow_fn, visibility="runtime-public")
    env.set_host("zip_entries", zip_entries_fn, visibility="runtime-public")
    env.set_host("entry_name", entry_name_fn, visibility="runtime-public")
    env.set_host("entry_bytes", entry_bytes_fn, visibility="runtime-public")
    env.set_host("set_entry_bytes", set_entry_bytes_fn, visibility="runtime-public")
    env.set_host("update_entry_bytes", update_entry_bytes_fn, visibility="runtime-public")
    env.set_host("entry_json", entry_json_fn, visibility="runtime-public")
    env.set_host("_cli_spec", cli_spec_fn, visibility="runtime-public")
    env.set_host("_cli_chars", cli_chars_fn, visibility="runtime-public")
    env.set_host("_cli_type_error", cli_type_error_fn, visibility="runtime-public")
    env.set_host("_cli_value_error", cli_value_error_fn, visibility="runtime-public")
    env.set_host("_cli_flag?", cli_flag_fn, visibility="runtime-public")
    env.set_host("_cli_option", cli_option_fn, visibility="runtime-public")
    env.set_host("_cli_option_or", cli_option_or_fn, visibility="runtime-public")
    env.set_host("_sum", sum_fn, visibility="runtime-public")
    env.set_host("_reduce_error", reduce_error_fn, visibility="runtime-public")
    env.set_host("apply_raw", apply_raw_fn, visibility="runtime-public")

    env.register_host_autoload("cli_parse", 1, "std/prelude/cli.genia", visibility="runtime-public")
    env.register_host_autoload("cli_parse", 2, "std/prelude/cli.genia", visibility="runtime-public")
    env.register_host_autoload("cli_flag?", 2, "std/prelude/cli.genia", visibility="runtime-public")
    env.register_host_autoload("cli_option", 2, "std/prelude/cli.genia", visibility="runtime-public")
    env.register_host_autoload("cli_option_or", 3, "std/prelude/cli.genia", visibility="runtime-public")
    env.register_host_autoload("lines", 1, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("evolve", 2, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("tee", 1, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("merge", 1, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("merge", 2, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("zip", 1, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("zip", 2, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("as_seq", 1, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("scan", 2, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("scan", 3, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("keep_some", 1, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("keep_some", 2, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("keep_some_else", 2, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("keep_some_else", 3, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("rules", 0, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("refine", 0, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("each", 2, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("collect", 1, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("run", 1, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("list", 0, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("first", 1, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("first_opt", 1, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("last", 1, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("find_opt", 2, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("rest", 1, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("empty?", 1, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("nil?", 1, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("append", 2, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("length", 1, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("reverse", 1, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("reduce", 3, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("map", 2, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("filter", 2, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("count", 1, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("any?", 2, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("nth", 2, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("nth_opt", 2, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("take", 2, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("head", 1, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("head", 2, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("drop", 2, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("range", 1, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("range", 2, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("range", 3, "std/prelude/list.genia", visibility="runtime-public")
    env.register_host_autoload("apply", 2, "std/prelude/fn.genia", visibility="runtime-public")
    env.register_host_autoload("compose", 1, "std/prelude/fn.genia", visibility="runtime-public")
    env.register_host_autoload("inspect", 1, "std/prelude/fn.genia", visibility="runtime-public")
    env.register_host_autoload("trace", 2, "std/prelude/fn.genia", visibility="runtime-public")
    env.register_host_autoload("tap", 2, "std/prelude/fn.genia", visibility="runtime-public")
    env.register_host_autoload("rule_skip", 0, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("step_skip", 0, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("rule_emit", 1, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("step_emit", 1, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("rule_emit_many", 1, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("step_emit_many", 1, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("rule_set", 1, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("step_set", 1, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("rule_ctx", 1, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("step_ctx", 1, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("rule_halt", 0, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("step_halt", 0, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("rule_step", 3, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("step_step", 3, "std/prelude/flow.genia", visibility="runtime-public")
    env.register_host_autoload("map_new", 0, "std/prelude/map.genia", visibility="runtime-public")
    env.register_host_autoload("map_get", 2, "std/prelude/map.genia", visibility="runtime-public")
    env.register_host_autoload("map_put", 3, "std/prelude/map.genia", visibility="runtime-public")
    env.register_host_autoload("map_has?", 2, "std/prelude/map.genia", visibility="runtime-public")
    env.register_host_autoload("map_remove", 2, "std/prelude/map.genia", visibility="runtime-public")
    env.register_host_autoload("map_count", 1, "std/prelude/map.genia", visibility="runtime-public")
    env.register_host_autoload("map_items", 1, "std/prelude/map.genia", visibility="runtime-public")
    env.register_host_autoload("map_item_key", 1, "std/prelude/map.genia", visibility="runtime-public")
    env.register_host_autoload("map_item_value", 1, "std/prelude/map.genia", visibility="runtime-public")
    env.register_host_autoload("map_keys", 1, "std/prelude/map.genia", visibility="runtime-public")
    env.register_host_autoload("map_values", 1, "std/prelude/map.genia", visibility="runtime-public")
    env.register_host_autoload("pairs", 2, "std/prelude/map.genia", visibility="runtime-public")
    env.register_host_autoload("validate_required", 2, "std/prelude/validation.genia", visibility="runtime-public")
    env.register_host_autoload("validate_optional", 2, "std/prelude/validation.genia", visibility="runtime-public")
    env.register_host_autoload("validate_optional", 3, "std/prelude/validation.genia", visibility="runtime-public")
    env.register_host_autoload("validate_field", 4, "std/prelude/validation.genia", visibility="runtime-public")
    env.register_host_autoload("validate_each", 2, "std/prelude/validation.genia", visibility="runtime-public")
    env.register_host_autoload("validate_record", 2, "std/prelude/validation.genia", visibility="runtime-public")
    env.register_host_autoload("validate_record", 3, "std/prelude/validation.genia", visibility="runtime-public")
    env.register_host_autoload("diagnostic_error", 4, "std/prelude/validation.genia", visibility="runtime-public")
    env.register_host_autoload("diagnostic_skipped", 4, "std/prelude/validation.genia", visibility="runtime-public")
    env.register_host_autoload("diagnostic_reason", 1, "std/prelude/validation.genia", visibility="runtime-public")
    env.register_host_autoload("diagnostic_field", 1, "std/prelude/validation.genia", visibility="runtime-public")
    env.register_host_autoload("rng", 1, "std/prelude/random.genia", visibility="runtime-public")
    env.register_host_autoload("rand_flow", 1, "std/prelude/random.genia", visibility="runtime-public")
    env.register_host_autoload("rand_int_flow", 2, "std/prelude/random.genia", visibility="runtime-public")
    env.register_host_autoload("rand", 0, "std/prelude/random.genia", visibility="runtime-public")
    env.register_host_autoload("rand", 1, "std/prelude/random.genia", visibility="runtime-public")
    env.register_host_autoload("rand_int", 1, "std/prelude/random.genia", visibility="runtime-public")
    env.register_host_autoload("rand_int", 2, "std/prelude/random.genia", visibility="runtime-public")
    env.register_host_autoload("ref", 0, "std/prelude/ref.genia", visibility="runtime-public")
    env.register_host_autoload("ref", 1, "std/prelude/ref.genia", visibility="runtime-public")
    env.register_host_autoload("ref_get", 1, "std/prelude/ref.genia", visibility="runtime-public")
    env.register_host_autoload("ref_set", 2, "std/prelude/ref.genia", visibility="runtime-public")
    env.register_host_autoload("ref_is_set", 1, "std/prelude/ref.genia", visibility="runtime-public")
    env.register_host_autoload("ref_update", 2, "std/prelude/ref.genia", visibility="runtime-public")
    env.register_host_autoload("spawn", 1, "std/prelude/process.genia", visibility="runtime-public")
    env.register_host_autoload("send", 2, "std/prelude/process.genia", visibility="runtime-public")
    env.register_host_autoload("process_alive?", 1, "std/prelude/process.genia", visibility="runtime-public")
    env.register_host_autoload("write", 2, "std/prelude/io.genia", visibility="runtime-public")
    env.register_host_autoload("writeln", 2, "std/prelude/io.genia", visibility="runtime-public")
    env.register_host_autoload("flush", 1, "std/prelude/io.genia", visibility="runtime-public")
    env.register_host_autoload("clear_screen", 0, "std/prelude/io.genia", visibility="runtime-public")
    env.register_host_autoload("move_cursor", 2, "std/prelude/io.genia", visibility="runtime-public")
    env.register_host_autoload("render_grid", 1, "std/prelude/io.genia", visibility="runtime-public")
    env.register_host_autoload("some", 1, "std/prelude/option.genia", visibility="runtime-public")
    env.register_host_autoload("err", 1, "std/prelude/option.genia", visibility="runtime-public")
    env.register_host_autoload("none?", 1, "std/prelude/option.genia", visibility="runtime-public")
    env.register_host_autoload("some?", 1, "std/prelude/option.genia", visibility="runtime-public")
    env.register_host_autoload("get", 2, "std/prelude/option.genia", visibility="runtime-public")
    env.register_host_autoload("get?", 2, "std/prelude/option.genia", visibility="runtime-public")
    env.register_host_autoload("map_some", 2, "std/prelude/option.genia", visibility="runtime-public")
    env.register_host_autoload("flat_map_some", 2, "std/prelude/option.genia", visibility="runtime-public")
    env.register_host_autoload("then_get", 2, "std/prelude/option.genia", visibility="runtime-public")
    env.register_host_autoload("then_first", 1, "std/prelude/option.genia", visibility="runtime-public")
    env.register_host_autoload("then_nth", 2, "std/prelude/option.genia", visibility="runtime-public")
    env.register_host_autoload("then_find", 2, "std/prelude/option.genia", visibility="runtime-public")
    env.register_host_autoload("or_else", 2, "std/prelude/option.genia", visibility="runtime-public")
    env.register_host_autoload("or_else_with", 2, "std/prelude/option.genia", visibility="runtime-public")
    env.register_host_autoload("unwrap_or", 2, "std/prelude/option.genia", visibility="runtime-public")
    env.register_host_autoload("absence_reason", 1, "std/prelude/option.genia", visibility="runtime-public")
    env.register_host_autoload("absence_context", 1, "std/prelude/option.genia", visibility="runtime-public")
    env.register_host_autoload("absence_meta", 1, "std/prelude/option.genia", visibility="runtime-public")
    env.register_host_autoload("is_some?", 1, "std/prelude/option.genia", visibility="runtime-public")
    env.register_host_autoload("is_none?", 1, "std/prelude/option.genia", visibility="runtime-public")
    env.register_host_autoload("byte_length", 1, "std/prelude/string.genia", visibility="runtime-public")
    env.register_host_autoload("is_empty", 1, "std/prelude/string.genia", visibility="runtime-public")
    env.register_host_autoload("concat", 2, "std/prelude/string.genia", visibility="runtime-public")
    env.register_host_autoload("contains", 2, "std/prelude/string.genia", visibility="runtime-public")
    env.register_host_autoload("starts_with", 2, "std/prelude/string.genia", visibility="runtime-public")
    env.register_host_autoload("ends_with", 2, "std/prelude/string.genia", visibility="runtime-public")
    env.register_host_autoload("find", 2, "std/prelude/string.genia", visibility="runtime-public")
    env.register_host_autoload("split", 2, "std/prelude/string.genia", visibility="runtime-public")
    env.register_host_autoload("split_whitespace", 1, "std/prelude/string.genia", visibility="runtime-public")
    env.register_host_autoload("join", 2, "std/prelude/string.genia", visibility="runtime-public")
    env.register_host_autoload("format", 2, "std/prelude/string.genia", visibility="runtime-public")
    env.register_host_autoload("format_compose", 1, "std/prelude/string.genia", visibility="runtime-public")
    env.register_host_autoload("trim", 1, "std/prelude/string.genia", visibility="runtime-public")
    env.register_host_autoload("trim_start", 1, "std/prelude/string.genia", visibility="runtime-public")
    env.register_host_autoload("trim_end", 1, "std/prelude/string.genia", visibility="runtime-public")
    env.register_host_autoload("lower", 1, "std/prelude/string.genia", visibility="runtime-public")
    env.register_host_autoload("upper", 1, "std/prelude/string.genia", visibility="runtime-public")
    env.register_host_autoload("parse_int", 1, "std/prelude/string.genia", visibility="runtime-public")
    env.register_host_autoload("parse_int", 2, "std/prelude/string.genia", visibility="runtime-public")
    env.register_host_autoload("json_parse", 1, "std/prelude/json.genia", visibility="runtime-public")
    env.register_host_autoload("json_decode", 1, "std/prelude/json.genia", visibility="runtime-public")
    env.register_host_autoload("json_schema", 1, "std/prelude/json.genia", visibility="runtime-public")
    env.register_host_autoload("parse_jsonl_record", 1, "std/prelude/json.genia", visibility="runtime-public")
    env.register_host_autoload("parse_csv_row", 1, "std/prelude/json.genia", visibility="runtime-public")
    env.register_host_autoload("parse_csv_row", 2, "std/prelude/json.genia", visibility="runtime-public")
    env.register_host_autoload("json_stringify", 1, "std/prelude/json.genia", visibility="runtime-public")
    env.register_host_autoload("json_encode", 1, "std/prelude/json.genia", visibility="runtime-public")
    env.register_host_autoload("json_pretty", 1, "std/prelude/json.genia", visibility="runtime-public")
    env.register_host_autoload("read_file", 1, "std/prelude/file.genia", visibility="runtime-public")
    env.register_host_autoload("write_file", 2, "std/prelude/file.genia", visibility="runtime-public")
    env.register_host_autoload("zip_read", 1, "std/prelude/file.genia", visibility="runtime-public")
    env.register_host_autoload("zip_write", 1, "std/prelude/file.genia", visibility="runtime-public")
    env.register_host_autoload("zip_write", 2, "std/prelude/file.genia", visibility="runtime-public")
    env.register_host_autoload("stream_cons", 2, "std/prelude/stream.genia", visibility="runtime-public")
    env.register_host_autoload("stream_head", 1, "std/prelude/stream.genia", visibility="runtime-public")
    env.register_host_autoload("stream_tail", 1, "std/prelude/stream.genia", visibility="runtime-public")
    env.register_host_autoload("stream_map", 2, "std/prelude/stream.genia", visibility="runtime-public")
    env.register_host_autoload("stream_take", 2, "std/prelude/stream.genia", visibility="runtime-public")
    env.register_host_autoload("stream_filter", 2, "std/prelude/stream.genia", visibility="runtime-public")
    env.register_host_autoload("self_evaluating?", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("symbol_expr?", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("tagged_list?", 2, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("quoted_expr?", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("quasiquoted_expr?", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("assignment_expr?", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("lambda_expr?", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("application_expr?", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("block_expr?", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("match_expr?", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("text_of_quotation", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("assignment_name", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("assignment_value", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("lambda_params", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("lambda_body", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("operator", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("operands", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("block_expressions", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("match_branches", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("branch_pattern", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("branch_has_guard?", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("branch_guard", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("branch_body", 1, "std/prelude/syntax.genia", visibility="runtime-public")
    env.register_host_autoload("empty_env", 0, "std/prelude/eval.genia", visibility="runtime-public")
    env.register_host_autoload("lookup", 2, "std/prelude/eval.genia", visibility="runtime-public")
    env.register_host_autoload("define", 3, "std/prelude/eval.genia", visibility="runtime-public")
    env.register_host_autoload("set", 3, "std/prelude/eval.genia", visibility="runtime-public")
    env.register_host_autoload("extend", 3, "std/prelude/eval.genia", visibility="runtime-public")
    env.register_host_autoload("eval", 2, "std/prelude/eval.genia", visibility="runtime-public")

    env.register_host_autoload("inc", 1, "std/prelude/math.genia", visibility="runtime-public")
    env.register_host_autoload("dec", 1, "std/prelude/math.genia", visibility="runtime-public")
    env.register_host_autoload("mod", 2, "std/prelude/math.genia", visibility="runtime-public")
    env.register_host_autoload("abs", 1, "std/prelude/math.genia", visibility="runtime-public")
    env.register_host_autoload("min", 2, "std/prelude/math.genia", visibility="runtime-public")
    env.register_host_autoload("max", 2, "std/prelude/math.genia", visibility="runtime-public")
    env.register_host_autoload("sum", 1, "std/prelude/math.genia", visibility="runtime-public")
    env.register_host_autoload("awkify", 2, "std/prelude/awk.genia", visibility="runtime-public")
    env.register_host_autoload("awk_filter", 2, "std/prelude/awk.genia", visibility="runtime-public")
    env.register_host_autoload("awk_map", 2, "std/prelude/awk.genia", visibility="runtime-public")
    env.register_host_autoload("awk_count", 2, "std/prelude/awk.genia", visibility="runtime-public")
    env.register_host_autoload("fields", 1, "std/prelude/awk.genia", visibility="runtime-public")
    env.register_host_autoload("cell", 1, "std/prelude/cell.genia", visibility="runtime-public")
    env.register_host_autoload("cell_with_state", 1, "std/prelude/cell.genia", visibility="runtime-public")
    env.register_host_autoload("cell_send", 2, "std/prelude/cell.genia", visibility="runtime-public")
    env.register_host_autoload("cell_get", 1, "std/prelude/cell.genia", visibility="runtime-public")
    env.register_host_autoload("cell_state", 1, "std/prelude/cell.genia", visibility="runtime-public")
    env.register_host_autoload("cell_failed?", 1, "std/prelude/cell.genia", visibility="runtime-public")
    env.register_host_autoload("cell_error", 1, "std/prelude/cell.genia", visibility="runtime-public")
    env.register_host_autoload("restart_cell", 2, "std/prelude/cell.genia", visibility="runtime-public")
    env.register_host_autoload("cell_status", 1, "std/prelude/cell.genia", visibility="runtime-public")
    env.register_host_autoload("cell_alive?", 1, "std/prelude/cell.genia", visibility="runtime-public")
    env.register_host_autoload("cell_stop", 1, "std/prelude/cell.genia", visibility="runtime-public")
    env.register_host_autoload("actor", 2, "std/prelude/actor.genia", visibility="runtime-public")
    env.register_host_autoload("actor_send", 2, "std/prelude/actor.genia", visibility="runtime-public")
    env.register_host_autoload("actor_call", 2, "std/prelude/actor.genia", visibility="runtime-public")
    env.register_host_autoload("actor_alive?", 1, "std/prelude/actor.genia", visibility="runtime-public")
    env.register_host_autoload("actor_stop", 1, "std/prelude/actor.genia", visibility="runtime-public")
    env.register_host_autoload("actor_restart", 2, "std/prelude/actor.genia", visibility="runtime-public")
    env.register_host_autoload("actor_state", 1, "std/prelude/actor.genia", visibility="runtime-public")
    env.register_host_autoload("actor_failed?", 1, "std/prelude/actor.genia", visibility="runtime-public")
    env.register_host_autoload("actor_error", 1, "std/prelude/actor.genia", visibility="runtime-public")
    env.register_host_autoload("actor_status", 1, "std/prelude/actor.genia", visibility="runtime-public")
    env.trusted_autoloads.update(env.autoloads.keys())
    # F2/P2: remember the autoload-target prelude files before any host pruning, so
    # the static runtime-owned name manifest (contract 16.1.1) is never shrunk.
    env.prelude_paths = frozenset(env.autoloads.values())

    # Host-callable documentation is attached only after the existing binding
    # inventory is complete. This changes metadata, never values or visibility.
    for entry in host_builtin_docs():
        if entry.stability == "internal":
            continue
        metadata = (
            GeniaMap()
            .put("doc", entry.doc)
            .put("category", entry.category)
            .put("stability", entry.stability)
        )
        if entry.since is not None:
            metadata = metadata.put("since", entry.since)
        if entry.deprecated is not None:
            metadata = metadata.put("deprecated", entry.deprecated)
        if entry.see_also:
            metadata = metadata.put("see_also", list(entry.see_also))
        env.merge_binding_metadata(entry.name, metadata)
    return env


def make_program_env(
    *args: Any,
    prepare: Optional[Callable[[Env], None]] = None,
    **kwargs: Any,
) -> Env:
    """Build the runtime scope R, finish host work on it, register E, and return E.

    The single construction helper for every program-evaluating host path
    (F2/P2 contract 16.6.2). `args`/`kwargs` are the `make_global_env`
    arguments. `prepare(runtime)` performs runtime-public host work (for example
    MCP pruning) on R strictly before E exists; an entry-only injection made
    there is rejected, since entry-only bindings belong to E (contract 16.6.1).
    Returns the registered entry scope; `runtime_scope()` yields R. Raises
    ValueError when `prepare` leaves an entry-only host binding on R.
    PYTHON REFERENCE HOST ONLY.
    """
    runtime = make_global_env(*args, **kwargs)
    if prepare is not None:
        prepare(runtime)
    if "entry-only" in runtime.host_binding_visibility.values():
        raise ValueError("entry-only host bindings must be installed after entry registration")
    return runtime.create_entry_scope()
