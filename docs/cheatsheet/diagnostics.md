# Diagnostics Cheatsheet

**Status: Experimental, Python reference host only.** `GENIA_STATE.md` (structured CLI diagnostics) is
the authority, and the approved contract is `docs/design/r33-structured-diagnostics-contract.md`.

- **Portable:** the record shape, codes, span units and JSON framing.
- **Not portable:** the wording of messages and help lines is host text.
- **C++:** the C++ host produces no diagnostic records yet. The shared cases that need them are known
  gaps (`diagnostics_json`, `diagnostic_locations`, #1280).

## What an error looks like

Every failure in file, `-c` or `-p` mode is reported as one diagnostic record. The default output is
for people:

```bash
$ printf 'x = 1\ny = 2\ng(1)\n' > app.genia
$ genia app.genia
Error: Undefined name: g
  --> app.genia:3:1
```

Classification: **Valid** (directly tested: `tests/doc/test_r33_diagnostics_cheatsheet.py` runs this transcript)

The `-->` line appears only when two things hold:
- the error has one of the five classified non-usage codes (parse syntax, undefined name, the two match
  codes, pipeline stage);
- its location is known.

For non-usage errors, human output prefixes the original message with `Error: `, and
the message may span several lines. An unclassified error, such as `exact division by zero`,
gets no `-->` line; its span appears only in JSON. Some pipe-mode guidance is a `help` list,
printed after the `-->` line (for example `-p 'map(parse_int) |> sum'`
suggests `collect |> sum`). Other guidance is still part of `message`, so the `-->` line follows it.
stdout and exit codes are the same as before R33.

## JSON lines for tools

`--error-format=json` writes each diagnostic to stderr as one compact JSON line:

```bash
$ genia app.genia --error-format=json
{"schema":"genia.diagnostic.v1","code":"genia.name.undefined","severity":"error","message":"Undefined name: g","params":{"name":"g"},"span":{"file":"app.genia","line":3,"column":1,"end_line":3,"end_column":2,"start_offset":12,"end_offset":13}}
```

Classification: **Valid** (directly tested: `tests/doc/test_r33_diagnostics_cheatsheet.py` runs this transcript)

**Rules for consumers:**
- **Matching:** match on `code` and `params`, never on `message`. Codes are stable identities, and
  messages are for people and may change.
- **Skipping:** a program's own stderr writes still appear among the records. Skip any line that is
  not a JSON object whose `schema` starts with `genia.diagnostic.`.
- **No nulls:** no field is ever `null`. A missing value means the field is omitted, so `span`,
  `help`, `related` and `related_truncated` may be absent.
- **Related records:** `related` lists earlier failures. A pipeline stage failure carries its wrapped
  failure as a `cause` entry, and `of` points to the record it explains.
  `--diagnostic-related-limit=N` (0–256, default 16) caps the list, and `related_truncated` counts
  the entries dropped.
- **Line starts:** a JSON line always starts at the beginning of a line, after output written through
  Genia's stderr sink. Raw host writes are not tracked.

## Codes

| Code | When | `params` |
|---|---|---|
| `genia.parse.syntax` | lex or parse error | `incomplete`; `expected` and `found` when known |
| `genia.name.undefined` | unbound name | `name` |
| `genia.match.no_case` | no clause or case matched, including an anonymous function called with the wrong arity | contract §4.4 (for example `arity`, `expected_arity`) |
| `genia.match.no_function` | a named function has no clause of that arity | `function`, `arity`, `available` |
| `genia.pipeline.stage_failed` | a `|>` stage failed | `stage`, `mode`, `stage_text`, `received` |
| `genia.cli.usage` | bad CLI arguments | none |
| `genia.eval.unclassified` / `genia.load.unclassified` / `genia.parse.unclassified` | anything not yet classified, by phase | none |

`genia.argument.invalid` is defined but has no producer yet. A handled `err(...)` Outcome is an
ordinary value, not a diagnostic: `genia -c 'err("bad")'` prints `err("bad")` and exits 0.

## Source names in `span.file`

| Source | `file` |
|---|---|
| a program file | the path as you typed it |
| an imported module | its path beside the importer, or relative to the base directory |
| `-c` / `-p` text | `<command>` / `<pipe>` |

- Lines and columns count from 1. Offsets count Unicode code points from 0, and ends are exclusive.
- A failure inside library code reports your call site.
- A failed explicit import, such as a missing module, reports its `import` statement. A library file that fails to load reports the user reference that triggered it, such as `sum`.
- An unreadable program file has no span.

## Options

- `--error-format=human|json` and `--diagnostic-related-limit=N` both accept the space form
  (`--error-format json`), and the last occurrence wins.
- An invalid value is a `genia.cli.usage` error, exit 2. The related limit is accepted in human
  mode and has no effect there.
- Both options are usage errors with the REPL, `--test`, `--debug-stdio`, `serve` and `test`.
- Usage errors keep argparse's `usage:`/`error:` text in human form. They are JSON only when the main
  parser has already accepted `--error-format=json`.
- Genia reads these options wherever it reads its own. To pass them to a file, `-c` or `-p`
  program as data, put them after `--`. For example, `genia -c 'print argv()' -- --error-format=json`
  prints `["--error-format=json"]` (`spec/cli/r33-cli-options-after-double-dash-are-data.yaml`).

## Parse messages

Parse messages use Genia's own quoting and kind names, and they include no character offset.
Examples are `Expected ")", found ","`, `Unexpected end of input`, `Unclosed "("` and
`Malformed exponent in numeric literal`. The MCP tools are unchanged: they return no records and the
same character offsets.

## Disclosure

- **Protected values:** a protected value renders as `<protected>`. Its payload is absent from
  the message, the params and a `related` cause, in `-c` and file mode, nested in a list, a map
  or `some(...)`, and in an unclassified message (`spec/cli/r33-cli-json-protected-*.yaml`,
  `tests/unit/test_r33_s3_runtime_producers.py::test_protected_value_nested_in_arguments_never_appears`).
- **Ordinary text still appears:** messages and params can contain unprotected argument values,
  source text and file paths, as error text always could. Treat diagnostics as being as sensitive as
  stderr.
- **Paths:** `span.file` is the path as given, which usually reveals less than a resolved path.

## Coverage and what is not covered

- Migrated: the codes above. Other runtime errors keep their messages and get the phase's
  unclassified code.
- Not covered:
  - diagnostics as runtime values;
  - warnings;
  - source excerpts;
  - JSON in the REPL;
  - HTTP, MCP or `serve` error mappings.
- Tracked follow-ups:
  - #1280: the C++ host;
  - #1441: too-large values in messages, and the `during` link;
  - #1443: inherited host text;
  - #1445: the omitted `arguments` param.
