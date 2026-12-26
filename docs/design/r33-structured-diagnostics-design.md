# R33 — Structured Diagnostics Design (Phase 2)

**Status: ACCEPTED (#1277; merged as PR #1444, `aedae89d`, 2026-12-24).** Later edits only align
the text with implemented slices. The accepted contract,
[`r33-structured-diagnostics-contract.md`](r33-structured-diagnostics-contract.md) at
`642b20c0` (merged to `main` as `0561ff6c`), is the design boundary, as amended by A7 in PR #1444 (design finding DF2). It covers P1–P7,
A1–A7, the corrections and R1–R14, all on [#1276](https://github.com/m0smith/genia-2026/issues/1276). This document adds no
public behaviour, contains no executable tests and changes no normative document. `GENIA_STATE.md`
remains the authority for implemented behaviour.

Scope is the Python reference host only. C++ realisation belongs to C++ milestone C5 (#1280)
and is covered here only by capability tags and gap entries (§8).

Baseline: genia-2026 `main` `aa6197fa` plus the contract branch at `642b20c0`. Facts are marked
**V** (verified in code or by a probe during this phase) or **P** (proposed). Section references
like "C§4.2" point into the contract.

## 1. Shape of the change

**One new module, `src/genia/diagnostics.py` (P),** owns everything the contract defines:
- the record (§2);
- the code registry (§2.2);
- span conversion (§3);
- both renderers (§5).

Producers do not build records. They **tag** the exception they already raise. The CLI reporter
builds exactly one record from the exception at the moment it reports it (§2.3). The legacy
human line and the JSON line come from that one record (C§10.6).

**Nothing else changes shape (V):**
- Exceptions keep their Python classes (`TypeError`, `NameError`, `RuntimeError`, `SyntaxError`).
  Code that catches them by class keeps working, outside the A7 construction path below.

**One deliberate class change (P).** On the A7 construction path (§4.2), a no-match whose
arguments cannot be rendered now raises the no-match error, with the `NumericResourceLimitError`
as its `__cause__`, where it raised the limit error before. The no-match error keeps its usual
class: `RuntimeError` for an ordinary function, and `OpenFunctionNoMatchingCaseError` (a
`TypeError`, V: callable.py about line 887) for an open function, whose constructor renders the
arguments and so takes the same `try`. `NumericResourceLimitError` subclasses `Exception`
(V: numeric_runtime.py), so the change matters to handlers that catch one class and not the other:
- **`except NumericResourceLimitError` (V):** only `PatternOutcomeError.__str__`
  (pattern_match.py, around `repr`) and `json_stringify` (builtins.py about line 5314). Neither
  surrounds a user call, so neither is affected.
- **`except RuntimeError` (V):** only the host bridge (host_bridge.py about line 241, in
  `_wrap_python_host_callable`), which re-raises it. Its `try` only converts arguments and calls a
  Python host function (file, `len`, `str` and JSON helpers), none of which calls a Genia
  function, so no no-match error can arise inside it and it is not affected.
- **`except TypeError` (V: 37 clauses name it, the host bridge's included):** these matter for the open-function path. A Phase 3
  obligation lists each one that can surround a user call, with its expected behaviour.

- Outcome values, validation maps (`diagnostic_error`, `collect_validated`), lifecycle results and
  the MCP envelope are untouched (C§10.7). The record exists only in the CLI reporter and the
  parse protocol (§8.1). No Genia value can reach a record, so no runtime map is ever serialised.

## 2. Record, registry and construction

### 2.1 Record (P)

```python
@dataclass(frozen=True)
class Diagnostic:
    code: str
    message: str
    params: tuple[tuple[str, object], ...]   # ordered as the registry lists them; may be empty
    span: DiagnosticSpan | None              # omitted from JSON when None (C§3)
    help: tuple[str, ...] = ()               # omitted when empty
    related: tuple[RelatedEntry, ...] = ()   # omitted when empty
    related_truncated: int = 0               # omitted when 0
    severity: str = "error"
```

`None`, an empty `help` or `related` and a `related_truncated` of `0` are Python-internal markers
for "absent". `params` is the exception: C§3 makes it always present, so an empty tuple is written
as `{}`. The JSON projection never writes `null` (C§10.3). `RelatedEntry` has exactly the C§8 fields: `relation`, `of`, `code`, `message`,
`params` and an optional `span`. It has no `severity`, `help` or nested `related`.

`DiagnosticSpan` has `file`, `line`, `column`, `end_line`, `end_column`, `start_offset` and
`end_offset`, with C§5 meanings. It is computed only by §3.3.

### 2.2 Code registry (P)

A module-level mapping from code to its parameter schema:
`{code: ((param, type, presence), ...)}`.
- **Types:** int, str, bool, or list of str.
- **Presence:** always, or optional.

The registry lists the C§4 codes only. These are `genia.parse.syntax`, `genia.name.undefined`,
`genia.match.no_case`, `genia.match.no_function`, `genia.pipeline.stage_failed`,
`genia.cli.usage`, the three `*.unclassified` codes, and `genia.argument.invalid`, which has no
producer. It is not loaded at runtime from data and has no numeric aliases (C§4.1).

**Validation at construction (P).** `make(code, message, params, *, phase, span, help, related, related_truncated)`
takes `params` as a dict and stores it in registry order. A param given as `None` is left out
(C§3), so an optional one is simply absent and an `always` one fails the check below. It checks
two things:
- the code is in the registry;
- every param is listed, has the listed type, and every `always` param is present.

A failed check falls back to the phase's unclassified code with the message unchanged and no
params (§7). The error is still reported, never dropped.
Phase 3 pins every producer against the registry with a unit test, so a fallback in production
means a missing test, not a silent change.

### 2.3 Tagging and building (P)

Producers call one helper on the exception they are about to raise:

```python
raise diagnostics.tag(NameError(f"Undefined name: {name}"), "genia.name.undefined", name=name)
```

`tag` stores a small seed, `(code, params)`, on the exception as `__genia_diagnostic__` and
returns it. It never changes `str(exc)`. Two more attributes are set later by the infrastructure,
each only if absent:
- `__genia_span__`, a parser `SourceSpan` (§3.4);
- `__genia_phase__`, `"parse"`, `"load"` or `"eval"` (§2.4).

**Why attributes and not new classes (V).** The pipeline wrapper rebuilds an exception as
`exc_type(rendered)` (evaluator.py, `_wrap_pipeline_stage_error`). Several call sites catch by
built-in class. Subclassing every raise site would ripple through them. Attribute writes on
built-in exception instances succeed. `tag` and the span hook wrap the write in
`try/except Exception`, so an exception type that refuses attributes is reported unclassified
with no span, never lost.

**Build (P).** `diagnostics.build(exc, *, units, related_limit) -> Diagnostic` is called once per
error, by the CLI reporter or by the parse adapter (§8.1). `units` is the source-unit table that
the source was registered in (§3.2):
1. **Code and params:** from the seed. With no seed, the phase's unclassified code with no params
   (C§4.7). The phase defaults to `eval`.
2. **Message:** `str(exc)`, computed here once; if it raises, A7 applies (§7). For `genia.cli.usage` it is the text after `genia: ` (§6.2). In `-p`
   mode it is the first line that `_format_pipe_mode_error` produces (§4.3).
3. **Span:** `__genia_span__` converted by §3.3 against `units`, when that span is user source.
   Otherwise absent.
4. **Related:** for `genia.pipeline.stage_failed` only, one `cause` entry built from
   `exc.__cause__` by the same steps 1–3, with `of: 0` (C§8). The limit is applied last.

Nothing in build reads message prose to choose a code (#1277). The one existing prose test, the
pipeline wrapper's `message.startswith("pipeline stage ")` re-wrap guard, is kept as it is. It
decides whether to wrap, not which code applies.

### 2.4 Phase tagging (P)

`__genia_phase__` is set with `diagnostics.note_phase(exc, phase)`, which writes it only if absent, at
three boundaries. The innermost boundary wins:

| Boundary | Phase |
|---|---|
| Lexing and parsing inside `run_source` (interpreter.py, about line 216) | `parse` |
| Source resolution and reading: `resolve_module_source`, `_load_source_from_path`, the import and autoload cycle checks (environment.py), and opening the entry file (interpreter.py, file mode) | `load` |
| Evaluation inside `run_source` | `eval` |

A library file's parse or eval failure is tagged by the library's own `run_source`, so it keeps
`parse` or `eval`. Only a missing or unreadable file, or a cycle, is `load`. That is C§4.7's
"code was running is `eval`; could not be found or read is `load`" rule.

## 3. Source units and spans

### 3.1 What exists today (V)

- `Token.pos` is a code-point index into the string given to `lex`. Python `str` indexes code
  points.
- `SourceSpan(filename, line, column, end_line, end_column)` has 1-based positions and an
  **inclusive** end (`Parser.span_for_tokens`). It has no offsets. AST and IR nodes carry
  `span: SourceSpan | None`.
- `filename` is a **load key**, not a display name:
  - the entry file is `str(Path(path).resolve())`;
  - a module found on disk is its resolved path;
  - a packaged or library file is the resolved resource path;
  - `-c` and `-p` sources are `<command>` and `<pipe>`.

  `loaded_files` and the module cache use this key for identity, so it must not change.
- Files are read with `read_text(encoding="utf-8")` or `open(..., encoding="utf-8")`. That is
  universal-newline mode: `\r\n` and a lone `\r` both become `\n` before lexing.
- The `-p` source is wrapped as `stdin |> lines |> {user} |> _pipe_run` and parsed as `<pipe>`.

### 3.2 Source-unit table (P)

When a source string is about to be lexed, the host registers a `SourceUnit` under its load key,
with `SourceUnits.register_file(key, original, *, display, user)` for text read from a file,
which returns the newline-translated text to lex, or `register_text(key, text, *, display, user,
shift=0)` for `-c` and `-p` text, which is lexed as given (V: the lexer skips `\r` as
whitespace and `-c` text is never translated today). For `<pipe>` the unit stores the user's
`-p` text, not the wrapper; `user_range` is `(shift, shift + len(text))`:

| Field | Meaning |
|---|---|
| `display` | The C§5 `file` value (R2), computed once at load time (below) |
| `user` | Whether it is user source (R6, R13): the entry, `-c`, `-p` (inside the user range only) or a user module. Never a packaged or library file |
| `original` | The decoded text **before** newline translation |
| `collapsed` | A sorted list of translated positions where an original `\r\n` became one `\n` |
| `user_range` | For `<pipe>` only: the translated `[start, end)` range of the user's text inside the wrapper |
| `shift` | For `<pipe>` only: the user text's starting index in the wrapper, subtracted from positions |

**Reading (P).** Each source read changes in one place. The file is opened with
`open(path, encoding="utf-8", newline="")`, not `Path.read_text(newline=)`, which needs Python
3.13 while the package supports 3.10 (V: `requires-python = ">=3.10"`). Package resources use the
same through their opened stream. That decoding
which gives `original`. The text that is lexed is computed from `original` with the same
translation Python applies (`\r\n` → `\n`, then lone `\r` → `\n`). So the lexed text, and
therefore evaluation, string literal values and existing messages, are byte-identical to today.
The read sites are:
- entry file mode;
- `resolve_module_source`;
- `_load_source_from_path`;
- `_resolve_packaged_module`;
- the debugger and `--test` paths. These are outside JSON scope, but they share the helper.

**Display names (R2, P).**
- **Entry:** the CLI argument exactly as given (`mode.program_path`).
- **Module found next to the importer:** the importer's `display` directory joined with
  `<name>.genia`, using `/`.
- **Module found in `BASE_DIR`:** the path relative to `BASE_DIR`. **V:** `BASE_DIR` is the source
  checkout root (`host_bridge.py`, `Path(__file__).resolve().parents[2]`), not the working
  directory.
- **Packaged module or library file:** `<genia>/` plus its resource path, e.g.
  `<genia>/std/prelude/flow.genia`.
- **`-c` / `-p`:** `<command>` / `<pipe>`.

**Scope.** The table is a `SourceUnits` object, and whoever lexes owns one:
- **A program run:** on its runtime root `Env` (`root.source_units`), so each run has its own,
  and in-process runs and tests never share entries. The reporter passes it to `build`.
- **Parsing outside a run:** the parse adapter creates no `Env` (V: `parse_and_normalize`). It
  makes its own `SourceUnits`, registers its one source as a user unit under the filename it
  parses with (`<memory>`), and passes that table to `build` (§8.1). The MCP worker's parse step
  builds no record: it reads only `legacy_offset` (§4.1), so it needs no table. A unit is
registered on **every** lex and overwrites any earlier entry with the same key. That matters for
`<pipe>`, which is lexed twice: `_validate_pipe_mode_expr` lexes the user's text alone (shift 0),
then `run_source` lexes the wrapper (with its shift). A validation failure is reported before the
wrapper is lexed, so each span is converted against the unit it came from. Library loads share
their root, under the existing `_BINDING_LOCK`.

### 3.3 Converting a parser span (P)

`diagnostics.convert(span: SourceSpan | None, units: SourceUnits) -> DiagnosticSpan | None`:
1. Look up the unit by `span.filename` in the `units` table `build` was given. With no unit, or with `user` false, return `None`.
2. From the parser span, recover translated start and end positions. The parser keeps them
   (below). Make the end exclusive. For `<pipe>`, return `None` unless the span lies inside
   `user_range`, then subtract `shift`.
3. Map each translated position `p` to an original offset:
   `p + bisect_left(collapsed, p)`.
4. Compute `line` and `column` from the **original** text, using C§5's rules:
   - `\n` and `\r\n` end a line; a lone `\r` does not;
   - the `\r` of `\r\n` is not a column but counts toward offsets. A position on the `\n` of an
     original `\r\n` maps to its `\r`, so `-c`/`-p` text, which is lexed untranslated, gives the
     same span as the same text read from a file;
   - a tab is one column.

**Why not reuse the parser's line and column (V).** They count the translated text, so a lone `\r`
in the original starts a new line there but not under C§5. The parser's line and column stay
exactly as they are for today's messages, such as the pipeline `[<file>:<line>]` text (P1).

**Parser change (P).** `SourceSpan` gains two trailing fields with defaults,
`start_pos: int = -1` and `end_pos: int = -1`. They hold translated code-point positions, with the
end exclusive. `span_for_tokens` and `merge_spans` fill them in.
- **Shell stage tokens:** they store less text than they cover (C§5). For `SHELL_STAGE`,
  `span_for_tokens` uses the token's true source extent: the lexer records the end on the token as
  `Token.end`, with a default of `pos + len(text)`.
- **Missing positions:** a span without positions (`-1`) is treated as unknown, and `convert`
  returns `None`. A location is never invented (C§10.5).

### 3.4 Attaching the innermost user-source span (R6, R13) (P)

**The hook.** `Evaluator.eval` wraps `_eval_impl`:

```python
try:
    result = self._eval_impl(node)
except GeniaQuietBrokenPipe:
    raise
except Exception as exc:
    diagnostics.note_span(exc, getattr(node, "span", None), units)
    raise
```

The same `try/except` wraps `Evaluator.eval_tail`, because tail positions reach `eval_call` and
`eval_pipeline` directly without passing through `eval` (V: `eval_tail`, evaluator.py about line
965). Phase 4 lists every other direct `self.eval_*` call that bypasses `eval` and either routes it
through `eval` or wraps it the same way. A RED case covers a tail-position call in a function body
and in a `case` arm.

`note_span` sets `__genia_span__` only when it is absent **and** the span's unit is user source.
Inner `eval` frames run their `except` first, so the innermost user-source node wins. Library
nodes are skipped, so the first user-source node outside the library call wins (the C§5.1 table,
row 2). **V:** on Python 3.11+ a `try` costs nothing on the no-exception path; on 3.10 it costs one
setup instruction per `eval`. Phase 4 measures both with the existing performance tests.

**Lazy stages (#1283 audit).** A Flow stage such as `map(f)` returns a lazy Flow before `f` runs,
so `f` runs while a later call pulls the Flow, such as `collect`. A failure inside `f`'s body is
still located by the innermost user-source node there. When calling `f` fails before its body
runs, as a pattern miss does, the pulling call is the innermost running user-source node and
supplies the span. Over a list, `map(f)` runs eagerly, so in that case the `map(f)` call itself
supplies it. Evidence: `spec/cli/r33-cli-json-protected-pipe.yaml`
(Flow) and `spec/cli/r33-cli-json-protected-cause.yaml` (list).

**C§5.1 rows that the hook does not reach on its own:**

| Row | Mechanism |
|---|---|
| A deferred tail call fails after its stage returned | `TailCall` gains `span: SourceSpan \| None`, set where the evaluator creates a tail call from a call node. The trampoline (callable.py, about line 825) keeps the latest **user-source** tail span, so a library function's own tail calls do not replace the user call that led into it (#1283 audit), and calls `note_span(exc, tail.span, units)` when the deferred call raises. That covers the no-match error raised inside the trampoline loop |
| `import` fails | The import statement's `eval` is the innermost user-source node, so the hook covers it (V: `requester` uses `node.span`) |
| A library file fails while loading | The library's nodes are not user source. The autoload is triggered while evaluating the user's `Var` or `Call`, whose `eval` frame tags it |
| The program file cannot be read | No `eval` frame is active, so no span |
| Parse errors | Raised before evaluation, so the parser attaches the span itself (§4.1). In a library file, the parse error's span is not user source, so the user-source reference that triggered the load replaces it (rule below) |

**Rule for a span that is already set.** `note_span` replaces an existing span only if that span
is not user source. So a library parse error, which carries a library span from the parser, is
re-tagged by the first user-source frame. It applies the same way to every code (R13).

## 4. Producers

### 4.1 Parse errors: `genia.parse.syntax` (C§4.2, R3, R7) (P)

**The exception class.** A new `GeniaSyntaxError(SyntaxError)` in `lexer.py` carries:
- `expected`, a tuple of rendered items;
- `found`, a rendered token, `"end of input"`, or absent;
- `incomplete`;
- the source span;
- `legacy_offset`: the position today's message embeds as ` at N`, or absent where today's
  message has none (DF3, decided).

All 91 raise sites change from `SyntaxError(...)` to a small family of constructors (§4.1.2).
`GeniaSyntaxError` stays a `SyntaxError`, so every existing catch still works. For the parse
protocol, the adapter would report `type(e).__name__`, which is now `GeniaSyntaxError`, so Phase 4
sets `type` to `SyntaxError` explicitly for this class. Hosts and old cases see no change (§8.1).

**MCP offsets stay exactly as they are (DF3, decided).** `hosts/python/mcp_parse_capability.py`
and `hosts/python/mcp_worker.py` read the MCP `offset` from the message with ` at (\d+)$` (V).
Dropping ` at N` would make every offset `null`. Both switch to `legacy_offset`, so each MCP
`offset` value, including the cases where it is `null` today, is byte-identical. That `null` is
part of the MCP reply, outside the diagnostic record, so C§10.3 does not apply to it.

**How each reader gets `legacy_offset` (P).** Both readers use one rule:
`offset = e.legacy_offset` for a `GeniaSyntaxError` (`null` when absent), and today's
` at (\d+)$` match on `str(e)` for a plain `SyntaxError`, so a host-raised `SyntaxError` is also
unchanged.
- **`mcp_worker.execute_source`** catches the exception itself (V), so it applies the rule
  directly.
- **`mcp_parse_capability.parse_source`** sees only the adapter's dictionary today (V). The adapter
  is split: a new `parse_or_raise(source, filename)` returns the normalised AST or raises, and
  `parse_and_normalize` becomes a wrapper around it whose output is unchanged apart from the
  optional `diagnostic` key (§8.1). `parse_source` calls `parse_or_raise(source, "<memory>")`, the adapter's default
  filename, and catches the error itself. Its reply is `syntax_error` exactly when today's would be: for `SyntaxError` and
  `GeniaSyntaxError`, whose adapter `type` is `SyntaxError`. Any other exception still gives
  `internal_error`. No offset passes through the parse protocol, so the `spec/parse` runner sees
  no new key apart from `diagnostic`.
- **Test seam (V).** `test_any_other_failure_is_internal_error_without_host_text`
  (tests/unit/test_r28_mcp_parse_capability.py) patches `parse_and_normalize` on the capability
  module to force an internal failure. Phase 4 moves that patch to `parse_or_raise`, the name
  `parse_source` then calls, with a stub matching its signature, `boom(source, filename)`, that
  records its call. The test asserts the stub was called once with `("x = 1", "<memory>")`, so an
  argument-count error cannot pass it, and keeps both assertions: the reply is `internal_error`,
  and no host text escapes. This keeps the
MCP envelope unchanged (C§10.7), and the R28 MCP conformance tests keep passing unchanged.

**Seeding.** Its constructor tags the exception `genia.parse.syntax` with the params. A plain
`SyntaxError` raised elsewhere, for example by host interop, carries no seed. It becomes its
phase's unclassified code. No code is ever inferred from the class name alone.

#### 4.1.1 Rendering tokens and kinds (C§4.2, R7) (V for the kinds, P for the mapping)

- **Fixed punctuation kinds** (`RPAREN`, `ARROW`, `COMMA` and the rest of `TOKEN_SPEC`) render as
  their fixed text, quoted by the Genia debug string rule: `")"`, `"->"`.
- **Variable kinds** render as closed-list kind names in `expected`:

  | Kind | Name |
  |---|---|
  | `IDENT` | `identifier` |
  | `NUMBER` | `number` |
  | `STRING` | `string` |
  | `GLOB` | `glob pattern` |
  | `SHELL_STAGE` | `shell stage` |
  | `NEWLINE` | `end of line` |
  | `EOF` | `end of input` |

  In `found`, a variable-kind token renders as its source text, quoted (`"5"`), except `EOF`,
  which is `end of input`.
- **Message templates (C§4.2).** When `found` is present, the message is built from the fields
  and nothing else:
  - `Expected X, found Y` with one expected item;
  - `Expected one of X, Y, found Z` with several, joined by `, `;
  - `Unexpected Y` with none.

  No context words are added, so `import 5` gives `Expected identifier, found "5"`.
- **When an error is "about one token" (P).** It is when the check's only complaint is that this
  token was not wanted. Then `found` is set and the template applies. When the message gives a
  reason in words, such as `cannot use reserved literal "nil" as a parameter`, it is about the
  construct: `found` is absent, the words stay, and the span is still on the token (Appendix A).

#### 4.1.2 Constructors (P)

| Constructor | Use | `found` | `incomplete` | Span |
|---|---|---|---|---|
| `expected(tok, items)` | A check named what it wanted | `tok` | `tok` is `EOF` | `tok`. At `EOF` it is zero-width at the end |
| `unexpected(tok)` | No specific expectation | `tok` | `tok` is `EOF` | Same |
| `unclosed(opener, expected)` | An open construct at end of input (R3) | absent | `true` | From the opener to the end of input. `expected` is the closer the failing check named, when it named one |
| `unterminated(kind, start)` | An unterminated string, triple-quoted string, glob or shell stage (R3) | absent | `true` | From `start` to the end of input |
| `invalid(message, span, *, incomplete)` | Every other rejection. The message is in words | absent | Given by the site: in the parser, whether the token it was looking at is `EOF`; for tokenless sites, see below | `span` as listed in Appendix A |

**`incomplete` at tokenless sites.** Lexer, lowering, pattern, numeric and evaluator sites have no
`EOF` token to look at. Only lexer.py:159 can pass `true`: exactly when nothing follows the `e` or
`E` except an optional `+` or `-`. So `1e` and `1e+` give `true`, and `1ex` gives `false`. Every other lexer site, and every lowering, pattern, numeric
and evaluator site, passes `false`, because each sees a complete construct.

**Open constructs (R3).** `Parser.__init__` makes one pass over the tokens with a bracket stack.
It records each opener whose closer never appears. When `expected` or `unexpected` is about to
raise at `EOF`, and some opener at or before the current position is unmatched, the parser raises
`unclosed(innermost unmatched opener, …)` instead. `expected` is carried over from an `expected`
check and absent from an `unexpected` one. So `f(1` and `(1 +` both give `Unclosed "("`.
`x = 1 +` has no open construct, so it stays `Unexpected end of input`.

**V (probes on main):**

| Source | Today |
|---|---|
| `f(1` | `Expected RPAREN, got EOF at 3` |
| `x = 1 +` | `Unexpected token '' (EOF) at 7` |
| `"abc` | `Unexpected character '"' at 0` |
| `import 5` | `import expected a module name identifier, got '5' (NUMBER) at 7` |

**Lexer open constructs.** An unterminated ordinary string is today's `Unexpected character '"'`
at lexer.py:201, where `STRING_RE` fails to match after a quote (V). That site is reached only after a quote, so its message becomes `Unterminated string`. The other `Unterminated …` sites already know their start.

**Appendix A** lists all 91 sites with the new message, `found`, span and reachability.

### 4.2 Names and matches (C§4.3, C§4.4, R4, R12, R14) (V for sites, P for tags)

| Code | Raise sites (all V) | Params |
|---|---|---|
| `genia.name.undefined` | environment.py:669, 695, 944, 983 | `name` |
| `genia.match.no_function` | callable.py:443, 516, 1044, 1952 | `function`, `arity`, `available` as a list built from the same data `_available_text` joins |
| `genia.match.no_case`, named | callable.py:480, 825, 1068; evaluator.py:961 (`eval_case_expr` with a function name, which is how `case` bodies of named functions report) | `function`, `arity`, `arguments` (the same `_format_args_for_diagnostic` string the message embeds) |
| `genia.match.no_case`, anonymous | evaluator.py:963 (`eval_case_expr` without a name, the `case` expression site), 1551 | `arity`, `arguments` |
| `genia.match.no_case`, plain lambda (R14) | evaluator.py:1541, 1543 | `arity`, `expected_arity`, `at_least` (`False` at 1541, `True` at 1543) |

- **`arguments` is computed once.** The message and the param use the same rendered string, so
  the two cannot disagree. It is inherited text under R11. A protected value renders as
  `<protected>`, as today (V: `f([token])` gives `… with arguments [[<protected>]]`).
- **`available` keeps today's order and spelling.** The list is built by the same expression
  `_available_text` joins (V: callable.py about line 445), so each item is exactly what the message
  shows: `name/arity`, or `name/arity+` for a varargs shape.
- **A callee resolved by name (V).** `eval_call` resolves a named callee with
  `_resolve_identifier` without calling `eval` on its `IrVar` (evaluator.py about line 1000), and
  pipeline stages do the same (about lines 1244 and 1251). The span hook would therefore see the
  call, but C§4.3 asks for the name reference. Each such site catches the undefined-name error and
  calls `note_span(exc, node.fn.span, units)` (or the stage `IrVar`'s span), so `missing(1)` reports
  the `missing` reference. Phase 4 lists every `_resolve_identifier` call site.
- **An argument that cannot be rendered (A7).** A no-match message embeds
  `_format_args_for_diagnostic(args)` while the exception is built. If that rendering raises, for
  example `numeric-resource-limit` for an Integer past the text limit (V:
  `f(0) = 1` then `f(p(10, 14))`, with `p` squaring 14 times, prints only
  `Error: numeric-resource-limit` today), the no-match error is never created. Each `no_case` site
  therefore renders the arguments inside a `try`. On failure it raises the `no_case` error with
  `message` set to the rendering failure's message, keeping every param except `arguments` (so
  `function` only for a named function, R12). `arguments`
  cannot be computed, since it is the text that failed to render, so it is left out (C§4.4; DF6,
  decided; #1445 revisits it). The rendering failure is its
  `__cause__`. The human first line stays byte-identical to today.
- **`OpenFunctionNoMatchingFunctionError` and `OpenFunctionNoMatchingCaseError`** (callable.py,
  about lines 1035 and 1056) are tagged in their constructors, so their subclass behaviour is kept.

### 4.3 Pipelines and pipe mode (C§4.5, R5) (P)

**The wrapper tag.** `_wrap_pipeline_stage_error` tags the rebuilt exception
`genia.pipeline.stage_failed` with these params:
- `stage`: `stage_index + 1`;
- `mode`: `_pipeline_stage_mode` without its trailing ` mode`, giving `Value`, `Flow` or
  `Explicit bridge` (V);
- `stage_text`: `_render_pipeline_stage(node)`;
- `received`: the stage input's type name. Today's message uses `_runtime_type_name`, which falls
  back to the Python class name for values it does not map (V: `cell(1) |> nope` gives
  `stage received GeniaCell`; `sheet([])` gives `GeniaSheet`). C§4.8 forbids host names in this
  param, so `received` comes from a separate helper, `diagnostics.genia_type_name(value)`. It
  returns `_runtime_type_name`'s answer when that is a Genia name, maps every other runtime value
  class Genia exposes to its Genia name, and returns `value` only for a foreign host object. The
  message keeps `_runtime_type_name`'s text, byte-identical (DF5, decided).

  **The helper's names (V for the classes, P for the names, approved under DF5 on
  2026-12-24).** These runtime classes reach `_runtime_type_name`'s class-name fallback today. Each
  name follows the existing lower-case, hyphenated convention (`model-provider`,
  `declassification-authority`):

  | Class | `received` |
  |---|---|
  | `GeniaCell` | `cell` |
  | `GeniaSheet` | `sheet` |
  | `GeniaSeq` | `seq` |
  | `ModuleValue` | `module` |
  | `GeniaLifecycleScope` | `lifecycle-scope` |
  | `GeniaProcessCapability` | `process-capability` |
  | `GeniaOpenContributionUnit` | `open-contribution` |
  | `GeniaEmbedProvider`, `GeniaIndexProvider`, `GeniaRerankProvider`, `GeniaRetrieveProvider` | `embed-provider`, `index-provider`, `rerank-provider`, `retrieve-provider` |
  | anything else, e.g. a Python `tuple` or `dict` | `value` |

  Every class `_runtime_type_name` already names keeps that name, including the callable
  `GeniaNamedPattern` (`named-pattern`) and `GeniaStdinSource` (`stdin`), and other callables
  (`function`). Option values are named recursively, as `_runtime_type_name` does, with this
  helper used for the inner value: `some(cell(1)) |> nope` keeps `some(GeniaCell)` in its message
  (V) and gives `received: "some(cell)"`. RED pins that case. The unit test enumerates the classes in `genia.values`, `genia.callable`,
  `genia.retrieval`, `genia.model`, `genia.sheet`, `genia.evaluator`, `genia.lifecycle_runtime`
  and `genia.process_capability`, and fails if one reaches `value`.

It also sets `__genia_span__` to the stage node's span (C§4.5). The inner exception stays as
`__cause__` (V: `raise wrapped from exc`), and §2.3 builds the `cause` entry from it. A preserved
error, one carrying `_genia_preserve_pipeline_error`, is not wrapped today, so it keeps its own
code. `_deferred_stage_error` goes through the same function, so tail stages are tagged the same
way.

**Pipe mode (`-p`):**
- **`_format_pipe_mode_error` returns `(message, help_lines)`.** Today it returns one string
  (V: errors.py). Branches that build separate lines, a `parts` list joined with `\n` or an f-string
  ending in `\n`, return those later lines as `help`. Guidance a branch appends **on the same
  line**, such as `f"{detail}. Use -c/--command …"` or the `received some` branch, stays in
  `message`, so no text is split out of a line. The human path prints `Error: {message}`, then the
  `-->` line (§5.1), then each help line. That is today's text with the location line inserted
  (R5).
- **Spans.** Only nodes inside `user_range` are user source (§3.2). So a failure in the user's
  stage gets a span inside the `-p` text, and a failure in `stdin`, `lines` or `_pipe_run` gets
  none (R5).
- **Wrong-shaped text.** `_validate_pipe_mode_expr` raises its three `ValueError`s tagged
  `genia.parse.unclassified` (R5), with `__genia_phase__ = "parse"`.
  - The `stdin` and `run` cases carry the span of the offending `Var` node.
    `_scan_pipe_mode_reserved_usage` returns the first such node for each name instead of its
    `(bool, bool)` pair (V).
  - The single-stage-expression case has three shapes (V: `-p ''` and `-p 'x = 1'` reach the
    same rejection as two statements). With no statement, no span. With one statement that is not
    an expression, that statement's span. With two or more, the second statement's span.
- **Wrapper-stage failures.** A failure of the wrapper's own `_pipe_run` stage, such as "Pipe mode
  stage must produce a flow", gets the code it would get anywhere else (C§5, R5):
  `genia.pipeline.stage_failed`, with its `cause`. Its `stage_text` is `run`, the name the CLI help
  gives this step, never `_pipe_run`; the other params are as for any stage (DF1, decided).

### 4.4 Usage errors (C§4.6) (P)

See §6.2.

### 4.5 Everything else (C§4.7) (V)

Every other raise site is untouched and gets its phase's unclassified code with today's message:
- the 199 argument-error sites (D1, C§4.8);
- host exceptions, such as the entry file's `[Errno 2] No such file or directory: 'missing.genia'`,
  which is inherited text under R11;
- `Module not found: nosuch`;
- the cycle errors;
- `protected-value: print`;
- the sheet and data-store errors.

## 5. Rendering

### 5.1 Human (C§6) (P)

`render_human(diag)` returns the lines to write. It reads only the record:
1. **The first line,** `Error: {message}`, using the message `build` put in the record (§2.3).
   `str(exc)` is never called again here, so a rendering failure cannot repeat (A7). That message
   is already final:
   - `str(exc)` for most codes, so the line is byte-identical to today;
   - the new §4.1 text for parse errors;
   - the `_format_pipe_mode_error` first line in `-p` mode (§4.3);
   - the rendering failure's message under A7 (§7).
2. **The location line,** `  --> {file}:{line}:{column}`, only for the C§4.2–C§4.5 codes, and only
   when the span is known.
3. **Each `help` line.**

Unclassified codes never print a location line (C§6). Related entries are never printed (D5).
`genia.cli.usage` is rendered by §6.2.

### 5.2 JSON (C§7.2) (P)

**Building the line.** `render_json(diag)` builds an ordered `dict` and serialises it with
`json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)`.
- **Member order:** `schema` (`"genia.diagnostic.v1"`), `code`, `severity`, `message`, `params`,
  `span`, `help`, `related`, `related_truncated`, skipping absent members.
- **`params`:** in registry order.
- **`span`:** in C§5 order.
- **A related entry:** `relation` and `of`, then the record order.

Output is deterministic: the order is fixed, and no `set` or `dict` iteration order matters.

**Values.** Param values are Python `int`, `str`, `bool` or `list[str]` by construction (§2.2).
`bool` is checked before `int`, so `at_least` is `true`, not `1`. A value of any other type
cannot get past validation. So the serialiser never sees a runtime value.

**Lone surrogates (V).** Text from argv or a path can hold lone surrogates (Python's
`surrogateescape`), which have no UTF-8 form. The projection writes each one as a JSON `\uDCxx`
escape, the only form JSON has for it. That is one of "the escapes JSON requires" (C§7.2), it is
deterministic, and the line can then always be encoded.

**UTF-8 bytes (P).** `json.dumps` returns text, and `sys.stderr` encodes with the locale, which
may not be UTF-8. Reconfiguring `sys.stderr` would also change how the program's own stderr writes
behave (V: `write(stderr, "\udcff")` exits 0 today and would raise under `errors="strict"`), and
C§7.2 keeps exit status the same in both formats. So only diagnostic lines are encoded, by one
function that owns both the framing newline and the line: `diagnostics.write_json_line(stream,
line, *, at_line_start)`. It flushes the text stream, then writes
`(("" if at_line_start else "\n") + line + "\n").encode("utf-8")` to `stream.buffer`, and
flushes that. Lone surrogates are already escaped, so the encode cannot fail. A stream without
`buffer`, as in unit tests, gets the same text. The sink path (§5.3) and the usage-error path
(§6.2, where `at_line_start` is true) both call it. Program writes, and everything in human mode, are unchanged.

### 5.3 Framing (R9) (P)

**Tracking line ends.** `GeniaOutputSink` gains `at_line_start: bool = True`. `write_text` updates
it after a successful non-empty write to `text.endswith("\n")`, and an empty write changes
nothing.

**Where it lives.** Only the runtime `stderr` sink is consulted. Other sinks carry the field
unused, which is cheaper than a subclass. Writes that bypass the sink are not seen (R9).

**Writing a diagnostic.** In JSON mode the reporter calls the sink's new
`write_diagnostic_line(line)`, which passes its stream and `at_line_start` to
`write_json_line` (§5.2), then sets `at_line_start` to true. The framing newline is never
written as text, so its bytes are UTF-8 whatever stderr's encoding is. The same stream is used,
and the text layer is flushed first, so ordering with program output is preserved (V:
`_emit_error` already writes through the sink). A host unit test pins the bytes after an
unterminated program write to stderr under `PYTHONIOENCODING=utf-16-le`: the program's own
bytes, then `0a`, then the UTF-8 JSON line.

### 5.4 The related limit (C§8) (P)

`build` collects related entries in C§8 order. It keeps the first `limit` entries, where the
default is 16, and sets `related_truncated` to the number dropped. In R33 there is at most one
entry. So only a limit of 0 can drop it, giving `related_truncated: 1`.

## 6. CLI

### 6.1 Options (C§7.1, R8, P4) (P)

The main parser (interpreter.py, `_main`) gains `--error-format` and `--diagnostic-related-limit`.
Both use `type=str` with **no `choices`**, so argparse keeps the last occurrence and the choice is
checked once afterwards (R8, point 1). **V:** argparse would reject a bad choice at its first
occurrence, so `--error-format=bad --error-format=json` would fail even though the last value is
valid.

**Checks, in order, after `parse_known_args`:**
1. **`--error-format`** must be `human` or `json`. Otherwise it is a usage error in human form.
2. **`--diagnostic-related-limit`** must match `^[0-9]+$` and lie in 0..256 (P3). Otherwise it is
   a usage error in the selected format.
   - **V:** Python `int()` accepts `"+5"`, `" 5"` and `"1_0"`, which the contract does not, so
     the check uses the regular expression.
3. **The selected mode.** If it is the REPL, `--test` or `--debug-stdio`, and either option was
   given, that is a usage error (P4, R8, point 5), in the selected format.

**Choosing the format when parsing stops.** JSON is selected exactly when `ns.error_format`
equals `"json"` at that moment. Any other value, including a bad one, selects human.

**Abbreviations (V).** argparse accepts unique prefixes (`allow_abbrev` defaults to true). Today
`--d` means `--debug-stdio`; once `--diagnostic-related-limit` exists, `--d` is ambiguous and
becomes a usage error. This is accepted (DF4, decided, §12).

**Space form and `--`.** argparse provides the space form. It stops at `--` before the parser
sees anything (V: `terminator_index` handling), so options after `--` are program data (R8,
point 2).

**`serve` and `test` subcommands.** These are handled before the main parser (V). They never
accept these options, and their usage errors stay human (R8, point 4). **V:** today
`genia test --error-format=json` has exactly one argument after `test`, so it tries to run a file
with that name. Each subcommand therefore rejects, as a human usage error (C§7.1, P4), a file argument that is
exactly `--error-format` or `--diagnostic-related-limit`, or one of them followed by `=` and a
value. Any other name, such as `--error-formatting.genia`, is still a file name, as today.

### 6.2 Usage errors in either format (C§4.6, R8) (P)

**Catching the error.** A subclass `_GeniaArgumentParser(argparse.ArgumentParser)` overrides
`error(message)` to raise `_UsageError(parser, message)` instead of exiting. The subclass is
used for the main parser only. `_main` passes its own `argparse.Namespace` into
`parse_known_args(raw_argv, namespace=ns)`.

**Choosing the format.** When an error interrupts parsing, `ns.error_format` holds exactly what
the main parser had accepted up to that point: argparse fills the namespace left to right, after
first applying defaults. That is R8's "what the main parser accepted", with no argv scan. Errors
raised later by `_select_execution_mode` (`parser.error(...)`) see the complete namespace.

**Output:**
- **Human:** `parser.print_usage(sys.stderr)`, then `f"{prog}: error: {message}\n"`, then exit 2.
  This is argparse's own `error` body, so the output is byte-identical (V: CPython `argparse`
  `ArgumentParser.error`).
- **JSON:** one line with `genia.cli.usage`, `message = f"error: {message}"` , `params: {}` and no span.
  It is written to `sys.stderr`, since no runtime sink exists yet, and the process exits 2.

### 6.3 The reporter (P)

`_emit_error(env, f"Error: {e}")` at the file, `-c` and `-p` sites (interpreter.py, about lines
674, 689 and 705) becomes `_report_error(env, exc, options)`:
- it builds the record once;
- it renders it human or JSON;
- it writes through the sink.

The REPL site (about line 418) and the serve and debug sites keep `_emit_error`, because their
modes are outside JSON scope (P4). The REPL also keeps today's single line, since its errors are
not CLI program errors and C§6 governs only the program modes. `-p` passes the
`_format_pipe_mode_error` result in.

## 7. Failure behaviour (#1277 acceptance) (P)

| Situation | Behaviour |
|---|---|
| Unknown code, or a param that fails validation | Report under the phase's unclassified code, with the message unchanged and no params. The error is never dropped. A Phase 3 unit test enumerates producers, so this cannot happen without a red test |
| A message cannot be rendered while the error is built (a no-match whose arguments cannot be rendered) | The producer keeps the code and every param except `arguments`, and `message` is the rendering failure's message (§4.2, A7). `arguments` is left out (DF6, decided). Host tests pin it with the `numeric-resource-limit` path, setting Python's digit limit themselves, because the limit is a host detail (R22; #1283 audit) |
| `str(exc)` raises while reporting | Keep every other field of the record, params included; `message` is the rendering failure's own message (A7, DF2). No current producer reaches this (V: `PatternOutcomeError.__str__` already catches the limit), so a unit test pins it with a tagged stub exception whose `__str__` raises `RuntimeError("boom")`: human `Error: boom` plus the code's location line, and JSON `"message":"boom"` with the stub's code, params and span |
| Writing to stderr fails | Unchanged from today: a broken pipe is quiet, other write errors propagate. The exit status is unchanged |
| Span conversion fails (no unit, positions `-1`, or a position out of range) | `span` is absent. Never invented |
| JSON serialisation fails | Unreachable by construction: every value is typed (§2.2) and lone surrogates are escaped (§5.2), and RED obligation 2 pins both. A7 does not cover it, and this design adds no fallback. JSON mode never falls back to human text (C§7.2) |
| Exception refuses attributes | Reported unclassified with no span |
| `GeniaQuietBrokenPipe` | Unchanged: never reported, exit 0 (V) |

**Determinism.** The same input always gives the same record. It never contains memory
addresses, apart from inherited text (R11, #1443), set order, time or host paths, apart from the
entry path as given and P1's embedded text.

## 8. Shared evidence, capabilities and C++

### 8.1 Parse protocol (A6) (P)

**What the protocol checks today (V).** It accepts a parse error result only with exactly the keys
`{kind, type, message}` (tools/spec_runner/protocol.py), and the loader requires `type`
(loader.py, about line 419).

**Changes:**
- **Protocol:** accept an optional fourth key, `diagnostic`, holding the C§3 record as the JSON
  projection, without `schema`. `PROTOCOL_VERSION` stays `"1"`, because the change is additive and
  optional. A host that omits the key is unaffected.
- **Python parse adapter** (hosts/python/parse_adapter.py): split into `parse_or_raise` and the
  `parse_and_normalize` wrapper (§4.1). The wrapper registers the source in its own `SourceUnits`
  (§3.2), adds `diagnostic` when the exception has a seed, built by `build(exc, units=…,
  related_limit=16)`, and reports `type` as today, `SyntaxError` for a `GeniaSyntaxError`.
- **Loader and comparator:** a parse expectation may give `code` instead of `type`. If it gives
  `code`, the comparator checks `diagnostic.code`. It also checks `expected`, `found` and
  `incomplete` when the case lists them, and `message` as a substring, as today.
- **Spec cases:** the 32 `spec/parse` files that assert `type: SyntaxError` switch to
  `code: genia.parse.syntax`, and gain `diagnostics_json` beside their existing `requires` (A6).

### 8.2 Capabilities and gaps (P)

`spec/manifest.json` `optional_capabilities` gains two entries. `diagnostics_json` arrives in S2,
with the first JSON CLI cases, and `diagnostic_locations` in S3 (maintainer decision 2026-12-24,
#1279). Python declares both, and C++
declares neither until C5:
- `diagnostic_locations`: exact-stderr cases that now include the `-->` line;
- `diagnostics_json`: JSON-mode CLI cases, and parse cases asserting `code`.

`spec/known_host_gaps.json` gains one entry per capability, with:
- `affected_host: "cpp"`;
- `tracking_issue`: `m0smith/genia-2026#1280`;
- `affected_tests`: the migrated cases;
- `removal_condition`: C5 declares the capability.

R31's design (§2) verified the gate mechanics this relies on: an undeclared capability with a
documented gap is `KNOWN_GAP`, not a failure.

### 8.3 JSON CLI cases and the runner (V, P)

A CLI case already compares `stderr` exactly. The JSON line's member order and separators are
fixed (§5.2), so a JSON-mode case is an exact-stderr case with `argv` carrying
`--error-format=json`. File and `-c` cases pass `argv` after the source, where the main parser's
`parse_known_args` already recognises options (V).

**Pipe mode needs a runner change (P).** Today a pipe-mode case cannot carry `argv`: the loader
rejects it (tools/spec_runner/loader.py, "cli pipe mode requires input.argv to be empty"), the
shared request builder sends only `["-p", command]` (host_executor.py, `_cli_argv`), and the
Python CLI adapter drops trailing arguments on its pipe path (hosts/python/exec_cli.py), and the
Python protocol adapter rebuilds a `-p` request with `argv=[]` (hosts/python/protocol_adapter.py,
about line 119). Slice S2 changes all four: pipe mode accepts `argv`, both builders append it
after the command, as command mode does, and the protocol adapter keeps `argv[2:]`. A RED
protocol round trip pins `-p collect --error-format=json`. Existing pipe cases have empty `argv`,
so they are unchanged.

**What a shared case cannot express (V).**
- **An empty `-p` stage.** The loader and both builders treat an empty `command` as absent
  (loader.py, `has_command`), so `-p ''` becomes the REPL or no mode. It is a host unit test that
  runs the CLI as a subprocess.
- **Exact bytes.** Both CLI comparison paths normalise newlines and strip trailing newlines
  (host_executor.py, `_outcome_to_actual_result`; hosts/python/adapter.py). A shared case checks
  the content. The R9 framing cases, the final LF and the UTF-8 encoding are host unit tests that
  compare the raw subprocess bytes.
- **A per-case environment.** `exec_cli` has none, so the non-UTF-8 locale case is a host unit
  test as well.

## 9. Walkthroughs (#1277 verification) (V for today's text, P for the result)

**Undefined name with Unicode before it.** A file `uni.genia` contains:
```
msg = "café"
println(msg, nope)
```
Run as `genia uni.genia`, today it prints `Error: Undefined name: nope` (V).
- Human output:
  ```
  Error: Undefined name: nope
    --> uni.genia:2:14
  ```
- JSON output:
  `{"schema":"genia.diagnostic.v1","code":"genia.name.undefined","severity":"error","message":"Undefined name: nope","params":{"name":"nope"},"span":{"file":"uni.genia","line":2,"column":14,"end_line":2,"end_column":18,"start_offset":26,"end_offset":30}}`
- Offsets count code points, so `é` counts once: line 1 is 12 code points plus its `\n`, so line
  2 starts at offset 13 and `nope` at 26. The
  `file` value is the path as given, while the parser key stays the resolved path.

**Parser failure.**
- `genia -c 'f(1'` prints `Error: Unclosed "("` and `  --> <command>:1:2`.
- JSON params are `{"expected":["\")\""],"incomplete":true}`, with no `found` (R3). The item is
  the token rendering `")"`, so it is quoted inside the JSON string. `expected` is listed because
  the failing check named the closer.
- The span runs from offset 1 to 3, the end of input.

**Type misuse.** `genia -c '1 + "a"'` is not an error today (V). It prints
`none("type-error", {source: "+", left: "int", right: "string"})` on stdout and exits 0. Outcome
values are unchanged (C§10.7), so neither renderer is involved.

**Nested protected value.** With `token` a protected value, `f(1) = 0` then `f([token])` gives:
- Human output, where the first line is byte-identical (V):
  ```
  Error: No matching case for function f/1 with arguments [[<protected>]]
    --> <command>:4:1
  ```
- JSON params: `{"function":"f","arity":1,"arguments":"[[<protected>]]"}`.
- The sentinel never appears, because `arguments` is the same string as the message (R10
  protection, C§9).

**Unknown host exception.** `genia missing.genia` prints
`Error: [Errno 2] No such file or directory: 'missing.genia'` (V).
- Human output is unchanged, with no location line (unclassified).
- JSON is `{"schema":"genia.diagnostic.v1","code":"genia.load.unclassified","severity":"error","message":"[Errno 2] No such file or directory: 'missing.genia'","params":{}}`.
- The message is inherited host text (R11), and the program file has no span (C§5.1).

**Pipeline with a cause.** `genia -c '[1, 2] |> map((x) -> x + nope)'` prints
`Error: pipeline stage 1 failed in Value mode at map((x) -> ...) [<command>:1]: stage received list; Undefined name: nope`
(V).
- Human output adds `  --> <command>:1:11`, the stage `map(...)`.
- JSON adds `"related":[{"relation":"cause","of":0,"code":"genia.name.undefined","message":"Undefined name: nope","params":{"name":"nope"},"span":{…the nope reference…}}]`.

**Absent location.** In `genia -p 'collect'`, the stage returns a list, and the failure is
`_pipe_run`'s, in the wrapper (V: `Error: Pipe mode stage must produce a flow; received list. Use
-c/--command when you want a final value such as …`). The whole line is `message`, because the
guidance is on the same line, so there is no `help`. No span and no location line. The raw error is
`pipeline stage 3 failed in Value mode at _pipe_run [<pipe>:1]: stage received list; run expected a flow, received list`,
with `__cause__` `TypeError('run expected a flow, received list')` (V).
- JSON:
  ```json
  {"schema":"genia.diagnostic.v1","code":"genia.pipeline.stage_failed","severity":"error","message":"Pipe mode stage must produce a flow; received list. Use -c/--command when you want a final value such as `collect |> sum` or `collect |> count`.","params":{"stage":3,"mode":"Value","stage_text":"run","received":"list"},"related":[{"relation":"cause","of":0,"code":"genia.eval.unclassified","message":"run expected a flow, received list","params":{}}]}
  ```
- `stage` is 3 because `lines` is stage 1 and the user's one-stage `collect` is stage 2 (C§4.5).
  Neither record has a span, because the wrapper is not user source.

## 10. Phase 3 RED obligations (P)

Each item is a failing test committed before its slice's GREEN commit. Shared cases go in `spec/`
where an observable CLI or parse result exists, and the rest are unit tests.
1. **Registry and records:** every C§4 code's params validate, and every producer in §4 builds a
   valid record (enumerated unit test). Unknown codes and bad params fall back (§7).
2. **JSON projection:** member order, no `null`, `ensure_ascii` off, `bool` versus `int`, and the
   limit with `related_truncated`.
3. **Spans:** every C§5.1 row, and every emitted C§5 `file` row. That includes a module next to
   the importer, a base-directory module, and a library failure reporting the user reference.
   Also:
   - non-ASCII text, tabs, a real CRLF file and a lone `\r`;
   - a padded shell stage;
   - zero-width spans at end of input;
   - `-p` offsets inside the user's text.
4. **Parse:** every reachable Appendix A site as a shared case, with its message built per §4.1.1. Unreachable sites get unit tests.
   Also each R3 open construct, a kind name in `expected`, and the migrated 32 parse files and at
   least 6 changed `spec/error` cases. One check confirms that `spec/error` and `spec/parse`
   agree on each parse message (C§14). MCP `offset` values are unchanged for every parse probe in
   the R28 MCP tests, plus `f(1`, `x = 1 +`, `"abc` and `import 5` (DF3).
5. **No-match:** a pattern miss, an arity miss, an anonymous pattern lambda (R12), both plain
   lambda messages (R14, including the existing `r30-map2-arity.yaml`), `available` order, and an
   argument that cannot be rendered (§4.2, A7). The program is
   `genia -c $'p(x, 0) = x\np(x, n) = p(x * x, n - 1)\nf(0) = 1\nf(p(10, 14))'`. It gives human
   `Error: numeric-resource-limit` plus `  --> <command>:4:1`, and JSON code
   `genia.match.no_case`, params `{"function":"f","arity":1}` (DF6) and the span of `f(p(10, 14))`.
   The report-time stub of §7 is a unit test whose seed already carries `arguments`, asserting it
   is kept.
   Names: `missing(1)` reports the `missing` reference, not the call (§4.2). The open-function
   version of the unrenderable case raises `OpenFunctionNoMatchingCaseError` with the limit error
   as `__cause__`. The §1 list of `except TypeError` handlers that can surround a user call is
   committed with RED, one test for each.
6. **Protected values:** a no-match whose arguments hold a protected value, nested in a list,
   asserting the sentinel is absent from both renderings (C§9).
7. **Pipeline:** the cause entry, `Explicit bridge` mode, a tail-stage failure, a preserved error
   (no wrap), and limit 0.
8. **Pipe mode:** a failure in the user text, the §9 wrapper failure byte for byte (DF1), each
   wrong-shape message with its span, including `-p ''` (no span, a host unit test, §8.3) and
   `-p 'x = 1'`, guidance as
   `help`, and JSON cases through the S2 runner change (§8.3).
   `received` for a cell and a sheet stage input, with the message unchanged, and the helper's
   enumerated class list (DF5).
9. **CLI:**
   - the R8 cases: last wins both ways, the space form, after `--`, P4 for each excluded mode, and
     `serve` and `test` staying human;
   - usage errors byte-identical in human mode and as JSON;
   - the related-limit validation, including `+5` and `1_0`;
   - `genia test --error-format=json` and `genia serve --error-format=json` as human usage errors;
   - a lone surrogate in a path, in JSON mode;
   - a non-ASCII message in JSON mode with stderr's locale encoding not UTF-8
     (`PYTHONIOENCODING=latin-1`), asserting UTF-8 bytes (§5.2), as a host unit test (§8.3), and
     `write(stderr, "\udcff")` still exiting 0 in both formats;
   - `genia test --error-formatting.genia` still treated as a file name.
10. **Framing:** the four R9 byte cases, as raw-byte host unit tests (§8.3).
11. **Unchanged:** the remaining exact-stderr cases pass untouched. REPL output is unchanged
    except for parse messages, which follow C§4.2 there too (DF3, decided).

## 11. Implementation slices (P)

Each slice is a RED commit, then a GREEN commit citing it, in its own PR. The slices land strictly
in order, S1, S2, S3, S4, because each one uses the previous one: S2 uses S1's model, S3 uses S2's
reporter, and S4 uses S2's reporter and S3's `-->` line, `diagnostic_locations` and gap entry.

| Slice | Content | Visible change |
|---|---|---|
| **S1 Model** | `diagnostics.py` (record, registry, `tag`, `note_span`, `build`, both renderers), source units and newline mapping, `SourceSpan` positions, `Token.end` | None. Unit tests only |
| **S2 CLI** | The two options, usage errors through `_GeniaArgumentParser`, the reporter, sink framing, the UTF-8 stderr boundary, the pipe-mode `argv` runner change (§8.3), `diagnostics_json` and its C++ gap. Every error is unclassified until S3 and S4 tag producers | New options. Default output unchanged |
| **S3 Runtime producers** | Phase tagging, the span hook, `TailCall.span`, names, matches, pipeline and pipe mode with `help`, the `-->` line, `diagnostic_locations`, and the C++ gap | About 84 exact-stderr cases gain the location line (C§14) |
| **S4 Parse** | `GeniaSyntaxError` and constructors at all 91 sites, open constructs, kind names, `legacy_offset` and the two MCP readers, the protocol `diagnostic` key, the parse case migration under `diagnostics_json`, added to its C++ gap | Parse messages change (C§4.2). At least 6 more cases gain the location line |

Docs (#1282) and the audit (#1283) follow S4. F4 can start after this design is accepted (D4).

## 12. Design findings and their decisions

- **DF1. Params for a pipe-mode wrapper-stage failure (decided 2026-12-23).** The code is
  `genia.pipeline.stage_failed` with its `cause` (C§5, R5). `stage` is the evaluator's stage
  number, `stage_text` is `run`, the name the CLI help gives the wrapper step
  (`stdin |> lines |> <stage_expr> |> run`), and `mode` and `received` are as for any stage. The
  host-internal name `_pipe_run` never reaches the record.
- **DF2. A message that cannot be rendered (decided 2026-12-23, contract amendment A7).** The
  record keeps the original error's code, params and span, and `message` is the rendering
  failure's own message, for example `numeric-resource-limit`. The original is never dropped
  (C§10.1). #1441 later adds the `during` link to the rendering failure.
- **DF3. MCP offsets and REPL text (decided 2026-12-23).** MCP `offset` values stay byte-identical
  through `legacy_offset` (§4.1). REPL parse messages follow C§4.2, as they share `str(exc)`.
- **DF4. Option abbreviation `--d` (decided 2026-12-24).** argparse accepts unique prefixes, so
  `--d` means `--debug-stdio` today. Once `--diagnostic-related-limit` exists, `--d` is ambiguous
  and becomes a usage error. This is accepted, and nothing else changes: abbreviations stay
  enabled, and every documented spelling keeps working. Genia never documented abbreviations.

- **DF5. Host class names in `received` (decided 2026-12-24).** `_runtime_type_name` returns
  the Python class name for runtime values it does not map: `cell(1) |> nope` prints
  `stage received GeniaCell` today, and `sheet([])` gives `GeniaSheet` (V). C§4.5 makes
  `received` a Genia type name, and C§4.8 forbids host names there. Decision: keep every message
  byte-identical, and give the param its name from a separate helper (§4.3). The helper covers
  every runtime value class Genia exposes, a unit test enumerates them, and the fixed fallback
  `value` is reached only by a foreign host object. Removing class names from the messages
  themselves belongs with inherited host text in #1443. The class-to-name table in §4.3 was
  approved as proposed on 2026-12-24.

- **DF6. `arguments` when the arguments cannot be rendered (decided 2026-12-24).** In the §4.2
  construction path, the `no_case` record keeps its code and every param except `arguments` (here
  `function` when the function is named, and `arity`), and its message
  is the rendering failure's. `arguments` is left out, because it is the text that failed to
  render and C§4.4 includes it only when the message shows the arguments. A report-time failure
  (§7) keeps `arguments`, because the record already had it. The result is still confusing, so
  #1445 revisits it, for example with a bounded argument rendering.

## 13. Exclusions

The following are out of scope for this design:
- C++ realisation (C5);
- a second conformance runner;
- source scanning as semantics;
- a public diagnostic map serialiser;
- Core IR changes beyond span positions;
- transport or telemetry;
- REPL JSON;
- `during` producers (#1441, F4);
- argument-error migration (C§4.8);
- inherited-text fixes (#1443);
- the definition site of an anonymous lambda or function in a no-match record. R33 reports the
  user's call site only; #1446 follows up (maintainer decision 2026-12-24).

## Appendix A. Syntax-error sites (C§4.2, R3, R7)

Line numbers are on `main` `aa6197fa` (V; 91 sites, 62 parser, 16 lexer, 4 lowering,
7 pattern, 1 numeric, 1 evaluator).

**Column key:**
- **Ctor** is the §4.1.2 constructor.
- **Span:**
  - T: the offending token;
  - E: zero-width at end of input;
  - O: from the opener to the end of input;
  - N: the named node, which the row describes.
- **Reach:**
  - V: reached by a probe;
  - R: reachable by the source form shown, which Phase 3 confirms;
  - U: an unreachable guard, which gets a unit test with the reason given.

**Mechanical rules applied to every row:**
- drop ` at {pos}`;
- replace `{x!r} ({KIND})` with the token rendering;
- replace kind names per §4.1.1.

| Site | Today (shape) | New message | Ctor | Span | Reach |
|---|---|---|---|---|---|
| parser.py:159 | `Expected RPAREN, got EOF` | `Expected ")", found end of input`, or `Unclosed "("` when an opener is open; with a token: `Expected ")", found "x"` | expected / unclosed | T, E or O | V |
| parser.py:185 | `… cannot use reserved literal 'nil' as a parameter` | `{context} cannot use reserved literal "nil" as a parameter` | invalid | T | R |
| parser.py:187 | `… cannot use '_' as a parameter name` | `{context} cannot use "_" as a parameter name` | invalid | T | R |
| parser.py:293 | `… can only have one rest parameter` | `{context} can only have one rest parameter` | invalid | T (second `..`) | U: only caller is `try_parse_function_header`, which nothing calls (V) |
| parser.py:296 | `Invalid … rest parameter token 'x' (KIND)` | `Expected identifier, found "x"` | expected | T | U: only caller is `try_parse_function_header`, which nothing calls (V) |
| parser.py:302 | `… rest parameter must be final` | `{context} rest parameter must be final` | invalid | T (the comma) | U: only caller is `try_parse_function_header`, which nothing calls (V) |
| parser.py:307 | `Invalid … parameter token 'x' (KIND)` | `Expected one of identifier, "..", found "x"` | expected | T | U: only caller is `try_parse_function_header`, which nothing calls (V) |
| parser.py:328 | `Lambda can only have one rest parameter` | unchanged | invalid | N (second rest) | R |
| parser.py:340 | `Lambda rest parameter must be final` | unchanged | invalid | N (rest parameter) | R |
| parser.py:375 | `Prefix annotations must be followed by …, got 'x' (KIND)` | `Prefix annotations must be followed by a top-level function definition or simple-name assignment` | invalid | T | R |
| parser.py:395 | `Format constructor requires call syntax: Format("...")` | unchanged | invalid | N (`Format`) | R |
| parser.py:397, 798, 903, 1371 | `Assignment target must be a simple name` | unchanged | invalid | N (the target) | V (fixture `error-eval-assignment-target`) |
| parser.py:406 | `import expected a module name identifier, got '5' (NUMBER)` | `Expected identifier, found "5"` | expected | T | V |
| parser.py:417 | `import as expected an alias identifier, got …` | `Expected identifier, found "x"` | expected | T | R |
| parser.py:471 | `Function definition cannot use reserved parameter 'nil'` | `Function definition cannot use reserved parameter "nil"` | invalid | T | R |
| parser.py:474 | `Function declaration target must be a simple name` | unchanged | invalid | N (the target) | R |
| parser.py:478 | `pattern/guard function headers cannot use ->` | unchanged | invalid | T (`->`) | R |
| parser.py:499 | `pattern/guard function header cannot have a grouped case body` | unchanged | invalid | N (the body opener) | R |
| parser.py:521 | `mixed-function-declaration-operators` | unchanged (an existing reason code; changing it is out of scope) | invalid | N (second operator) | R |
| parser.py:539 | `pattern expected a name identifier, got …` | `Expected identifier, found "x"` | expected | T | R |
| parser.py:547, 552 | `named pattern {name} expects exactly one parameter` | unchanged | invalid | N (the parameter list) | R |
| parser.py:676 | `open clause with a grouped case body cannot also have a header guard` | unchanged, minus the position | invalid | N (the guard) | R |
| parser.py:680 | `open clause with a grouped case body requires plain identifier parameters (dispatch belongs in the case arms)` | unchanged, minus the position | invalid | N (the parameters) | R |
| parser.py:686 | `open-function-header-capture: 'x' is a header name of 'f' and is not bound in this clause` | `open-function-header-capture: "x" is a header name of "f" and is not bound in this clause` | invalid | N (the capture use) | V (fixture `error-r20-open-grouped-header-capture`) |
| parser.py:707 | `open-function-redeclaration: 'f' is already declared open in this module` | `open-function-redeclaration: "f" is already declared open in this module` | invalid | T (the name) | R |
| parser.py:722 | `extend target must be spelled alias.name` | unchanged, minus the position | invalid | T | R |
| parser.py:739 | `use ... from expected a module alias identifier, got …` | `Expected identifier, found "x"` | expected | T | R |
| parser.py:744 | `use ... from X expected 'with'` | `Expected "with", found "x"` | expected | T | R |
| parser.py:752 | `use ... with expected a contribution module alias, got …` | `Expected identifier, found "x"` | expected | T | R |
| parser.py:768 | `Annotation expected a name identifier, got …` | `Expected identifier, found "x"` | expected | T | R |
| parser.py:772 | `Annotation @x expected a value expression, got …` | `Annotation @x expected a value expression` | invalid | T | R |
| parser.py:784 | `Annotation @x must end at a newline before its target, got …` | `Expected end of line, found "y"` | expected | T | R |
| parser.py:895 | `Case expression must be final in a block` | unchanged | invalid | N (the case expression) | R |
| parser.py:1033, 1051 | `some(...)` / `err(...) pattern expects at most 2 inner patterns` | unchanged, minus the position | invalid | T (the third-item comma) | R |
| parser.py:1040 | `err(...) pattern expects 1 or 2 inner patterns` | unchanged, minus the position | invalid | T | R |
| parser.py:1060, 1064 | `named pattern X expects exactly one pattern argument` | unchanged | invalid | N (the argument list) | R |
| parser.py:1077 | `..rest must be the final item in a list pattern` | unchanged | invalid | N (the rest item) | V (fixture `error-parse-bad-rest-pattern`) |
| parser.py:1089 | `Invalid pattern token 'x' (KIND)` | `Unexpected "x"` | unexpected | T | R |
| parser.py:1112 | `none(...) reason pattern expects a literal, symbol label, or _` | unchanged, minus the position | invalid | T | R |
| parser.py:1118, 1129 | `none(...) pattern expects 1 or 2` / `at most 2 inner patterns` | unchanged, minus the position | invalid | T | R |
| parser.py:1137, 1148 | `none(...) expects 1 or 2` / `at most 2 arguments` | unchanged, minus the position | invalid | T | R |
| parser.py:1243 | `Unexpected token 'x' (KIND)` | `Unexpected "x"`, `Unexpected end of input`, or `Unclosed "("` when an opener is open | unexpected / unclosed | T, E or O | V |
| parser.py:1257 | `named access requires an identifier after '.'` | `Expected identifier, found "x"`, or `Expected identifier, found end of input` | expected | T or E | V (`person.`) |
| parser.py:1300 | `Invalid map key token 'x' (KIND)` | `Unexpected "x"` | unexpected | T | R |
| parser.py:1344 | `Map pattern shorthand is only allowed for identifier keys` | unchanged, minus the position | invalid | T (the key) | R |
| parser.py:1350 | `Invalid map pattern key token 'x' (KIND)` | `Unexpected "x"` | unexpected | T | R |
| parser.py:1379, 1383 | `{name}(...) expects exactly one argument` | unchanged | invalid | N (the call) | R |
| parser.py:1410, 1416, 1422 | `delay`, `unquote`, `unquote_splicing(...) expects exactly one argument` | unchanged | invalid | N (the call) | R |
| parser.py:1412, 1418, 1424 | `… does not accept spread arguments` | unchanged | invalid | N (the spread argument) | R |
| lexer.py:159 | `Malformed exponent in numeric literal` | unchanged, minus the position | invalid | N (the literal so far) | V (`1e`) |
| lexer.py:179 | `Unterminated glob pattern literal` | `Unterminated glob pattern` | unterminated | O | V |
| lexer.py:197 | `Unterminated triple-quoted string` | unchanged, minus the position | unterminated | O | R |
| lexer.py:201, 249 | `Unexpected character 'x'` | `Unterminated string` when `x` is a quote; otherwise `Unexpected character "x"` | unterminated / invalid | O / N (the character) | V (`"abc`, `é`) |
| lexer.py:214 | `nested shell stages are not supported` | unchanged, minus the position | invalid | N (the inner `$(`) | R |
| lexer.py:222 | `Unterminated shell stage $(...)` | unchanged, minus the position | unterminated | O | R |
| lexer.py:225 | `shell stage: empty command` | unchanged, minus the position | invalid | N (the stage) | R |
| lexer.py:266 | `Invalid string literal: 'x'` | unchanged, with Genia quoting | invalid | none | U (the parser passes only delimited `STRING` tokens, as Codex found) |
| lexer.py:278 | `Trailing backslash in string literal` | unchanged | invalid | N (the literal) | U (the lexer's string regex cannot end in a lone backslash) |
| lexer.py:296, 299 | `Invalid \u escape in string literal` | unchanged | invalid | N (the literal) | V |
| lexer.py:305 | `Unsupported escape sequence: \q` | unchanged | invalid | N (the literal) | V |
| lexer.py:311 | `Invalid glob literal: 'x'` | unchanged, with Genia quoting | invalid | none | U (same guard as 266) |
| lexer.py:323 | `Invalid glob literal: trailing backslash` | unchanged | invalid | N (the literal) | U (same as 278) |
| lexer.py:329 | `Invalid glob literal escape: \q` | unchanged | invalid | N (the literal) | V |
| lowering.py:283, 289, 295, 307 | annotation placement messages | unchanged; `'f'` becomes `"f"` | invalid | N (the annotation) | R |
| pattern_match.py:37, 62, 79, 84, 98, 105, 115 | `Invalid glob pattern: …` | unchanged | invalid | N (the glob literal) | V for 62, 79, 105 and 115; R for the others. Phase 3 confirms or records U |
| numeric_source.py:118 | `Malformed numeric literal: 'x'` | unchanged, with Genia quoting | invalid | N (the literal) | U (the lexer regexes accept only well-formed literals), unless Phase 3 finds a source |
| evaluator.py:1461 | `shell stage $(...) is only valid as a pipeline stage` | unchanged | invalid | N (the stage) | V |

**Notes:**
- **"Unchanged" means** the message keeps today's words. Only the ` at {pos}` suffix and the
  Python quoting change, as the mechanical rules say.
- **`mixed-function-declaration-operators`** is an existing reason-code-style message. Renaming it
  would be a behaviour change outside this contract, so it stays.
- **`expected` and `found`** appear only on `expected`, `unexpected` and `unclosed` rows, and
  those messages are built from the fields with no added words (C§4.2). `invalid` rows have no
  `found` and no `expected`; their message says in words what is wrong (A2), and their span is
  still on the token or node shown.
- **Context lost by the templates.** Messages such as today's `import expected a module name
  identifier` become `Expected identifier, found "5"`. The span still points at the token, so the
  location line shows where. This follows C§4.2's template rule as written.
