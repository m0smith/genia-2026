# Genia

Genia is a small, functional-first, expression-oriented language prototype. It explores how pattern matching, explicit Outcome values, and readable pipelines can make data-processing programs easier for people and tools to understand.

Its first killer workflow is **outcome-aware validated data pipelines**:

```text
messy records in → clear pipelines → validated shaped output / reports + useful diagnostics
```

The strongest end-to-end proof is the [validated pipeline demo](#run-the-validated-pipeline-demo-experimental). For the implementation and portability boundaries, see the [current language state](GENIA_STATE.md).

> **Current status:** Genia is a prototype. Python is the full-language reference host; C++ is the bounded R27 production host with Ref, Cell, local Process, a scripted REPL, Bytes/UTF-8 plus strict JSON data bridges, Flow phase 1, and pipe mode. Shared cross-host enforcement is Partial, and surfaces marked Experimental—including `genia serve`—should not be read as production-readiness or broad multi-host support.

The bounded C++ host preserves ordinary fixed-arity `main/1` then `main/0`
selection in command/file mode and raw command arguments. Its scripted REPL
evaluates complete semicolon-separated submissions without implicit `main`
dispatch. These repairs do not implement Python Slice C's default-open functions.

## Model B declarations: partial support

Python executes immutable `name =: expr` (optional capability `immutable_bindings`):
a fresh binding in the current scope, rejected before its initializer on any
same-scope binding and, **at entry scope only**, on any runtime-owned name
(module and nested scopes may still declare such a name locally). Later
`=`/function/import writes to it are rejected, `=` before its right-hand side
runs. Binding immutability is shallow. Ordinary pattern/guard-headed
`name(header) = body` declarations execute as default-open clauses (Python
reference host; shared cases require `default_open_functions`): same-scope,
same-name declarations accumulate in declaration order into one group that
aliases share, a call selects the fixed or sole varargs shape and then the first
matching clause, equal pattern/guard keys are duplicates, and declaring through
an alias or imported binding is rejected with `function-declaration-not-owner`.
Atomic closed-function clause groups (`f(...) =: body`) execute on Python (Experimental, capability
`closed_functions`): the name, annotation names and whole group validate before any annotation runs, annotations then
run in order and publication is one atomic commit; a failed publication leaves a failed callable that can be passed
but not used, and no clause is added through any binding. See `GENIA_STATE.md` Model B declarations.
Python supports explicit ordinary-base
`extend`/`use` through completed-module witnesses; selection freezes clauses and
metadata and validates cross-unit keys/shapes. Explicit R20 views share that
validation and canonical contributor order; their reflection precedence is unchanged.
C++ supports guards inside ordinary grouped bodies (with header capture) and
local explicit-R20 clauses (whose grouped headers remain nonbinding), with
guard-sensitive duplicate keys. C++ also executes local unguarded fixed-arity
`none(reason)` pattern declarations with same-arity ordinary fallbacks.
General pattern and guard headers, `default_open_functions` and `=:` remain unsupported.
Historical ordinary `=` dotted targets remain literal binding names (including
function declaration targets), not property writes. New `=:` targets and new
pattern/guard declaration targets require simple names.
See `GENIA_STATE.md`, section 3, for the grammar and grouping boundary.
Python source and direct Core IR closed declarations run T0-T7 (`GENIA_STATE.md`, section 3): the
declaration's own synchronous annotation calls may invoke the unpublished callable, while every
other use and all `doc`/`meta`/`help` reflection are rejected until commit. A post-commit fault
rolls forward, and one lock-acquisition or cleanup fault in a publication step is recovered.


## Quick start

Python privately snapshots ordinary clauses/provenance and three B1 metadata
channels at successful module completion. Live callables stay unchanged;
re-exports reuse exact original completion witnesses. There is no public snapshot
API. Explicit `use f from base with ext` selects frozen ordinary-base views;
there is no rename-on-use or implicit contribution activation, and a committed
closed export is not a link target.

Start the REPL from a source checkout:

```bash
PYTHONPATH=src python3 -m genia.interpreter
```

Run the validated-data-pipeline example:

```bash
PYTHONPATH=src python3 -m genia.interpreter examples/validated_pipeline_demo.genia
```

Run the Experimental local Ollama chat example:

```bash
genia examples/ollama_chat.genia --backend ollama --model llama3.2
```

The same application can target Groq through the current narrow Python
reference-host launcher:

```bash
export GROQ_AUTHORIZATION="Bearer $GROQ_API_KEY"
python -m hosts.python.exec_ollama_chat --backend groq
```

Classification: **Valid** (directly tested). The example uses named Value
Templates and three R20 open functions so each backend independently owns its
profile, request operation, and response extractor while the conversation and
response pipeline stay shared. `GROQ_AUTHORIZATION` contains the complete
header value because pure Genia cannot prepend `Bearer ` to a protected carrier.
The launcher creates the matching declassification authority in the Python host;
it is not portable Genia behavior or the final launcher architecture. Secret
ergonomics and launcher removal are separate roadmap work.

Start here:

- [Function Reference](https://m0smith.github.io/genia-2026/reference/)
- [Release Roadmap](https://m0smith.github.io/genia-2026/strategy/release-roadmap/) (planning guidance, not implemented behavior)
- [Working examples](#run-the-validated-pipeline-demo-experimental)
- [Genia MCP server](https://github.com/m0smith/genia-2026/blob/main/docs/mcp/demo.md) (R28: a local stdio MCP server, a native Genia program on the Python reference host; exactly `genia_capabilities`, `genia_parse`, `genia_run`, `genia_language_profile` (added after the authentic VS Code + GitHub Copilot acceptance run, which saw the first three; A7 adds static scoped maturity/gap facts mapped to STATE, 15 after A8, A9, and A10); not a security sandbox, no HTTP, no C++ MCP; see `GENIA_STATE.md` sections 9.49–9.50)
- [Architecture and portability](#core-ir-layer)
- [Implemented language snapshot](#language-snapshot-implemented)
- [CLI reference](#command-line-interface-cli)
- [Repository process and documentation](#documentation)
- [Implementation](https://github.com/m0smith/genia-2026/tree/main/src/genia)

## Repository capabilities

This repository contains the Python reference interpreter and CLI/REPL, a small Core IR and AST-to-IR lowering pass, executable semantic specs, the autoloaded standard library, focused host adapters, and runnable examples. The detailed implemented inventory is maintained in [Language snapshot (implemented)](#language-snapshot-implemented), [Builtins](#builtins), and `GENIA_STATE.md` rather than duplicated in the opening.


## Core Surface Freeze

Genia intentionally keeps a small and consistent core surface.

New features are only accepted if they:

- reinforce value templates (refinement, shapes, variants, contracts)
- reinforce canonical patterns (pattern matching and flow/pipeline)
- reduce ambiguity in how programs are written and understood

Features are not added if they:
- duplicate existing capabilities
- introduce alternative ways to express the same concept
- increase surface area without improving clarity

The goal is not to limit the language, but to ensure that it becomes
simpler, more consistent, and easier to reason about over time.
## LLM-Assisted Development

Genia changes must follow the workflow in:

- `AGENTS.md`
- `docs/process/run-change.md`
- `docs/process/llm-prompts.md`

Do not use one-shot implementation prompts for behavior changes.

### R26+ change intake

Starting with R26, qualifying work must complete the
[GENIA Change Pre-Flight](https://github.com/m0smith/genia-2026/blob/main/.github/ISSUE_TEMPLATE/genia-change-preflight.md)
before implementation. The gate covers new release work and semantic,
language, runtime, host, conformance/spec, or multi-file changes; small typo or
documentation-only fixes may skip it when they have no semantic, host,
conformance, or process impact. The canonical rules, including Python/C++
parity and temporary host-gap handling, are in
[`docs/process/run-change.md`](https://github.com/m0smith/genia-2026/blob/main/docs/process/run-change.md).
This is a project
process control, not Genia runtime behavior, and it is not retroactive to
closed releases through R25.

### Containerized development and conformance

A Docker development image is available for reproducible Python/C++ build and
multi-host conformance work without installing the full toolchain on the host.
It is development infrastructure only; it does not define Genia deployment or
runtime semantics. See [Containerized Development and Conformance Environment](docs/architecture/development-container.md).

## Host Portability & Spec Contract

**LANGUAGE CONTRACT:**
- The portable contract covers: parse, ir, eval, cli, flow, error (see `GENIA_STATE.md` for current scope).
- `eval`, `ir`, `cli`, first-wave `flow`, initial `error`, and initial `parse` are active for executable shared spec files.
- Within the current implemented shared semantic-spec scope, eval and cli compare normalized `stdout`, normalized `stderr`, and exact `exit_code`; Python-specific leakage is not part of the portable contract.
- CLI pipe mode and Flow are part of the current shared public behavior.

**PYTHON REFERENCE HOST:**
- Python is the full-language reference host; C++ implements the bounded R27 floor (R24's minimal conforming floor, R25's stateful runtime, R26's scripted REPL plus Bytes/UTF-8 and strict JSON data bridges, and R27's Flow phase 1 and `genia -p` pipe mode; HTTP serving and outbound HTTP are not implemented in C++).
- The shared contract categories above exist now, and the implemented shared semantic-spec suite currently covers `eval`, `ir`, `cli`, first-wave `flow`, initial `error`, and initial `parse`.
- CLI shared specs use the same top-level YAML envelope as other executable shared specs and cover deterministic non-interactive file, command, and pipe modes.
- REPL mode is covered only by three capability-gated `requires: [repl]`
  whole-session shared cases (issue #1023); no other REPL scenario is
  covered by shared executable specs.
- The approved R26-1 portable REPL contract is intentionally smaller than the
  Python terminal UI: persistent complete submissions, canonical result echo,
  normalized error recovery, clean EOF, and no implicit `main` dispatch are
  portable; banners, prompts, terminal mechanics, signals, and Python colon
  commands are host-local. Shared executable evidence passes against both the
  Python reference host and the bounded C++ host, which declares `repl`
  supported with the host parity gate reporting `PARITY_OK`. See
  `docs/design/r26-cpp-repl-contract.md`.
- The current eval and cli shared case inventory covers deterministic `stdout`, `stderr`, and `exit_code` behavior, including eval Option rendering/propagation cases for `some(...)` and `none(...)`, plus deterministic pattern-matching eval cases (first-match, literal/wildcard/binding, list/tuple/map/option/guard/glob forms) for already-implemented behavior.
- The HTTP helper surface and actor surface are Python reference host behavior only (**Python-host-only**; not portable contract).
- The shell pipeline stage `$(...)` is a **Python-host-only feature**: implemented and supported only on Python, not part of the portable Core IR or shared multi-host contract. Other hosts do not support it.
- `execution.process(capability, request)` (`import execution`) is direct external process execution under a **portable semantic contract** (structured argv, no shell, no `PATH` search, independent 1,048,576-byte stdout/stderr bounds, `1..300000`ms timeout, nonzero exit as ordinary data, a closed normalized failure taxonomy, protected request values rejected with no declassification sink) — distinct from, and not a replacement for, `$(...)`. The Python reference host currently implements this contract; that is not yet evidence that any other host does, and the capability itself must be supplied by privileged host-side code (there is no Genia-facing constructor). See `GENIA_STATE.md` section 9.40 and `docs/host-interop/capabilities.md`.
- See `docs/host-interop/` and `spec/` for details.

Maturity:

- `Stable`: core parser/eval surfaces and the documented portable contract categories enforced through the current Python reference host
- `Partial`: shared-host enforcement beyond Python and broader host-capability coverage
- `Experimental`: explicitly marked surfaces such as the shell pipeline stage `$(...)` and `execution.process`

Other hosts, browser runtimes, and playgrounds are not implemented yet; all related directories are documentation scaffolds only.


## Semantic Spec System

The Semantic Spec System defines and validates observable behavior for Genia using executable spec cases.

**LANGUAGE CONTRACT:**
- The spec system covers these categories:
  - eval (active, executable shared spec files)
  - ir (active, executable shared spec files)
  - cli (active, executable shared spec files)
  - flow (active, executable shared spec files; first-wave coverage only)
  - error (active, executable shared spec files; initial coverage only)
  - parse (active, executable shared spec files; initial coverage only)
- Spec coverage has expanded to all six categories: `eval`, `ir`, `cli`, first-wave `flow`, initial `error`, and initial `parse` behavior are all implemented as executable shared spec files in the Python reference host.
- The spec is authoritative for covered categories; uncovered behavior is not guaranteed.
- Coverage is still partial and experimental.

**PYTHON REFERENCE HOST:**
- Python is the full-language reference host; C++ implements the bounded R27 floor.
- The current shared spec runner executes eval cases (spec/eval/), comparing normalized stdout, stderr, and exit_code.
- The current shared spec runner executes CLI cases (spec/cli/), comparing normalized stdout, stderr, and exit_code.
- The current shared spec runner executes IR cases (spec/ir/), comparing normalized portable Core IR output before host-local optimization.
- The current shared spec runner executes Flow cases (spec/flow/) through command-source execution, comparing normalized stdout, stderr, and exit_code.
- The current shared spec runner executes Error cases (spec/error/) through the same eval execution path used by eval cases, comparing normalized stdout, stderr, and exit_code.
- The current shared spec runner executes Parse cases (spec/parse/) by calling the Python host parse adapter directly; for `kind: ok` cases the normalized AST is compared exactly; for `kind: error` cases the error type is compared exactly and the message is matched as a substring; a case that gives `code` in place of, or alongside, `type` (R33, `requires: [diagnostics_json]`) checks the protocol `diagnostic` record's `code`, any `expected`, `found` and `incomplete` it lists, and that the record's message equals the result's message (the case's own `message` stays a substring check).
- CLI shared specs use the same envelope shape as eval and IR specs. Their input fields are `source`, `file`, `command`, `test`, `stdin`, `argv`, and `debug_stdio`; their expected fields are `stdout`, `stderr`, and `exit_code`.
- CLI shared specs cover file mode, command mode, pipe mode, and selected native test-mode outcomes. Current shared CLI coverage includes basic file execution, file-mode `main(argv())` dispatch, trailing `argv()` exposure, command-mode final-value execution, valid pipe-mode Flow-stage usage, current pipe-mode guidance/error cases for explicit `stdin`, explicit `run`, bare per-item stages, bare reducers, non-Flow final results, selected native test-runner passing, runtime-erroring, and discovery-error suite outcomes, and three capability-gated `requires: [repl]` whole-session REPL cases. Every other REPL scenario remains excluded from shared executable coverage.
- Flow shared coverage is partial and limited to first-wave cases proving lazy pull-based observable behavior through early termination, single-use enforcement, deterministic outputs, `evolve(init, f)` progression, `refine(..steps)`, `rules(..fns)`, `step_*` / `rule_*` equivalence, `rules()` identity, selected rule result defaulting/no-effect behavior, deterministic `keep_some(...)` option-filtering behavior, selected Seq-compatible terminal behavior including `reduce` accumulation over Flow, and a resource lifecycle case (`seq-finalization-drop-take`) proving Flow-aware `drop |> take |> collect` composition with bounded pulling and correct output; focused core stdlib Flow coverage for direct `map`, `filter`, and `scan` over Flow inputs (including composed `map`/`filter` and bounded `evolve |> scan |> take |> collect` cases) has been added but does not constitute full stdlib conformance.
- Error shared coverage is active but initial only. Current error shared cases assert only the observable surface: `stdout`, `stderr`, and `exit_code`; this now includes deterministic pattern-related failure coverage for match-miss, guard-all-fail, and malformed glob diagnostics. In this phase, `stdout` must be `""`, `stderr` must match exactly, `exit_code` must be `1`, and `notes` remain informational only.
- Parse shared coverage is active but initial only. Current parse shared cases cover stable, already-implemented syntax forms. Parse spec coverage expands only when new forms are explicitly added and tested.

**How to run the spec suite:**

```bash
python -m tools.spec_runner
```

```bash
python -m tools.spec_runner --verbose
```

- `--verbose` / `-v` prints each spec name before execution begins, then prints a single elapsed-time line in the format `<spec-name>\t<elapsed>s`.

**What the spec guarantees:**
- For eval: the runner executes each case independently and compares `stdout`, `stderr`, and `exit_code` with newline normalization.
- For cli: the runner executes deterministic non-interactive CLI cases and compares `stdout`, `stderr`, and `exit_code` with newline normalization.
- For ir: the runner executes each case independently and compares normalized portable Core IR output captured before host-local optimization.
- For flow: the runner executes first-wave command-source Flow cases and compares `stdout`, `stderr`, and `exit_code` with newline normalization.
- For error: the runner executes initial normalized error cases and compares only `stdout`, `stderr`, and `exit_code`; R33 cases whose exact `stderr` includes the `  -->` location line declare `requires: [diagnostic_locations]`.
- For parse: the runner executes parse cases and compares normalized parse output (`kind: ok` exact AST; `kind: error` exact type or diagnostic `code`, plus message substring).
- Uncovered or partial categories are not guaranteed and may differ in future implementations.

**Limitations:**
- Spec coverage is expanded but still partial and experimental.
- Active executable shared categories are eval, ir, cli, first-wave flow, initial error, and initial parse; coverage remains partial and category-scoped.
- GENIA_STATE.md is the final authority for implemented behavior. All other docs/specs must align with this contract.

## Language quick start

```bash
python3 -m genia.interpreter
```

Run a program:

```bash
python3 -m genia.interpreter path/to/program.genia
```

Small annotation example:

```genia
@doc "Adds one"
inc(x) -> x + 1

meta("inc")
```

Classification: **Valid** (directly tested)

Result:

```genia
{doc: "Adds one"}
```

## Documentation & Metadata

Genia annotations are runtime metadata for top-level bindings, not macros.

---

**Note:** All example classifications in this README follow:
- **Valid** = directly tested in the reviewed examples
- **Likely valid** = not directly tested in the reviewed examples, but consistent with current implementation
- **Illustrative** = documentation/example text, not meant to be runnable
- **Invalid** = outdated, broken, or contradicted by implementation

The canonical `@doc` formatting guide lives in `docs/style/doc-style.md`.

Supported built-ins in this phase:

- `@doc "text"`
- `@meta { ... }`
- `@since "0.4"`
- `@deprecated "message"`
- `@category "name"`
- `@route {method: "GET", path: "/path"}` (Experimental inert R8 route descriptor; named one-argument functions only)
- `@server {host: "127.0.0.1", port: 8000}` (Experimental inert R8 server configuration; top-level assignments only)
- `@cors {origin: "*", methods: ["GET"], headers: ["content-type"]}` (Experimental inert R8 application CORS policy; only on the assignment that owns `@server`)

Supported built-in metadata annotations are `@doc`, `@meta`, `@since`, `@deprecated`, `@category`, `@route`, `@server`, and `@cors`; native test mode also consumes `@test`. `@route`, `@server`, and `@cors` remain inert in ordinary evaluation and activate only through Experimental Python-host-only `genia serve <file>`.
Naming rule reminder: new `?`-suffixed APIs are boolean-returning; `get?` remains the current compatibility exception.

Useful lookup helpers:

```genia
@doc "Adds one"
@category "math"
@since "0.4"
inc(x) -> x + 1

[doc("inc"), meta("inc")]
```

Style note:

- keep `@doc` concise and source-friendly
- use the Markdown subset defined in `docs/style/doc-style.md`

Pass raw trailing CLI args into the running program:

```bash
python3 -m genia.interpreter path/to/program.genia --pretty input.txt
```

Run inline source from the command line:

```bash
genia -c "[1,2,3] |> count"
```

Run a pipeline stage expression:

```bash
printf 'a\nb\n' | genia -p 'head(1) |> each(print)'
```

Pipe-mode mental model:

- Pipe mode runs the stage expression over `stdin |> lines`, then consumes the final Flow automatically.
- write one stage expression, not a full program
- do not write explicit `stdin` or explicit `run`
- in `-p`, each stage still receives the current Flow unless you introduce a per-item Flow stage such as `map(...)`, `filter(...)`, `each(...)`, or `keep_some(...)`
- ordinary stages lift over `some(x)` automatically, and lifted non-Option results are wrapped back into `some(...)`
- stages that already return `some(...)` or `none(...)` preserve that Option result as-is
- direct calls still receive explicit `some(...)` values unchanged; automatic lifting is pipeline-only
- use explicit helpers such as `flat_map_some(...)`, `map_some(...)`, or `then_*` when you want direct Option-aware control
- raw values stay raw values, and `none(...)` skips the remaining stages
- reducers such as `sum` expect plain numbers after explicit filtering or recovery
- if you want a final collected value such as `sum` or `count`, use `-c` or file mode instead of `-p`
- pipeline debug helpers are available as identity stages:
  - `inspect(value)` logs the current value and returns it unchanged
  - `trace(label, value)` logs a label plus value and returns value unchanged
  - `tap(fn, value)` runs `fn(value)` for side effects and returns value unchanged
- common mistakes in `-p`:
  - `genia -p 'parse_int'` — per-item functions receive the whole Flow; use `map(parse_int)` or `keep_some(parse_int)`
  - `genia -p 'sum'` — reducers expect a list, not a Flow; use `-c` with `collect |> sum`
  - `genia -p 'collect'` — `collect` materializes a list; the final `run` expects a Flow; use `-c` instead

Unix-style examples:

```bash
printf '  alpha  \n\n beta\n' | genia -p 'map(trim) |> filter((line) -> line != "") |> each(print)'
printf '10\noops\n20\n' | genia -p 'map((row) -> unwrap_or("bad", row |> parse_int |> flat_map_some((n) -> some(n + 1)))) |> each(print)'
printf '1\n2\n3\n4\n' | genia -c 'stdin |> lines |> scan((state, x) -> [state + x, state + x], 0) |> collect'
printf 'a b c d 5 x\n1 2 3 4 6 y\nshort\n' | genia -c 'stdin |> lines |> rules((r, _) -> split_whitespace(r) |> nth(4) |> parse_int |> flat_map_some(rule_emit)) |> collect |> sum'
printf '1\n2\n3\n' | genia -c 'stdin |> lines |> map(parse_int) |> keep_some |> collect |> trace("after parse") |> sum'
```

- use `-p` for stage expressions that still produce a flow
- use `-c` or a script when you want a final collected value such as `sum`

## CLI behavior contract

- mode selection:
  - `genia serve path/to/file.genia` -> Experimental Python-host-only server mode
  - `genia path/to/file.genia [args ...]` -> file mode
  - `genia -c 'source' [args ...]` -> command mode
  - `genia -p 'stage_expr' [args ...]` -> pipe mode
  - `genia` -> REPL mode
  - `genia test path/to/test_file.genia` -> minimal native test runner entry point (Experimental, Python reference host)
  - `genia --test path/to/test_file.genia` -> legacy native test mode (Experimental, Python reference host)
  - native tests may be authored with legacy `test(name, body)` or as `@test "description"` annotated zero-argument functions; annotated tests are discovered only in native test mode

### Choose `-p` vs `-c`

| Goal | Use | Why |
| --- | --- | --- |
| Stream stdin rows through Flow stages and perform side effects | `-p` | `-p` injects `stdin |> lines` and final `run` |
| Produce a final value (for example `count`, `sum`, map/list result) | `-c` or file mode | you control full program shape and final materialization |
| Reuse file-based program logic with `main(argv())` dispatch | file mode | file mode supports trailing args and runtime `main` convention |
| Quick one-off expression/program from shell | `-c` | inline source without creating a file |

- mode boundaries:
  - serve mode evaluates exactly one entry file without `main` dispatch and activates only valid entry-file server descriptors
  - file/command mode evaluate source, then dispatch `main(argv())` if `main/1` exists, else `main()` if `main/0` exists, else preserve the evaluated result
  - pipe mode never dispatches `main`; it runs the stage expression over `stdin |> lines`, then consumes the final Flow automatically
  - pipe mode rejects explicit `stdin` and explicit `run` in unbound stage usage
- args and errors:
  - trailing CLI args are available through `argv()` in file/command/pipe modes
  - option-like trailing args are preserved as plain strings (for example `--pretty`); an explicit `--` is not injected into `argv()` unless the user actually passed it
  - when no `-c` or `-p` mode is selected, the first non-mode argument must be a file path
  - use `--` to stop option parsing when a literal arg/path starts with `-`

## Canonical CLI tasks

```bash
# 1) line filtering
printf 'ok\nerror one\nwarn\nerror two\n' | genia -p 'filter((l) -> contains(l, "error")) |> each(print)'

# 2) trimming blank lines
printf '  alpha  \n\n beta\n' | genia -p 'map(trim) |> filter((line) -> line != "") |> each(print)'

# 3) extracting a field
printf 'a b c d five\n1 2 3 4 six\n' | genia -p 'map(split_whitespace) |> map((r) -> nth(4, r)) |> keep_some |> each(print)'

# 4) parse/filter/sum pipeline
printf 'a b c d 5 x\n1 2 3 4 6 y\nshort\n' | genia -c 'stdin |> lines |> rules((r, _) -> split_whitespace(r) |> nth(4) |> parse_int |> flat_map_some(rule_emit)) |> collect |> sum'
```

```bash
# 5) command mode with main(argv()) dispatch
genia -c 'main(args) = args' --pretty input.txt
```

```genia
# 5b) file mode with main(argv()) dispatch
main(args) = args
```

```bash
genia script.genia --pretty input.txt
```

Run the ants demos:

```bash
python3 -m genia.interpreter examples/ants.genia --seed 7
python3 -m genia.interpreter examples/ants_terminal.genia --ants 10 --steps 120 --delay 80 --seed 7
python3 -m genia.interpreter examples/ants_terminal.genia --mode actor --ants 10 --steps 120 --delay 80 --seed 7
python3 -m genia.interpreter examples/ants_actor.genia --seed 7
python3 -m genia.interpreter examples/ants_web.genia --port 8082
```

Run the HTTP service demo:

```bash
python3 -m genia.interpreter examples/http_service.genia --port 8080
```

The demo serves:

- `GET /health` -> plain-text `ok`
- `GET /info` -> JSON service metadata

The ants demos accept explicit seeds for reproducible runs. `examples/ants.genia` is the canonical pure simulation teaching surface: it threads RNG state through an explicit world value, advances with `step(world) -> world2`, and demonstrates nest/home regions, food pickup and return, pheromone deposit/evaporation, and weighted direction-aware movement. `examples/ants_terminal.genia` is the text developer UI for that model: it shows ants, nest, food, pheromone heat, run stats, and a legend, with CLI controls `--seed`, `--ants`, `--steps`, `--delay`, `--size`, and `--mode pure|actor`. Same seed plus same config gives the same progression for a given mode. It is still a blocking text demo built on `clear_screen`, `move_cursor`, `render_grid`, `sleep`, and `cli_parse`; it does not use `stdin_keys` and has no pause/step key controls. `examples/ants_actor.genia` runs the same colony rules using actor-based concurrency: a coordinator actor owns the world state while ant workers request sense data and submit move intents via `actor_call`. That actor mode is an optional coordination comparison, not the first simulation model.

`examples/ants_web.genia` is a browser viewer over that same simulation, served through the current minimal HTTP helper. Run it with `python3 -m genia.interpreter examples/ants_web.genia --port 8082` and open `http://127.0.0.1:8082/`. It serves `GET /`, `/app.js`, `/style.css`, and `/state`, plus `POST /reset` and `/step`. The browser renders JSON snapshots with Canvas and implements run/pause by repeatedly calling `/step`; this is not a browser-native Genia runtime, a playground runtime, WebSockets, or SSE.

`web.with_headers(headers, response)` (**Python-host-only**, Partial) returns a new response with lowercase merged header names. Supplied headers win case-insensitive collisions; status, body, additional response entries, and all inputs are preserved. It remains the single response-header composition helper and adds no new `json`/`text` arities.

`web.cors(policy, handler)` (**Python-host-only**, Partial) is the single CORS handler wrapper. Its closed policy optionally configures `origin`, `methods`, and `headers`; it answers true browser preflight requests with a bodyless `204`, delegates incomplete `OPTIONS` requests, and decorates ordinary responses through `with_headers`. `examples/http_service.genia` demonstrates the wrapper without manual CORS headers in route handlers.

## Run the Validated Pipeline Demo (Experimental)

`examples/validated_pipeline_demo.genia` is the experimental first demo milestone for Genia's Outcome-aware validated data pipeline direction.

```bash
python3 -m genia.interpreter examples/validated_pipeline_demo.genia
```

The demo reads `examples/data/validated_pipeline_demo.jsonl`, parses each JSONL line using `parse_jsonl_record`, validates each parsed record using `validate_each`, `validate_record`, `validate_required`, and `validate_field`, then collects results with `collect_validated` into `{clean: [...], diagnostics: [...]}`. Clean records and recoverable diagnostics are returned with exit code 0.

This is a file-mode demo covered by shared CLI spec `spec/cli/validated-data-pipeline-demo.yaml`. It demonstrates the intended Outcome-aware validated data pipeline direction using only existing helper/runtime semantics. It does not add new syntax, Sheets, lifecycle, actors, browser work, or a general ETL framework.

## Build a Game in Genia

`examples/zip_json_puzzle.genia` shows how to build a small puzzle game around Genia’s JSON, ZIP, and pipeline helpers.

The game reads a puzzle archive, lets the player provide a transformation pipeline, and validates the transformed JSON against the expected result stored in the puzzle metadata.

Run the briefing for a puzzle zip:

```bash
python3 -m genia.interpreter examples/zip_json_puzzle.genia puzzle.zip
```

Play it with a pipeline:

```bash
python3 -m genia.interpreter examples/zip_json_puzzle.genia puzzle.zip --pipeline 'pick:rows,field:label,trim_each,drop_empty,upper_each'
```

Trace each stage and write a result archive:

```bash
python3 -m genia.interpreter examples/zip_json_puzzle.genia puzzle.zip --pipeline 'pick:rows,field:label,trim_each,drop_empty,upper_each' --trace --out solved.zip
```

The example uses:

- `zip_read` to load `puzzle.json` and the input payload from the archive
- `json_parse` / `json_stringify` to move between zip bytes and puzzle data
- named stage application to build a player-defined pipeline
- `trace` to debug puzzle loading and each pipeline stage
- `zip_write` to emit `summary.txt`, `actual.json`, and `expected.json` when `--out` is provided

Puzzle format and stage vocabulary are documented in `examples/zip_json_puzzle.md`.


## Requirements

- Python 3.10 or newer (see [pyproject.toml](https://github.com/m0smith/genia-2026/blob/main/pyproject.toml))

Genia supports the stable CPython releases from Python 3.10 through 3.15.
Python 3.10 reached upstream end of life in October 2026; Genia still tests and
supports it until a separate decision drops it. Otherwise Genia follows the
upstream CPython support lifecycle. Routine push and pull-request CI uses the latest
stable Python, currently Python 3.15, for fast feedback. A separate nightly and
manually dispatchable regression workflow validates the full supported-Python
matrix. Python 3.16 is tracked there experimentally on an allowed-to-fail
(`continue-on-error`) basis until it becomes stable.

The regression workflow also runs slow unit, spec, and demo coverage plus the
authoritative full Python subprocess-protocol parity proof on canonical Python
3.15. Keeping the deepest behavioral proof on one canonical interpreter avoids
pointlessly multiplying it across the compatibility matrix while preserving the
complete proof outside the routine development loop.

Run tests:

```bash
uv run pytest -n auto -q
```

Test suite note:

- `tests/cases/` holds reusable black-box language-semantic cases
- native tests complement pytest and shared semantic specs; they do not replace pytest or shared semantic specs
- repository policy: Genia-first placement for new and materially changed unit and integration tests; document host-test exceptions and preserve shared conformance authority (see `AGENTS.md` and `docs/process/04-test.md`)
- native test support is Experimental and Python reference host only in this phase
- Genia-native tests belong to Genia-facing behavior that can be expressed and verified in Genia source, such as Outcome helpers, validation helpers, visible Flow/Seq behavior, implemented Sheet helper behavior, and user-facing examples
- pytest files keep host/runtime-substrate coverage that is still specific to the Python reference host, including parser, lexer, AST, Core IR, host adapter, CLI harness, spec runner, native-test stack internals, and Python-specific normalization or exception behavior
- shared semantic specs remain authoritative for covered portable observable behavior across eval, CLI, flow, error, parse, and IR; native tests may complement that coverage but must not replace it
- `tests/native/outcome_rendering.genia` provides selected Genia-native coverage for current Outcome constructor, representation, predicate, and structured absence inspection behavior through `genia test` (Python reference host only)
- `tests/native/sheet_helper_behavior.genia` provides selected Genia-native coverage for current Sheet helper behavior through `genia test` (Python reference host only)

## Documentation

Published documentation is deployed with GitHub Pages from the `main` branch at:

- `https://m0smith.github.io/genia-2026/`

The published site includes the repo homepage, current state/rules/runtime references, the cheatsheets, host-interop docs, and core reference material from this repository.

To preview locally:

```bash
uv sync --dev
uv run python tools/stage_docs_for_mkdocs.py
uv run mkdocs serve --strict
```

To validate the published-learning-doc surfaces locally:

```bash
uv run pytest -q tests/test_cheatsheet_*.py tests/test_sicp_code_blocks.py tests/test_book_chapter_status_sections.py
uv run mkdocs build --strict
```

The MkDocs build uses a temporary staged docs tree so the repo’s source-of-truth markdown can stay where it already lives.

## License

Original Genia code and documentation are licensed under the [Apache License 2.0](https://github.com/m0smith/genia-2026/blob/main/LICENSE).

Third-party material remains subject to its own license and attribution requirements and must be identified separately. In particular, text or closely adapted instructional material from the [open-access edition of *Structure and Interpretation of Computer Programs*](https://mitpress.mit.edu/9780262011532/structure-and-interpretation-of-computer-programs/) is not relicensed under Apache-2.0; such material must retain its applicable CC BY-SA attribution and ShareAlike terms. The current repository does not contain a `docs/sicp` content tree.

LLM instruction sync note:

- shared cross-tool LLM guidance lives in `docs/ai/LLM_CONTRACT.md`
- tool-specific instruction files should stay thin and point back to `GENIA_STATE.md`, `GENIA_RULES.md`, and `AGENTS.md`
- CI validates that these instruction files stay synchronized

## Core IR Layer

Genia lowers parsed source into a small host-neutral Core IR before evaluation.

This IR is meant to be:

- simple enough for future hosts to consume
- explicit about semantic structure
- separate from execution strategy

The frozen minimal portable Core IR node/pattern families are documented in `docs/architecture/core-ir-portability.md`.

Small schematic example:

```text
source: 3 |> inc |> double
ast:    Binary(Binary(Number(3), PIPE_FWD, Var("inc")), PIPE_FWD, Var("double"))
ir:     IrPipeline(source=IrLiteral(3), stages=[IrVar("inc"), IrVar("double")])
```

Option constructors are also explicit in the lowered IR:

```text
some(1)                  -> IrOptionSome(IrLiteral(1))
none("parse-error", ctx) -> IrOptionNone(IrLiteral("parse-error"), <lowered ctx>)
```

The current Python host may still apply small post-lowering optimizations such as `IrListTraversalLoop`, but those optimized nodes are not the minimal portability contract.

Boundary validation note:

- lowered programs are validated against the minimal portable Core IR contract before host-local optimization in the current Python reference host
- shared IR semantic-spec cases validate that lowering contract in the current Python reference host

## Multi-Host Direction

Python is the full-language reference host. `m0smith/genia-cpp` (R24) is a second
production host implementing the complete, deliberately bounded R27 capability floor
— see its `README.md`/`AGENTS.md` for the exact current boundary.

The repo now also includes shared portability scaffolding for future hosts, plus a
generic multi-host conformance runner (R16 E16-1 through E16-7, issues #758-#764;
see `GENIA_STATE.md` §0):

- host interop contract docs: `docs/host-interop/`
- Core IR portability note: `docs/architecture/core-ir-portability.md`
- shared spec suite + manifest: `spec/`
- host layout/migration notes: `hosts/`
- `tools/spec_runner --host '<command>'`: runs applicable shared spec cases through a
  versioned subprocess protocol, with capability advertisement, revision pinning, and
  deterministic per-host evidence reporting. Proven against the Python reference host
  and [`m0smith/genia-cpp`](https://github.com/m0smith/genia-cpp), which is a real
  second production host for the evidence-backed R24 subset.
- `tools/spec_runner/host_parity_gate.py` plus `spec/known_host_gaps.json`: the
  enforced host-parity CI gate. It compares Python and C++ evidence documents at
  the optional-capability granularity and fails on any undocumented or stale
  gap. Each temporary gap must include an issue reference, affected host,
  affected tests or spec area, and removal condition; see
  `docs/architecture/development-container.md`'s "Host parity gate" section to
  run it locally, and `.github/workflows/host-parity.yml` for the CI job.

Alignment rule:

- future hosts may differ internally
- they must preserve shared semantics, Core IR lowering meaning, and shared CLI/runtime behavior
- Core IR plus the shared spec infrastructure are the intended portability/alignment mechanisms
- planned hosts are not treated as implemented until code, tests, and capability status exist

Current host status:

| Host | Status |
| --- | --- |
| Python | Implemented reference host |
| C++ | R27-complete production host ([`m0smith/genia-cpp`](https://github.com/m0smith/genia-cpp)): bounded R24 floor plus portable Ref/Cell/local Process (R25), scripted REPL (R26-1), Bytes/UTF-8 plus strict JSON (R26-2), and Flow phase 1 plus `genia -p` pipe mode (R27, 53 gated shared cases), with `793 total / 257 pass / 536 unsupported` and zero failure-class outcomes; HTTP serving and outbound HTTP deferred; not Python feature parity |
| Node.js / Java / Rust / Go | Planned only |

For formal status term definitions see `docs/host-interop/HOST_INTEROP.md` §Status Terms.

Current shared spec status:

- implemented shared case files currently exist under `spec/eval/`, `spec/ir/`, `spec/cli/`, `spec/flow/`, `spec/error/`, and `spec/parse/`
- flow shared coverage is partial and limited to first-wave cases proving lazy pull-based observable behavior through early termination, single-use enforcement, deterministic outputs, `evolve(init, f)` progression, `refine(..steps)`, `rules(..fns)`, `step_*` / `rule_*` equivalence, `rules()` identity, focused Flow `map` / `filter` / `scan` behavior, selected Seq-compatible terminal behavior including `reduce` accumulation over Flow, and a resource lifecycle case (`seq-finalization-drop-take`) proving Flow-aware `drop |> take |> collect` composition with bounded pulling and correct output
- error shared coverage is initial only; current cases assert `stdout: ""`, exact `stderr`, and `exit_code: 1`
- parse shared coverage is initial only; current cases cover stable, already-implemented syntax forms
- the shared runner is implemented, and its current executable shared case coverage is eval, ir, cli, first-wave flow, initial error, and initial parse

## Browser playground architecture

Browser playground architecture docs are now scaffolded under:

- docs/browser/README.md
- docs/browser/PLAYGROUND_ARCHITECTURE.md
- docs/browser/RUNTIME_ADAPTER_CONTRACT.md

Truthful status:

- implemented now: documentation and architecture/contract scaffolding only
- planned V1 runtime path: browser UI backed by the current Python reference host on a backend service
- planned later: browser-native runtime via a JavaScript host or Rust/WASM host behind the same runtime adapter boundary

Related shared portability docs:

- docs/host-interop/capabilities.md
- docs/host-interop/HOST_INTEROP.md
- docs/host-interop/HOST_PORTING_GUIDE.md
- docs/host-interop/HOST_CAPABILITY_MATRIX.md
- docs/architecture/core-ir-portability.md
- spec/README.md
- spec/manifest.json
- tools/spec_runner/README.md

## Language snapshot (implemented)

### Runtime value categories

- Core values: Number, Symbol, String, Boolean, Pair, `none` / `none(reason)` / `none(reason, context)` / `some(value)`, List, Map
  - `none` is shorthand for `none("nil")`
  - legacy surface `nil` also normalizes to `none("nil")`
- Function / module values: Function, Module
- Callable behaviors:
  - functions/lambdas are callable values
  - maps are callable lookup values
  - strings can act as callable map projectors
  - named reusable patterns are Experimental callable Template values: one-argument Outcome matchers that may be stored, passed, returned, imported, called directly, and composed
  - refinement/open structural Templates are Experimental: `refinement_match(predicate, value)` lifts boolean constraints, and `open_shape_match({field: Template}, value)` requires listed fields while preserving extra fields and the original map
  - exact/closed structural Templates are Experimental: `exact_shape_match({field: Template}, value)` requires an equal ordinary-map key set, preserves the original map, and distinguishes missing from extra fields without nominal Struct values
  - carrier representations are Experimental ordered value facets: `represent(facet, value)` constructs one layer, `representation_match(facet, value)` observes one requested outer layer as an Outcome, and `strip_representation(facet, value)` explicitly removes one matching outer layer
  - representation-aware patterns reuse named Templates, for example `pattern Json(value) = representation_match("json", value)` followed by `Json(inner)`; no JSON decoder, structural declaration syntax, secret policy, parser syntax, or Core IR node is added by this slice
  - ordinary calls, collections, pipelines, Seq, Flow, and Sheet cells transport represented values unchanged; derived results receive no facet implicitly, and generic display/debug output is the opaque `<represented>`
  - Runtime capability values:
    - ordinary provenance-owned document chunking (`chunk/2`, Experimental R12 E12-1; local portable value/callable/Outcome behavior with no provider capability)
    - explicitly injected embed provider and returned callable embedder (`embed/4`, Experimental R12 E12-2; explicit chunk/query variants, exact identity, finite vector/dimension/space validation, one deterministic offline attempt, and no ambient capability)
    - explicitly injected index provider and returned callable indexer (`index/4`, Experimental R12 E12-3; nonempty compatible embedded corpus, validation before one authorized offline attempt, and opaque non-serializable `<index-handle>` result)
    - explicitly paired retrieval provider and returned callable retriever (`retrieve/4`, Experimental R12 E12-4; explicit query embedding and `k`, identity/space/dimension guards before one authorized offline attempt, ordered exact indexed evidence, and exact no-results absence)
    - explicitly injected rerank provider and returned callable reranker (`rerank/4`, Experimental R12 E12-5; empty zero-attempt short path, one authorized offline attempt otherwise, finite score replacement, and exact duplicate-aware evidence/provenance multiset preservation)
    - application-owned grounded context/answer composition (Experimental R12 E12-6; exact evidence preservation, ordered first-occurrence exact-source deduplication, successful-R11-Outcome gate, and one supplied unchanged model call with no new public builtin/provider boundary)
    - cross-mode grounded hardening and proving case (Experimental R12 E12-7; concern-specific R10 authorities, bounded demand, recursive non-leakage, existing parse/Core IR forms, and explicit validated composition through unchanged R11 `model/4`; no new semantics)
    - runnable release examples and implemented-truth synchronization (Experimental R12 E12-8; documentation verification only) plus E12-9 release truth audit/distillation; R12 is release-complete without runtime changes
    - explicit immutable configuration provider (`<config-provider>`, Experimental)
    - explicitly injected model provider and returned callable model (`model/4`, Experimental R11 E11-1 through E11-8; R11 is release-complete, conversation and validated-pipeline proofs remain application code over existing composition, E11-7 adds documentation/example verification only, and E11-8 adds audit/distillation only)
  - `stdout`
  - `stderr`
  - MetaEnv
  - Flow (runtime Phase 1 is implemented)
  - Ref
  - Process handle
  - Bytes wrapper
  - Zip entry wrapper

Current consistency note:

- absence semantics are now unified around `some(value)` and structured `none(reason, meta?)`
- plain `none` and legacy `nil` both evaluate to `none("nil")`
- canonical access/search APIs use the absence family directly:
  - `get`
  - `first`
  - `last`
  - `nth`
  - string `find`
  - list predicate-search helper `find_opt`
  - `parse_int`
- lookup surfaces such as `map_get`, callable map/string lookup, dot access, and `cli_option` now also return structured `none(...)` on missing results
- compatibility aliases retained:
  - `get?`
  - `first_opt`
  - `nth_opt`
- preferred modern absence style in new code:
  - `get`, `first`, `last`, `nth`, string `find`, `find_opt`
- pipelines short-circuit on `none(...)` and automatically lift ordinary stages over `some(x)`; lifted non-Option results are wrapped back into `some(...)`; Option stage results (`some(...)` / `none(...)`) are preserved as-is
- direct calls still receive explicit `some(...)` values unchanged; automatic lifting is pipeline-only
- helpers such as `map_some`, `flat_map_some`, `then_get`, `then_first`, `then_nth`, and `then_find` remain useful for explicit Option values and higher-order code
- public String, Map, Ref, Process, and sink helper names are prelude-backed wrappers over host-backed runtime primitives
- the public Option helper surface remains help-visible through prelude/autoload metadata, while canonical `some(...)` / `none(...)` constructor forms also lower explicitly in Core IR
- public Flow helper names such as `lines`, `evolve` (experimental), `rules`, `each`, `collect`, and `run` are also prelude-backed; the host keeps the lazy Flow kernel while `rules` orchestration/defaulting live in prelude
- `_seq_transform(initial_state, step, source)` is an internal kernel primitive for shared list/Flow transformation mechanics; it preserves source kind, is not an ordinary user-callable Genia name, and does not create a public `Seq` value/type/helper
- Flow reuse and invalid flow-source failures are surfaced as clear Genia-facing runtime errors rather than raw Python iterator errors
- `help()` points users toward the public stdlib surface; registered public
  Python-host callables expose canonical documentation metadata while internal
  bridges remain excluded
- REPL/debug output now renders structured absence with visible context metadata, for example `none("missing-key", {key: "name"})`
- `display(value)` and `debug_repr(value)` are the first public rendering/Representation System entry points: they return display/debug strings without writing output, render Outcome values directly including `none(...)`, and remain separate from carrier representations
- representation does not change value identity; value templates describe or constrain values, while representation formats describe output strings
- `format(template_or_format, values)` is a public prelude-backed string helper: it returns a string, writes nothing, does not mutate inputs, uses `display(value)` for ordinary replacements, supports debug placeholders `{name:?}` / `{0:?}` using `debug_repr(value)`, supports `{name}`, `{0}`, `{{`, `}}`, field-path placeholders `{user.name}` / `{user.address.city}` for dot-separated nested map lookup (Experimental, #290), and a limited set of field format specs (Experimental, #169: alignment `<N`/`>N`/`^N`, precision `.N`, zero-pad `0N`, comma-group `,`); its first argument is a raw string template or a `Format` value
- `Format(template)` constructs an untagged first-class representation value from a string template (Experimental, #168); `format(Format("{a}"), values)` is equivalent to `format("{a}", values)`
- `Format(template, tag)` constructs a tagged first-class representation value; `tag` must be a non-empty string; the tag is metadata only and does not affect rendering or display/debug output (Experimental, #292)
- `format_template(fmt)` returns the source template string from a first-class `Format` value (Experimental, #294); `display(Format(...))` and `debug_repr(Format(...))` remain opaque as `<format>`; non-Format input fails with a deterministic `TypeError`
- `format_tag(fmt)` returns `some(tag)` for a tagged `Format` value or `none("missing-format-tag")` for an untagged `Format` value (Experimental, #292)
- `format_compose(parts)` creates a composed `Format` value from an ordered list of raw string templates and `Format` values; rendering concatenates each piece rendered with the same values map; all placeholders share one input namespace; composition is pure with no parser syntax or Value Template behavior (Experimental, #293)
- `some(pattern)`, `none(reason)`, and `none(reason, context)` are supported in pattern matching for Option values
- new `?`-suffixed APIs are boolean-returning; `get?` remains the current compatibility exception and `get` is the preferred maybe-aware lookup name
- Flow, MetaEnv, Ref, and Process handles are runtime values, but they are not plain data in the same sense as numbers/lists/maps

### Programs as Data

Genia has a minimal `quote(expr)` special form for syntax-as-data.

```genia
quote(x)
quote([a, b, c])
quote(1 + 2)
```

- `quote(x)` returns a symbol distinct from the string `"x"`
- `quote([a, b, c])` returns a pair chain of symbols ending in `nil`
- `quote(1 + 2)` returns `(app + 1 2)`, not `3`
- quoted source applications use `(app operator operand1 operand2 ...)`
- there is no `'x` shorthand in this phase

### Pairs and Lists

Genia also has immutable pairs for pair-based structural data.

```genia
cons(1, 2)
cons(1, cons(2, nil))
```

- `car` and `cdr` access pair fields
- `pair?(x)` checks for pairs
- `null?(x)` checks for `nil`
- pair-built lists end in `nil`
- ordinary list literals remain separate list values in this phase

### Functions and lambdas

```genia
square(x) = x * x
inc = (x) -> x + 1
list = (..xs) -> xs
```

- functions are dispatched by name + arity shape (fixed arity preferred over varargs)
- varargs supported in named functions and lambdas via `..rest`
- lambda parameter position supports existing Genia patterns as a single-arm match, including list, map, tuple, option, wildcard, binding, rest, duplicate-binding, and glob patterns
- multi-arm lambdas are not implemented
- `delay(expr)` creates a delayed promise value; `force(x)` forces promises and returns non-promises unchanged
- `quasiquote(expr)` constructs quoted data with selective evaluation via `unquote(...)`
  - `unquote_splicing(...)` is supported in quasiquoted list contexts
- quoted/quasiquoted data can now be inspected with the syntax helper prelude
  - `self_evaluating?`, `symbol_expr?`, `quoted_expr?`, `assignment_expr?`, `lambda_expr?`, `application_expr?`, `block_expr?`, `match_expr?`
  - selectors include `text_of_quotation`, `assignment_name`, `assignment_value`, `lambda_params`, `lambda_body`, `operator`, `operands`, `block_expressions`, `match_branches`, `branch_pattern`, `branch_has_guard?`, `branch_guard`, `branch_body`
  - parser/quote substrate stays host-backed, while most user-facing structural selectors now live in `src/genia/std/prelude/syntax.genia`
- Genia also now includes a minimal phase-1 metacircular evaluator over quoted expressions
  - environment helpers: `empty_env`, `lookup`, `define`, `set`, `extend`
  - evaluator entry: `eval(expr, env)`
  - `apply(proc, args)` still applies ordinary callables and now also applies metacircular compound procedures and metacircular matcher procedures
  - metacircular env/runtime substrate stays host-backed, while dispatch/helper glue live in `src/genia/std/prelude/eval.genia`
- named functions may include optional docstring metadata:
  - example:
    ```genia
    inc(x) = """
    # inc

    Increment by one.
    """ x + 1
    ```
  - `help(name)` renders docstrings with lightweight Markdown-aware formatting
  - official style guide: `docs/style/doc-style.md`
- closures are supported
- `name = expr` also works as lexical assignment in blocks
  - it rebinds the nearest existing lexical name when present
  - otherwise it defines a name in the current scope
  - function parameters are assignable
  - assignment targets are identifier tokens; historical ordinary `=` dotted names remain literal bindings, not property writes
- calls in tail position are guaranteed to run in constant stack space
- promises are separate from Flow
  - promises are memoized delayed ordinary values
  - Flow remains the single-use pipeline/runtime stream model
- stdlib streams are implemented on top of pairs + promises
  - `stream_cons`, `stream_head`, `stream_tail`, `stream_map`, `stream_take`, `stream_filter`
  - streams are pure delayed data and remain separate from Flow

### Pattern matching

```genia
head(xs) =
  [x, .._] -> x
```

Supported pattern forms:

- literals (`0`, `"ok"`, `true`, legacy `nil`)
- option patterns (`none`, `some(pattern)`)
- glob string patterns (`glob"..."`) for whole-string string matching
- variable bindings
- wildcard `_`
- tuple patterns (`(a, b)`)
- list patterns (`[x, ..rest]`)
- map patterns (`{name}`, `{name: n}`, `{"name": n}`; partial by default)
- map pattern shorthand is identifier-only (`{"name"}` shorthand is invalid; use `{"name": n}`)
- guards (`pattern ? condition -> result`)
- duplicate bindings (`[x, x]` only matches equal values)
- named reusable patterns (`pattern Name(value) = body` and `Name(inner_pattern)`) — Experimental

Pattern forms are accepted in named function clauses, case expressions, and lambda parameter position. Lambdas remain single-arm.

A named reusable pattern is also a first-class Template value. Direct calls return its `some(...)`, `none(...)`, or `err(...)` unchanged; `@?` and `@!` retain the original subject on success. Templates do not add a nominal type or separate namespace.

Refinement, open structural, and exact structural Templates reuse that same protocol. Wrap `refinement_match`, `open_shape_match`, or `exact_shape_match` in an existing `pattern` declaration. Open shapes accept extras; exact shapes require an equal key set. Both preserve the original ordinary map. Structural declaration syntax, positional/labeled shapes, and nominal Structs remain unavailable.

`refinement(predicate)`, `open_shape(fields)`, and `exact_shape(fields)` (**Experimental**, R15 E15-1, issue #728) are curried builders that return a Template directly, with the same behavior as the corresponding `*_match` helper. Templates built this way, and Templates returned by `json_schema`, carry an inert, host-independent description that `template_description(template)` returns as `some(description)`; every other Template (arbitrary callables and named patterns) remains fully callable but returns `none("opaque-template")`. Descriptions never affect callability, identity, matching, or `@?`/`@!`/`&` semantics, and construction/inspection perform no effects.

`default_field(default, template)` (**Experimental**, R15 E15-2, issue #729) wraps a field Template with an explicit missing-only default for use inside `open_shape`/`exact_shape`: a present field is always validated by `template` and never falls back to `default`, while a missing field validates `default` itself before inserting it. A shape with no applied defaults returns the exact original subject; one with applied defaults returns a new map extending it. Explicit normalization needs no new builtin — `record |> normalize_fn |> Shape` is already ordinary pipeline composition.

`accumulate(template, value)` (**Experimental**, R15 E15-3, issue #730) validates `value` against an inspectable Template, collecting every independent field/index failure instead of short-circuiting on the first one. It recurses depth-first into nested `open_shape`/`exact_shape` structure (a bare `refinement` or other inspectable Template is one leaf check); each diagnostic is `{path, kind, reason}` with `path` built only from the Template's own specification and `reason` never carrying the underlying Outcome's context, so protected/represented payloads can never leak through. Zero diagnostics returns the real Template's own success value; otherwise it returns `err(quote(accumulated-validation-failed), {diagnostics})`. `accumulate` changes no pattern-dispatch, `@?`/`@!`/`&`, or Template direct-call semantics, and touches no Flow/Seq state itself.

`template_schema(template)` (**Experimental**, R15 E15-4, issue #731) is the bounded reverse of `json_schema`: pure inspection over `template_description` data that never invokes `template` or executes a refinement predicate. A `json_schema`-compiled Template's own description, and any `open_shape`/`exact_shape` whose fields all recursively convert, generate a faithful schema; an opaque Template, a bare `refinement` field (no derivable type), or a `default_field` (JSON Schema `default` is an annotation, not an insertion transform) fail deterministically as `err(quote(unsupported-template), {path, kind})` rather than approximating.

`alternatives(discriminator, branches)` (**Experimental**, R15 E15-5, issue #732) selects exactly one branch by reading an explicit string discriminator field, then validates only that branch against the full original value — ordinary map/value payloads only, never a nominal variant object. Missing/invalid/unknown discriminators produce deterministic `none(...)` diagnostics; a branch's own mismatch/error surfaces unchanged and no other branch is ever attempted. It composes with named patterns and `@?`/`@!`/`&` exactly like any other Template, is inspectable via `template_description`, recurses into `accumulate`, and is deterministically unsupported by `template_schema`. Only the structural-validation portion of issue #92 is absorbed here; nominal variant identity, constructors, sealed hierarchies, and exhaustiveness remain deferred.

`recursive_template(name, build_fn, max_depth)` (**Experimental**, R15 E15-6, issue #733) builds a self-recursive Template through one explicit named reference. `build_fn(ref)` runs once at construction; `ref(name)` returns a self-reference Template while any other requested name always fails deterministically. Depth is tracked per instance (never a shared/global registry) and capped by `max_depth` (at most 100), so a self-reference beyond the bound fails with `err("recursive-template-depth-exceeded", {limit})` rather than ever risking a host `RecursionError`. `accumulate` and `template_schema` treat it as one leaf check at every level — a documented boundary, not a gap — while direct-call validation still performs real bounded recursive traversal over ordinary tree-shaped data.

### Conditionals in Genia

- Genia does **not** use `if` or `switch`
- all conditional logic is expressed with function-based pattern matching
- pattern matching is the only branching mechanism

### Case placement rules

Case expressions are valid only:

- as a function body
- as the final expression in a block

### Lists and spread

```genia
[1, ..[2, 3], 4]
add(..[20, 22])
```

- list literal spread is implemented
- function call argument spread is implemented

### Map literals

```genia
person = { name: "Matthew", age: 42 }
point = { "x": 10, "y": 20 }
empty = {}
```

- identifier keys in literals are sugar for string keys
- trailing commas are supported
- duplicate keys are deterministic last-one-wins


### Modules (Phase 1)

```genia
import math
import math as m

[math.pi, m.inc(2)]
```

- `import mod` binds a module value to `mod`
- `import mod as alias` binds the same module value to `alias`
- module imports are cached by module name (`loaded_modules`) so duplicate imports are not re-evaluated
- Python host: module code does not see the entry program's own bindings, and a module read of an entry binding is the ordinary `Undefined name` error, apart from runtime-owned names the entry declares (written through to the runtime scope; see `GENIA_STATE.md` section 9)
- module exports are accessed with narrow dot access (`mod.name`)
- modules are immutable runtime namespace values (distinct from maps)

### Default-open ordinary functions (Python reference host, Model B Slice C)

```genia
fact(0) = 1
fact(n) = n * fact(n - 1)

fact(5)
```

- Ordinary `name(header) = body` declarations are open by default: identifier,
  pattern and `? guard` headers in one scope accumulate, in declaration order and
  also when noncontiguous, into one function group; no `open` keyword is needed
- a call runs the first clause whose pattern and guard match among the clauses of
  its arity (or the one eligible varargs shape); if none match it fails with
  `No matching case for function fact/1 with arguments [...]`
- clauses whose pattern and guard are equal up to variable names are duplicates and
  rejected when declared; declaring a name that is an alias of, or imported from,
  another binding's function is rejected with `function-declaration-not-owner`
- Python links completed exported ordinary functions with explicit `extend`/`use`;
  frozen selections retain closures and independent doc/meta/help channels.
  Selection rejects equal keys or conflicting fixed/varargs shapes across units,
  including explicit R20 views. No rename-on-use or import-driven activation.
- C++ supports the local fixed-arity absence-pattern subset above. The
  `default_open_functions` and `multi_file_eval` capabilities remain unsupported.
  Closed `f(...) =: body` groups execute on Python (capability `closed_functions`).

### Open functions (Experimental, R20)

```genia
open gcd(a, 0) = a
gcd(a, b) = gcd(b, a % b)

gcd(48, 18)
```

- `open name(<pattern>, ...) = body` declares a new open interface; repeated
  bare `name(<pattern>, ...) = body` clauses in the same module append to it
- a single clause whose body is a grouped `(pat) -> ... | (pat) -> ...` case
  dispatches identically to the repeated-statement spelling above
- another module can contribute clauses explicitly:
  ```genia
  # store_impl.genia
  import base
  extend base.get("db", db, key) = db_get(db, key)

  # consumer.genia
  import base
  import store_impl

  use get from base with store_impl
  ```
- plain `import store_impl` never changes what `base.get` resolves to —
  only the explicit `use ... from ... with ...` in a consuming module links
  selected contributions into one immutable view, local to that module
- calls in tail position out of an open clause (to itself, another open
  function, a linked view, or an ordinary function) are proper tail calls, so
  mutual recursion across them runs in constant stack space on the Python
  reference host
- interface documentation and metadata go on the `open` declaration with
  `@doc`/`@meta` (for example `@doc "Counts things."` before `open f(0) = ...`);
  repeated clauses, `extend`, and `use` cannot carry annotations, and a string
  after `=` is always the clause body
- see `docs/design/r20-open-functions-contract.md` and `GENIA_STATE.md`
  section 4.7 for the full semantics, diagnostics, and known limitations of
  this Experimental release

### Python host interop (Phase 1, allowlisted)

Genia currently reuses the existing module system for a minimal Python-host-only host bridge.
There is no new member-access syntax for this.

```genia
import python
import python.json as pyjson
```

- supported host modules in this phase:
  - `python`
  - `python.json`
- supported root exports:
  - `python.open`, `python.read`, `python.write`, `python.close`
  - `python.read_text`, `python.write_text`
  - `python.len`, `python.str`
- supported `python.json` exports, usually imported with `import python.json as pyjson`:
  - `pyjson.loads`, `pyjson.dumps`
- host imports are allowlisted; `import python.os` is rejected
- host functions participate in ordinary calls and Option-aware pipelines
- host `None` maps to Genia `none`
- host exceptions remain explicit errors rather than turning into success values

Working examples:

```genia
import python
"file.txt" |> python.open |> python.read
```

```genia
import python.json as pyjson
unwrap_or("fallback", "null" |> pyjson.loads)
```

```genia
import python
[1, 2, 3] |> python.len
```

Failure example:

```genia
import python.json as pyjson
"{" |> pyjson.loads
```

- raises `ValueError("python.json/loads invalid JSON: ...")`

### Named access

Dot is the canonical named-access separator:

```genia
person = { name: "Matthew", age: 42 }
[person.name, person.age, person.middle]
```

- `lhs.name` is the canonical narrow named-access form (bare identifier RHS only; not general field-path lookup)
- map named access returns the value when present
- missing map keys return `none("missing-key", {key: "middle"})`
- module named access returns exported bindings
- missing module exports raise a clear error
- legacy `lhs/name` slash access has been removed; use canonical dot access or maybe-aware lookup:

```genia
get("name", person)
```

### Pipeline operator (Phase 2)

```genia
[1, 2, 3] |> map(inc)
```

- `|>` now evaluates as an Option-aware pipeline stage operator
- AST lowering preserves pipelines explicitly in Core IR as `IrPipeline(source, stages)` rather than nested calls
- ordinary stage call shape is preserved:
  - `x |> f` calls `f(x)`
  - `x |> f(y)` calls `f(y, x)` (append piped value as final argument)
- left-associative chaining is supported (`a |> f |> g`)
- multiline formatting around `|>` is supported:
  ```genia
  value
    |> f
    |> g
  ```
- Option propagation is built into pipeline evaluation:
  - if a stage input is `none(...)`, remaining stages do not execute and the same `none(...)` is returned
  - if a stage input is `some(x)` and the stage is not explicitly Option-aware, the stage receives `x`
  - when that lifted stage returns a non-Option value `y`, the pipeline wraps it back into `some(y)`
  - when that lifted stage returns `some(...)` or `none(...)`, that Option result is preserved as-is
- pipeline-visible function modes are now interpreted as:
  - Value -> Value
  - Flow -> Flow
  - explicit Value <-> Flow bridge
- recovery/defaulting should wrap the whole pipeline result:
  - `unwrap_or("unknown", record |> get("user") |> get("name"))`
  - `unwrap_or(0, fields(row) |> nth(5) |> parse_int)`
- reducers stay explicit:
  - `sum` expects plain numbers, so filter/recover Option values before `collect |> sum`
- Flow is still explicit:
  - Flow values move through pipelines only when explicit bridge/stage functions such as `lines` and Flow-side `collect` / `run` are used
  - there is no implicit Value↔Flow conversion
  - Seq is the semantic abstraction for ordered value production.
    - List is the eager reusable Seq-compatible value.
    - Flow is the lazy single-use Seq-compatible value.
    - Iterator is a host implementation detail.
    - Seq is not a public runtime type, syntax form, helper, or Core IR node.
  - the host has an internal `_seq_transform` kernel primitive for shared list/Flow transformation mechanics; it preserves source kind, is reserved for trusted prelude/runtime code, and does not create a public Seq surface

### Flow runtime (Phase 1)

```genia
stdin |> lines |> take(2) |> each(print) |> run
```

- `stdin |> lines` creates a lazy, pull-based, single-use Flow
- Flow is a runtime value produced/consumed by flow builtins; it is not a separate syntax category
- public flow helpers from `src/genia/std/prelude/flow.genia`: `lines`, `evolve` (experimental), `tee`, `merge`, `zip`, `scan`, `keep_some`, `keep_some_else`, `rules`, `refine`, `each`, `collect`, `run`, `as_seq`, plus `rule_*` compatibility constructors and preferred `step_*` constructors
- `as_seq(value)` explicitly adapts a list or string into a Seq-compatible ordered source; lists are returned unchanged, strings are decomposed into one-character strings; strings remain atomic unless passed to `as_seq`
- the host Flow kernel stays intentionally small:
  - lazy pull/consume and single-use enforcement
  - source-bound stdin integration
  - sink/materialization boundaries
- reusable pipeline stages are ordinary functions of shape `(flow) -> flow`
- `evolve(init, f)` creates a lazy progression Flow that emits `init` first, then emits `f(previous_value)` as downstream pulls later items; bounded integer steps use a function such as `inc(n) -> n + 1` with `evolve(0, inc) |> take(n)`
- `tee(flow)` returns `[left_flow, right_flow]`; `merge(pair)` and `zip(pair)` consume that two-element list pair
- `keep_some_else(stage, dead_handler)` is an explicit dead-letter Flow stage for Option-returning item transforms:
  - `stage` receives the original raw item
  - `some(v)` continues on the main flow as `v`
  - `none(...)` drops that item from the main flow and calls `dead_handler(original_item)`
  - ordinary `|>` semantics stay unchanged outside this helper
- `keep_some(flow)` / `keep_some(stage, flow)` are the keep-only forms:
  - they unwrap `some(v)` to `v`
  - they drop `none(...)`
- `rules(..fns)` is a stateful rule-driven stage over any incoming Flow:
  - each rule runs as `(record, ctx)`
  - `ctx` starts as `{}` and persists across items
  - `rules()` is the identity stage
  - orchestration, defaulting, and most contract validation now live in prelude/Genia code
  - the host rules kernel consumes normalized rule output from prelude rather than providing user-visible defaults itself
- `take` stops upstream pulling as soon as the limit is satisfied
- `take` / `head` and quiet broken-pipe termination stop generator-backed upstream work promptly
- `each`, `collect`, and `run` accept Seq-compatible public values: list or Flow
- `each(fn, list)` and `each(fn, flow)` return lazy tap-style Flow stages; effects run only when the returned Flow is consumed
- `collect(list)` returns list data; `collect(flow)` materializes emitted Flow items into a reusable list
- `run(list)` traverses without printing and returns `nil`; `run(flow)` consumes the Flow to completion and returns `nil`
- `stdin()` remains separate and returns a cached list of full stdin lines for non-stream use
- `-p` / `--pipe` run a stage expression over `stdin |> lines`, then consume the final Flow automatically for ergonomic Unix pipeline use
- `-p` expects a stage expression only; omit explicit `stdin` and `run`
- no `pipe(...)` helper function exists in this phase

### Output sinks (Phase 1)

```genia
write(stdout, "a")
writeln(stderr, "oops")
flush(stdout)
```

- `stdout` and `stderr` are first-class host-backed sink values
- public helpers from `src/genia/std/prelude/io.genia`: `write`, `writeln`, `flush`
- `write(sink, value)` writes display-formatted output with no newline
- `writeln(sink, value)` writes display-formatted output with a trailing newline
- `flush(sink)` flushes a sink and returns `none("nil")`
- `print(...)` writes to `stdout`, and `log(...)` writes to `stderr`
- `display(value)` and `debug_repr(value)` return representation strings and do not write output
- `format(template_or_format, values)` returns a string built from named or positional placeholders and does not write output; ordinary placeholders use display rendering, exact `:?` placeholders use debug rendering; accepts a raw string or a `Format` value
- `input()` remains independent of `stdin`
- broken pipe on `stdout` output in Unix pipelines is treated as normal downstream termination
- flow-driven stdout writes use the same quiet broken-pipe path

### Concurrency and cells

Ref, Cell, and local Process observations are portable R25 capability
contracts. The Python reference host implements and passes their E25-0 shared
evidence; the bounded C++ host also implements and passes the applicable cases.
Actor remains Python-host-only and is excluded from R25.

```genia
counter = cell(0)
cell_send(counter, (n) -> n + 1)
cell_get(counter)
```

- public helpers from `src/genia/std/prelude/process.genia`: `spawn`, `send`, `process_alive?`, `process_failed?`, `process_error`
- `spawn(handler)` creates a host-thread worker with FIFO mailbox
- `send(process, message)` enqueues messages
- `process_alive?(process)` reports worker liveness
- processes are fail-stop: handler exceptions cache an error string, exit the worker, and cause future `send` calls to raise
- `process_failed?(process)` and `process_error(process)` inspect the failure state
- prelude provides `cell`, `cell_with_state`, `cell_send`, `cell_get`, `cell_state`, `cell_failed?`, `cell_error`, `restart_cell`, `cell_status`, `cell_alive?`
- cells are fail-stop:
  - failed updates preserve last successful state
  - failed cells cache an error string and reject future `cell_send` / `cell_get`
  - `restart_cell(cell, new_state)` clears failure and discards queued pre-restart updates in this phase

### Actors

```genia
handler(state, msg, _ctx) = ["ok", state + msg]
a = actor(0, handler)
actor_send(a, 5)
actor_send(a, 10)
actor_call(a, 3)
```

- `actor_call` with `["ok", new_state]` replies with `new_state` (`18` above)
- `actor_call` with `["reply", new_state, response]` replies with `response`
- `actor_call` with `["stop", reason, new_state]` replies with `none("actor-stopped")`
- public helpers from `src/genia/std/prelude/actor.genia`: `actor`, `actor_send`, `actor_call`, `actor_alive?`, `actor_stop`, `actor_restart`, `actor_state`, `actor_failed?`, `actor_error`, `actor_status`
- `actor(initial_state, handler)` creates a message-passing stateful actor backed by a cell
- handler shape: `handler(state, msg, ctx) -> ["ok", new_state]`, `["reply", new_state, response]`, or `["stop", reason, new_state]`
- `actor_send(actor, msg)` enqueues a message for asynchronous processing
- `actor_call(actor, msg)` sends a message and blocks until the handler replies
- `actor_alive?(actor)` reports worker liveness
- `actor_stop(actor)` gracefully stops the actor after draining the mailbox
- `actor_restart(actor, new_state)` restarts a failed or stopped actor with new state
- `actor_state(actor)` reads the current state; `actor_failed?`, `actor_error`, `actor_status` inspect health
- failure semantics are inherited from the backing cell (fail-stop)
- actors are public Python-host behavior in this phase, not a shared-host contract surface

## Builtins

### Document chunking with exact provenance (Experimental R12 E12-1)

`chunk(chunker, document)` validates one exact closed document, calls the
ordinary chunker exactly once with its text, validates the returned ordered
Unicode-code-point spans, and constructs exact source-bearing chunks from the
original document. Metadata must be an existing R9 `json`-represented object
and is preserved exactly. Valid zero results are `some([])`; malformed or
out-of-bounds spans return indexed `chunk-invalid`.

The chunker supplies only `{offset, length}` spans and cannot inject text,
source, document identity, or metadata. This Experimental E12-1 boundary is
local and portable; embedding, indexing, retrieval, reranking, providers,
grounding, model changes, and citation rendering are not implemented by it.

See [the active R12 release page](docs/releases/R12.md) for a runnable example.

### Unified corpus/query embedding fixture (Experimental R12 E12-2)

`embed(provider, config, credential, authority)` returns an ordinary callable
for exactly one explicit chunk or query variant. Successful results preserve the
exact input chunk/text and carry a nonempty finite vector, matching dimensions,
and the exact application-configured compatibility space. Query embedding never
fabricates chunk provenance.

The Python reference host implements one explicitly injected deterministic
offline fixture. Construction is inert; locally invalid input makes no attempt;
one valid invocation declassifies the R10 protected string credential just in
time through `quote(embed_call)` and makes one synchronous attempt with no
retry. The capability is opaque, non-ambient, and not source-constructible.
There is no network embed adapter, reranking, grounding,
implicit query embedding, persistence, or provider registry in E12-2.

See [the active R12 release page](docs/releases/R12.md) for its executable proof.

### Indexing capability and opaque handle (Experimental R12 E12-3)

`index(provider, config, credential, authority)` returns an ordinary callable
that accepts one nonempty list of exact embedded chunks. It validates every
chunk/vector and exact corpus dimensions/space before declassifying through
`quote(index_call)`, then makes one deterministic offline fixture attempt.

Success exposes only `some(<index-handle>)`. The host-produced handle is fixed-
rendering and cannot be source-constructed, inspected, compared, keyed, copied,
serialized, or persisted. The fixture retains a private compatibility identity
used by the separate E12-4 paired retrieval boundary; E12-3 itself adds no
retrieval attempt, vector database, network adapter, public index storage,
retry, or provider registry.

See [the active R12 release page](docs/releases/R12.md) for its executable proof.

### Retrieval capability and compatibility guards (Experimental R12 E12-4)

`retrieve(provider, config, credential, authority)` returns an ordinary callable
that accepts one opaque E12-3 index handle, one explicit E12-2 query embedding,
and `k` in `1..1000`. Before declassification it checks the paired private
capability identity, exact embedding space, and exact dimensions in that order.

One valid call declassifies through `quote(retrieve_call)` and makes one
deterministic offline fixture attempt. Nonempty success preserves provider
best-first order and returns at most `k` finite-scored exact indexed chunks;
empty success is `none("retrieval-no-results")`. The fixture adds no implicit
embedding, reranking, grounding, networking, persistence/vector database,
score normalization, retry, or provider registry.

See [the active R12 release page](docs/releases/R12.md) for its executable proof.

### Provider reranking and provenance integrity (Experimental R12 E12-5)

`rerank(provider, config, credential, authority)` returns an ordinary callable
accepting a nonempty query and exact retrieved evidence. Valid empty evidence
returns `some([])` without declassification or an attempt. Otherwise one valid
call declassifies through `quote(rerank_call)` and makes one deterministic
offline fixture attempt.

Success may reorder occurrences and replace scores with finite numbers only.
The exact duplicate-aware multiset of chunk text, source, and represented
metadata is preserved; providers cannot add, drop, duplicate, replace, or
mutate evidence. Pure local rerankers remain differently named ordinary
application/library functions. E12-5 adds no score normalization, grounding,
citation rendering, networking, persistence, retry, or provider registry.

See [the active R12 release page](docs/releases/R12.md) for its executable proof.

### Grounded context and answer composition (Experimental R12 E12-6)

The importable `examples/r12_grounded_context_answer.genia` module assembles
exact closed grounded contexts and answers over ordinary values. Context
assembly makes no provider/model attempt and preserves exact evidence order.
Answer assembly accepts only an existing R11 Outcome: `some(response)` supplies
the exact answer content, while `none(...)` and `err(...)` propagate unchanged.

Sources retain the first exact `{doc_id, offset, length}` occurrence in evidence
order. The module's generation wrapper invokes a supplied unchanged R11 model
callable once. This adds no public grounding builtin or provider boundary and
does not standardize citation labels, prose validation, numbering, or rendering.

See [the active R12 release page](docs/releases/R12.md) for its executable proof.

### Cross-mode grounded proving (Experimental R12 E12-7)

`examples/r12_cross_mode_grounded_proving.genia` explicitly composes existing
validation/diagnostics, chunking, corpus/query embedding, indexing, retrieval,
provider reranking, grounded context, and one unchanged R11 model call. The
deterministic Python fixture proof keeps each R10 concern authority separate,
checks bounded Flow demand and recursive non-leakage, and retains exact source
provenance in the final grounded answer.

E12-7 adds conformance evidence and application-owned composition only. It adds
no public helper, provider behavior, retry, network adapter, citation policy,
syntax, or Core IR node. See [the R12 release page](docs/releases/R12.md).

R12 E12-8 adds no runtime behavior. It synchronizes that release page and
focused executable documentation coverage with the implemented E12-1 through
E12-7 boundary. E12-9 also adds no runtime behavior; its truth audit makes R12
release-complete while the APIs remain Experimental, Python remains the only
implemented host, and shared/multi-host conformance remains Partial.

### AI model invocation, Flow conversation, and validated-pipeline proof (Experimental R11 E11-1 through E11-8)

`model(provider, config, credential, authority)` returns an ordinary callable
whose text or explicit R9-structured request produces an existing Outcome.
E11-1 through E11-4 validate closed ordinary message/request/response maps, declassify
the R10 protected string credential only at invocation, and make exactly one
synchronous provider attempt. Structured output uses existing `json_schema`,
`json_decode`, and an explicit callable Template; invalid decode/Template
Outcomes are preserved inside `model-structured-output-invalid` without repair
or retry.

The Python reference host supports the explicitly selected deterministic test
fixture and one explicitly constructed Google Gemini Developer API capability.
The Gemini adapter uses direct standard-library `v1beta models.generateContent`
REST with one configured-timeout attempt, no SDK, no redirect, and no retry.
Automated tests inject a fake transport and remain offline. Ordinary
CLI/file/import/test/serve execution has no ambient provider, credential, or
authority binding; general HTTP, provider discovery/fallback, streaming,
tools/agents, a conversation runtime, and retrieval are not implemented. E11-5
instead provides `examples/r11_flow_conversation.genia`, an application-defined
ordinary state machine consumed by existing list/Flow `scan`. It owns no input
source, memory, retry, or termination helper; stop and failed states are inert,
and only a successful `some(response)` appends an assistant message.
Shared eval, error, Flow, and CLI conformance cases can explicitly select the
private deterministic fixture; this does not add a user CLI flag or ambient
binding. Parse and Core IR coverage confirms `model/4` remains an ordinary call.

`examples/r11_validated_pipeline_proving_case.genia` is the focused E11-6
executable proof. Mixed JSONL records pass through existing parsing and
validation before an ordinary structured model stage; R9 represented results
and existing `collect_validated` produce clean values plus diagnostics. The
fixture remains offline and explicit, attempts at most once per valid record,
and adds no repair, retry, helper, or AI framework.

E11-7 adds no runtime behavior. It synchronizes the runnable public examples and
the implemented/portable/Python-host-only labels in [the R11 release page](docs/releases/R11.md).
E11-8 also adds no runtime behavior; its truth audit makes R11 release-complete
while the APIs remain Experimental, Python remains the only implemented host,
and shared/multi-host conformance remains Partial.

### Explicit configuration acquisition (Experimental)

R10 — Configuration & Secrets is release-complete through E10-8. Release completion means the approved acquisition/protection scope and its truth audit are complete; these APIs remain Experimental, shared conformance is Partial, and Python remains the only implemented host.

`config_provider(sources)` constructs an opaque immutable provider from an explicit highest-to-lowest source list. Literal, Python-host environment, and Python-host `.env` descriptors use quoted symbols, so no source-kind global names are added:

```genia
provider = config_provider([
  {kind: quote(values), values: {PORT: "9000"}},
  {kind: quote(environment)}
]) |> unwrap_or(none)

config_get(provider, "PORT")
```

The result is `some("9000")`. Lookup returns exact strings, treats `""` as present, and returns `none("config-missing")` when absent. Construction snapshots once, first source wins, and diagnostics do not include configuration keys or source values.

R13 E13-1 adds Experimental qualified views over that unchanged provider:

```genia
server = config_view(provider, "SERVER_")
openai = secret_view(provider, "OPENAI_", quote(model_call))

server("PORT")
openai("API_KEY")
```

Construction is inert. Each call concatenates the exact prefix and non-empty logical name, performs one existing `config_get` or `secret_get`, and returns its exact Outcome. Empty prefixes are valid; views add no caching, fallback, precedence, defaulting, conversion, named access, source acquisition, or ambient lookup. Secret views preserve the existing provider identity, purpose, protected sinks, authority, audit, and declassification boundary.

R13 E13-2 adds pure adaptation of explicit raw program arguments into the existing literal descriptor shape:

```genia
config_args(["--server-port", "8080", "--", "input.jsonl"])
```

This returns `some({kind: values, values: {SERVER_PORT: "8080"}})`. Long option names normalize to uppercase underscore keys, values remain exact, and standalone `--` ignores the remaining strings. Malformed string data returns non-sensitive `config-source-invalid`; invalid input types are runtime misuse. `config_args` does not read `argv()` itself, parse interpreter flags, construct a provider, convert values, or add a host capability.

R13 E13-3 adds one explicit `.env` snapshot source:

```genia
provider = config_provider([
  {kind: quote(dotenv), path: "examples/r13_dotenv_example.env", required: true}
]) |> unwrap_or(none)

config_get(provider, "SERVER_PORT")
```

The Python host reads that exact path once during construction. The deterministic grammar supports UTF-8 with an optional leading BOM, LF/CRLF, blank and full-comment lines, ASCII identifier keys, unquoted/single-quoted/double-quoted values, and the documented narrow double-quote escapes. Optional absence is an empty source; required absence/read failure, unavailable capability, and invalid UTF-8/grammar remain distinct non-sensitive Outcomes. There is no discovery, interpolation, expansion, multiline value, or refresh.

R13 E13-4 adds `config_standard(overrides, args)` and its explicit-path three-argument form. They preserve four fixed indices and precedence: overrides > normalized explicit arguments > environment > `.env`. Two arguments use optional `.env`; a supplied path is required. Construction returns the exact existing provider Outcome, snapshots once, and leaves ordinary/secret views and protected boundaries unchanged. E13-5 verifies cross-mode explicit construction, snapshot-before-use/no-refresh behavior, normalized sentinel-free failures, exact R10 protected authority/audit/sink behavior, and unchanged ordinary parse/Core IR forms without adding runtime semantics.

Run `genia examples/r13_validated_pipeline_proving_case.genia` for the E13-6 offline application proof. One conventional provider supplies distinct server, database, and metrics `PORT` values through qualified views, explicit `parse_int`, and a callable Template; existing record helpers produce clean values plus ordered diagnostics. The public result observes its credential only as `<protected>`. Python reference-host tests inject the matching authority and outbound fixture to prove exactly one authorized reveal/audit/attempt, while mismatches and provider failures remain effect-free and non-revealing. E13-6 adds no API, runtime semantics, networking, retry, fallback, ambient lookup, or lifecycle behavior.

R13 E13-7 adds no runtime behavior. It synchronizes the release page and focused executable documentation coverage with the implemented E13-1 through E13-6 boundary. E13-8 also adds no runtime behavior; its truth audit makes R13 release-complete. The APIs remain Experimental, Python is the only implemented host, and shared/multi-host conformance remains Partial.

R14 E14-1 adds an Experimental lifecycle instance/execution-scope core over ordinary calls and values — `lifecycle_scope(peers, work)`, `lifecycle_child(scope_handle, peers, work)`, and `lifecycle_context(scope_handle, name)`:

```genia
config = {name: quote(config), enter: (h) -> some("prod"), exit: (h, s) -> some("nil")}
lifecycle_scope([config], (root) ->
  lifecycle_child(root, [], (req) -> lifecycle_context(req, quote(config)) |> unwrap_or(none))
)
```

A peer is an ordinary closed map `{name, enter, exit}`; peers enter in list order and unwind in strict reverse order, and `work`'s return value is carried into the result verbatim (never inspected). `lifecycle_child` runs a nested scope synchronously from any code running during the parent's `work`, including nested scopes; a child's `LifecycleResult` comes back as ordinary data, so a failed child never implicitly fails the parent. To pass a child's failure on, call `lifecycle_require(lifecycle_child(s, peers, work))`: it returns the child's value, or fails the parent and keeps every inner failure. `lifecycle_context` reads inward-only, checking the calling scope then each ancestor in turn — it never writes and never becomes a lexical binding. A scope handle is valid only for the duration of its own operation; later use raises the same "already consumed" family of error as a stale Flow.

Python E32-1 adds experimental [DataStore acquisition](docs/design/r32-portable-data-store-contract.md). An embedding host supplies a binding and configuration. Use `datastore_peer(name, binding, config, authority)` in a lifecycle scope and inspect the live handle with `datastore_capabilities(handle)`. E32-3 adds reads: `datastore_request(dialect, body, params)` builds an opaque request, `datastore_read(handle, request)` returns a lazy Flow of `some(value)` items that ends with one `err(...)` if the provider fails, and `datastore_get(handle, key)` gives `some(value)` or `none("datastore-absent")`. Use `keep_some` to make a failed read fail `work`. E32-6 adds `datastore_read_sheet(handle, request)`, which reads a whole read-only result into a Sheet and returns every failure as an `err(...)`: inside a transaction, a program that ignores that `err` still commits. E32-4 adds `datastore_submit(handle, request)`, which submits one provider-dialect change set and returns `some({applied: n})` or an `err(...)`; the fixture applies it atomically. E32-7 adds `datastore_transaction_peer(name, datastore_name)`. Attach it after the DataStore peer. It commits if the status is `ok` when its exit runs and rolls back on `error`. A later cleanup failure cannot undo a commit. While the transaction is open, use its handle. Operations on the outer DataStore raise `datastore-misuse`. Work that returns `err(...)` as data still commits, so let a failure raise (for example through `keep_some`) to roll back. Data-store sinks reject protected values: storing one needs an explicit `declassify`, and storing a reference or a one-way hash is usually better than storing the secret itself.

E32-9 adds an experimental [host-supplied SQLite binding](https://github.com/m0smith/genia-2026/blob/main/hosts/python/README.md#sqlite-datastore). Use `quote(sqlite_sql)` and bind values through the request parameters. An empty Sheet keeps the selected columns. Alias duplicate names in joins. The host controls the database path and transaction boundaries.

R14 is complete through E14-15 (issues #621, #692, #693, #694, #622, #623, #624, #625, #626, #627, #695, #628, #696, #629, #630), building on this same scope core: `lifecycle_repeat(peers, source, element_work)` runs one fresh element scope per consumed `List`/`Flow` element with reserved `element`/`index` context; `lifecycle_config(provider)` binds an already-constructed R10/R13 configuration provider as one reserved, non-shadowable peer; `http_operation(method, base_url, path, headers, query, body)` builds one inert closed value with zero network IO, and `web.http_send(operation, authority, timeout_ms)` composes it with a narrow Python-host transport capability into the first outbound HTTP call reachable from Genia source — a protected value may sit in `headers` and is declassified only immediately before the one transport attempt; `@get {path}`/`@post {path}` are inert descriptor metadata (annotating a function never changes how it is called), and `web.send_annotated(fn, base_url, authority, timeout_ms)` is the sole function that reads them and performs IO; and an R8 route handler is an ordinary function that may call `web.http_send`/`web.send_annotated` any number of times per request while the server stays active. Two proving applications compose all of this over real loopback fixtures with no real network/credential dependency: `examples/r14_repeated_record_lifecycle_proving_case.genia` (repeated record processing) and `examples/r14_youversion_bible_proxy_proving_case.genia` (a configured, protected vertical HTTP proxy). A combined cross-cutting hardening pass (E14-13) further confirms import/discovery inertness, sentinel-free rendering, combined multi-peer failure ordering, and Python-exception normalization all hold together; E14-14/E14-15 completed documentation synchronization and a **PASS** release truth audit with no runtime behavior. R14 is release-complete and adds no new `map`/`filter`/`scan`/`rules` mechanism, AWK syntax, dependency injection, or second server/routing/configuration system; see `docs/releases/R14.md` and `GENIA_STATE.md` section 9.8 (digest) for the complete contract.

Also cross-cutting (no release number): `import execution` then
`execution.process(capability, request) -> some({exit_code, stdout,
stderr}) | err(reason, context)` is direct external process execution.
`capability` is an opaque, host-created value with no Genia-facing
constructor — this is explicit-provider capability acquisition, exactly
like R11's model provider or R14's outbound-HTTP transport. `request` is
the closed map `{executable: symbol, args: [string, ...], timeout_ms:
integer}`: `executable` is a provider-bound symbolic identity, never a
`PATH`-searched command or OS path, and every `args` element becomes one
exact child argv element with no shell parsing, quoting, or expansion
anywhere in the call. A completed attempt is `some(...)` even for a
nonzero exit code — only an inability to complete the attempt at all is
`err(...)` — and `stdout`/`stderr` are independently bounded `Bytes`
values at `1,048,576` bytes each. A request value carrying a protected
leaf anywhere is rejected before any resolution or launch (reusing R10's
existing protected-value machinery); v1 defines no process
declassification sink. See `GENIA_STATE.md` section 9.40 for the full
contract and closed failure taxonomy.

`config_get_or(provider, key, default)` invokes its zero-argument default exactly once only when lookup is missing. Found and empty values bypass it. Ordinary default results become `some(...)`; returned Outcomes remain unchanged. Conversion stays explicit and composes with existing callable Templates:

```genia
pattern Positive(value) = refinement_match((n) -> n > 0, value)
config_get_or(provider, "TIMEOUT", () -> "30") |> parse_int |> Positive
```

E10-3 also provides explicit protected acquisition and matching:

```genia
pattern Secret(value) = protected_match("secret", value)
credential = secret_get(provider, "API_TOKEN", quote(outbound_api))
```

Successful acquisition creates one reserved protected `secret` carrier. `Secret(x)` binds the protected subject, generic `represent`/`representation_match`/`strip_representation` reject `"secret"`, protected values are not map keys, and ordinary transport preserves exact protected leaves without tainting containers. Diagnostic rendering recursively substitutes `<protected>`; Format, output, JSON, Sheet CSV, resource, HTTP, and ordinary host boundaries reject protected leaves before effects, including leaves inside Pairs and represented values. `declassify(authority, token)` is the sole reveal operation and succeeds only for an exact host-injected provider/purpose-scoped authority, recording a non-sensitive audit event before returning an ordinary value.

This E10-1/E10-7 surface has no ambient lookup, implicit conversion/coercion, new validation system, annotation injection, or new syntax/Core IR. File, command, pipe, import, native-test, and serve-entry evaluation retain the same explicit semantics: imports acquire only through explicit calls, serve snapshots finish before listener activation, and requests do not refresh configuration automatically.

Run `genia examples/r10_validated_pipeline_proving_case.genia` for the executable E10-7 composition proof. It validates ordinary endpoint/port configuration through existing Outcomes and callable Templates, aggregates clean records plus diagnostics with `validate_each`/`collect_validated`, and observes the credential only as `<protected>` plus a successful protected match. Python reference-host tests inject the matching authority and fixture outbound callable to prove explicit declassification immediately at that boundary; the public example has no real credential or network dependency.

### Core

- direct runtime names: `log`, `print`, `display`, `debug_repr`, `input`, `stdin`, `stdout`, `stderr`, `help`
- public flow helpers from `src/genia/std/prelude/flow.genia`: `lines`, `rules`, `refine`, `each`, `collect`, `run`, plus `rule_*` compatibility constructors and preferred `step_*` constructors
- public sink helpers from `src/genia/std/prelude/io.genia`: `write`, `writeln`, `flush`
- special form: `quote(expr)`
- pair builtins: `cons`, `car`, `cdr`, `pair?`, `null?`
- `help(name)` prints named-function/prelude metadata when available (`name/shape`, source if available, rendered docstring, or undocumented fallback)
- `help()` prints a compact overview of the public prelude-backed stdlib families, with public family names grouped from registered prelude autoloads
- `help("name")` can autoload registered prelude helpers before rendering their docstrings
- `help("name")` for a registered public Python-host callable renders canonical
  host-registry documentation, category, and stability metadata
- internal host bridges are explicitly registry-classified with
  `stability: "internal"` and excluded from public coverage and generated reference output
- `help("missing")` prints a short missing-name note rather than an undefined-name traceback
- stdlib prelude helpers include Markdown docstrings for learn-by-inspection via `help("name")`
- constants: `pi`, `e`, `true`, `false`, legacy alias `nil`
- option runtime + public helpers:
  - `none` remains a runtime literal/value
  - public helpers from `src/genia/std/prelude/option.genia`: `some`, `get`, `get?`, `map_some`, `flat_map_some`, `then_get`, `then_first`, `then_nth`, `then_find`, `unwrap_or`, `is_some?`, `is_none?`, `some?`, `none?`, `or_else`, `or_else_with`, `absence_reason`, `absence_context`
- canonical maybe-returning list/search helpers: `first`, `last`, `nth`, `find` (string search), `find_opt` (predicate search)
- compatibility aliases: `first_opt`, `nth_opt`
- canonical pipeline style now prefers direct absence-aware stages such as `get`, plus explicit chaining helpers like `then_first`, `then_nth`, `then_find`, and `flat_map_some(...)` when the next stage needs the inner value of `some(...)`
- explicit helpers such as `map_some`, `flat_map_some`, `then_get`, `then_first`, `then_nth`, and `then_find` remain useful for direct Option values, higher-order code, and non-pipeline composition
- flow runtime (Phase 1): `lines`, `keep_some_else`, flow-aware `map`/`filter`, `take`, `rules`, `refine`, `each`, `collect`, `run`, plus prelude `head` aliases, `rule_*` compatibility constructors, and preferred `step_*` constructors

### CLI args / options (runtime layer)

- `argv()` is the raw host-backed CLI primitive and exposes trailing CLI args as a plain list of strings
- public CLI helpers now live in `src/genia/std/prelude/cli.genia`
- `cli_parse(args)` and `cli_parse(args, spec)` return `[opts_map, positionals]`
- `cli_flag?(opts, name)`, `cli_option(opts, name)`, `cli_option_or(opts, name, default)` help read options cleanly
- host-side CLI support is intentionally small: raw `argv()`, spec normalization/validation, token character decomposition, and deterministic CLI-specific error raising
- no `$1`/`$2` syntax is added; positional arguments are list-pattern friendly


## Command-Line Interface (CLI)

Genia provides a CLI for running programs, evaluating expressions, and more.

### Basic usage

```bash
genia --help
```

### Show Genia version

```bash
genia --version
genia -V
```

Prints the current Genia version and exits.

### Entrypoint convention

See below for the `main` entrypoint convention.

---

## CLI Programs (`main` Entrypoint Convention)

In file mode (`genia path/to/program.genia`) and command mode (`genia -c "..."`), Genia checks for `main` after top-level evaluation:

1. `main/1` → called as `main(argv())`
2. else `main/0` → called as `main()`
3. else → no implicit entrypoint call

`main` is a runtime convention, not syntax.

Pipe mode (`genia -p "..."` / `genia --pipe "..."`) is separate:

1. it runs the provided stage expression over `stdin |> lines`, then consumes the final Flow automatically
2. it does not apply the `main` convention
3. it rejects explicit `stdin` and explicit `run` inside the provided stage expression

Example (`main/1` + list pattern matching):

```genia
main(args) =
  [] -> print("usage") |
  ["hello", name] -> print("Hello " + name) |
  _ -> print("unknown command")
```

Example (`main/0`):

```genia
main() = print("Hello world")
```

### Refs

- public helpers from `src/genia/std/prelude/ref.genia`: `ref`, `ref_get`, `ref_set`, `ref_is_set`, `ref_update`
- portable R25 `refs` contract; Python and C++ implemented/evidenced

### Strings

- public helpers from `src/genia/std/prelude/string.genia`: `byte_length`, `is_empty`, `concat`, `contains`, `starts_with`, `ends_with`
- `find`, `split`, `split_whitespace`, `join`
- `trim`, `trim_start`, `trim_end`, `lower`, `upper`
- `parse_int`
- these remain thin wrappers over the same host-backed string runtime behavior

Examples:

```genia
parse_int("42")
parse_int("ff", 16)
```

- returns `some(int)` on success
- returns `none("parse-error", context)` for invalid integer text
- base 10 by default
- explicit base supported in `2..36`
- surrounding whitespace is ignored

### Pipeline migration note

Old helper-heavy style:

```genia
record |> get("user") |> then_get("name") |> or_else("unknown")
```

New canonical style:

```genia
unwrap_or("unknown", record |> get("user") |> get("name"))
```

Old parse pipeline:

```genia
nth(5, fields(row)) |> map_some(parse_int) |> unwrap_or(0)
```

New canonical style:

```genia
unwrap_or(0, fields(row) |> nth(5) |> parse_int)
```

Short design note: [design/pipeline-semantics.md](design/pipeline-semantics.md)
Integration note: [design/pipeline-semantics.md](design/pipeline-semantics.md)
- non-string input and invalid bases still raise explicit errors

### Concurrency

- public helpers from `src/genia/std/prelude/process.genia`: `spawn`, `send`, `process_alive?`, `process_failed?`, `process_error`
- processes are fail-stop: handler exceptions are cached and queryable
- portable local R25 `process_primitives` contract; Python and C++ implemented/evidenced
- Actor is not included; portable Actor semantics belong to R38

### Simulation primitives (Phase 2)

- `rng(seed)` returns an explicit deterministic RNG state
- `rand()` returns a convenience host-RNG float in `[0, 1)`
- `rand(rng_state)` returns `[next_rng_state, float]`
- `rand_int(n)` returns a convenience host-RNG integer in `[0, n)` for positive integer `n`
- `rand_int(rng_state, n)` returns `[next_rng_state, int]` deterministically in `[0, n)`
- `rand_flow(seed)` returns a lazy single-use Flow of floats in `[0, 1)`; same seed yields same bounded output (experimental)
- `rand_int_flow(seed, n)` returns a lazy single-use Flow of integers in `[0, n)`; same seed and `n` yield same bounded output (experimental)
- `sleep(ms)` blocks for `ms` milliseconds
- intentionally simple: no scheduler, no async/await, no event loop

### Bytes / JSON / ZIP bridge builtins (Phase 1)

- `utf8_encode(string) -> bytes`
- `utf8_decode(bytes) -> string`
- `json_decode(string_or_bytes) -> some(json_represented_value, context) | err(reason, context)` — strict portable JSON representation boundary (**Experimental**)
- `json_encode(value) -> some(json_text, context) | err(reason, context)` — deterministic portable JSON encoding (**Experimental**)
- `json_schema(json_represented_schema) -> some(template, context) | err(reason, context)` — compile the supported JSON Schema structural subset into an ordinary Template (**Experimental**)
- `json_parse(string) -> value | none("json-parse-error", context)`
- `json_stringify(value) -> string | none("json-stringify-error", context)`
- `json_pretty(value) -> string | none(...)` (compatibility alias for `json_stringify`)
- `parse_jsonl_record(line) -> some(record, context) | none("blank_line", context) | err(reason, context)` — parse one JSONL object line into an Outcome for record pipelines (**Experimental**)
- `parse_csv_row(line) -> some(fields, context) | none("blank_line", context) | err(reason, context)` — parse one CSV row into a list of field strings for record pipelines (**Experimental**)
- `parse_csv_row(headers, line) -> some(record, context) | none("blank_line", context) | err(reason, context)` — parse one CSV row into a header-mapped record for record pipelines (**Experimental**)
- `read_file(path) -> string | none(...)`
- `write_file(path, string) -> path | none(...)`
- `zip_read(path) -> flow | none(...)`
- `zip_write(path, flow_or_list) -> path | none(...)`
- `zip_write(path) -> stage` (pipeline stage form)
- `zip_entries(path) -> list of zip entries`
- `zip_write(entries, path) -> path` (also accepts `(path, entries)` for pipeline style)
- `entry_name(entry)`, `entry_bytes(entry)`, `set_entry_bytes(entry, bytes)`, `update_entry_bytes(entry, f)`, `entry_json(entry)`

This is a minimal host-backed bridge for pipeline-first archive transforms; it is **not** the full Flow runtime system.

`json_decode` attaches exactly one outer `"json"` facet to an ordinary decoded root. A fraction/exponent JSON number token decodes to an exact Decimal (never a host binary64 float, R23 E23-3, issue #915). It rejects duplicate object names, invalid UTF-8/Unicode, integers outside ±9007199254740991, a Decimal/Rational/Float64 value failing the `stable_json_decimal` round-trip check or a non-finite Float64/`NaN`/`Infinity` spelling, malformed input, and nesting beyond 128 containers as recoverable `err` Outcomes. `json_encode` accepts that represented root or a supported ordinary value (Integer, a `stable_json_decimal` Decimal, a terminating-and-stable Rational, or a finite Float64) and emits sorted, two-space-indented JSON while preserving array order. The older parse/stringify/JSONL helpers remain compatibility surfaces, do not attach representation facets, and (R23 E23-5, issue #923) share the same lexical Decimal decode without the stability gate, plus Decimal/Rational/Float64 encode support using the same canonical digits.

`json_schema` consumes a `json`-represented schema map and returns an ordinary callable Outcome Template. Its deliberately closed subset requires `type` (`object`, `array`, `string`, `number`, `integer`, `boolean`, or `null`) and supports only type-appropriate `properties`, `required`, `items`, and boolean `additionalProperties`. Unsupported keywords and malformed schemas are explicit `err` Outcomes; references, unions/combinators, constraints, formats, defaults, coercion, recursion, and full JSON Schema conformance are not implemented.

The directly tested `examples/r9_composed_json_template_pipeline.genia` combines this boundary and Template with representation-aware matching, `validate_each`, and `collect_validated`. It is an integration example and adds no new language behavior.

`parse_csv_row` is a one-row helper, not a CSV framework. It supports comma-delimited rows, double-quoted fields, quoted commas, doubled quotes, and empty fields; it does not trim fields, infer types, read whole files, support multiline fields, expose dialect options, or create Sheets. Malformed row data returns `err(quote(invalid_csv_row), context)`, header/field count mismatch returns `err(quote(csv_header_mismatch), context)`, and invalid argument/header shapes are runtime misuse errors.

Example archive rewrite pipeline (list-based in this phase):

```genia
rewrite_entry(entry) =
  entry ? entry_json(entry) ->
    update_entry_bytes(entry, compose(utf8_encode, json_pretty, json_parse, utf8_decode)) |
  _ -> entry

rewrite_zip(in_path, out_path) =
  zip_entries(in_path)
    |> map(rewrite_entry)
    |> zip_write(out_path)
```

Flow-native zip pipeline example:

```genia
rewrite_item(item) =
  ([name, content]) ? ends_with(name, ".json") -> [name, json_parse(utf8_decode(content)) |> json_stringify |> utf8_encode] |
  ([name, content]) -> [name, content]

zip_read("in.zip")
  |> map(rewrite_item)
  |> zip_write("out.zip")
```

File API example:

```genia
text = read_file("input.json")
result = text |> json_parse |> json_stringify
write_file("output.json", unwrap_or("{}", result))
```

### Phase 1 persistent associative maps

- host-backed map helpers from `src/genia/std/prelude/map.genia`: `map_new`, `map_get`, `map_put`, `map_has?`, `map_remove`, `map_count`, `map_items`, `map_item_key`, `map_item_value`, `map_keys`, `map_values`
- implemented as an opaque host-backed runtime wrapper (no map syntax added)
- persistent semantics from Genia perspective (`map_put`/`map_remove` return new map values)
- `pairs(xs, ys)` is a pure Genia prelude function (not host-backed): zips two lists into `[[x, y], ...]` bounded by the shorter input; raises `TypeError` on non-list arguments

### Minimal record validation helpers

- public validation helpers from `src/genia/std/prelude/validation.genia`: `validate_required`, `validate_field`, `validate_optional`, `validate_record`, `validate_each`, `diagnostic_error`, `diagnostic_skipped`, `diagnostic_reason`, and `diagnostic_field` (Experimental)
- `validate_required(field, record)` returns `some(record)` when a map record contains `field`; otherwise it returns `err("missing required field", context)`
- `validate_field(field, predicate, expected, record)` returns `some(record)` only when the field exists and `predicate(value) == true`; missing or invalid user data returns recoverable `err(...)` diagnostics
- validation diagnostic fields are Experimental and stable per producing layer, not as one universal schema: missing-field helper context has `field` and `reason`, invalid-field helper context also has `expected` and `actual`, and either includes `row` only when the input record contains it
- `field` may be a flat name or a simple dot-joined nested path such as `"patient.name"` or `"patient.address.zip"` for validation helper lookup and diagnostic metadata only; this is not a general field-path language feature
- `validate_optional(field, record[, validator])` validates optional record fields (**Experimental**): missing field returns `none({field: field, reason: quote(missing_optional_field)})`; present field with no validator returns `some(value, {field: field})`; present field with validator preserves `some(...)`, keeps `err(...)` meaning while prefixing a `field` context entry to the full nested path when applicable, and normalizes validator `none(...)` to `err(quote(optional_field_validator_returned_none), ...)`; non-map record, non-callable validator, and validator returning non-Outcome are runtime errors
- non-callable predicates remain runtime errors; no schema DSL, Sheet integration, Flow collector, or report helper is added by this surface
- `diagnostic_error(index, field, reason, context)` and `diagnostic_skipped(index, field, reason, context)` create ordinary five-key maps `{index, field, kind, reason, context}` (**Experimental**, issue #393); constructor arguments are preserved without coercion or context wrapping, including `none(...)`, while `kind` is `quote(error)` or `quote(skipped)`
- `diagnostic_reason(diagnostic)` and `diagnostic_field(diagnostic)` read those keys from any map using existing `map_get` behavior: a missing key returns `none("missing-key", {key: key})`, and non-map input is runtime misuse
- these helpers do not replace or normalize helper context, `validate_record` field diagnostics, or `collect_validated` aggregate diagnostics; they do not add automatic collection, logging, reporting, or rendering
- `validate_record(record, validators)` and `validate_record(record, validators, context)` compose field validators over one map record and return one record-level Outcome (**Experimental**):
  - `validators` is a map whose keys are field paths and whose values are callable validators; each callable receives the original `record` and must return an Outcome
  - `some(value)` field results contribute present values to `clean_record`; `none(...)` field results are successful absence; `err(...)` field results are aggregated into diagnostics; all validators run
  - success returns `some(clean_record, context?)`; failure returns `err(quote(record_validation_failed), context_with_diagnostics)`
  - each field diagnostic has stable keys `field`, `status`, `reason`, and `context`; failure context has stable key `diagnostics`, while caller-supplied context remains at the outer record layer
  - non-map record, non-map validators, non-callable validators, and non-Outcome validator returns are runtime misuse errors
  - does not mutate the input record; does not add a schema DSL, Sheet behavior, or value-template integration
- `validate_each(source, validator)` applies a callable validator to each item of a list or Flow source and returns one Outcome per item (**Experimental**, issue #392, issue #415, issue #416):
  - `source` must be a list or Flow; `validator` must be callable and must return an Outcome
  - classifies each source item before invoking the validator: upstream `err(...)` and `none(...)` items are preserved unchanged without calling the validator; upstream `some(payload)` items have the validator called with the unwrapped `payload`; plain records and values are passed to the validator directly
  - list input returns a list of Outcome values in source order; output length equals input length
  - Flow input returns a lazy Flow of Outcome values; validation happens during consumption
  - does not aggregate; compose with `collect_validated` for aggregation
  - `validate_each/3` and Sheet behavior are not implemented in this phase

### collect_validated terminal helper (**Experimental**, issue #383)

- `collect_validated(results)` is an explicit terminal helper for Outcome-aware validated data pipelines
- accepts a Seq-compatible source (list or Flow); non-Seq-compatible input is a runtime error
- every item must be an Outcome; non-Outcome items raise a runtime error with the item index
- `some(value)` and `some(value, context)` append `value` to `clean`; `some` context is ignored in this first version
- `none(...)` appends a diagnostic with `kind: quote(skipped)`
- `err(...)` appends a diagnostic with `kind: quote(error)`
- diagnostics include `index`, `kind`, `reason`, and `context` (`some(ctx)` or `none("nil")`)
- nested diagnostic context remains producer-owned; `collect_validated` does not normalize it into a shared schema
- returns `{clean: [...], diagnostics: [...]}`
- does not create Sheets itself; does not change Outcome semantics, pipeline short-circuit behavior, or existing helpers

### collect_sheet terminal helper (**Experimental**, issue #395)

- `collect_sheet(records)` explicitly converts a finite list or Flow of homogeneous map records into an immutable Sheet — the landing-zone step after `collect_validated`
- accepts a Seq-compatible source (list or Flow) of plain maps; non-Seq-compatible input or a non-map item is a runtime error naming the offending item's index
- empty input returns the same zero-row/zero-column Sheet as `sheet([])`
- the first record's key order becomes the Sheet's column order; every later record must have exactly that key set (order-independent) — no column union, padding, or dropped fields
- values are stored as ordinary cells with no coercion; it does not read or unwrap Outcome values

```genia
validated = collect_validated(validate_each(records, validate_customer))
report = collect_sheet(map_get(validated, "clean"))
```

### render_csv Sheet output helper (**Experimental**, issue #396)

- `render_csv(sheet)` returns CSV text for an immutable Sheet and performs no I/O
- headers use Sheet column order and records use Sheet row order; a non-zero-column result ends every record with `\n`
- commas, double quotes, newlines, and carriage returns trigger CSV double-quoting; embedded double quotes are doubled and other whitespace is preserved
- string, symbol, Integer, Decimal, Rational, Float64, boolean, and nil fields are supported; numbers use existing scalar text without coercion; nil is an empty field, while composite and non-nil Outcome fields fail with a zero-based row/column diagnostic
- a zero-column Sheet returns `""`; use existing `write(stdout, render_csv(report))` to emit the result

```genia
report = collect_sheet([
  {name: "Ann", note: "hello, world"},
  {name: "Bob", note: "said \"hi\""}
])
render_csv(report)
```

### Shaped computation (**Experimental, Python reference host**)

Read a column as an eager List with `column(name, sheet)`. Attach computed
values with `with_column(name, values, sheet)`, which returns a new Sheet and
requires exactly one value per stored row. `map2(f, xs, ys)` combines two
equal-length Lists in order. Callbacks receive exact elements, including
Outcomes, and returned Outcomes remain in the result List. Ordinary outer call
propagation of `none` still applies. The bounded C++ host supports these Sheet
operations under `sheet_values` (R31 CPP-6, #1330).
Standalone C++ `map2` support is tracked for R33 (#1018).

### Relational Sheets (**Experimental, Python and C++ hosts**)

Use `s |> sort_rows(before)` to stably order rows. The comparator takes two
rows in the `rows/1` pair format and returns a Boolean. Use
`left |> inner_join(left_key, right_key, right)` to match legal key values.
The result keeps the left columns, appends the right non-key columns, and
retains duplicate matches in left-then-right order. Empty results keep this
schema. Both operations preserve their inputs. The pinned C++ host supports
both under `sheet_relational` (R31 CPP-7, #1346). Protected-key evidence
remains on the Python reference host under F6.
Run `genia examples/r31_relational_validated_report.genia` for the tested
supplier-order workflow. [R31 release evidence](docs/releases/R31.md)

### Explicit Sheet records (**Experimental, Python reference host**)

`sheet_records(s)`
purely materializes a reusable ordered List of distinct row Maps. Raw column
keys and cell references, including protected carriers and Outcomes, are preserved
in column/row order without mutation, coercion, unwrapping, callbacks or IO.
For example, `sheet_records(sheet([["n", [1, 2]]]))` gives `[{n: 1}, {n: 2}]`.

Zero rows yield `[]` and lose column schema; r zero-column rows yield r distinct
empty Maps. Unchanged nonempty records reconstruct the Sheet through
`collect_sheet`; zero-row column schema does not round-trip. Wrong input raises
marked `TypeError("sheet_records expected a Sheet")`; ordinary arity, aliases,
module/parameter rules and entry runtime-name reservation still apply.

Sheet remains non-Seq. Conversion is eager even if a later application-built Flow
is bounded; no implicit Sheet-to-Flow or new List-to-Flow builtin is added.
Compose the List with existing filter/map/validation. Bind
`validated = collect_validated(results)`, then call `collect_sheet(validated.clean)`. Existing
protected sinks, Outcome data and lifecycle envelopes retain their own rules.
C++ `sheet_values` is **SUPPORTED** for its 46 shared cases (R31 CPP-6, #1330). The Model B prerequisite is satisfied by [#1251 foundation acceptance](https://github.com/m0smith/genia-2026/issues/1251#issuecomment-7106114342).
See the [R29 release record](docs/releases/R29.md) for the merged scope and verification evidence.

### row_get ergonomic row access (**Experimental**, issue #363)

- `row_get(row, column_name)` returns the value paired with `column_name` in a row — a `list` of `[name, value]` pairs, the same shape `rows(sheet)` returns and `where`/`derive` row functions already receive
- it does not take a Sheet directly, so it composes inside `where`/`derive` callbacks without extra unwrapping
- lookup uses the same column-name identity rules as `sheet`/`select`; a missing column, a non-list row, or a malformed row entry each fail clearly with a `TypeError`
- introduces no new syntax — `row_get(row, quote(age))` is an ordinary function call over the existing pair-list row representation

```genia
people = sheet([
  [quote(name), ["Ann", "Bob", "Cara"]],
  [quote(age), [30, 22, 41]]
])

older = people
  |> where((row) -> row_get(row, quote(age)) >= 30)
  |> derive(quote(age_next), (row) -> row_get(row, quote(age)) + 1)
```

## Autoloaded stdlib highlights

- list helpers: `list`, `first`, `rest`, `append`, `length`, `reverse`, `reduce`, `map`, `filter`, `nth`, `take`, `drop`, `range`, ...
- canonical maybe-returning list/search helpers: `first`, `last`, `nth`, `find` (string search), `find_opt` (predicate search)
- compatibility aliases: `first_opt`, `nth_opt`
- fn helpers: `apply`, `apply_raw`, `compose`
  - `apply_raw(f, args)` — calls `f` with list `args` as positional arguments, bypassing automatic `none(...)` propagation; `args` must be a list
- map helpers: `map_new`, `map_get`, `map_put`, `map_has?`, `map_remove`, `map_count`, `map_items`, `map_item_key`, `map_item_value`, `map_keys`, `map_values`, `pairs`
- data parsing helpers: `json_decode`, `json_encode`, `json_schema` (Experimental portable boundaries), `json_parse`, `json_stringify`, `json_pretty`, `parse_jsonl_record` (Experimental), `parse_csv_row` (Experimental)
- validation helpers: `validate_required`, `validate_field`, `validate_optional`, `validate_record`, `validate_each`, `diagnostic_error`, `diagnostic_skipped`, `diagnostic_reason`, `diagnostic_field` (Experimental); `collect_validated` (host-backed builtin, Experimental)
- Sheet helpers: `sheet`, `shape`, `columns`, `select`, `where`, `derive`, `rows`, `row_get`, `collect_sheet`, `render_csv`, `sheet_records`, `column`, `with_column`, `sort_rows`, `inner_join` (host-backed builtins, Experimental)
- ref helpers: `ref`, `ref_get`, `ref_set`, `ref_is_set`, `ref_update`
- process helpers: `spawn`, `send`, `process_alive?`, `process_failed?`, `process_error`
- sink helpers: `write`, `writeln`, `flush`
- math helpers: `inc`, `dec`, `mod`, `abs`, `min`, `max`, `sum`
- awk-ish helpers: `awkify`, `awk_filter`, `awk_map`, `awk_count`, `fields`
- cells: `cell`, `cell_with_state`, `cell_send`, `cell_get`, `cell_state`, `cell_failed?`, `cell_error`, `restart_cell`, `cell_status`, `cell_alive?`
## Design Notes

See docs/design for in-progress ideas and future directions.

## Not implemented yet

- quote sugar (`'x`)
- macros
- general unrestricted host interop / FFI
- general member access / indexing syntax
- full flow system beyond Phase 1 (async scheduling, multi-port stages, richer cancellation/backpressure controls)
- full Flow system (stages/sinks/backpressure/multi-port pipelines)
- language-level scheduler/event loop for simulations

For stricter implementation constraints and invariants, see:

- `GENIA_STATE.md`
- `GENIA_RULES.md`
- `GENIA_REPL_README.md`

### Maintained code documentation

Contributors follow the [code documentation contract](docs/contract/code-documentation.md)
and [coverage/checker guide](docs/process/code-documentation.md). The gate covers
maintained first-party code, including applications and substantial internal
bindings, while tracking pre-existing debt explicitly.
