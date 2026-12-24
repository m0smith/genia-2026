# R33 structured diagnostics: contract (Phase 1)

**Status:** ACCEPTED 2026-12-23 by the maintainer. That covers approval points P1–P7, amendments
A1–A6, the first-round corrections, decisions R1–R10 from the second review round and R11–R14 from
the third and fourth (§12). All
are recorded on #1276. P8 was withdrawn by A1. Amendment A7 (2026-12-23, during Phase 2) is
recorded on #1276 and #1277. Phase 2 design (#1277) may start.
**Issue:** #1276 (Phase 1), epic #1274. Pre-flight: #1275 (decisions D1–D5, 2026-12-23).
**Maturity:** Experimental, Python reference host. C++ follows in host milestone C5 (#1280).
**Baseline:** `main` a42a6cf9.

`GENIA_STATE.md` is the final authority on what is implemented. This document describes
behavior that does **not exist yet**. If something is not written here, it is not part of
R33 structured diagnostics.

## 1. Purpose

Today an error is a single line of prose on stderr. Tools have to parse that prose to work
out what went wrong and where, and for most errors "where" is not available at all.

This contract makes every error the CLI reports a **diagnostic**. A diagnostic is a record with:
- a stable code;
- typed parameters;
- a message;
- a source span, where one is known;
- related failures.

The record has two forms: an opt-in JSON form, and a human form, which is today's output plus a
location line. Five families of errors get specific codes. Every other error gets a
catch-all code for its phase, so no error is lost.

## 2. Scope

**Included:**
- The diagnostic record (§3).
- The code rules and the R33 code set (§4).
- Span units (§5, from D2).
- The human rendering (§6, from D3).
- The JSON rendering and its options (§7).
- Related failures and their limit (§8, from D5 and A5).
- The parse-error fields (§4.2, from #1276 and A2).
- The argument-error standard (§4.8, from D1). The standard is defined here, but its existing
  call sites are not migrated in R33.

**Order of work (D4).** The lost-error fixes #1419 and then #1415 come before Phase 3; #1418 runs
alongside. F4 (interrupted cleanup) follows the Phase 2 design, so its report can use this model,
and may overlap Phases 3 and 4. #1422 stays out of R33.

**Excluded:** see §11.

## 3. The diagnostic record

Each error reported by the CLI in file, `-c` or `-p` mode, and each CLI usage error,
produces exactly one diagnostic. **No field is ever `null`** (A1b): a field without a value is
left out.

| Field | Type | Presence | Meaning |
|---|---|---|---|
| `code` | string | always | Stable identity (§4) |
| `severity` | string | always | Always `"error"` in R33 |
| `message` | string | always | The error line a person reads: the human first line without the `Error: ` prefix. For `genia.cli.usage` see §4.6. Guidance lines are in `help`, not here |
| `params` | map of string to value | always, may be empty | Typed parameters for this code (§4) |
| `span` | span (§5) | only when a location is known | Where the error is. A location is never made up |
| `related` | list of related records | only when not empty | Failures that led to this one (§8) |
| `related_truncated` | positive integer | only when entries were dropped | How many related entries the limit dropped (§8) |
| `help` | list of strings | only when there is guidance | Advice lines for a person, one string per line, such as the pipe-mode guidance (R5). Advice is not a failure, so it is not in `related` |

A param value is a string, an integer, a boolean, or a list of these. A param with no value is
left out.

A diagnostic is the reporting form of an error. It is not a Genia runtime value in R33: programs
cannot construct, catch or inspect one (§11).

## 4. Codes

### 4.1 Rules

- **Form.** At least three dot-separated segments: `genia`, a family, and a name, each segment
  matching `[a-z][a-z0-9_]*`. Every R33 code has exactly three, and unclassified errors have
  families too (§4.7).
- **No host words.** A code never names a host exception type, a host function, a token kind used
  only inside the implementation, or a host-internal stage such as a lexer, parser or lowering
  pass (R19 §5.4, R7).
- **Stable.** A code keeps its meaning once it is released. A withdrawn code is never reused.
- **Splitting.** A more specific code may later take over some of a general code's cases. That
  needs an amendment to this contract that names the cases. The general code keeps every case
  not named.
- **No numeric aliases, and no catalog loaded at runtime** (R19 §5.6).
- **Adding a code** needs an amendment to this contract. This is this contract's own rule. R19 §5.6
  permits centralised templates but does not require amendments.
- **No host repr in new text (R11).** Text this contract constructs contains no host exception
  type and no host repr: codes, param names, kind names, and the new and
  rewritten parse messages. Text a diagnostic carries over from elsewhere is passed through as it
  is today: unclassified messages (§4.7), argument renderings in `arguments`, `stage_text`, `help`
  lines, which carry today's guidance text (R5), and an
  inner message embedded in a classified message, such as a format error inside a pipeline
  message. Fixing that inherited text, such as Python function reprs with memory addresses, is
  #1443.

### 4.2 `genia.parse.syntax`: parse and lex errors

One code covers every syntax error: every rejection of the source's form, wherever the host
detects it. That includes the lexer, the parser, lowering, pattern compilation, numeric literals,
and `$(…)` outside a pipeline (#1276, R7). One exception: `-p` text that parses but has the wrong
shape for pipe mode is `genia.parse.unclassified` (§4.7, R5).

| Param | Type | Presence | Meaning |
|---|---|---|---|
| `expected` | list of strings | only when the failing check named what it wanted | What that check named, each item a token rendering or a kind name (below). It is not the full set of tokens that could legally appear |
| `found` | string | only when the error is about one specific token or the end of input | That token as a token rendering, or `end of input` |
| `incomplete` | boolean | always | `true` exactly when the parser ran out of input, an unterminated string included. When it is `true`, `found` is absent or `end of input`, never a token (R3) |

**Token rendering.** A token is shown as its source text, quoted with the Genia debug string
rendering rule (R19 §5.5). For example, a `)` token is shown as `")"`. Internal token kinds such
as `RPAREN` or `IDENT`, and Python reprs such as `''`, never appear (#1276).

**Kind names (R7).** When a check wants a kind of token rather than a fixed one, the `expected`
item is an unquoted kind name from a small closed list in Genia terms, such as `identifier`,
`number`, `string` and `end of line`. Phase 2 fixes the list. The quotes tell the two forms
apart, as in `Expected identifier, found "5"`.

**Message.** D2 takes precedence over the old text, so a parse message contains no character
offset (no `at N`) and no host repr. When `found` is present, the message is built from the
fields:
- `Expected <e>, found <found>` when there is one expected item;
- `Expected one of <e1>, <e2>, …, found <found>` when there are several;
- `Unexpected <found>` when there are none.

When `found` is absent, because the error is not about one token, the message says what is
wrong in words. An example is `named pattern Positive expects exactly one pattern argument`.
This rule applies wherever the error is detected (A2, R7).

**Constructs left open (R3).** A string, bracket, parenthesis or block still open at end of input
is reported in words, for example `Unterminated string` or `Unclosed "("`. `found` is omitted,
`incomplete` is `true`, and the span runs from the construct's start (the opening quote or
bracket) to the end of input. An expression that simply stops, such as `x = 1 +`, is not an open
construct: it is `Unexpected end of input`, with `found: "end of input"`.

**Span:** the offending token. An expression that stops at end of input gets a zero-width span at
the end of the source. For an open construct the span is as above. For other errors that are not
about a token, Phase 2 defines the span of each message.

Phase 2 lists all 91 syntax-error sites (62 parser, 16 lexer, 4 lowering, 7 pattern compilation,
1 numeric literal, 1 evaluator). For each it gives the new text, says whether it has a `found`
token or is an open construct, and defines its span. It also marks the sites no Genia program can
reach, such as defensive checks behind the lexer. Phase 3 fixes every reachable site as a RED
shared case. An unreachable site gets a host unit test of its message, or Phase 2 records why it
is unreachable.

**`incomplete` and the REPL.** The REPL still decides whether to keep reading with its existing
bracket count (`is_complete`). `incomplete` is information only in R33.

### 4.3 `genia.name.undefined`

| Param | Type | Meaning |
|---|---|---|
| `name` | string | The name as written in source |

The message is unchanged: `Undefined name: <name>`. Span: the name reference.

### 4.4 `genia.match.no_case` and `genia.match.no_function` (R4)

**`genia.match.no_case`** is a pattern miss: clauses exist for that number of arguments, but none
matched. For an anonymous function it is any miss, the wrong number of arguments included (R12):
a pattern lambda's message, e.g. `No matching case for arguments [[1, 2], 9]`, does not tell the
two apart.
A plain lambda (no pattern) called with the wrong number of arguments reports
`lambda expected 1 args, got 2`, or `lambda expected at least 1 args, got 0` with a rest
parameter. These are `no_case` too, with `expected_arity` and `at_least`, and without `arguments`,
because the message shows none (R14).

| Param | Type | Presence | Meaning |
|---|---|---|---|
| `function` | string | only for a named function | The function's name. It is left out for an anonymous function |
| `arity` | integer | always | The number of arguments in the call |
| `arguments` | string | only when the message shows the arguments | The arguments as the message shows them today, inherited text under R11. Protected values are rendered as they are today |
| `expected_arity` | integer | only for a plain lambda arity miss | The number of arguments the lambda takes (R14) |
| `at_least` | boolean | exactly when `expected_arity` is present | `true` for a lambda with a rest parameter, `false` otherwise (R14) |

The message is unchanged, e.g. `No matching case for function f/1 with arguments [2]`.

**`genia.match.no_function`** is an arity miss on a named function: no clause takes that many
arguments. Splitting lambda arity misses out of `no_case` later needs an amendment.

| Param | Type | Meaning |
|---|---|---|
| `function` | string | The function's name |
| `arity` | integer | The number of arguments in the call |
| `available` | list of strings | The arities that exist, e.g. `["f/1", "f/3"]` |

The message is unchanged, e.g. `No matching function: f/2. Available: f/1`. An arity miss never
gains argument values.

For both codes the span is the call expression (§5.1). Phase 2 confirms that every no-match site,
including `case`, fits one of the two codes, and Phase 3 splits the family's spec cases between
them.

### 4.5 `genia.pipeline.stage_failed`

| Param | Type | Meaning |
|---|---|---|
| `stage` | integer | The stage's position as today's message shows it, starting at 1. In `-p` mode this counts the wrapper's `lines` stage as stage 1 (R5) |
| `mode` | string | The mode as today's message names it: `"Value"`, `"Flow"` or `"Explicit bridge"` |
| `stage_text` | string | The stage as the message shows it today |
| `received` | string | The Genia type name of the stage input (§4.8) |

The message text is unchanged. Span: the stage expression. The failure inside the stage is its
first `related` entry, with relation `cause` (§8).

### 4.6 `genia.cli.usage`

No params. The `message` is the usage error text that follows `genia: `, `genia serve: ` or
`genia test: `, e.g. `error: argument -c/--command: expected one argument`; human output keeps
today's `usage:` lines (§6). No span. Exit status stays 2.

### 4.7 Unclassified errors (A4)

Every other error gets the catch-all code for the phase in which it happened:

| Code | Phase |
|---|---|
| `genia.eval.unclassified` | Evaluating the program, including library code and host functions it calls |
| `genia.load.unclassified` | Reading source: the program file, an imported module or a library file. Examples: not found, an import cycle, an autoload cycle |
| `genia.parse.unclassified` | Parsing, when the failure is not a syntax error, e.g. nesting too deep. Also `-p` text that parses but has the wrong shape: several statements, or the user writing `stdin` or `run` (R5) |

- No params. The message is today's full message, unchanged.
- **Span (A1):** the span known under §5.1, the innermost user-source node. For wrong-shaped `-p`
  text it is the offending part where known, such as the `stdin` reference. When there is none,
  the field is left out.
- **Phase:** a library file whose code was running when the error was raised is `eval`; one that
  could not be found or read is `load`. Phase 2 maps every failure site to its phase.
- R33 reports these errors as they are instead of hiding them. Moving an error to a specific code
  is an amendment under §4.1.

### 4.8 Argument-error standard: `genia.argument.invalid` (defined, not migrated)

This is the standard for "wrong kind of argument" errors. About 199 raise sites and 77 shared
cases use this shape today.

| Param | Type | Meaning |
|---|---|---|
| `function` | string | The Genia name of the function called |
| `expected` | string | What it accepts, in Genia type names (e.g. `int`, `string`, `list`) |
| `received` | string | The Genia type name of the value it was given |

- The message is `<function> expected <expected>, received <received>`.
- **Genia type names** are the runtime type names `GENIA_STATE.md` documents. Host type names are
  never used (R19 §5.4). The failure-diagnostics contract (§6) asked whether names like `int`
  are host names, so Phase 2 lists the source of each name these codes use.
- Span: under §5.1, the call expression when it is known; otherwise the field is left out.
- **In R33** the existing sites keep their `genia.eval.unclassified` code. A later change migrates
  them through one shared helper, which R19 §5.6 permits.
- **Argument errors written after this contract** follow this standard (D1).

## 5. Spans (D2)

| Field | Type | Meaning |
|---|---|---|
| `file` | string | The source's name under the rules below (A3, R2) |
| `line`, `column` | integers, from 1 | The start position |
| `end_line`, `end_column` | integers, from 1 | The end position, **exclusive** |
| `start_offset`, `end_offset` | integers, from 0 | Code-point offsets into the source text, end **exclusive** |

**`file` (A3, R2):**

| Source | `file` |
|---|---|
| Entry program | The path as the user gave it, e.g. `src/app.genia`, not the resolved path |
| A user module found next to the importer | The importer's `file` directory plus the module's file name, e.g. `src/util.genia` |
| A user module found in the base directory | The path relative to the base directory, e.g. `util.genia` |
| A standard-library or packaged file | A fixed logical name under `<genia>/`, e.g. `<genia>/std/prelude/flow.genia` |
| `-c` / `-p` | `<command>` / `<pipe>` |

The general rule covers future loaders, such as remote or package loading:
- `file` is the source's name as the user wrote it, when they wrote one. Otherwise it is a stable
  logical name that is the same on every machine and host and never reveals a local install path.
- A remote source uses the location as the user gave it, with credentials removed: no user-info
  part, and no query string or fragment, because those often carry tokens (R10 protection).
- Every new kind of loader defines its `file` form in an amendment to this contract before it
  ships. Remote loading does not exist today.

**Units:**
- Columns and offsets count **Unicode code points** of the source text as decoded from the file,
  before any newline translation. A tab is one column.
- **Not used:** UTF-8 byte offsets, which may be added later if C++ or an editor integration needs
  them, and UTF-16 or LSP 0-based positions, which belong to the later editor gate's own
  conversion.
- `\n` and `\r\n` each end a line. A lone `\r` does not. In `\r\n`, the `\r` is not a column of the
  line it ends, but it does count toward offsets.
- A zero-width span has its start equal to its end.
- **Pipe mode (P6, R5):** offsets and positions index the `-p` argument text the user typed, not
  the wrapper the CLI builds around it. A failure in the wrapper itself, such as reading stdin or
  the implicit `run`, has no span, keeps today's message, and gets the code it would get anywhere
  else (R5).

The parser's internal spans have an inclusive end, and some tokens, such as a shell stage, store
less text than they cover. Converting them to the true source extent is the host's job and is
not visible here.

### 5.1 Which span an error gets (R6)

For every code, a reported span points into **user source**: the entry program or a user module,
never a `<genia>/` library file (R6, R13). Library code may be native on another host, so its
positions are not portable. Each code's own span rule (§4) applies within user source; when the
error arises inside library code, the span is the user-source node that led there, as below.
Wherever this contract says a host attaches the span it knows, the span is the innermost such
node.

| Situation | Span |
|---|---|
| Raised directly by user code (`1 / 0`) | That expression |
| A host or library function fails (`map(f, 5)` failing inside the library) | The user-source call that led into it |
| A deferred tail call fails after its stage returned | The call expression where the deferred call was written, not the stage |
| `import` fails (not found, cycle) | The `import` statement |
| A library file fails while loading | The user-source reference that triggered the load |
| The program file itself cannot be read | No span |

So R2's `<genia>/` `file` row is never emitted in R33. It stays defined for a later `related`
relation that would carry library positions, which needs an amendment (§8).

**Sources.** D2 follows established formats. These are cited here rather than summarised from
memory:
- [rustc JSON diagnostics](https://doc.rust-lang.org/rustc/json.html): 1-based line and column,
  exclusive end, `children`.
- [SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html): regions,
  `relatedLocations`, rule identifiers.
- [LSP 3.17](https://microsoft.github.io/language-server-protocol/specifications/lsp/3.17/specification/):
  0-based UTF-16 positions, the reason those are left to an editor gate.
- [GNU error-message format](https://www.gnu.org/prep/standards/html_node/Errors.html):
  `file:line:column`.

## 6. Human rendering (D3)

This is the default, and the same as `--error-format=human`.

```
Error: <message>
  --> <file>:<line>:<column>
```

- The first line is today's line. For every migrated family except parse errors, it stays
  **byte-identical**. Parse messages change as §4.2 describes.
- The `  -->` line appears only for the codes in §4.2–§4.5, and only when a span is known. It
  starts with two spaces. `<file>` follows §5.
- **Guidance lines (R5):** when a diagnostic has `help`, its lines follow the `-->` line, exactly as
  today's guidance text.
- `genia.cli.usage` keeps today's argparse output (`usage: …` then `genia: error: …`).
- Unclassified errors (§4.7) keep today's single line, even when a span is known. Their span
  appears only in JSON.
- Related entries are not shown in human output (D5).
- stdout and exit codes do not change.
- **P1:** the pipeline message keeps its embedded `[<file>:<line>]` text, with today's resolved
  path. The `-->` line gives the location in §5 form. The embedded text is settled when P1 is
  revisited after R33.

## 7. JSON rendering

### 7.1 Options

- **`--error-format=human`** (the default) or **`--error-format=json`**. The space form,
  `--error-format json`, is also accepted. When the option is repeated, the last occurrence wins
  (R8). A final value other than `human` or `json` is a `genia.cli.usage` error, reported in human
  form.
- **Program data (R8):** everything after `--` is program data, never an option. Options are
  recognised wherever Genia's own options are recognised today.
- **Where it applies:** file, `-c` and `-p` modes, and usage errors. Combined with the REPL,
  `--test`, `--debug-stdio`, `serve` or `test`, it is a `genia.cli.usage` error (P4), because
  those modes have their own protocols.
- **Usage errors** are reported as JSON exactly when the main option parser accepted
  `--error-format=json`; the CLI never scans raw argv (R8). That includes the P4 usage error with
  the REPL, `--test` and `--debug-stdio`. The `serve` and `test` subcommands do not accept these
  options, and their usage errors are always in human form.
- **`--diagnostic-related-limit=N`** (§8) follows the same rules: the space form is accepted and
  the last occurrence wins. With the REPL, `--test`, `--debug-stdio`, `serve` or `test` it is a
  usage error. An invalid value is a usage error in the selected format. It is accepted, with no
  effect, in human mode.

### 7.2 Framing

- Each diagnostic is written to stderr as **one line**: a compact JSON object, UTF-8, ending in
  `\n`. Non-ASCII text is written as UTF-8, not as `\u` escapes, except for the escapes JSON
  requires.
- **Member order:** `schema` first, with the value `"genia.diagnostic.v1"` (P5), then `code`,
  `severity`, `message`, `params`, `span`, `help`, `related`, `related_truncated`. Absent members
  are skipped. Span members keep the §5 order. A related entry starts with `relation` and `of`,
  then follows the same order as the record.
- **A JSON line always starts at the start of a line (R9).** Only writes through Genia's runtime
  stderr sink count. The sink records whether its last non-empty write ended in `\n`, and an empty
  write changes nothing. Before a JSON line, the CLI writes `\n` only if that last write did not
  end in one. Writes that bypass the sink, such as raw host or Python-interop writes, are not
  tracked (host-local, R19 class C).

  | Before the error | stderr bytes |
  |---|---|
  | No program output | `{json}\n` |
  | `warn` with no newline | `warn\n{json}\n` |
  | `warn`, then an empty write | `warn\n{json}\n` |
  | `warn\n` | `warn\n{json}\n` |
- **Program output:** the CLI writes no other text to stderr in JSON mode. A program's own stderr
  writes still appear, so consumers skip any line that is not a JSON object whose `schema`
  starts with `genia.diagnostic.`.
- stdout and exit codes are the same as in human mode.

## 8. Related failures (D5, A5)

- **Shape.** `related` is one flat list. Each entry has:
  - `relation`: the kind of link;
  - `of`: the record this entry relates to. `0` is the top diagnostic and `k` is the k-th entry of
    `related`, counting from 1. `of` always points backward: it is smaller than the entry's own
    position (decision R10);
  - `code`, `message` and `params`, plus `span` when known, with the §3 meanings.

  Entries never nest. `of` lets the flat list describe a tree.
- **Direction (R1).** An entry is always the earlier failure A, and the record its `of` names is
  the later failure B. The top diagnostic is therefore what finally happened, and the entries are
  what led to it, as with Python's `__context__`.
- **Relations** form a closed set. R33 defines:
  - **`cause`**: B wraps A. The pipeline stage error (B) wraps the failure inside the stage (A),
    for example.
  - **`during`**: B happened while A was being handled or reported. It is defined here for #1441
    and F4, and R33 produces none.

  Other relations, such as `cleanup` (a sibling cleanup failure) or `concurrent` (parallel
  failures), are added by amendment, as codes are (§4.1).
- **Not related entries:** lifecycle `cleanup_failures` are siblings recorded in the lifecycle
  result. They stay unchanged and are not related entries (D5).
- **Producers in R33.** Only `genia.pipeline.stage_failed` produces entries: one `cause`. When
  pipeline stages are nested, the innermost stage's error is already the one reported, so an R33
  chain has at most one link. A wrapped failure that is not one of the §4 specific codes gets its
  phase's unclassified code (§4.7).
- **Order (decision R10).** Entries are listed walking from the top record outward: each record's related
  failures come before their own related failures.
- **Limit.** By default at most 16 entries are listed. `--diagnostic-related-limit=N` changes the
  limit, for any integer N from 0 to 256 (P3). With 0, no entries are listed, and in R33 that is
  the only limit that can drop an entry. Any other value is a `genia.cli.usage` error. The first N
  entries are kept, so because `of` points backward every kept entry refers to a kept record.
  When entries are dropped, `related_truncated` gives the number.
- R10 protection applies to every entry exactly as it does to the top-level record (§9).
- Related entries appear only in JSON (§6).

## 9. Security (R10 protection)

- No protected value, and no secret it guards, appears in any field: `message`, `params`,
  `help`, related entries, or any future source excerpt. A protected value is shown as it is today
  (`<protected>`).
- `params` values this contract constructs are rendered by named Genia rules (R19 §5.5), never by
  host `str` or `repr`. Inherited param text (`arguments`, `stage_text`) and `help` lines, which
  carry today's guidance text (R5), are passed through as §4.1 says (R11, #1443).
- **What does not change:** messages and params can still contain unprotected argument values,
  source text and file paths, as error text can today (failure-diagnostics contract §8). JSON
  makes this easier to store and send onward, so consumers must treat diagnostics as being as
  sensitive as stderr. §5's "path as given" usually shows less of the local file system than
  today's resolved path.

## 10. Invariants

1. Every error the CLI reports in the §7.1 modes produces exactly one diagnostic. None is dropped
   or merged. If the error's message itself cannot be rendered, the diagnostic keeps every other
   field of the original record (code, params, span, and `help` and `related` when present), and
   its `message` is the rendering failure's own message, for example `numeric-resource-limit`
   (A7). A param whose presence depends on what the message shows, such as `arguments` (§4.4),
   follows the substituted message. Linking the two failures with `during` is #1441.
2. Every diagnostic has a code from §4. An error that is not classified gets its phase's
   unclassified code; it is never left out.
3. No field of a diagnostic, related entry or span is ever `null`. A field without a value is
   left out.
4. Every `of` points to an earlier record, so truncation never breaks a reference.
5. `span` is present exactly when the host knows a user-source location (§5.1). A location is
   never made up.
6. The human and JSON forms come from the same record, so their `message` matches.
7. stdout, exit codes, Outcome propagation, validation-map shapes (`diagnostic_error`,
   `collect_validated`), the MCP envelope and lifecycle results are unchanged.
8. Default human output changes only as §6 describes.
9. R10 protection holds (§9).
10. Text this contract constructs contains no host exception type or host repr. Inherited text is
   passed through as it is today (§4.1, R11).

## 11. Non-goals

- Diagnostics as Genia runtime values, or any way for a program to catch or inspect them.
- Warnings and notes. `severity` is fixed at `error`.
- Source excerpts with a caret (deferred by D3).
- REPL continuation driven by `incomplete`, and JSON in the REPL.
- LSP, editor integration, formatter, rename and references.
- HTTP, MCP and `serve` error mappings (later R33 gates). The MCP envelope is unchanged.
- Migrating the `genia.argument.invalid` sites (§4.8), or any site beyond §4.2–§4.6.
- Relations other than `cause` and `during`, and producers of `during` (#1441, F4).
- Localization, numeric codes, telemetry, new Core IR nodes.
- Changes to F4 interrupt handling. F4 follows the Phase 2 design (D4).
- C++. C++ reports `unsupported` for the new capabilities until C5 (#1280).

## 12. Decisions made in this contract

All are maintainer decisions of 2026-12-23, recorded on #1276. R1–R14 are the review
rounds' decision numbers. They are not release names: "R10 protection" and "R19" elsewhere in
this document mean releases.

| # | Decision |
|---|---|
| P1 | The pipeline message keeps its `[<file>:<line>]` text in R33; it is revisited after R33 |
| P2 | `expected` is a list (§4.2) |
| P3 | `--diagnostic-related-limit=N`: 0–256, default 16, 0 = none. A5 renamed it from the cause limit |
| P4 | `--error-format` outside file, `-c` and `-p` modes is a usage error |
| P5 | Each JSON line starts with `"schema":"genia.diagnostic.v1"` |
| P6 | Pipe-mode spans index the user's `-p` text |
| P7 | The capability tags are `diagnostic_locations` (the human `-->` line) and `diagnostics_json` |
| P8 | Withdrawn by A1 |
| A1 | Unclassified errors carry a span when the host knows one (follows D1) |
| A1b | No `null` anywhere; a field without a value is left out |
| A2 | `found` only for a specific token or end of input; `incomplete` is always present; no separate lex-error rule |
| A3 | `file` is the path as given; `<command>` and `<pipe>`; D2's `<stdin>` is dropped |
| A4 | Unclassified codes by phase: `genia.eval.unclassified`, `genia.load.unclassified`, `genia.parse.unclassified` |
| A5 | One flat `related` list with `relation` and `of`; relations `cause` and `during` |
| A6 | The parse spec plan (§14) |
| R1 | A related entry is always the earlier failure (§8) |
| R2 | `file` for modules, library files and future loaders (§5) |
| R3 | Constructs left open at end of input (§4.2) |
| R4 | Two no-match codes: `genia.match.no_case` and `genia.match.no_function` (§4.4) |
| R5 | Pipe-mode spans and the `help` field (§3, §5, §6) |
| R6 | The innermost user-source span rule (§5.1), extended to every code by R13 |
| R7 | Kind names in `expected`; syntax errors are `genia.parse.syntax` wherever detected (§4.2) |
| R8 | CLI option edge cases (§7.1) |
| R9 | Which writes the newline rule considers (§7.2) |
| R10 | `of` counts from 1 and points backward (§8) |
| R11 | Inherited host text is passed through for now; #1443 fixes it (§4.1) |
| R12 | Every miss on an anonymous function is `genia.match.no_case` (§4.4) |
| R13 | The user-source span rule applies to every code (§5.1) |
| R14 | Plain lambda arity misses: `arguments` omitted, `expected_arity` and `at_least` added (§4.4) |
| A7 | A message that cannot be rendered: keep every other field of the original record, and use the rendering failure's message (§10, from design finding DF2 on #1277) |

## 13. Examples

These examples show the shape. Phase 3 fixes the exact values as RED cases.

**Minimal.** `genia app.genia`, where `app.genia` holds the three lines `x = 1`, `y = 2` and `g(1)`.

Human (exit 1):
```
Error: Undefined name: g
  --> app.genia:3:1
```
JSON, with `--error-format=json` (one line, wrapped here):
```
{"schema":"genia.diagnostic.v1","code":"genia.name.undefined","severity":"error",
 "message":"Undefined name: g","params":{"name":"g"},
 "span":{"file":"app.genia","line":3,"column":1,"end_line":3,"end_column":2,
 "start_offset":12,"end_offset":13}}
```

**Parse error at end of input.** `genia -c 'x = 1 +'`. Today this prints
`Error: Unexpected token '' (EOF) at 7`.
```
Error: Unexpected end of input
  --> <command>:1:8
```
`params`: `{"found":"end of input","incomplete":true}`. The span is zero-width at offset 7.

**Parse error at a wrong token.** `genia -c '(1, 2'`. Today this prints
`Error: Expected RPAREN, got COMMA at 2`.
```
Error: Expected ")", found ","
  --> <command>:1:3
```
`params`: `{"expected":["\")\""],"found":"\",\"","incomplete":false}`.

**Real: pipeline.** The source of `spec/error/tail-stage-innermost-wins.yaml`:
```
Error: pipeline stage 1 failed in Value mode at d [<command>:2]: stage received int; exact division by zero
  --> <command>:2:13
```
The JSON `related` member is
`[{"relation":"cause","of":0,"code":"genia.eval.unclassified","message":"exact division by zero","params":{},"span":{…}}]`.
The span is the division inside `d`.

**Unclassified.** `genia -c '1 / 0'` prints `Error: exact division by zero` in human form,
unchanged. In JSON the code is `genia.eval.unclassified`, with the span of `1 / 0`.

**Usage.** `genia --error-format=json -c` writes one line with `"code":"genia.cli.usage"` and no
`span`, and exits 2.

## 14. Evidence and compatibility

- **Changed exact-stderr cases.** At least **90** cases gain the `-->` line and
  `requires: [diagnostic_locations]`: 14 undefined name, 28 no-match, 42 pipeline stage and at
  least 6 parse. Phase 3 settles the parse part of the count. Each case keeps its existing `requires` tags. The 8 usage cases have no span, so they are
  unchanged. The parse cases also change their first line under §4.2; since R7 that is at least 6,
  including the bad rest pattern, invalid assignment target, malformed glob and open header
  capture cases. In pipeline cases with guidance, the
  `-->` line goes before the guidance lines (R5). Phase 3 confirms the exact list.
- **Parse cases (A6):**
  - the `spec/parse` cases that assert `type: SyntaxError` (32 files at 1ee25aff; A6 said about
    30) replace it, a host exception name under R19 §5.4, with `code: genia.parse.syntax`. The
    spec runner reads `code` from the diagnostic record;
  - substring matches are updated to the §4.2 text in the same RED commit, and where a case checks
    `found`, `expected` or `incomplete`, it asserts those fields;
  - the rewritten cases gain `diagnostics_json` alongside their existing `requires` tags, so C++
    reports them `unsupported` until C5. That temporary loss of C++ parse coverage is accepted;
  - one check confirms that the `spec/error` and `spec/parse` parse cases agree on message text
    (R19 §5.3).
- **Unchanged cases.** The remaining exact-stderr cases stay as regression evidence and must pass
  unchanged.
- **New shared cases** cover:
  - one case per produced code, including each unclassified phase. `genia.argument.invalid` has no
    producer in R33 (§4.8), so it has none;
  - one case per §5.1 row, and one per §5 `file` row that R33 can emit. The `<genia>/` row is
    never emitted (§5.1); its case instead checks that a library failure reports the user-source
    reference;
  - spans over non-ASCII text, tabs, and a real file saved with `\r\n` line ends (not only `-c`
    text), and a shell stage with padding inside `$( … )`;
  - each R3 open construct, and a kind name in `expected`;
  - a pipe-mode failure in the user's text, in the wrapper, one wrong-shaped `-p` text, and one
    with `help`;
  - a pattern-lambda arity miss under `genia.match.no_case` (R12), both plain lambda arity
    messages (R14; the fixed-arity one is already pinned by `spec/error/r30-map2-arity.yaml`), and
    an `Explicit bridge` stage failure;
  - the R9 newline bytes, and the R8 option cases;
  - zero-width spans at end of input;
  - a span left out when none is known;
  - JSON framing, member order and the newline rule;
  - `related` with relation `cause`;
  - `related_truncated` with a limit of 0;
  - the option forms and usage errors in §7.1;
  - protected values absent from every field.
- **C++:** these cases report `unsupported`. Gap entries carry `host_milestone: C5` under #1018 and
  #1280.

## 15. Doc notes

- `GENIA_STATE.md` describes diagnostics as **Experimental, Python reference host**, in §9 next to
  the R19 section. It lists the §4 codes, the §5 span units and the two output forms. It is at its
  word cap, so Phase 5 makes room before adding text.
- `GENIA_RULES.md`: codes are stable identities and messages are for people; a diagnostic never
  contains `null`.
- The MCP language profile gains the codes and the JSON form (Phase 7).
- `spec/error/README.md` and `spec/parse/README.md`: the `requires` tags, the `code` assertion
  and the new cases.
