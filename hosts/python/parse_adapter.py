"""Python parse adapter for the shared parse contract: normalized AST, or a parse error
with its R33 diagnostic record (design §8.1)."""

# Minimal Python parse adapter for shared parse contract
# All normalization logic is here. No raw AST escapes.

from src.genia.interpreter import lex, Parser  # Correct parser import for Genia parse contract

# Contract-defined AST projection

def normalize_ast(node):
    # Deterministic, idempotent projection to contract shape
    if isinstance(node, list):
        # For parse_program, return the first node for single-statement programs
        if len(node) == 1:
            return normalize_ast(node[0])
        # If multiple nodes, return a list of normalized nodes (not expected in current contract)
        return [normalize_ast(n) for n in node]
    if node is None:
        return None
    # Map Genia AST class names to contract kinds
    node_type = type(node).__name__
    if node_type == 'ExprStmt':
        # Unwrap expression statements to their inner expression
        return normalize_ast(getattr(node, 'expr', None))
    if node_type == 'Number':
        return {'kind': 'Literal', 'value': getattr(node, 'value', None)}
    if node_type == 'Var':
        return {'kind': 'Var', 'name': getattr(node, 'name', None)}
    if node_type == 'Assign':
        return {
            'kind': 'Assign',
            'name': getattr(node, 'name', None),
            'value': normalize_ast(getattr(node, 'expr', None))
        }
    if node_type == 'FuncDef':
        # Params: ordered list of parameter names (no rest param for contract)
        params = list(getattr(node, 'params', []))
        # Only plain names, no extra structure
        params = [str(p) for p in params]
        # Normalize body to contract shape only
        body = normalize_ast(getattr(node, 'body', None))
        return {
            'kind': 'FuncDef',
            'name': getattr(node, 'name', None),
            'params': params,
            'body': body
        }
    if node_type == 'OpenFuncDef':
        return {
            'kind': 'OpenFuncDef',
            'name': getattr(node, 'name', None),
            'clause_count': len(getattr(node, 'clauses', [])),
        }
    if node_type == 'OpenExtendDef':
        return {
            'kind': 'OpenExtendDef',
            'target_module_alias': getattr(node, 'target_module_alias', None),
            'target_name': getattr(node, 'target_name', None),
            'clause_count': len(getattr(node, 'clauses', [])),
        }
    if node_type == 'OpenUseDef':
        return {
            'kind': 'OpenUseDef',
            'local_name': getattr(node, 'local_name', None),
            'target_module_alias': getattr(node, 'target_module_alias', None),
            'target_name': getattr(node, 'target_name', None),
            'contribution_module_aliases': list(getattr(node, 'contribution_module_aliases', [])),
        }
    if node_type == 'NamedPatternDef':
        return {
            'kind': 'NamedPatternDef',
            'name': getattr(node, 'name', None),
            'params': [getattr(node, 'param', None)],
        }
    if node_type == 'NamedPatternUse':
        return {
            'kind': 'NamedPatternUse',
            'name': getattr(node, 'name', None),
            'inner': normalize_ast(getattr(node, 'inner', None)),
        }
    if node_type == 'Binary':
        op_symbol_map = {
            'PLUS': '+',
            'MINUS': '-',
            'STAR': '*',
            'SLASH': '/',
            'PERCENT': '%',
            'LT': '<',
            'LE': '<=',
            'GT': '>',
            'GE': '>=',
            'EQEQ': '==',
            'NE': '!=',
            'AND': '&&',
            'OR': '||',
            'PIPE_FWD': '|>',
            'AT_CHECK': '@?',
            'AT_ASSERT': '@!',
            'AMP': '&',
        }
        op = getattr(node, 'op', None)
        op_str = op_symbol_map.get(op, op)
        return {
            'kind': 'Binary',
            'op': op_str,
            'left': normalize_ast(getattr(node, 'left', None)),
            'right': normalize_ast(getattr(node, 'right', None))
        }
    # Add more node kinds as contract expands
    # Fallback: only include kind
    return {'kind': node_type}


def parse_or_raise(source, filename="<memory>"):
    """Lex and parse `source`, returning the normalised AST or raising the parse error."""
    tokens = lex(source)
    parser = Parser(tokens, source=source, filename=filename)
    return normalize_ast(parser.parse_program())


def _genia_syntax_error_types():
    """`GeniaSyntaxError` as each supported import path loads it: this adapter's `src.genia`,
    and the installed `genia` package when it is importable."""
    from src.genia.lexer import GeniaSyntaxError as packaged

    types = [packaged]
    try:
        from genia.lexer import GeniaSyntaxError as installed
    except ImportError:
        return tuple(types)
    if installed is not packaged:
        types.append(installed)
    return tuple(types)


def is_genia_syntax_error(error):
    """A Genia syntax error, recognised by type (design §4.1); a host SyntaxError subclass,
    whatever attributes it carries, is not one."""
    return isinstance(error, _genia_syntax_error_types())



def _diagnostic(error, source, filename):
    """The C§3 record for a seeded parse error as the JSON projection without `schema`."""
    from src.genia import diagnostics
    from src.genia.lexer import span_in

    if getattr(error, diagnostics._SEED_ATTR, None) is None:
        return None
    units = diagnostics.SourceUnits()
    units.register_text(filename, source, display=filename, user=True)
    start = getattr(error, "start", -1)
    if isinstance(start, int) and start >= 0:
        diagnostics.note_span(error, span_in(filename, source, start, error.end), units)
    return diagnostics.json_object(diagnostics.build(error, units=units, related_limit=16), schema=False)


def parse_and_normalize(source, filename="<memory>"):
    """The parse protocol result: `ok` with the AST, or `error` with type, message and,
    for a seeded error, the optional `diagnostic` record (design §8.1)."""
    try:
        return {"kind": "ok", "ast": parse_or_raise(source, filename)}
    except Exception as e:
        etype = "SyntaxError" if is_genia_syntax_error(e) else type(e).__name__
        result = {"kind": "error", "type": etype, "message": str(e)}
        # Not guarded: a failure building the record is a host fault and must surface (A7).
        diagnostic = _diagnostic(e, source, filename)
        if diagnostic is not None:
            result["diagnostic"] = diagnostic
        return result
