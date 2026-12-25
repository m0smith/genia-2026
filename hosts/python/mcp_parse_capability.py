"""Narrow host parse capability for the native Genia MCP server (R28 E28-2, issue #703).

`parse_source(source)` reaches the existing normalized parse surface
(`hosts/python/parse_adapter.parse_and_normalize`, unchanged) because Genia source
cannot call the parser itself (ledger R28-H17). It returns text of exactly one shape:

- parsed: `{"status": "parsed"}` + "\n" + the unchanged normalized AST serialized
  losslessly (exact integers, never rounded or stringified; no raw newline). The AST
  is opaque transport data for `mcp.genia` and is deliberately not routed through the
  R9 portable-JSON range (ledger R28-H22, contract Clarification A3);
- syntax error: `{"offset": <int or null>, "status": "syntax_error"}` (no AST);
- `{"status": "internal_error"}`.

It never evaluates source, reads files, or resolves imports, and no exception text,
class name, or source fragment crosses back. It contains no MCP protocol, tool, or
envelope logic.
"""


from __future__ import annotations

import json
import re

from hosts.python.parse_adapter import is_genia_syntax_error, parse_or_raise

_TRAILING_OFFSET = re.compile(r" at (\d+)$")
_PARSED_HEADER = '{"status": "parsed"}'
_INTERNAL_ERROR = '{"status": "internal_error"}'


def parse_source(source: str) -> str:
    """Parse source without evaluation and return the module-defined text transport.

    Success carries a parsed header and lossless normalized AST JSON on a second
    line. Syntax failure carries an integer offset or null; all other failures,
    including serialization exceptions, yield the fixed internal_error reply.
    Source validation and MCP envelopes belong to the native caller.
    """
    try:
        try:
            ast = parse_or_raise(source, "<memory>")
        except SyntaxError as error:
            if type(error) is not SyntaxError and not is_genia_syntax_error(error):
                # Design §4.1: a host SyntaxError subclass, such as IndentationError, stays an
                # internal error, as before S4.
                return _INTERNAL_ERROR
            # DF3: the MCP offset is the pre-R33 ` at N` position, byte-identical.
            reply = {"status": "syntax_error", "offset": legacy_offset(error)}
            return json.dumps(reply, ensure_ascii=False, allow_nan=False, sort_keys=True)
        ast_text = json.dumps(
            ast,
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ": "),
        )
        return _PARSED_HEADER + "\n" + ast_text
    except Exception:
        return _INTERNAL_ERROR


def legacy_offset(error: SyntaxError) -> int | None:
    """The MCP offset (DF3): a Genia syntax error's `legacy_offset`, else today's trailing
    ` at N` in the message of a plain `SyntaxError`; None when there is none."""
    if is_genia_syntax_error(error):
        value = error.legacy_offset
        return value if isinstance(value, int) else None
    match = _TRAILING_OFFSET.search(str(error))
    return int(match.group(1)) if match else None
