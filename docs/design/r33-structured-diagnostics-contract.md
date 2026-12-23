# R33 structured diagnostics: contract (Phase 1)

**Status:** ACCEPTED 2026-12-23 by the maintainer, including approval points P1–P8 (§12). Phase 2 design (#1277) may start.
**Issue:** #1276 (Phase 1), epic #1274. Pre-flight: #1275 (decisions D1–D5, 2026-12-23).
**Maturity:** Experimental, Python reference host. C++ follows in host milestone C5 (#1280).
**Baseline:** `main` a42a6cf9.

`GENIA_STATE.md` is the final authority on what is implemented. This document describes
behavior that does **not exist yet**. If something is not written here, it is not part of
R33 structured diagnostics.

## 1. Purpose

Today an error is a single line of prose on stderr. Tools have to parse that prose to work
out what went wrong and where, and for most errors "where" is not available at all.

This contract makes every error the CLI reports a **diagnostic**: a record with a stable
code, typed parameters, a message, and, where known, a source span. The record has one
JSON form, which you opt into, and one human form, which is today's output plus a location
line. Five families of errors are given specific codes. Every other error gets one
explicit catch-all code, so no error is lost.

## 2. Scope

**Included:**
- The diagnostic record (§3).
- The code rules and the R33 code set (§4).
- Span units (§5, from D2).
- The human rendering (§6, from D3).
- The JSON rendering and the `--error-format` option (§7).
- Causes and the cause limit (§8, from D5).
- Parse-error fields (§4.2, decided on #1276).
- The argument-error standard (§4.8, from D1). It is defined here, but its call sites are not
  migrated in R33.

**Excluded:** see §11.

## 3. The diagnostic record

Each error reported by the CLI in file, `-c` or `-p` mode, and each CLI usage error,
produces exactly one diagnostic with these fields:

| Field | Type | Presence | Meaning |
|---|---|---|---|
| `code` | string | always | Stable identity (§4) |
| `severity` | string | always | Always `"error"` in R33 |
| `message` | string | always | The text a person reads. It is the human first line without the `Error: ` prefix |
| `params` | map of string to value | always, may be empty | Typed parameters for this code (§4) |
| `span` | span or `null` | always | Where the error is (§5). `null` means no location is known |
| `causes` | list of cause records | always, may be empty | The failures this one wraps (§8) |
| `causes_truncated` | non-negative integer | only when greater than 0 | The number of causes dropped by the limit (§8) |

The values in `params` are strings, integers, booleans, `null`, or lists of these. Nothing
else is allowed.

A diagnostic is the reporting form of an error. It is not a Genia runtime value in R33.
Programs cannot construct, catch or inspect one (§11).

## 4. Codes

### 4.1 Rules

- **Form.** At least three dot-separated segments. The first is `genia`. Each segment matches
  `[a-z][a-z0-9_]*`. Example: `genia.name.undefined`.
- **No host words.** A code never names a host exception type, a host function, or a token
  kind used only inside the implementation (R19 §5.4).
- **Stable.** A code keeps its meaning once it is released. A code that is withdrawn is never
  reused.
- **Splitting.** A more specific code may later take over some of a general code's cases. That
  needs a contract amendment that names the cases. The general code stays for every case
  not named.
- **No numeric aliases, and no catalog loaded at runtime** (R19 §5.6).
- **Adding a code** needs a contract amendment, as R19 §5.6 requires for centralised templates.

### 4.2 `genia.parse.syntax`: parse and lex errors

There is one code for every parse and lex error (decided on #1276).

| Param | Type | Presence | Meaning |
|---|---|---|---|
| `expected` | list of strings | only when the parser knows what it expected | What the parser accepts at this point, deterministically ordered, each item a token rendering (below) |
| `found` | string | always | What the parser saw: a token rendering, or `end of input` |
| `incomplete` | boolean | always | `true` exactly when `found` is `end of input` |

**Token rendering.** A token is shown as its source text, quoted with the Genia debug
string rendering rule (R19 §5.5). For example, a `)` token is shown as `")"`. Internal token
kinds such as `RPAREN` and Python reprs such as `''` never appear (decided on #1276).

**Message.** D2 takes precedence over the old text, so parse messages contain no character
offset (no `at N`) and no host repr. The message is built from `expected` and `found`:
- `Expected <e>, found <found>` when there is one expected item;
- `Expected one of <e1>, <e2>, …, found <found>` when there are several;
- `Unexpected <found>` when there are none.

A lex error whose meaning is not about tokens, such as an unterminated string or a bad
escape, keeps a descriptive message without an offset or repr. Its `found` is the offending
text, quoted, or `end of input`. Phase 2 lists every message the parser and lexer produce,
about 63 today, with its new text. Phase 3 fixes them as RED cases.

**Span:** the offending token. At end of input, the span is zero-width at the end of the
source.

**`incomplete` and the REPL.** The REPL still decides whether to keep reading with its
existing bracket count (`is_complete`). `incomplete` is reported information only. Making the
REPL use it is a later step (§11).

### 4.3 `genia.name.undefined`

| Param | Type | Meaning |
|---|---|---|
| `name` | string | The name as written in source |

Message, unchanged: `Undefined name: <name>`. Span: the name reference.

### 4.4 `genia.match.no_case`

| Param | Type | Meaning |
|---|---|---|
| `function` | string or `null` | The function's name, or `null` for an anonymous function |
| `arity` | integer | The number of arguments in the call |
| `arguments` | string | The arguments as the message shows them today. Protected values are rendered as they are today |

The message text is unchanged, e.g. `No matching case for function f/1 with arguments [2]`.
Span: the call expression.

### 4.5 `genia.pipeline.stage_failed`

| Param | Type | Meaning |
|---|---|---|
| `stage` | integer | The stage's position, starting at 1 |
| `mode` | string | `"Value"` or `"Flow"`, as in today's message |
| `stage_text` | string | The stage as the message shows it today |
| `received` | string | The Genia type name of the stage input |

The message text is unchanged. Span: the stage expression. The failure inside the stage is its
first cause (§8).

### 4.6 `genia.cli.usage`

No params. The message is the usage error text after `genia: ` (or `genia serve: `, `genia
test: `), e.g. `error: argument -c/--command: expected one argument`. Span: `null`. Exit
status stays 2.

### 4.7 `genia.unclassified`

Every other error. No params. The message is today's full message, unchanged. Span: `null`.

R33 reports these as they are instead of hiding them. Moving a site out of this code is an
amendment under §4.1.

### 4.8 Argument-error standard: `genia.argument.invalid` (defined, not migrated)

This is the standard for "wrong kind of argument" errors. About 199 raise sites and 77
shared cases use this shape today.

| Param | Type | Meaning |
|---|---|---|
| `function` | string | The Genia name of the function called |
| `expected` | string | What it accepts, in Genia type names (e.g. `int`, `string`, `list`) |
| `received` | string | The Genia type name of the value it was given |

The message is `<function> expected <expected>, received <received>`. Host type names are
never used (R19 §5.4). Span: the call expression when it is known, otherwise `null`.

**In R33,** these sites keep reporting `genia.unclassified`. A later change migrates them
through one shared helper. The standard is fixed now so that change does not need another
contract.

## 5. Spans (D2)

A span has these fields:

| Field | Type | Meaning |
|---|---|---|
| `file` | string | The name the CLI already uses: the resolved path in file mode, `<command>` in `-c` mode, `<pipe>` in `-p` mode |
| `line`, `column` | integers, from 1 | The start position |
| `end_line`, `end_column` | integers, from 1 | The end position, **exclusive** |
| `start_offset`, `end_offset` | integers, from 0 | Code-point offsets into the source text, end **exclusive** |

Units:
- Columns and offsets count **Unicode code points**, not bytes or UTF-16 units. A tab is one
  column.
- `\n` and `\r\n` each end a line. A lone `\r` does not. In `\r\n`, the `\r` is not a column
  of the line it ends, but it does count toward offsets.
- A zero-width span has start equal to end.
- **Pipe mode:** positions refer to the stage expression the user typed, not to the wrapper
  the CLI builds around it.

The parser's internal spans have an inclusive end. Converting them is the host's job and is
not visible here.

## 6. Human rendering (D3)

This is the default, and the same as `--error-format=human`.

```
Error: <message>
  --> <file>:<line>:<column>
```

- The first line is today's line. For every migrated family except parse, it stays
  **byte-identical**. Parse messages change as §4.2 describes.
- The `  -->` line appears only for the codes in §4.2–§4.5, and only when `span` is not `null`.
  It starts with two spaces.
- `genia.cli.usage` keeps today's argparse output (`usage: …` then `genia: error: …`).
  `genia.unclassified` keeps today's single line.
- Causes are not shown in human output (D5). The pipeline message already includes the inner
  failure's text.
- stdout and exit codes do not change.
- The pipeline message still contains its `[<file>:<line>]` text, because D3 keeps the first
  line identical. The `-->` line repeats that location more precisely. Removing the
  bracketed text would change about 42 cases and needs its own decision (§12).

## 7. JSON rendering

### 7.1 The option

- `--error-format=human` (the default) or `--error-format=json`. Any other value is a
  `genia.cli.usage` error, reported in human form.
- It applies in file, `-c` and `-p` modes, and to usage errors. Used with the REPL,
  `--test`, `--debug-stdio`, `serve` or `test`, it is a `genia.cli.usage` error. Those modes
  have their own protocols.
- A usage error is reported as JSON when the arguments include a valid `--error-format=json`.

### 7.2 Framing

- Each diagnostic is written to stderr as **one line**: a compact JSON object, UTF-8, ending
  in `\n`. Non-ASCII text is written as UTF-8, not as `\u` escapes, apart from the escapes JSON
  requires.
- The object has a `schema` member, `"genia.diagnostic.v1"`, followed by the §3 fields in
  this order: `schema`, `code`, `severity`, `message`, `params`, `span`, `causes`,
  `causes_truncated` (when present). The span fields keep the §5 order.
- The CLI writes no other text to stderr in JSON mode. A program's own writes to stderr
  still appear, so consumers must skip any line that is not a JSON object whose `schema`
  starts with `genia.diagnostic.`.
- stdout and exit codes are the same as in human mode.

## 8. Causes (D5)

- A cause record has `code`, `message`, `params` and `span`, with the §3 meanings. Causes do
  not nest. The chain is flattened into `causes`, outermost first.
- In R33 a cause is recorded only where a migrated producer wraps another failure, which is
  `genia.pipeline.stage_failed`. A wrapped failure that is not one of the §4 codes appears as
  `genia.unclassified`, with its message.
- **Limit.** By default at most 16 causes are listed. `--diagnostic-cause-limit=N` changes
  this, for any integer N from 0 to 256. With 0, no causes are listed. Any other value is a
  `genia.cli.usage` error. When causes are dropped, `causes_truncated` gives the number dropped.
  The outermost causes are the ones kept.
- R10 protection applies to every cause exactly as it does to the top-level record (§9).
- Causes appear only in JSON (§6).

## 9. Security (R10)

- No protected value, and no secret it guards, appears in any field: `message`, `params`,
  cause records, or any future source excerpt. A protected value is shown as it is today
  (`<protected>`).
- `params` values are rendered by named Genia rules (R19 §5.5), never by host `str` or `repr`.
- **What does not change:** messages and params can still contain unprotected argument
  values, source text and file paths, as error text can today (failure-diagnostics contract
  §8). JSON makes this easier to store and send onward. Consumers must treat diagnostics as
  being as sensitive as stderr.

## 10. Invariants

1. Every error the CLI reports in the §7.1 modes produces exactly one diagnostic. None is
   dropped or merged.
2. Every diagnostic has a code from §4. Anything that is not classified is
   `genia.unclassified`, never omitted.
3. `span` is always present: a span or `null`.
4. The human and JSON forms come from the same record, so their `message` matches.
5. stdout, exit codes, Outcome propagation, validation-map shapes (`diagnostic_error`,
   `collect_validated`), the MCP envelope and lifecycle results are unchanged.
6. Default human output changes only as §6 describes.
7. R10 holds (§9).
8. No code, message or param contains a host exception type or host repr.

## 11. Non-goals

- Diagnostics as Genia runtime values, or any way for a program to catch or inspect them.
- Warnings and notes. `severity` is fixed at `error`.
- Source excerpts with a caret (deferred by D3).
- REPL continuation driven by `incomplete`, and JSON in the REPL.
- LSP, editor integration, formatter, rename and references.
- HTTP, MCP and `serve` error mappings (later R33 gates). The MCP envelope is unchanged.
- Migrating the `genia.argument.invalid` sites (§4.8), or any site beyond §4.2–§4.6.
- Localization, numeric codes, telemetry, new Core IR nodes.
- Changes to F4 interrupt handling. F4 follows the Phase 2 design (D4).
- C++. C++ reports `unsupported` for the new capabilities until C5 (#1280).

## 12. Approval points

The pre-flight settled the decisions above. These points are new in this contract:

| # | Point | Decision (approved 2026-12-23) |
|---|---|---|
| P1 | Pipeline message keeps its `[<file>:<line>]` text | Keep in R33 (D3 first line byte-identical); revisit after R33 |
| P2 | `expected` is a list, not a single string | List, so "expected one of" needs no new field |
| P3 | Cause limit option name and range | `--diagnostic-cause-limit=N`, 0–256, default 16, 0 = none |
| P4 | `--error-format` outside file, `-c` and `-p` | Usage error |
| P5 | JSON schema tag | `"schema":"genia.diagnostic.v1"` first in each line |
| P6 | Pipe-mode spans | Relative to the user's stage text, not the wrapper |
| P7 | Capability names for shared cases | `diagnostic_locations` (human `-->` line) and `diagnostics_json` |
| P8 | `genia.unclassified` span | Always `null` in R33, even when a node is known |

## 13. Examples

**Minimal.** `genia -c 'g(1)'`

Human (exit 1):
```
Error: Undefined name: g
  --> <command>:1:1
```
JSON, with `--error-format=json` (one line, wrapped here):
```
{"schema":"genia.diagnostic.v1","code":"genia.name.undefined","severity":"error",
 "message":"Undefined name: g","params":{"name":"g"},
 "span":{"file":"<command>","line":1,"column":1,"end_line":1,"end_column":2,
 "start_offset":0,"end_offset":1},"causes":[]}
```

**Parse, at end of input.** `genia -c 'x = 1 +'`. Today this prints `Error: Unexpected token '' (EOF) at 7`.
```
Error: Unexpected end of input
  --> <command>:1:8
```
`params`: `{"found":"end of input","incomplete":true}`. Span: zero-width at offset 7.

**Parse, wrong token.** `genia -c '(1, 2'`. Today this prints `Error: Expected RPAREN, got COMMA at 2`.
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
JSON `causes`:
`[{"code":"genia.unclassified","message":"exact division by zero","params":{},"span":null}]`.

**Usage.** `genia --error-format=json -c` writes one line with `"code":"genia.cli.usage"` and
exits 2.

Columns in these examples are illustrative. Phase 3 fixes the exact values as RED cases.

## 14. Evidence and compatibility

- About 94 existing exact-stderr cases (the D1 families) gain the `-->` line, and they gain
  `requires: [diagnostic_locations]`. The 2 parse cases with exact stderr also change their
  first line. The 30 parse cases that match on substrings are re-checked against the §4.2
  messages.
- The remaining exact-stderr cases (about 296 of 390) stay as regression evidence and must
  pass unchanged.
- New shared cases cover:
  - one case per code;
  - spans over non-ASCII text, tabs and `\r\n`;
  - zero-width spans at end of input;
  - JSON framing;
  - `causes_truncated` and the limit option;
  - protected values absent from every field.
- C++: these cases report `unsupported`. Gap entries carry `host_milestone: C5` under #1018
  and #1280.

## 15. Doc notes

- `GENIA_STATE.md` describes diagnostics as **Experimental, Python reference host**, in §9
  next to the R19 section. It lists the §4 codes, the §5 span units, and the two output forms.
- `GENIA_RULES.md`: codes are stable identities, and messages are for people.
- The MCP language profile gains the codes and the JSON form (Phase 7).
- `spec/error/README.md`: the `requires` tags and the new cases.
