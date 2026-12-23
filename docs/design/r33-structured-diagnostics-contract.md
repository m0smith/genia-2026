# R33 structured diagnostics: contract (Phase 1)

**Status:** ACCEPTED 2026-12-23 by the maintainer. That covers approval points P1–P7 (§12),
amendments A1–A6 and the corrections from the first review round, all recorded on #1276. P8 was
withdrawn by A1. Phase 2 design (#1277) may start.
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

**Order of work (D4).** Before Phase 3: the lost-error fixes #1419, then #1415 and #1418. F4
(interrupted cleanup) follows the Phase 2 design, so its report can use this model. #1422 stays
out of R33.

**Excluded:** see §11.

## 3. The diagnostic record

Each error reported by the CLI in file, `-c` or `-p` mode, and each CLI usage error,
produces exactly one diagnostic. **No field is ever `null`** (A1b): a field without a value is
left out.

| Field | Type | Presence | Meaning |
|---|---|---|---|
| `code` | string | always | Stable identity (§4) |
| `severity` | string | always | Always `"error"` in R33 |
| `message` | string | always | The text a person reads. It is the human first line without the `Error: ` prefix |
| `params` | map of string to value | always, may be empty | Typed parameters for this code (§4) |
| `span` | span (§5) | only when a location is known | Where the error is. A location is never made up |
| `related` | list of related records | only when not empty | Failures linked to this one (§8) |
| `related_truncated` | positive integer | only when entries were dropped | How many related entries the limit dropped (§8) |

A param value is a string, an integer, a boolean, or a list of these. A param with no value is
left out.

A diagnostic is the reporting form of an error. It is not a Genia runtime value in R33: programs
cannot construct, catch or inspect one (§11).

## 4. Codes

### 4.1 Rules

- **Form.** Exactly `genia.<family>.<name>`: three dot-separated segments, each matching
  `[a-z][a-z0-9_]*`. There are no exceptions; unclassified errors have families too (§4.7).
- **No host words.** A code never names a host exception type, a host function, or a token
  kind used only inside the implementation (R19 §5.4).
- **Stable.** A code keeps its meaning once it is released. A withdrawn code is never reused.
- **Splitting.** A more specific code may later take over some of a general code's cases. That
  needs an amendment to this contract that names the cases. The general code keeps every case
  not named.
- **No numeric aliases, and no catalog loaded at runtime** (R19 §5.6).
- **Adding a code** needs an amendment to this contract. This is this contract's own rule. R19 §5.6
  permits centralised templates but does not require amendments.

### 4.2 `genia.parse.syntax`: parse and lex errors

One code covers every syntax error from the lexer or the parser (#1276).

| Param | Type | Presence | Meaning |
|---|---|---|---|
| `expected` | list of strings | only when the failing check named what it wanted | The token or tokens that check named, each as a token rendering. It is not the full set of tokens that could legally appear |
| `found` | string | only when the error is about one specific token or the end of input | That token as a token rendering, or `end of input` |
| `incomplete` | boolean | always | `true` exactly when the parser ran out of input, an unterminated string included |

**Token rendering.** A token is shown as its source text, quoted with the Genia debug string
rendering rule (R19 §5.5). For example, a `)` token is shown as `")"`. Internal token kinds such
as `RPAREN`, and Python reprs such as `''`, never appear (#1276).

**Message.** D2 takes precedence over the old text, so a parse message contains no character
offset (no `at N`) and no host repr. When `found` is present, the message is built from the
fields:
- `Expected <e>, found <found>` when there is one expected item;
- `Expected one of <e1>, <e2>, …, found <found>` when there are several;
- `Unexpected <found>` when there are none.

When `found` is absent, because the error is not about one token, the message says what is
wrong in words. An example is `named pattern Positive expects exactly one pattern argument`.
This rule covers lexer and parser errors alike (A2).

Phase 2 lists every message the parser and lexer produce, about 63 today. For each it gives the
new text and says whether it has a `found` token. Phase 3 fixes them as RED cases.

**Span:** the offending token. When the error is not about a token, the span covers the
construct the message describes. At end of input, the span is zero-width at the end of the
source.

**`incomplete` and the REPL.** The REPL still decides whether to keep reading with its existing
bracket count (`is_complete`). `incomplete` is information only in R33.

### 4.3 `genia.name.undefined`

| Param | Type | Meaning |
|---|---|---|
| `name` | string | The name as written in source |

The message is unchanged: `Undefined name: <name>`. Span: the name reference.

### 4.4 `genia.match.no_case`

| Param | Type | Presence | Meaning |
|---|---|---|---|
| `function` | string | only for a named function | The function's name. It is left out for an anonymous function |
| `arity` | integer | always | The number of arguments in the call |
| `arguments` | string | always | The arguments as the message shows them today. Protected values are rendered as they are today |

The message text is unchanged, e.g. `No matching case for function f/1 with arguments [2]`. Span:
the call expression. Phase 2 confirms that every no-match site, including `case`, fits these
params.

### 4.5 `genia.pipeline.stage_failed`

| Param | Type | Meaning |
|---|---|---|
| `stage` | integer | The stage's position, starting at 1 |
| `mode` | string | `"Value"` or `"Flow"`, as in today's message |
| `stage_text` | string | The stage as the message shows it today |
| `received` | string | The Genia type name of the stage input (§4.8) |

The message text is unchanged. Span: the stage expression. The failure inside the stage is its
first `related` entry, with relation `cause` (§8).

### 4.6 `genia.cli.usage`

No params. The message is the usage error text that follows `genia: `, `genia serve: ` or
`genia test: `, e.g. `error: argument -c/--command: expected one argument`. No span. Exit status
stays 2.

### 4.7 Unclassified errors (A4)

Every other error gets the catch-all code for the phase in which it happened:

| Code | Phase |
|---|---|
| `genia.eval.unclassified` | Evaluating the program, including library code and host functions it calls |
| `genia.load.unclassified` | Reading source: the program file, an imported module or a library file. Examples: not found, an import cycle, an autoload cycle |
| `genia.parse.unclassified` | Parsing, when the failure is not a syntax error, e.g. nesting too deep |

- No params. The message is today's full message, unchanged.
- **Span (A1):** the host attaches the span of the innermost node being evaluated or read
  when the error was raised. When there is no such node, the field is left out.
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
- Span: the call expression when it is known; otherwise the field is left out.
- **In R33** the existing sites keep their `genia.eval.unclassified` code. A later change migrates
  them through one shared helper, which R19 §5.6 permits.
- **Argument errors written after this contract** follow this standard (D1).

## 5. Spans (D2)

| Field | Type | Meaning |
|---|---|---|
| `file` | string | The path as the user gave it (e.g. `app.genia`, not the resolved path), or `<command>` for `-c`, or `<pipe>` for `-p` (A3) |
| `line`, `column` | integers, from 1 | The start position |
| `end_line`, `end_column` | integers, from 1 | The end position, **exclusive** |
| `start_offset`, `end_offset` | integers, from 0 | Code-point offsets into the source text, end **exclusive** |

**Units:**
- Columns and offsets count **Unicode code points**. A tab is one column.
- **Not used:** UTF-8 byte offsets, which may be added later if C++ or an editor integration needs
  them, and UTF-16 or LSP 0-based positions, which belong to the later editor gate's own
  conversion.
- `\n` and `\r\n` each end a line. A lone `\r` does not. In `\r\n`, the `\r` is not a column of the
  line it ends, but it does count toward offsets.
- A zero-width span has its start equal to its end.
- **Pipe mode (P6):** offsets and positions index the `-p` argument text the user typed, not the
  wrapper the CLI builds around it.

The parser's internal spans have an inclusive end. Converting them is the host's job and is not
visible here.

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
  `--error-format json`, is also accepted. Any other value is a `genia.cli.usage` error, reported
  in human form.
- **Where it applies:** file, `-c` and `-p` modes, and usage errors. Combined with the REPL,
  `--test`, `--debug-stdio`, `serve` or `test`, it is a `genia.cli.usage` error (P4), because
  those modes have their own protocols.
- **Usage errors** are reported as JSON when the arguments include a valid
  `--error-format=json`. That includes the P4 usage error.
- **`--diagnostic-related-limit=N`** (§8) is accepted in both formats. It has no effect in human
  mode.

### 7.2 Framing

- Each diagnostic is written to stderr as **one line**: a compact JSON object, UTF-8, ending in
  `\n`. Non-ASCII text is written as UTF-8, not as `\u` escapes, except for the escapes JSON
  requires.
- **Member order:** `schema` first, with the value `"genia.diagnostic.v1"` (P5), then `code`,
  `severity`, `message`, `params`, `span`, `related`, `related_truncated`. Absent members are
  skipped. Span members keep the §5 order. A related entry starts with `relation` and `of`, then
  follows the same order as the record.
- **A JSON line always starts at the start of a line.** If the program's own last stderr write
  did not end in `\n`, the CLI writes `\n` first.
- **Program output:** the CLI writes no other text to stderr in JSON mode. A program's own stderr
  writes still appear, so consumers skip any line that is not a JSON object whose `schema`
  starts with `genia.diagnostic.`.
- stdout and exit codes are the same as in human mode.

## 8. Related failures (D5, A5)

- **Shape.** `related` is one flat list. Each entry has:
  - `relation`: the kind of link;
  - `of`: the record this entry relates to, where `0` is the top diagnostic and `k` is the k-th
    entry of `related`;
  - `code`, `message` and `params`, plus `span` when known, with the §3 meanings.

  Entries never nest. `of` lets the flat list describe a tree.
- **Relations** form a closed set. R33 defines:
  - **`cause`**: this record's failure wraps the entry's failure. The pipeline stage error wraps
    the failure inside the stage, for example.
  - **`during`**: the entry's failure happened while this record's failure was being handled or
    reported. It is defined here for #1441 and F4, and R33 produces none.

  Other relations, such as `cleanup` (a sibling cleanup failure) or `concurrent` (parallel
  failures), are added by amendment, as codes are (§4.1).
- **Not related entries:** lifecycle `cleanup_failures` are siblings recorded in the lifecycle
  result. They stay unchanged and are not related entries (D5).
- **Producers in R33.** Only `genia.pipeline.stage_failed` produces entries: one `cause`. When
  pipeline stages are nested, the innermost stage's error is already the one reported, so an R33
  chain has at most one link. A wrapped failure that is not one of the §4 specific codes gets its
  phase's unclassified code (§4.7).
- **Limit.** By default at most 16 entries are listed. `--diagnostic-related-limit=N` changes the
  limit, for any integer N from 0 to 256 (P3). With 0, no entries are listed, and in R33 that is
  the only limit that can drop an entry. Any other value is a `genia.cli.usage` error. Entries are
  kept in report order; when entries are dropped, `related_truncated` gives the number.
- R10 protection applies to every entry exactly as it does to the top-level record (§9).
- Related entries appear only in JSON (§6).

## 9. Security (R10)

- No protected value, and no secret it guards, appears in any field: `message`, `params`,
  related entries, or any future source excerpt. A protected value is shown as it is today
  (`<protected>`).
- `params` values are rendered by named Genia rules (R19 §5.5), never by host `str` or `repr`.
- **What does not change:** messages and params can still contain unprotected argument values,
  source text and file paths, as error text can today (failure-diagnostics contract §8). JSON
  makes this easier to store and send onward, so consumers must treat diagnostics as being as
  sensitive as stderr. §5's "path as given" usually shows less of the local file system than
  today's resolved path.

## 10. Invariants

1. Every error the CLI reports in the §7.1 modes produces exactly one diagnostic. None is dropped
   or merged.
2. Every diagnostic has a code from §4. An error that is not classified gets its phase's
   unclassified code; it is never left out.
3. No field of a diagnostic, related entry or span is ever `null`. A field without a value is
   left out.
4. `span` is present exactly when the host knows a location. A location is never made up.
5. The human and JSON forms come from the same record, so their `message` matches.
6. stdout, exit codes, Outcome propagation, validation-map shapes (`diagnostic_error`,
   `collect_validated`), the MCP envelope and lifecycle results are unchanged.
7. Default human output changes only as §6 describes.
8. R10 holds (§9).
9. No code, message or param contains a host exception type or a host repr.

## 11. Non-goals

- Diagnostics as Genia runtime values, or any way for a program to catch or inspect them.
- Warnings and notes. `severity` is fixed at `error`.
- Source excerpts with a caret (deferred by D3).
- REPL continuation driven by `incomplete`, and JSON in the REPL.
- LSP, editor integration, formatter, rename and references.
- HTTP, MCP and `serve` error mappings (later R33 gates). The MCP envelope is unchanged.
- Migrating the `genia.argument.invalid` sites (§4.8), or any site beyond §4.2–§4.6.
- Relations other than `cause` and `during`, and producers of `during` (#1441, F4).
- Linking a failure to an earlier one that reached it only as an Outcome value. That is a
  provenance question for the language, not for diagnostics.
- Localization, numeric codes, telemetry, new Core IR nodes.
- Changes to F4 interrupt handling. F4 follows the Phase 2 design (D4).
- C++. C++ reports `unsupported` for the new capabilities until C5 (#1280).

## 12. Decisions made in this contract

All are maintainer decisions of 2026-12-23, recorded on #1276.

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

- **Changed exact-stderr cases.** About **86** cases gain the `-->` line and
  `requires: [diagnostic_locations]`: 14 undefined name, 28 no-match, 42 pipeline stage and 2
  parse. The 8 usage cases have no span, so they are unchanged. The 2 parse cases also change their
  first line. Phase 3 confirms the exact list.
- **Parse cases (A6):**
  - the 30 `spec/parse` cases replace `type: SyntaxError` (a host exception name, R19 §5.4) with
    `code: genia.parse.syntax`, and the spec runner reads `code` from the diagnostic record;
  - substring matches are updated to the §4.2 text in the same RED commit, and where a case checks
    `found`, `expected` or `incomplete`, it asserts those fields;
  - the rewritten cases gain `requires: [diagnostics_json]`, so C++ reports them `unsupported`
    until C5. That temporary loss of C++ parse coverage is accepted;
  - one check confirms that the `spec/error` and `spec/parse` parse cases agree on message text
    (R19 §5.3).
- **Unchanged cases.** The remaining exact-stderr cases stay as regression evidence and must pass
  unchanged.
- **New shared cases** cover:
  - one case per code, including each unclassified phase;
  - spans over non-ASCII text, tabs and `\r\n`;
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
