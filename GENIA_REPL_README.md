# Genia Prototype REPL

This document describes the **actual current behavior** of the Python reference host prototype in `src/genia/interpreter.py`.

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
In the REPL a closed declaration prints `<closed-function f>`; a completed submission ends the group, a failed
publication leaves the name reusable, and later submissions cannot add clauses: a clause under the committed
defining name is the existing immutable-binding error (`Cannot rebind immutable binding: f`), while a clause declared
through an alias, or through the name restored to a failed callable, is `closed-function-not-extensible`.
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


## Run

Python module completion privately snapshots ordinary clauses/provenance and the
three B1 metadata channels. It preserves live callable and reflection behavior;
re-exports reuse only exact original completion witnesses. This introduces no
REPL command or public snapshot API. Explicit `use f from base with ext` selects
frozen ordinary-base views; later selections/rebindings do not alter earlier views.
It binds the exported name without renaming; dotted import aliases stay literal.
A committed closed export is not a link target.

Run the REPL:

```bash
python3 -m genia.interpreter
```

Run a program file:

```bash
python3 -m genia.interpreter path/to/file.genia
```

Pass raw CLI args into a program:

```bash
python3 -m genia.interpreter path/to/file.genia --pretty input.txt
```

Run a command string:

```bash
python3 -m genia.interpreter -c "[1,2,3] |> count"
```

Run a pipeline stage expression:

```bash
python3 -m genia.interpreter -p 'head(1) |> each(print)'
```

Run the ants demos:

```bash
python3 -m genia.interpreter examples/ants.genia --seed 7
python3 -m genia.interpreter examples/ants_terminal.genia --ants 10 --steps 120 --delay 80 --seed 7
python3 -m genia.interpreter examples/ants_terminal.genia --mode actor --ants 10 --steps 120 --delay 80 --seed 7
python3 -m genia.interpreter examples/ants_web.genia --port 8082
```

Run the HTTP service example:

```bash
python3 -m genia.interpreter examples/http_service.genia --port 8080
```

Run in stdio debug-adapter mode:

```bash
python3 -m genia.interpreter --debug-stdio path/to/file.genia
```


CLI contract summary (actual behavior):

- serve mode: `genia serve path/to/file.genia` (Experimental, Python-host-only; exactly one existing file, no `main` dispatch)
- file mode: `genia path/to/file.genia [args ...]`
- command mode: `genia -c 'source' [args ...]`
- pipe mode: `genia -p 'stage_expr' [args ...]` runs the stage expression over `stdin |> lines`, then consumes the final Flow automatically
- REPL mode: `genia`
- native test mode: `genia test path/to/test_file.genia` (minimal entry point) or legacy `genia --test path/to/test_file.genia` (Experimental, Python reference host; see `GENIA_STATE.md` section 9.2); native tests may be authored with legacy `test(name, body)` or as `@test "description"` annotated zero-argument functions; annotated tests are discovered only in native test mode
- file/command dispatch: call `main(argv())` when `main/1` exists, otherwise call `main()` when `main/0` exists
- pipe mode bypasses `main`
- trailing args are exposed through `argv()` as plain strings (including option-like values)
- in pipe mode, explicit unbound `stdin` and explicit unbound `run` are rejected with clear errors
- when no `-c`/`-p` mode is selected, the first non-mode argument must be a source file path (`--` stops option parsing for dash-prefixed literal args/paths)
- `--debug-stdio` accepts exactly one program path and rejects `-c`/`-p` combinations with explicit parser errors
- `--test` is mutually exclusive with `-c`, `-p`, and `--debug-stdio`; invalid combinations exit with code `2`
- errors (Experimental, Python reference host): file, `-c` and `-p` failures print `Error: <message>`, then `  --> <file>:<line>:<column>` for classified errors with a known span (unclassified errors show their span only in JSON), then any help lines; `--error-format=json` instead writes one `genia.diagnostic.v1` JSON line per failure to stderr, and `--diagnostic-related-limit=N` (0-256, default 16) bounds its `related` list. Usage errors keep argparse text unless the main parser already accepted `--error-format=json`. Genia consumes these options wherever it reads its own options, so in file, `-c` and `-p` modes pass them to a program as data after `--`. Both are usage errors with the REPL, `--test`, `--debug-stdio`, `serve` and `test`. See `GENIA_STATE.md` (structured CLI diagnostics) and `docs/cheatsheet/diagnostics.md`.
- native test assertion helpers (Python reference host, Experimental): `assert_true(value)` and `assert_eq(actual, expected)` are minimal assertion helpers available in native test bodies; passing helpers return `none` and print nothing; inside native test mode, failing helpers are reported as test `FAIL` outcomes rather than evaluation `ERROR` outcomes; incorrect arity remains an evaluation `ERROR`; this is not a full assertion framework; see `GENIA_STATE.md` section 9.1.1

**Limitations:**
- Python is the full-language reference host. The bounded C++ production host
  (`m0smith/genia-cpp`) also implements the approved portable REPL contract's
  scripted-session observations (`docs/design/r26-cpp-repl-contract.md`) and
  declares `repl` supported. Complete semicolon-separated programs evaluate
  as one submission and echo the final value; incomplete input at EOF stays
  inert, and REPL evaluation never implicitly calls `main`. Interactive terminal
  mechanics (banner, prompts, line editing, signals, colon commands) remain
  host-local and are not part of the portable contract.
- The bounded C++ host also implements `genia -p '<stage expr>'` pipe mode for
  the `requires: [cli_pipe_mode]` shared cases (R27) and declares `cli_pipe_mode`
  supported. It does not accept trailing script arguments after the stage
  expression, and pipe-mode pipelines that need configuration, model, Template,
  or `json_compat` features remain Python-host-only.
- No browser, Node.js, or other host runtimes are implemented.
- No undocumented modes or advanced CLI features exist; only the modes above are supported. Server annotations remain inert outside explicit serve mode.

## Implemented today

**LANGUAGE CONTRACT:**
- the shared portable contract is documented in `GENIA_STATE.md`, `README.md`, and `docs/host-interop/*`

**PYTHON REFERENCE HOST:**
- Python-host-only capabilities below are labeled explicitly where they are not part of that shared contract

- parser keeps a surface AST and lowers it into a minimal Core IR before evaluation
- runtime value categories today:
  - core values: Number, Promise, Symbol, String, Boolean, Pair, Outcome (`none`, `some(value)`, `some(value, context)`, `err(reason, context?)`), List, Map
    - `none` is shorthand for `none("nil")`
    - legacy surface `nil` also normalizes to `none("nil")`
    - `some(value, context)` — successful presence with optional context metadata (Experimental)
    - `err(reason, context?)` — recoverable value-level failure; not a runtime error (Experimental)
  - function / module values: Function, Module
  - callable behaviors layered on values: functions/lambdas, callable maps, callable string projectors
  - runtime capability values:
    - shared/runtime-surface values: `stdout`, `stderr`, MetaEnv, Flow (runtime Phase 1 is implemented)
    - explicit opaque configuration providers (Experimental): portable literal snapshots plus a Python-host environment snapshot capability
    - Experimental text or R9-validated JSON model callables created by `model/4` from an explicitly host-injected provider, protected credential, and authority; R11 E11-1 through E11-8 are release-complete across the implemented callable boundary, conformance, application-owned list/Flow conversation state, validated JSONL composition, runnable truth synchronization, and final audit, with no ambient REPL binding or AI framework runtime
    - Experimental R12 E12-1 `chunk/2` ordinary behavior validates exact documents and spans, slices original text by Unicode code points, and constructs exact provenance while preserving R9 represented metadata; it uses no provider capability
    - Experimental R12 E12-2 `embed/4`, E12-3 `index/4`, E12-4 `retrieve/4`, and E12-5 `rerank/4` return ordinary callables over explicit opaque Python fixture capabilities; E12-6 adds an importable application module that assembles exact grounded context/answers, preserves evidence order, derives first-occurrence exact sources, propagates non-success model Outcomes, and invokes a supplied unchanged R11 model callable once; E12-7 adds explicit cross-mode hardening plus a complete Outcome-aware grounded proving example without new semantics; E12-8 synchronizes runnable release examples and public truth, and E12-9 completes audit/distillation without runtime changes; R12 is release-complete, its APIs remain Experimental, and citation presentation remains unimplemented
    - portable capability values implemented by Python and C++: Ref, Cell, and local Process handle (R25 shared-evidenced)
    - Python-host-only capability values: Bytes wrapper, Zip entry wrapper, blocking HTTP server bridge
  - maybe/absence behavior is unified: canonical helpers such as `get`, `first`, `last`, `nth`, string `find`, `find_opt`, `parse_int`, `map_get`, callable map/string lookup, dot map access, and `cli_option` all use structured `none...` for missing/absent results
  - compatibility aliases retained: `get?`, `first_opt`, `nth_opt`
  - Outcome pattern matching supports literal `none`, structured `none(reason)` / `none(reason, context)`, constructor pattern `some(pattern)`, and `err(reason)` / `err(reason, context)` forms
  - new `?`-suffixed APIs are boolean-returning; `get?` remains the current compatibility exception and `get` is the preferred maybe-aware lookup name
- literals: numbers, strings (single/double quotes + escapes, plus triple-quoted multiline strings), booleans, legacy `nil`, `none`
  - numeric literals classify their source as Integer (`DIGIT+`) or
    Decimal (`DIGIT+ "." DIGIT+`, an exponent form such as `1e3`/`1E+3`, or
    both) per R21 E21-1; `1.25e-2` is a valid Decimal literal, `.5`/`5.`
    are not literals, and a malformed exponent (`1e`) is a deterministic
    parse error — see `GENIA_STATE.md` section 9.21
  - since R22, Integer source materializes to arbitrary-precision Integer
    (unchanged) and Decimal source materializes to an exact runtime
    `GeniaDecimal`, never a host binary float; `rational(n, d)`,
    `float64(value)`, and `exact(value)` construct/convert the runtime
    Rational and explicit Float64 domains — see `GENIA_STATE.md` section
    9.21 and `docs/releases/R22.md`
- quote special form: `quote(expr)` for syntax-as-data
- explicit configuration/protected acquisition, CLI adaptation, and qualified views (Experimental): `config_args`, `config_provider`, `config_get`, `config_get_or`, `config_view`, `secret_get`, `secret_get_or`, `secret_view`, and `protected_match`; source/purpose names are quoted symbols, not new global names
  - R10 is release-complete, but this surface remains Experimental; only the Python reference host is implemented
- quasiquote special form: `quasiquote(expr)` with `unquote(...)` and list-context `unquote_splicing(...)`
- delay special form: `delay(expr)` for delayed ordinary values
- variables and lexical assignment (`name = expr`)
  - assignment defines a name in the current scope when none exists in the reachable lexical chain
  - otherwise it updates the nearest existing lexical binding
  - parameters are assignable
  - assignment targets are identifier tokens; historical ordinary `=` dotted names remain literal bindings, not property writes
- unary/binary operators: `!`, unary `-`, `+ - * / %`, comparisons, equality, `&&`, `||`
- pipeline operator (phase 2): `|>` with Outcome-aware stage semantics
  - ordinary call shape is preserved: `x |> f` calls `f(x)`, `x |> f(y)` calls `f(y, x)`, and `x |> expr` calls `expr(x)` when `expr` is valid in ordinary call-callee position
  - example: `record |> "name"` behaves like `"name"(record)`
  - `none(...)` short-circuits the rest of the pipeline and is returned unchanged
  - `err(...)` short-circuits the rest of the pipeline and is returned unchanged; `err(...)` is not converted to `none(...)`
  - when the current value is `some(x)` and the next stage is not explicitly Outcome-aware, the stage receives `x`
  - when that lifted stage returns a non-Outcome value `y`, the pipeline wraps it back into `some(y)`
  - when that lifted stage returns `some(...)`, `none(...)`, or `err(...)`, that Outcome result is preserved as-is
  - raw non-Outcome values stay raw values through ordinary stages
  - pipeline evaluation does not silently discard Outcome structure at the final result boundary
  - pipeline-visible function modes are interpreted as Value -> Value, Flow -> Flow, or explicit Value <-> Flow bridge
  - stage failures now report stage index, stage rendering, mode classification, and received runtime type names when possible
  - multiline formatting is accepted around the operator:
    ```genia
    value
      |> f
      |> g
    ```
  - lowering/desugaring happens in the AST→Core IR pass
- matcher operators (Experimental):
  - `value @? matcher` — applies `matcher(value)`; returns the matcher Outcome unchanged (`some(value)` on success, `none(...)` or `err(...)` on failure); never returns a boolean
  - `value @! matcher` — applies `matcher(value)`; returns the original `value` when the matcher succeeds; raises a runtime error when the matcher returns `none` or `err`
  - `matcher_a & matcher_b` — creates a composed matcher: applies `matcher_a` first; short-circuits on `none` or `err`; if `matcher_a` succeeds, applies `matcher_b` to the original subject
- function definitions with expression body, block body, or case body
- proper tail-call optimization for calls in tail position
  - self tail recursion runs in constant stack space
  - mutual tail recursion also works through the same trampoline path
  - non-tail recursion is unchanged and can still hit Python recursion limits
- optional named-function docstring metadata:
  - `f(x) = """ ... """ x + 1` (multi-line Markdown docstring literal)
  - docstring is attached to function metadata (not evaluated as runtime expression)
  - lambdas do not support docstrings
  - `help(name)` renders docstrings as lightweight Markdown text (headings, lists, inline code, fenced code blocks)
  - `help()` prints a small overview centered on the public prelude-backed stdlib surface, with family names grouped from registered prelude autoloads
  - public Python-host callables such as `print` use canonical `doc`, `category`,
    and `stability` metadata from the host-builtin registry; internal bridges are
    excluded from the public help/reference surface
  - `help("missing")` prints a short missing-name note instead of raising an undefined-name traceback
  - help output normalizes docstring indentation/blank lines and strips optional outer triple-quote wrappers in docstring text
  - official docstring style/templates live in `docs/style/doc-style.md` and the current cheatsheets
- lambda expressions, including varargs lambdas with `..rest` and single-arm lambda parameter patterns using existing Genia pattern forms
- list literals with spread (`[..xs]`, `[1, ..xs, 2]`)
- map literals (`{name: "m"}`, `{"name": "m"}`, `{}`)
- module import forms: `import mod`, `import mod as alias`
  - imports are cached by module name; repeated imports/aliases reuse the same module value
- named accessor (phase 1): `lhs.name` is the canonical form; legacy `lhs/name` compatibility has been removed (bare identifier RHS only; not general field-path lookup)
- callable data (phase 1 subset):
  - map lookup calls: `m(key)`, `m(key, default)`
  - string projector calls over maps: `"key"(m)`, `"key"(m, default)`
- function-call argument spread (`f(..xs)`)
- pattern matching:
  - tuple patterns
  - list patterns
  - map patterns (`{name}`, `{name: n}`, `{"name": n}`)
  - glob string patterns (`glob"..."`) with whole-string matching only
  - Outcome constructor patterns: `some(pattern)`, literal `none`, and `err(reason)` / `err(reason, context)` forms
  - wildcard `_`
  - rest pattern `..rest` / `.._`
  - duplicate-binding equality semantics (`[x, x]`) — consistent exactly when the bound values are equal under Genia's one equality relation (R18), the same relation `==`, literal patterns, and `assert_eq` use
  - guards with `?`
  - named reusable patterns (`pattern Name(value) = body` / `Name(inner_pattern)`) — Experimental; the body must return an Outcome value: `some(...)` (match success), `none(...)` (pattern miss), or `err(...)` (recoverable failure, does not fall through as a miss)
  - Template values — Experimental; a named reusable pattern is an ordinary one-argument Outcome matcher that can be stored, passed, returned, imported, called directly, and used by higher-order functions; direct calls return the matcher Outcome unchanged, while `@?`/`@!` keep their original-subject behavior
  - refinement/open structural Templates — Experimental; `refinement_match(predicate, value)` lifts a boolean predicate, while `open_shape_match({field: Template}, value)` requires listed map fields, allows and preserves extras, and propagates nested mismatch/error Outcomes
  - exact/closed structural Templates — Experimental; `exact_shape_match({field: Template}, value)` requires precisely the listed ordinary-map field set, preserves the original map, and returns distinct missing/extra mismatch Outcomes without Struct objects or layout promises
  - inert inspectable Template descriptions — Experimental, R15 E15-1 (issue #728); `refinement(predicate)`, `open_shape(fields)`, and `exact_shape(fields)` are curried one-argument Template builders behaving identically to their `*_match` counterparts, and `template_description(template)` returns `some(description)` for a Template built this way (or by `json_schema`) and `none("opaque-template")` for any other callable/named-pattern Template; descriptions are inert ordinary data with no effect on identity, matching, or `@?`/`@!`/`&`
  - explicit missing-only field defaults — Experimental, R15 E15-2 (issue #729); `default_field(default, template)` wraps a field Template used inside `open_shape`/`exact_shape` so a missing field validates and inserts `default` while a present field is always validated by `template` and never falls back; a shape with no applied defaults returns the original subject unchanged, and `template_description` records only that a default exists, never its literal value; explicit normalization is ordinary pipeline composition, not a new builtin
  - accumulated path-aware validation diagnostics — Experimental, R15 E15-3 (issue #730); `accumulate(template, value)` validates against an inspectable Template and collects every independent field/index failure (deep for `open_shape`/`exact_shape`, one leaf check otherwise) as `{path, kind, reason}` entries, never carrying the underlying Outcome's context; zero diagnostics returns the real Template success value, otherwise `err(quote(accumulated-validation-failed), {diagnostics})`; no change to pattern dispatch, `@?`/`@!`/`&`, or Flow bounded-demand semantics
  - faithful Template to JSON Schema generation — Experimental, R15 E15-4 (issue #731); `template_schema(template)` reverses `json_schema` through pure inspection over `template_description` data, never invoking the Template or a refinement predicate; a `json_schema`-derived Template and any `open_shape`/`exact_shape` of fully-convertible fields generate a faithful schema, while an opaque Template, a bare `refinement` field, or a `default_field` fail deterministically as `err(quote(unsupported-template), {path, kind})` rather than approximating
  - structural discriminated alternatives — Experimental, R15 E15-5 (issue #732); `alternatives(discriminator, branches)` selects exactly one branch by an explicit string discriminator field and validates only that branch against the full subject, with deterministic `none(...)` diagnostics for missing/invalid/unknown discriminators and no speculative other-branch attempts; composes with patterns/`@?`/`@!`/`&`, `accumulate`, and `template_description` automatically, and is deterministically unsupported by `template_schema`; only #92's structural-validation portion is absorbed, nominal variant identity/constructors/exhaustiveness remain deferred
  - bounded named recursive Template references — Experimental, R15 E15-6 (issue #733); `recursive_template(name, build_fn, max_depth)` builds a self-recursive Template through one explicit named reference resolved entirely within its own construction-time closure (no global registry, config, or lifecycle state), with a dedicated per-instance depth counter capped at `max_depth` (at most 100) so a bound-exceeding self-reference fails deterministically rather than ever risking a host `RecursionError`; `accumulate`/`template_schema` treat it as one leaf check at every level, a documented boundary rather than a gap
  - carrier representations — Experimental; `represent(facet, value)` adds one ordered outer facet, `representation_match(facet, value)` returns `some(carried)` or `none("representation-mismatch")`, and `strip_representation(facet, value)` explicitly removes one matching outer layer
  - representation-aware matching reuses named Templates: `pattern Name(value) = representation_match("facet", value)` enables `Name(inner)` without new syntax or a second matcher namespace
  - represented values transport unchanged through ordinary calls, collections, pipelines, Seq, Flow, and Sheet cells; derived values do not inherit facets implicitly; generic display/debug output is opaque as `<represented>`
- case expressions in function bodies and as final expression in a block
- conditionals expressed only through pattern matching in function definitions/case expressions; lambdas can pattern-match a single parameter arm but do not support multi-arm lambda syntax
- function resolution with fixed arity + varargs precedence
- autoloaded stdlib functions keyed by `(name, arity)`
  - includes list transforms/helpers such as `reduce`, `map`, `filter`, `first`, `last`, `nth`, `find_opt`, and `range`
  - includes public map helpers from `src/genia/std/prelude/map.genia`: `map_new`, `map_get`, `map_put`, `map_has?`, `map_remove`, `map_count`, `map_items`, `map_item_key`, `map_item_value`, `map_keys`, `map_values`, `pairs`
  - includes public validation helpers from `src/genia/std/prelude/validation.genia`: `validate_required`, `validate_field`, `validate_optional`, `validate_record`, `validate_each`, `diagnostic_error`, `diagnostic_skipped`, `diagnostic_reason`, `diagnostic_field` (Experimental)
  - includes public R25-portable ref helpers from `src/genia/std/prelude/ref.genia`: `ref`, `ref_get`, `ref_set`, `ref_is_set`, `ref_update` (Python and C++ implemented/evidenced)
  - includes public R25-portable local process helpers from `src/genia/std/prelude/process.genia`: `spawn`, `send`, `process_alive?` (Python and C++ implemented/evidenced)
  - includes public output sink helpers from `src/genia/std/prelude/io.genia`: `write`, `writeln`, `flush`
  - includes public flow helpers from `src/genia/std/prelude/flow.genia`: `lines`, `keep_some_else`, `rules`, `refine`, `each`, `collect`, `run`
  - includes public option helpers from `src/genia/std/prelude/option.genia`: `some`, `none?`, `some?`, `get`, `get?`, `map_some`, `flat_map_some`, `then_get`, `then_first`, `then_nth`, `then_find`, `unwrap_or`, `is_some?`, `is_none?`, `or_else`, `or_else_with`, `absence_reason`, `absence_context`
  - includes public string helpers from `src/genia/std/prelude/string.genia`: `byte_length`, `is_empty`, `concat`, `contains`, `starts_with`, `ends_with`, `find`, `split`, `split_whitespace`, `join`, `trim`, `trim_start`, `trim_end`, `lower`, `upper`, `parse_int`
  - includes a public Python-host-only web module in `src/genia/std/prelude/web.genia` (import via `import web` and use exports such as `web.serve_http`, `web.get`, `web.post`, `web.route_request`, `web.with_headers`, `web.cors`, `web.json`, and `web.ok_text`)
  - includes a public Python-host-only external-process module in `src/genia/std/prelude/execution.genia` (import via `import execution`, then `execution.process(capability, request) -> some({exit_code, stdout, stderr}) | err(reason, context)`); `capability` must be an already-provisioned opaque process capability supplied by the host — there is no Genia-facing constructor for one, so no standalone pure-Genia example can mint `capability` itself (see `GENIA_STATE.md` section 9.40 for the full contract, request/result shape, and failure taxonomy)
  - includes Flow rule/refine helper constructors from `src/genia/std/prelude/flow.genia`: `rule_skip`, `rule_emit`, `rule_emit_many`, `rule_set`, `rule_ctx`, `rule_halt`, `rule_step`, plus preferred `step_*` aliases
  - includes stream helpers `stream_cons`, `stream_head`, `stream_tail`, `stream_map`, `stream_take`, `stream_filter`
  - includes syntax helpers `self_evaluating?`, `symbol_expr?`, `tagged_list?`, `quoted_expr?`, `quasiquoted_expr?`, `assignment_expr?`, `lambda_expr?`, `application_expr?`, `block_expr?`, `match_expr?`, `text_of_quotation`, `assignment_name`, `assignment_value`, `lambda_params`, `lambda_body`, `operator`, `operands`, `block_expressions`, `match_branches`, `branch_pattern`, `branch_has_guard?`, `branch_guard`, `branch_body`
  - includes metacircular evaluator helpers `empty_env`, `lookup`, `define`, `set`, `extend`, `eval`
  - includes R25-portable `cell_primitives` helpers `cell`, `cell_with_state`, `cell_send`, `cell_get`, `cell_state`, `cell_failed?`, `cell_error`, `restart_cell`, `cell_status`, `cell_alive?` (Python and C++ implemented/evidenced)
  - includes Python-host-only actor helpers `actor`, `actor_send`, `actor_call`, `actor_alive?`, `actor_stop`, `actor_restart`, `actor_state`, `actor_failed?`, `actor_error`, `actor_status`
  - autoloaded function names can be used as plain function values in higher-order positions, not only in direct call position
  - `help("name")` can autoload a registered prelude function before rendering its docstring/help text
  - bundled prelude `.genia` sources are loaded from package resources rather than checkout-relative paths
  - prelude helper docs are Markdown docstrings and display through `help("name")`
- builtins:
  - direct I/O/runtime names: `log`, `print`, `display`, `debug_repr`, `input`, `stdin`, `stdout`, `stderr`, `help`
  - first rendering/Representation System entry points (separate from carrier representations):
    - representation renders values as strings for output and debugging
    - representation does not change value identity
    - representation is separate from value templates; value templates describe or constrain values, while representation formats describe output strings
    - `display(value)` returns the user-facing display representation string without writing output
    - `debug_repr(value)` returns the debug representation string without writing output
    - `display(value)` and `debug_repr(value)` render Outcome values directly, including `none(...)`; this is representation behavior and does not change Outcome identity or pipeline propagation
    - these entry points are minimal #185 surface area; #166 owns the broader Representation System model
  - public prelude-backed string formatting helper:
    - `format(template_or_format, values)` returns a string built from `{name}` or `{0}` placeholders using display rendering; `{name:?}` and `{0:?}` use debug rendering; it supports escaped braces with `{{` and `}}`; field-path placeholders `{user.name}` / `{user.address.city}` use dot (`.`) as the canonical separator for nested map lookup (**Experimental**, #290)
    - `format(template_or_format, values)` does not write output and does not mutate the input template, `Format` value, or values map/list
    - `format` accepts either a raw string template or a `Format` value as its first argument
    - `Format` is for output representation and does not affect value identity
    - `Format` is separate from value templates
    - `Format(template)` constructs an untagged first-class representation value from a string template (**Experimental**, #168); `format(Format("{a}"), values)` is equivalent to `format("{a}", values)`
    - `Format(template, tag)` constructs a tagged first-class representation value; `tag` must be a non-empty string; the tag is metadata only and does not affect rendering or display/debug output (**Experimental**, #292)
    - `format_template(fmt)` returns the original source template string from a `Format` value (**Experimental**, #294); `display(Format(...))` and `debug_repr(Format(...))` remain opaque as `<format>`
    - `format_tag(fmt)` returns `some(tag)` for a tagged `Format` value or `none("missing-format-tag")` for an untagged `Format` value (**Experimental**, #292)
    - `format_compose(parts)` creates a composed `Format` from an ordered list of raw string templates and `Format` values; rendering concatenates each piece rendered with the same values map; empty composition is valid; pieces share one input namespace (**Experimental**, #293)
    - see `docs/design/representation-system-and-format.md` for the focused representation and `Format` documentation
  - public flow helpers are prelude-backed wrappers: `lines`, `keep_some_else`, `rules`, `refine`, `each`, `collect`, `run`, plus `rule_*` compatibility constructors and preferred `step_*` constructors
  - public sink helpers are prelude-backed wrappers: `write`, `writeln`, `flush`
    - `config_provider(sources)` constructs an explicit immutable opaque provider; supported descriptors are `{kind: quote(values), values: map}`, Python-host `{kind: quote(environment)}`, and Python-host `{kind: quote(dotenv), path, required}`
    - `config_args(args)` purely normalizes an explicit string list such as `argv()` into `some({kind: quote(values), values: map})`; it accepts long option/value pairs, stops at `--`, and returns non-sensitive `config-source-invalid` for malformed string data
    - `.env` descriptors read the exact path once during construction using the narrow deterministic E13-3 grammar; optional absence is an empty source, required absence/read failure is `config-provider-failure`, unavailable capability is `config-source-unavailable`, and invalid UTF-8/grammar is `config-source-invalid`
  - `config_get(provider, key)` returns `some(exact_string)` (including empty) or `none("config-missing")`
  - `config_get_or(provider, key, default)` preserves found/empty values; only missing invokes the zero-argument default exactly once, wrapping ordinary results in `some(...)` and preserving returned Outcomes
  - `config_view(provider, prefix)` returns an inert one-argument callable; each call concatenates the exact prefix and logical name, delegates once to `config_get`, and preserves its Outcome
  - `secret_get(provider, key, purpose)` and `secret_get_or(provider, key, purpose, default)` protect successful values once; `protected_match("secret", value)` returns the exact protected subject
  - `secret_view(provider, prefix, purpose)` is the protected counterpart and preserves the exact R10 provider/purpose/carrier boundary; views add no source acquisition, defaults, conversion, caching, named access, or ambient lookup
  - generic representation construction/matching/stripping reject `"secret"`; protected values are not map keys and transport unchanged without container taint
  - diagnostic rendering recursively substitutes `<protected>`; output/format/serialization/resource/HTTP/host boundaries reject protected leaves before effects
  - `declassify(authority, protected_value)` is the sole reveal operation and requires an exact host-injected provider/purpose-scoped authority; success audits and returns an ordinary value
  - file, command, pipe, import, native-test, and serve-entry evaluation preserve the same explicit semantics; modes create no ambient provider, imports acquire only through explicit calls, serve snapshots precede activation, and requests do not refresh automatically
  - R13 E13-5 adds shared and Python-host conformance proof for standard-provider snapshots, normalized non-leaking failures, exact R10 protection/authority/audit behavior, and unchanged ordinary parse/Core IR forms; it adds no runtime surface
  - R13 E13-6 proves the existing Outcome-aware validated-pipeline composition, E13-7 synchronizes runnable release examples and public truth without runtime changes, and E13-8 completes audit/distillation without runtime changes; R13 is release-complete and remains Experimental, Python is the only implemented host, and shared/multi-host conformance remains Partial
  - Experimental Python DataStore builtins include `datastore_peer`, `datastore_capabilities`, `datastore_request`, `datastore_read`, `datastore_read_sheet`, `datastore_get`, `datastore_submit` and `datastore_transaction_peer`. The REPL supplies no binding or credentials. An embedding host can supply an experimental SQLite binding for `quote(sqlite_sql)` requests. Handles expire when peer exit starts.
  - R14 is complete through E14-15: `lifecycle_scope`/`lifecycle_child`/`lifecycle_context`/`lifecycle_repeat`/`lifecycle_config` are an Experimental parent/child/peer/repeated-element execution-scope core over ordinary calls and values, with no new syntax; `http_operation`/`web.http_send` add one inert closed HTTP-operation value and one narrow Python-host outbound transport capability, with a protected value in `headers` declassified only immediately before the one transport attempt; `@get`/`@post` are inert descriptor metadata activated only by the explicit `web.send_annotated` call; an R8 route handler may call either any number of times per request while the server stays active; E14-13 proves the whole combined surface holds at cross-cutting breadth (import/discovery inertness, sentinel-free rendering, combined failure ordering) with zero additional runtime code; and E14-14/E14-15 completed documentation synchronization and a **PASS** release truth audit with no runtime behavior — R14 is release-complete and remains Experimental, Python is the only implemented host, and shared/multi-host conformance remains Partial; see `docs/releases/R14.md` and `GENIA_STATE.md` section 9.8 (digest)
  - conversion stays explicit through ordinary Outcome-returning callables such as `parse_int`; callable Templates validate converted successes through existing pipeline rules. No ambient lookup or annotation injection is implemented
  - `examples/r10_validated_pipeline_proving_case.genia` is the executable E10-7 source-visible composition proof; authority injection and the authorized outbound fixture remain Python-reference-host test capabilities
  - raw CLI primitive: `argv`
  - public Python-host-only CLI helpers from `src/genia/std/prelude/cli.genia`: `cli_parse`, `cli_flag?`, `cli_option`, `cli_option_or`
  - R25-portable ref runtime helpers are exposed publicly through prelude-backed wrappers: `ref`, `ref_get`, `ref_set`, `ref_is_set`, `ref_update` (Python and C++ implemented/evidenced)
  - R25-portable local process runtime helpers are exposed publicly through prelude-backed wrappers: `spawn`, `send`, `process_alive?` (Python and C++ implemented/evidenced; Actor excluded)
  - phase-1 persistent associative map helpers are exposed publicly through prelude-backed wrappers: `map_new`, `map_get`, `map_put`, `map_has?`, `map_remove`, `map_count`, `map_items`, `map_item_key`, `map_item_value`, `map_keys`, `map_values`
  - minimal record validation helpers are exposed publicly through prelude-backed wrappers: `validate_required(field, record)` and `validate_field(field, predicate, expected, record)` return `some(record)` for valid map records and recoverable `err(...)` diagnostics for missing/invalid fields; `field` may be a flat name or simple dot-joined nested path such as `"patient.name"` for validation helper lookup and diagnostic metadata only; non-callable predicates remain runtime errors
  - validation diagnostic fields are Experimental and stable per producing layer rather than one universal schema: missing-field helper context has `field` and `reason`; invalid-field helper context also has `expected` and `actual`; either has `row` only when the input record contains it; `validate_record` field diagnostics have `field`, `status`, `reason`, and nested `context`, with outer `diagnostics`; `collect_validated` aggregate diagnostics have zero-based `index`, `kind`, `reason`, and wrapped `context`
  - `diagnostic_error(index, field, reason, context)` and `diagnostic_skipped(index, field, reason, context)` create ordinary field/index-aware maps with exact keys `index`, `field`, `kind`, `reason`, and `context` (**Experimental**, issue #393); caller values are preserved without coercion or context wrapping, including `none(...)`; `diagnostic_reason(diagnostic)` and `diagnostic_field(diagnostic)` reuse existing map lookup behavior; these helpers do not alter or automatically integrate with existing validation diagnostic layers
  - `validate_optional(field, record[, validator])` validates optional record fields (**Experimental**): missing field returns `none({field: field, reason: quote(missing_optional_field)})`; present field with no validator returns `some(value, {field: field})`; present field with validator preserves `some(...)`, keeps `err(...)` meaning while prefixing a `field` context entry to the full nested path when applicable, and normalizes validator `none(...)` to `err(quote(optional_field_validator_returned_none), ...)`; non-map record, non-callable validator, and validator returning non-Outcome are runtime errors
  - `validate_record(record, validators)` and `validate_record(record, validators, context)` compose field validators over one map record (**Experimental**): each validator callable in `validators` receives the original `record` and must return an Outcome; `some(...)` field results contribute present values to `clean_record`; `none(...)` means successful absence; `err(...)` results are aggregated into field-level diagnostics; success returns `some(clean_record, context?)`; failure returns `err(quote(record_validation_failed), context_with_diagnostics)`; non-map record, non-map validators, non-callable validators, and non-Outcome validator returns are runtime misuse errors
  - `collect_validated(results)` is a host-backed terminal builtin (Experimental, issue #383) that accepts a Seq-compatible source of Outcome items and returns `{clean: [...], diagnostics: [...]}`; `some(value)` contributes `value` to clean; `none(...)` and `err(...)` produce structured diagnostics with `index`, `kind` (`quote(skipped)` or `quote(error)`), `reason`, and `context`; does not create Sheets itself or change Outcome semantics — pass `clean` to `collect_sheet` for an explicit Sheet conversion
  - `collect_sheet(records)` is a host-backed terminal builtin (Experimental, issue #395) that accepts a Seq-compatible source (list or Flow) of plain map records and returns an immutable Sheet; empty input returns the same zero-shape Sheet as `sheet([])`; the first record's key order becomes column order and every later record must have exactly that key set (order-independent) or it fails with a `TypeError` naming the row and column; values are stored as ordinary cells with no coercion and Outcome values are not unwrapped — a bare `some`/`none`/`err` item is rejected as a non-map record
  - `render_csv(sheet)` is a host-backed pure builtin (Experimental, issue #396) that returns deterministic CSV text without writing it; headers follow Sheet column order, rows follow Sheet row order, CSV-sensitive fields are quoted with doubled quotes, and non-zero-column output ends in `\n`; supported fields are string, symbol, Integer, Decimal, Rational, Float64, boolean, and nil (numbers use existing scalar text without coercion), while composite and non-nil Outcome fields fail with a located `TypeError`; compose with `write(stdout, render_csv(report))` when output is required
  - `column(name, sheet)` extracts exact cells as a List. `with_column(name, values, sheet)` appends an explicit List to a new Sheet and requires a distinct canonical name and exactly the stored row count. Both are Experimental on the Python reference host; the bounded C++ host supports them under `sheet_values` (R31 CPP-6, #1330).
  - `map2(f, xs, ys)` applies an ordinary callback to two equal-length Lists in order. Ordinary outer `none` arguments propagate before validation. Outcome elements enter callbacks unchanged and returned Outcomes remain List elements. Experimental on the Python reference host, with C++ tracked for R33 (#1018).
  - `sheet_records(sheet)` is a pure eager **Experimental** builtin on the **Python reference host**: Sheet → reusable ordered List<Map>, one distinct Map per row with exact raw keys/cells in column order. Zero rows lose schema; r zero-column rows give r empty Maps. Sheet stays non-Seq. It does not unwrap Outcomes, mutate, coerce, perform IO or create a Flow; later Flow bounds cannot reduce its allocation. Non-Sheet input raises marked `TypeError("sheet_records expected a Sheet")`; ordinary arity/alias/module/parameter rules and entry runtime-name reservation apply. Protected sinks and lifecycle/validation behavior are unchanged. C++ `sheet_values` is **SUPPORTED** for its 46 shared cases (R31 CPP-6, #1330). See the [R29 release record](https://github.com/m0smith/genia-2026/blob/main/docs/releases/R29.md).
  - `sort_rows(before, sheet)` stably orders rows with a Boolean comparator over fresh row-pair Lists. Use `sheet |> sort_rows(before)`.
  - `inner_join(left_key, right_key, right, left)` matches legal keys, keeps every match in left-then-right order, and preserves the full output schema for empty results. Use `left |> inner_join(left_key, right_key, right)`. Both operations are Experimental on the Python reference host and the C++ host under `sheet_relational` (R31 CPP-7, #1346).
  - Run `genia examples/r31_relational_validated_report.genia` for a tested Python reference-host report with validation diagnostics, exact totals and stable CSV.
  - `row_get(row, column_name)` is a host-backed pure builtin (Experimental, issue #363) that returns the value paired with `column_name` in a row — a list of `[name, value]` pairs, the same shape `rows(sheet)` returns and `where`/`derive` row functions already receive; it does not take a Sheet directly; lookup uses the same column-name identity rules as `sheet`/`select`; a non-list row, a malformed row entry, or a missing column each fail with a located/named `TypeError`; introduces no new syntax
  - `validate_each(source, validator)` is a prelude-backed validation helper (Experimental, issue #392, issue #415) that applies a callable validator to each item of a list or Flow source and returns one Outcome per item; list input returns a list of Outcome values; Flow input returns a lazy Flow of Outcome values; `validator` must be callable and must return an Outcome (`some(...)`, `none(...)`, or `err(...)`); non-Outcome results raise `TypeError("validate_each expected validator to return an Outcome, received <type> at index <n>")`; for Flow input, non-Outcome validator failures occur when the returned Flow is consumed; output order matches source order; does not aggregate — compose with `collect_validated` for aggregation; `validate_each/3` and Sheet behavior are not implemented in this phase
  - `pairs(xs, ys)` is a pure Genia prelude function (not host-backed): zips two lists into `[[x, y], ...]` bounded by the shorter input; raises `TypeError` on non-list arguments
  - phase-2 primitive option model runtime:
    - `none` remains a runtime literal/value
    - public helpers such as `some`, `get`, `map_some`, `flat_map_some`, `then_get`, `then_first`, `then_nth`, `then_find`, `unwrap_or`, `is_some?`, `is_none?`, `some?`, `none?`, `or_else`, `or_else_with`, `absence_reason`, and `absence_context` are prelude-backed wrappers over host-backed option primitives
  - raw callback invocation: `apply_raw(f, args)` — language-contract host primitive; bypasses `none(...)` short-circuit; `args` must be a list
  - promises: `force`
  - pair primitives: `cons`, `car`, `cdr`, `pair?`, `null?`
  - Python-host-only simulation primitives (phase 2): explicit `rng(seed)` plus `rand`, `rand_int`, `rand_flow`, `rand_int_flow`, and `sleep`
  - Python-host-only bytes/json/zip bridge builtins (phase 1):
    - `utf8_encode`, `utf8_decode`
    - internal JSON bridge primitives: `_json_parse`, `_json_stringify`
    - public JSON wrappers: `json_parse`, `json_stringify`, `json_pretty`
    - public JSONL record helper: `parse_jsonl_record` (**Experimental**)
    - public CSV row helper: `parse_csv_row` (**Experimental**)
    - `zip_entries`, `zip_write`
    - `entry_name`, `entry_bytes`, `set_entry_bytes`, `update_entry_bytes`, `entry_json`
  - Python-host-only HTTP serving bridge builtins (phase 1):
    - internal primitives: `_serve_http`, `_with_headers`, `_cors`
    - public web-module exports in `std/prelude/web.genia`: `serve_http`, `get`, `post`, `route_request`, `response`, `with_headers`, `cors`, `json`, `text`, `ok`, `ok_text`, `bad_request`, `not_found`
    - `with_headers(headers, response)` returns a new response with lowercase merged names; supplied headers win case-insensitive collisions and inputs are not mutated
    - `cors(policy, handler)` wraps one handler, answers true browser preflight with a bodyless `204`, and decorates ordinary responses through `with_headers`; the closed policy optionally configures `origin`, `methods`, and `headers`
    - this public HTTP helper surface is Python reference host behavior in this phase (**Python-host-only**), not a shared cross-host contract category
  - Python-host-only resource IO bridge builtins (phase 1, Experimental):
    - import via `import resource as res`; use exports via dot syntax (`res.read_text(ref)`, etc.)
    - `ResourceRef` is a plain Genia map `{uri: string, backend: "fs"}`; constructed by `res.resource_ref(path)`
    - `ResourceMeta` is a plain Genia map `{exists: boolean, size?: integer, backend: string}`
    - public module exports: `resource_ref`, `discover`, `read_text`, `read_bytes`, `write_text`, `write_bytes`, `delete`, `copy`, `resource_meta`, `resource_capabilities`
    - `discover(root_ref)` returns a lazy, recursive, single-use `Flow` of `ResourceRef` maps (files only, no directories)
    - all failures return structured `none(...)` with locked reason strings: `resource-not-found`, `resource-read-error`, `resource-write-error`, `resource-delete-error`, `resource-copy-error`, `resource-meta-error`, `resource-unsupported`, `resource-malformed-ref`
    - `fs` backend only in this phase; does not deprecate `read_file`/`write_file`
  - string runtime helpers are exposed publicly through prelude-backed wrappers: `byte_length`, `is_empty`, `concat`, `contains`, `starts_with`, `ends_with`, `find`, `split`, `split_whitespace`, `join`, `trim`, `trim_start`, `trim_end`, `lower`, `upper`, `parse_int`
  - constants: `pi`, `e`, `true`, `false`, legacy alias `nil`
- flow runtime (phase 1):
  - `stdin |> lines` creates a lazy single-use flow
  - Flow is a runtime value family; Flow/value crossing still depends on explicit bridge/stage helpers such as `lines` and Flow-side `collect` / `run`
  - Seq is the semantic abstraction for ordered value production.
    - List is the eager reusable Seq-compatible value.
    - Flow is the lazy single-use Seq-compatible value.
    - Iterator is a host implementation detail.
  - binding `stdin` into a flow does not read all input up front
  - `stdin()` still returns cached full stdin lines for compatibility
  - `_seq_transform(initial_state, step, source)` is an internal kernel primitive for shared list/Flow transformation mechanics; it preserves source kind, is not an ordinary user-callable Genia name, and does not create a public Seq surface
  - explicit adapter: `as_seq(list_or_string)` — converts a list or string into a Seq-compatible ordered source; strings remain atomic unless passed to `as_seq`
  - transforms: `lines`, `tee`, `merge`, `zip`, `scan`, `keep_some`, `keep_some_else`, `map`, `filter`, `take`, `rules`
  - stdlib aliases: `head(flow)`, `head(n, flow)`
  - Seq-compatible sinks/materialization: `each`, `run`, `collect` accept list or Flow; raw `stdin` is not directly Seq-compatible and must be adapted through `stdin |> lines` first
  - the host Flow kernel remains intentionally small:
    - lazy pull-based single-use flow mechanics
    - source/runtime integration
    - sink/materialization boundaries
  - consuming the same flow twice raises `RuntimeError("Flow has already been consumed")`
  - `tee(flow)` returns `[left_flow, right_flow]` as a public two-element list pair
  - `merge(pair)` and `zip(pair)` accept the two-element list pair produced by `tee(flow)`
  - `take`/`head` perform early upstream termination without over-reading one extra item (normal completion)
  - short-circuiting flow consumers and downstream broken-pipe termination stop generator-backed upstream work promptly
  - invalid flow-source misuse fails with clear Genia-facing runtime errors instead of leaked Python iterator errors
  - `rules(..fns)` is stateful:
    - each rule runs as `(record, ctx)`
    - running `ctx` starts as `{}` and persists across input items
    - `rules()` is the identity stage
    - orchestration/defaulting/most contract validation now live in `src/genia/std/prelude/flow.genia`
    - the host rules kernel consumes normalized rule output from prelude rather than providing user-visible defaults itself
    - contract violations raise runtime errors prefixed with `invalid-rules-result:`
  - `keep_some_else(stage, dead_handler, flow)` is explicit dead-letter routing for Option-returning per-item stages:
    - `stage` receives the original raw item
    - `some(value)` continues on the main output flow as `value`
    - `none(...)` drops that item from the main output flow and calls `dead_handler(original_item)`
    - non-Option stage results raise a clear user-facing error
    - this helper does not change ordinary `|>` semantics or introduce a second live flow output
  - `keep_some(flow)` / `keep_some(stage, flow)` are keep-only Flow helpers:
    - they unwrap `some(value)` to `value`
    - they drop `none(...)`
- shell pipeline stage (Python-host-only, experimental):
  - `$(command)` executes a shell command as a pipeline stage
  - pipeline value is materialized to stdin bytes: strings→UTF-8, lists/flows→newline-joined display, numbers/bools→display
  - stdout captured as UTF-8 string; single trailing newline stripped
  - empty stdout → `none("empty-shell-output")`
  - non-zero exit → `RuntimeError("shell stage: command failed (exit <code>): <command>")`
  - Option propagation: `none(...)` short-circuits; `some(x)` unwraps, result re-wrapped
  - `$(...)` outside a pipeline is a `SyntaxError`
  - not part of portable Core IR; Python-host-only in this phase
  - distinct from `execution.process` (`import execution`): this stage
    remains nonportable host-shell text execution, while
    `execution.process` is structured direct execution (exact argv, no
    shell, no `PATH` search) under a portable contract currently
    implemented by Python — see `GENIA_STATE.md` section 9.40
- promises:
  - `delay(expr)` captures an unevaluated expression plus its lexical environment
  - `force(promise)` evaluates once and memoizes the successful value
  - `force(x)` returns non-promise values unchanged
  - failed forcing leaves the promise unforced, so a later `force(...)` retries
  - promises are ordinary delayed values and are separate from Flow
- streams (stdlib layer):
  - stream nodes are built from pairs plus delayed tails
  - `stream_cons(head, tail_fn)` delays `tail_fn()`
  - `stream_head` / `stream_tail` expose stream structure
  - `stream_map` and `stream_filter` build lazy derived streams
  - `stream_take` materializes a prefix as an ordinary list
  - streams are distinct from Flow
- Option/list notes:
  - `first([])` and `last([])` return `none("empty-list")`
  - `nth(index, list)` returns `none("index-out-of-bounds", { index: i, length: n })` when out of range
  - `find(string, needle)` returns `some(index)` or `none("not-found", { needle: needle })`
  - `parse_int(string)` returns `some(int)` or `none("parse-error", context)`
  - `find_opt(predicate, list)` returns `none("no-match")` when nothing matches
  - canonical maybe-aware lookup: `get(key, target)`; `get?(key, target)` remains as a compatibility alias
  - compatibility aliases: `first_opt` for `first`, `nth_opt` for `nth`
  - prefer `get`, `first`, `last`, `nth`, string `find`, and `find_opt` in new examples; compatibility surfaces now return the same structured absence family but are still secondary in docs
  - explicit Option helpers still exist for direct Option values and higher-order use: `map_some`, `flat_map_some`, `then_get`, `then_first`, `then_nth`, `then_find`, `none?`, `some?`, `or_else`, `or_else_with`, `absence_reason`, `absence_context`
  - canonical direct pipeline style is:
    - `record |> get("a") |> get("b") |> get("c")`
    - `data |> get("items") |> then_nth(0) |> then_get("name")`
  - canonical recovery wraps the whole pipeline result:
    - `unwrap_or("unknown", record |> get("profile") |> get("name"))`
    - `unwrap_or(0, fields(row) |> nth(5) |> parse_int)`
  - plain stages lift over `some(...)` in pipelines:
    - `some(3) |> inc` returns `some(4)` when `inc(x) = x + 1`
  - `map_some` / `flat_map_some` unwrap only at their explicit helper boundary
  - `then_get`, `then_first`, `then_nth`, and `then_find` accept raw targets, `some(target)`, or `none(...)`
  - `sum(xs)` expects a plain list of numbers; use `keep_some(...)`, `keep_some_else(...)`, or per-item `unwrap_or(...)` before `collect |> sum`
  - `some(nil)` now renders as `some(none("nil"))`
  - REPL/debug rendering preserves structured absence syntax directly:
    - `none("missing-key", {key: "name"})`
    - `none("index-out-of-bounds", {index: 8, length: 2})`
    - `some(none("nil"))`
  - public evaluator result boundaries normalize raw host `None` to `none("nil")`, including empty top-level program results returned through `run_source(...)`
  - `some?` / `none?` are the preferred short predicate names; `is_some?` / `is_none?` remain supported aliases
- cell semantics (phase 1 fail-stop):
  - cells queue asynchronous updates and run them one at a time
  - failed updates preserve prior state, cache an error string, and mark the cell failed
  - failed cells reject future `cell_send` and `cell_get`
  - `cell_error(cell)` returns `none` or `some(error_string)`
  - `restart_cell(cell, new_state)` clears failure and discards queued pre-restart updates
  - nested `cell_send` calls made during an update are committed only if that update succeeds
- CLI pipe mode:
  - `-p` / `--pipe` run the provided stage expression over `stdin |> lines`, then consume the final Flow automatically
  - pipe mode expects a single stage expression, not a full standalone program
  - explicit `stdin` and explicit `run` are rejected with a clear error
  - if the stage expression does not produce a flow for the automatic final `run`, pipe mode reports a clear user-facing error
  - `collect_validated` record-pipeline aggregate results have a targeted diagnostic that names the original stage expression and suggests `-c/--command` mode or explicit print-with-empty-Flow as alternatives (Python reference host)
  - if a pipe-mode stage receives the whole Flow where it expected one item, the error points toward Flow stages such as `map(...)`, `filter(...)`, `each(...)`, `keep_some(...)`, or toward `-c` / file mode for reducers such as `sum`
  - common `some(...)` mismatch errors in pipe mode add a note pointing toward explicit Option helpers such as `flat_map_some(...)`, `map_some(...)`, and `then_*`, while keeping the stage text Genia-facing
  - pipe mode bypasses the `main` convention
  - no `pipe(...)` helper function exists in this phase
- output routing:
  - `print(...)` writes to `stdout`
  - `log(...)` writes to `stderr`
  - `display(value)`, `debug_repr(value)`, and `format(template_or_format, values)` return strings and do not write to `stdout` or `stderr`
  - `write(sink, value)` / `writeln(sink, value)` are public prelude-backed wrappers over the host sink bridge
  - `flush(sink)` is a public prelude-backed wrapper over the host sink bridge
  - broken pipe on `stdout` output in command/file execution is treated as normal downstream termination without a Python traceback
  - flow-driven stdout writes use the same quiet broken-pipe path
  - REPL results go to `stdout`; REPL and command/file diagnostics go to `stderr`

## Symbols and quote

`quote(expr)` returns the unevaluated structure of `expr` as runtime data.

```genia
quote(x)
quote([a, b, c])
quote(1 + 2)
```

Current behavior:

- `quote(x)` returns a symbol value distinct from the string `"x"`
- `quote([a, [b, c]])` returns nested pair chains of symbols
- `quote(1 + 2)` returns the data form `(app + 1 2)`, not `3`
- quoted maps preserve key shape:
  - `quote({a: 1})` uses symbol key `a`
  - `quote({"a": 1})` uses string key `"a"`
- quoted list-like forms use pairs ending in `nil`
- quoted source applications use the explicit tag form `(app operator operand1 operand2 ...)`
- ordinary list literals remain ordinary list values
- there is no `'x` shorthand in this phase

## Quasiquote

`quasiquote(expr)` constructs the same data representation as `quote(expr)`, but selected parts may be evaluated with `unquote(...)`.

```genia
x = 10
quasiquote([a, unquote(x), c])
```

Current behavior:

- this produces the data form `(a 10 c)`
- non-unquoted identifiers still become symbols
- plain subexpressions are not evaluated automatically

Nested quasiquote example:

```genia
x = 7
quasiquote([a, quasiquote([b, unquote(x)]), c])
```

- this produces `(a (quasiquote (b (unquote x))) c)`
- inner `unquote(x)` belongs to the inner quasiquote, not the outer one

Splicing example:

```genia
xs = [1, 2]
quasiquote([a, unquote_splicing(xs), b])
```

- this produces `(a 1 2 b)`

Failure cases:

- `unquote(1)` outside quasiquote raises a clear runtime error
- `quasiquote(unquote_splicing(xs))` raises a clear runtime error because splicing is only valid in quasiquoted list context

## Programs-as-data helpers

Genia now includes a small syntax helper layer for quoted expressions.

Current note:

- the parser/quote/quasiquote substrate remains host-backed
- most user-facing selectors and structural helpers now live in `src/genia/std/prelude/syntax.genia`

Lambda detection:

```genia
lambda_expr?(quote((x) -> x + 1))
```

- this returns `true`

Application inspection:

```genia
operator(quote(f(1, 2)))
operands(quote(f(1, 2)))
application_expr?(quote([f, 1, 2]))
```

- `operator(...)` returns `f`
- `operands(...)` returns `(1 2)` as the current quoted operand tail
- `application_expr?(quote([f, 1, 2]))` returns `false`

Match inspection:

```genia
branches = match_branches(quote(0 -> 1 | x ? x > 0 -> x))
branch_has_guard?(car(branches))
branch_has_guard?(car(cdr(branches)))
```

- this returns `false` and `true`

Assignment inspection:

```genia
assignment_name(quote(x = 10))
assignment_value(quote(x = 10))
```

- these return `x` and `10`

Current note:

- the helper layer reuses the existing quote/quasiquote representation
- quoted source applications use the explicit `(app ...)` tag
- quoted pair/list data remain plain data and are not classified as applications

## Metacircular evaluation

Genia now includes a minimal phase-1 metacircular evaluator over quoted expressions.

Current note:

- metacircular environment/runtime substrate remains host-backed
- evaluator dispatch and helper glue live in `src/genia/std/prelude/eval.genia`
- unsupported quoted forms still fail clearly instead of widening evaluator coverage

Basic evaluation:

```genia
eval(quote(42), empty_env())
```

- this returns `42`

Lambda / application example:

```genia
eval(quote(((x) -> x + 1)(5)), empty_env())
```

- this returns `6`

Closure example:

```genia
expr = quote({
  make_adder = (n) -> (x) -> x + n
  add5 = make_adder(5)
  add5(10)
})
eval(expr, empty_env())
```

- this returns `15`

Quoted match example:

```genia
matcher = eval(quote(x ? x > 0 -> x | _ -> 0), empty_env())
[apply(matcher, [5]), apply(matcher, [-1])]
```

Python host: `empty_env()` is based on the runtime scope, so entry-program names are not implicitly visible to `eval`; supply them with `define(empty_env(), quote(name), value)`. Raw `doc`/`meta`/`help` read inside `eval` resolve names in the meta frame, including names supplied by `define`/`extend`.

- this returns `[5, 0]`

Current limits:

- supported quoted forms are self-evaluating literals, symbols, quotes, assignments, lambdas, match/case expressions, applications, and blocks
- `eval` is only defined for the supported expression families

## String parsing

`parse_int` turns strings into integers with explicit, predictable rules.

```genia
parse_int("42")
parse_int("  -17  ")
parse_int("ff", 16)
```

Current behavior:

- `parse_int(string)` returns `some(int)` on success
- `parse_int(string, base)` accepts bases `2..36`
- invalid integer text returns `none("parse-error", context)`
- surrounding whitespace is ignored
- leading `+` / `-` is supported
- non-string input raises `TypeError`

## Lexical assignment

Genia now supports lexical rebinding with the existing `name = expr` syntax.

```genia
{
  x = 1
  x = 2
  x
}
```

Current behavior:

- the block returns `2`
- assignment updates the nearest existing lexical binding when one exists
- otherwise it creates a name in the current scope
- function parameters are assignable lexical bindings

Closures observe rebinding through their captured environment:

```genia
make_counter() = {
  n = 0
  () -> {
    n = n + 1
    n
  }
}
```

Failure case:

```genia
{
  (1 + 2) = 3
}
```

- raises `SyntaxError("Assignment target must be a simple name")`

## Promises

Promises support delayed evaluation without using the Flow runtime.

```genia
force(delay(1 + 2))
```

Current behavior:

- this returns `3`
- `delay(expr)` does not evaluate `expr` immediately
- promises capture lexical scope the same way closures do
- `force(x)` returns `x` unchanged when `x` is not a promise

Memoization example:

```genia
{
  n = 0
  p = delay({
    n = n + 1
    n
  })
  [force(p), force(p), force(p)]
}
```

- this returns `[1, 1, 1]`

Pair-tail example:

```genia
ones() = cons(1, delay(ones()))
car(force(cdr(ones())))
```

- this returns `1`

Failure case:

- if forcing raises, the promise remains unforced and a later `force(...)` retries evaluation

## Streams

Streams are ordinary delayed data built in stdlib from pairs plus promises.

```genia
ones() =
  stream_cons(1, () -> ones())

stream_take(3, ones())
```

Current behavior:

- this returns `[1, 1, 1]`
- the stream tail stays delayed until `stream_tail(...)` / `force(...)`
- streams are reusable pure data, not Flow values

Natural numbers:

```genia
from(n) =
  stream_cons(n, () -> from(n + 1))

stream_take(5, from(1))
```

- this returns `[1, 2, 3, 4, 5]`

Mapped stream:

```genia
from(n) =
  stream_cons(n, () -> from(n + 1))

stream_take(5, stream_map((x) -> x * 2, from(1)))
```

- this returns `[2, 4, 6, 8, 10]`

Failure/edge note:

- `stream_take(1, from(1))` returns `[1]` without trying to realize the rest of the infinite stream

## Pairs

Pairs are immutable two-field values.

```genia
cons(1, 2)
cons(1, cons(2, nil))
```

Current behavior:

- `car(cons(1, 2))` returns `1`
- `cdr(cons(1, 2))` returns `2`
- `pair?(cons(1, nil))` is `true`
- `null?(nil)` is `true`
- lists built from pairs end in `nil`
- ordinary list literals such as `[1, 2, 3]` are still separate list values in this phase

## REPL commands

**PYTHON REFERENCE HOST (host-local commands, not portable REPL semantics):**

- `:help`
- `:env` (lists the entry scope's bindings, including runtime-owned names the program declared; runtime and autoloaded bindings are not listed, except runtime-owned names the program bound successfully)
- `:quit`
- `help()` for the public stdlib/help overview
- `help(name)` to inspect named-function, prelude, or registered public Python-host metadata

## Tail calls

Tail-position calls are guaranteed to run in constant stack space.

```genia
sum_to(n, acc) =
  (n, acc) ? n == 0 -> acc |
  (n, acc) -> sum_to(n - 1, acc + n)

sum_to(100000, 0)
```

This works in the current runtime without growing the Python call stack.

Non-tail recursion is different:

```genia
bad(n) =
  (n) ? n == 0 -> 0 |
  (n) -> 1 + bad(n - 1)
```

This recursive shape is not in tail position and can still hit Python recursion limits.

## Not implemented (current)

- regex patterns / extglob operators
- `$1` / `$2` / `ARGV`-style special CLI syntax
- general host interop / FFI
- general member access and indexing syntax
- a language-level scheduler (concurrency is host-thread based)
- full Flow runtime system beyond phase 1 (async scheduling, multi-port stages, richer cancellation/backpressure controls)
- quote sugar (`'x`) and macros
- mutable pairs

## Conditionals in Genia

- Genia does **not** use `if` or `switch`.
- All branching is expressed through pattern matching.
- There is no dedicated conditional keyword.

## CLI args model (list-first)

- `argv()` remains the raw host-backed trailing command-line args primitive and returns a plain list of strings.
- Positional-only CLI programs should pattern match directly on that list.
- public CLI helper names are thin prelude wrappers in `src/genia/std/prelude/cli.genia`.
- `cli_parse(args)` returns `[opts, positionals]` where `opts` is a persistent map.
- `cli_parse(args, spec)` supports minimal map spec keys:
  - `flags`: list of names forced to boolean
  - `options`: list of names forced to consume values
  - `aliases`: map alias->canonical name
- the host bridge for CLI parsing is intentionally small:
  - raw `argv()`
  - spec normalization/validation
  - token character decomposition
  - deterministic CLI-specific error raising
- the option-parsing walk itself now lives in prelude/Genia code
- This layer does **not** add shell tokenization, dotted access syntax, or `$` positional variables.

## Program entrypoint behavior

- In **file mode** and **`-c` command mode**, Genia applies a runtime `main` convention after top-level evaluation:
  1. If `main/1` exists, it runs `main(argv())`.
  2. Else if `main/0` exists, it runs `main()`.
  3. Else, no entrypoint call is made (existing behavior is preserved).
- In **pipe mode** (`-p` / `--pipe`), Genia runs the wrapped flow directly and does not apply the `main` convention.
- In **REPL mode**, no automatic `main` invocation is performed.
- `main` remains a normal function name (not syntax).

## Simulation primitive semantics

- `rng(seed)` returns an explicit RNG state and raises:
  - `TypeError` when `seed` is not an integer
  - `ValueError` when `seed < 0`
- `rand()` returns a host-RNG float in `[0, 1)`.
- `rand(rng_state)` returns `[next_rng_state, float]` using a deterministic explicit RNG sequence.
- `rand_int(n)` returns an integer in `[0, n)` and raises:
  - `TypeError` when `n` is not an integer
  - `ValueError` when `n <= 0`
- `rand_int(rng_state, n)` returns `[next_rng_state, int]` using the same deterministic explicit RNG sequence and raises:
  - `TypeError` when `rng_state` is not an explicit RNG value
  - `TypeError` when `n` is not an integer
  - `ValueError` when `n <= 0`
- `sleep(ms)` blocks execution for `ms` milliseconds and raises:
  - `TypeError` when `ms` is not numeric
  - `ValueError` when `ms < 0`

The explicit seeded RNG is reproducible: the same seed yields the same sequence on the current Python host.
These are blocking/runtime primitives only; they do not introduce scheduler/async runtime behavior.

## Bytes / JSON / ZIP bridge semantics

- `utf8_encode(string)` returns an opaque bytes wrapper value.
- `utf8_decode(bytes)` decodes UTF-8 and raises `ValueError` for invalid byte sequences.
- `json_parse(string)` parses JSON and returns parsed value or `none("json-parse-error", context)`.
  - JSON objects become runtime map values (same family used by `map_new`/`map_put`).
- `json_stringify(value)` renders deterministic pretty JSON (`indent=2`, sorted keys) or returns `none("json-stringify-error", context)`.
- `json_pretty(value)` remains a compatibility alias for `json_stringify(value)`.
- `json_decode(string_or_bytes)` (**Experimental**) is the portable R9 boundary. Success is `some(represent("json", ordinary_root), context)`; malformed JSON, invalid UTF-8, duplicate names, out-of-range numbers, invalid Unicode, or excessive nesting are normalized `err` Outcomes.
- `json_encode(value)` (**Experimental**) accepts a supported ordinary value or one outer `json`-represented value and returns `some(text, context)`. Unsupported values return `err`; output is two-space-indented with sorted object names and preserved array order.
- `json_schema(json_represented_schema)` (**Experimental**) compiles the closed structural subset `type`/`properties`/`required`/`items`/boolean `additionalProperties` into an ordinary callable Outcome Template. Unsupported keywords and malformed schemas return normalized `err` Outcomes rather than being ignored.
- `examples/r9_composed_json_template_pipeline.genia` is the directly tested E9-7 integration case: represented JSON records are matched through a JSON Schema-derived `Person` Template and aggregated with existing Outcome validation helpers; it adds no new semantics.
- The portable domain uses safe integers through ±9007199254740991, exact Decimal fraction/exponent values satisfying `stable_json_decimal` (R23 E23-3/E23-4, issue #915/#921 -- never a host binary64 float; NaN/infinity remain invalid), Unicode scalar strings, string object names, and at most 128 nested containers. It adds no JSON-specific runtime value class or Core IR node.
- `json_parse`, `json_stringify`, `json_pretty`, and `parse_jsonl_record` are not aliases for the representation-aware boundary and keep their own `none(...)` failure shape. R23 E23-5 (issue #923) gave them the same lexical Decimal decode as the strict boundary (a fraction/exponent token always decodes to an exact Decimal, never a host float) plus Decimal/terminating Rational/finite Float64 encode support, deliberately without the `stable_json_decimal` stability gate -- legacy JSON tolerance still never rejects a syntactically valid number.
- `parse_jsonl_record(line)` (**Experimental**) parses one JSONL string line into an Outcome for record-oriented pipelines:
  - every recoverable Outcome context includes the exact original input string as `line: <original_line>`
  - valid JSON object → `some(parsed_record, context)` with `kind: quote(jsonl_record)`, `status: quote(parsed)`, `reason: quote(parsed)`, `line: <original_line>`
  - blank or whitespace-only line → `none("blank_line", context)` with `kind: quote(jsonl_record)`, `status: quote(skipped)`, `reason: quote(blank_line)`, `line: <original_line>`
  - malformed JSON → `err(quote(invalid_jsonl_record), context)` with `status: quote(error)`, `message: "..."`, `line: <original_line>`, `column: <col>` (1-based column position from JSON parse error)
  - valid JSON that is not an object → `err(quote(jsonl_record_not_object), context)` with `status: quote(error)`, `value_type: <type_symbol>` (one of `list`, `string`, `number`, `bool`, `null`), `line: <original_line>`
  - non-string input is a runtime/type misuse error
  - does not change `json_parse` behavior; additive helper only
- `parse_csv_row(line)` and `parse_csv_row(headers, line)` (**Experimental**) parse one CSV row string into an Outcome for record-oriented pipelines:
  - supported row subset: comma delimiter, double-quote quoting, quoted commas, doubled quotes inside quoted fields, empty fields, no automatic trimming
  - unsupported: multiline quoted fields, alternate delimiters/quote characters, escape options, comments, dialect options, automatic type inference, file-level CSV reading, and Sheet conversion
  - every recoverable Outcome context includes the exact original input string as `line: <original_line>`
  - `parse_csv_row(line)` valid non-blank row → `some(fields, context)` with `kind: quote(csv_row)`, `status: quote(parsed)`, `reason: quote(parsed)`, `field_count: <n>`, where `fields` is a list of strings
  - `parse_csv_row(headers, line)` valid non-blank row → `some(record, context)` with the same status/reason plus `header_count: <n>`, where `record` maps each header string to the parsed field string at the same position
  - blank or whitespace-only line → `none("blank_line", context)` with `status: quote(skipped)`, `reason: quote(blank_line)`
  - malformed row data (unterminated quote, quote in an unquoted field, data after a closing quote, or an embedded newline/carriage return) → `err(quote(invalid_csv_row), context)` with `status: quote(error)`, `message: "..."`
  - header/field count mismatch → `err(quote(csv_header_mismatch), context)` with `status: quote(error)`, `field_count: <n>`, `header_count: <n>`
  - non-string line, non-list headers, non-string header items, empty header names, and duplicate header names are runtime/type misuse errors, not recoverable Outcomes
  - does not change `json_parse` behavior; additive helper only
- `zip_entries(path)` returns an eager list of zip entry wrapper values in archive order.
- `zip_write(entries, path)` writes entries in order and returns `path`.
  - It also accepts `(path, entries)` to stay pipeline-friendly with the current `|>` call-shape rules.

## Demo note: ants simulation example

- `examples/ants.genia` is the canonical deterministic pure colony simulation demo.
- It threads an explicit world value through `step(world) -> world2`, keeps RNG state in that world, and uses seeded `rand_int(rng_state, n)` only for weighted movement choice.
- The implemented colony behavior includes nest/home region handling, food pickup and return, pheromone deposit, pheromone evaporation, and direction-aware movement bias.
- `examples/ants_terminal.genia` is a blocking terminal developer UI over the same colony model. It renders nest, food, ants, carrying ants, and pheromone heat, plus a stats panel with seed, mode, evolve, remaining steps, ants, carrying count, delivered food, remaining food, pheromone total, active trail count, and delay.
- Terminal UI flags: `--seed`, `--ants`, `--steps`, `--delay`, `--size`, and `--mode pure|actor`.
- Same seed plus same config gives the same progression for a given mode.
- These demos use builtins only (`map_*`, explicit `rng(seed)` + `rand_int(rng_state, n)`, `sleep`, `print`, terminal helpers) with no new syntax.
- The terminal UI does not use `stdin_keys` and does not provide pause/step/quit key controls; speed and length are controlled by CLI flags.
- `examples/ants_actor.genia` provides the actor/coordinator mode for comparison; it is an optional coordination layer over the pure world-step model and does not provide a scheduler/event loop abstraction.
- actor helpers remain public Python-host behavior in this phase; they are not promoted to a shared cross-host contract here.
- `examples/ants_web.genia` is a browser viewer over the same simulation using the current host-backed `web.serve_http` helper. It serves static HTML/CSS/JS plus JSON endpoints: `GET /state`, `POST /reset`, and `POST /step`.
- The browser uses Canvas rendering and client-side repeated `/step` calls for run/pause controls. It is not a browser-native Genia runtime, a browser playground runtime, WebSockets, SSE, or a richer server runtime.
