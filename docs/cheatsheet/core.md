# Note: Examples in this cheatsheet are validated by the Semantic Spec System where covered. Active shared semantic spec categories: parse, ir, eval, cli, flow, error. Coverage is partial and experimental; Python is the full-language reference host and C++ is the bounded R24 production host. See GENIA_STATE.md for authoritative status.

# Genia Core Cheatsheet

Dense reference of currently implemented features.
If anything here disagrees with GENIA_STATE.md, GENIA_STATE.md wins.

Validation: runnable snippets include `[case: <id>]` markers and are executed by pytest. Examples are classified as **Valid** if directly tested, **Likely valid** if not directly tested, **Illustrative** if not runnable, or **Invalid** if contradicted by implementation.

Model B `name =: expr` is an **immutable binding in Python** (optional
capability `immutable_bindings`; no C++ support): a fresh name in the current
scope, rejected before its initializer if the name is already bound there or (at entry
scope only) is runtime-owned, and later `name = ...` fails before evaluating the right-hand side.
Ordinary pattern/guard headers execute on the Python host as default-open clauses
(declaration order, first match). Closed `f(x) =: body` groups also execute on Python (Experimental
`closed_functions`; no C++ support): one atomic publication, and the committed
callable renders `<closed-function f>`.

<!-- [case: core-immutable-binding-shallow] -->
```genia
r =: ref(0)
ref_set(r, 5)
ref_get(r)
```
Classification: **Valid** (directly tested, Python only)

## Language Forms

| Category | Forms | Notes |
| --- | --- | --- |
| literals | `1`, `"x"`, `true`, `false`, `nil`, `none`, `[a, b]`, `{k: v}` | `nil` normalizes to `none("nil")` |
| function | `f(x) = expr` | named functions are first-class |
| lambda | `(x) -> expr`, `([a, b]) -> expr`, `(..xs) -> expr` | single-arm pattern lambdas and varargs supported |
| assignment | `name = expr` | lexical define/rebind |
| immutable binding | `name =: expr` | fresh, shallow-immutable binding in the current scope (Python only) |
| annotations | `@doc "..."`, `@meta {...}`, `@since "..."`, `@deprecated "..."`, `@category "..."`, `@route {...}`, `@server {...}`, `@cors {...}` | top-level metadata; Experimental R8 descriptors are inert |
| block | `{ expr1 expr2 ... }` | returns final expression |
| pipeline | `x |> f |> g` | explicit pipeline IR stage list |
| quote | `quote(expr)`, `quasiquote(expr)` | programs-as-data helpers exist |
| delay | `delay(expr)` + `force(promise)` | stream prelude uses this |
| import | `import mod`, `import mod as alias` | module value + dot access |

## Pattern Matching

| Pattern | Example |
| --- | --- |
| wildcard | `_` |
| binding | `x` |
| literal | `0`, `"ok"`, `true` |
| tuple | `(x, y)` |
| list + rest | `[x, ..rest]` |
| map (partial) | `{name}`, `{name: n}` |
| Outcome constructor | `some(x)`, `some(x, ctx)`, `none`, `none(reason)`, `none(reason, ctx)`, `err(reason)`, `err(reason, ctx)` |
| named Template | declaration: `pattern Name(value) = body`; pattern use: `Name(inner)`; direct call: `Name(value)` |
| refinement Template | `refinement_match(predicate, value)`; true preserves the subject, false is a mismatch |
| open map Template | `open_shape_match({field: Template}, value)`; listed fields required, extras preserved |
| exact map Template | `exact_shape_match({field: Template}, value)`; precisely listed fields required |
| represented value | `represent(facet, value)`; observe with `representation_match(facet, value)`; explicitly remove with `strip_representation(facet, value)` |
| JSON representation boundary | `json_decode(text_or_bytes)` and `json_encode(value)` return Outcomes; decoded roots carry one outer `"json"` facet |
| JSON Schema Template | `json_schema(json_represented_schema)` compiles the supported structural subset into an Outcome containing a callable Template |
| configuration provider | adapt explicit raw args with `config_args(args)`; construct explicit sources with `config_provider` or fixed conventional sources with `config_standard(overrides, args[, dotenv_path])`; lookup with `config_get`/`config_get_or`; qualify with `config_view` or protected `secret_view` — **Experimental** |
| protected secret | `secret_get(provider, key, purpose)`, missing-only `secret_get_or(provider, key, purpose, default)`, and `protected_match("secret", value)` — **Experimental** |
| guard | `(x) ? x > 0 -> ...` |

Outcome matcher bodies return `some(...)`, `none(...)`, or `err(...)`; `err(...)` is recoverable failure and does not fall through as absence. A named Template is an Experimental first-class one-argument Outcome matcher: it can be stored, passed, returned, imported, called, or used by higher-order functions. Direct calls return the matcher Outcome unchanged.

Carrier facets are Experimental ordered layers. A representation-aware named Template returns `representation_match(...)`; matching consumes one requested outer layer, while ordinary transport preserves the represented value and generic display/debug output remains `<represented>`.

`json_decode`/`json_encode` are the Experimental portable JSON boundary. Decode success contains one `"json"`-represented ordinary root; encode accepts that value or a supported ordinary JSON-domain value. Duplicate names, unsafe/non-finite numbers, invalid UTF-8/Unicode, nesting beyond 128 containers, malformed input, and unsupported encoding values are `err` Outcomes. A fraction/exponent JSON number token decodes to an exact Decimal, never a host float, on either boundary; a Decimal failing the `stable_json_decimal` stability check is a strict `json_decode`/`json_encode` `err(json_number_out_of_range, {cause, ...})`, while legacy `json_parse`/`json_stringify` (R23 E23-5) is deliberately more permissive — it still accepts any syntactically valid number and now also encodes Decimal/terminating Rational/finite Float64 values using the same canonical digits as the strict boundary.

`json_schema` is Experimental and intentionally limited: each schema node requires `type`; object `properties`/`required`, array `items`, primitive types, and boolean `additionalProperties` are supported. Unsupported keywords fail compilation and are never ignored.

For the complete boundary → representation match → schema Template → Outcome aggregation composition, run `examples/r9_composed_json_template_pipeline.genia`. Classification: **Valid** (directly tested, Experimental integration example).

Configuration/protected acquisition is explicit and Experimental. `config_args(args)` purely normalizes explicit long option/value strings into an R10 values descriptor, stops at `--`, and returns non-sensitive `config-source-invalid` for malformed data; it does not read process state. Provider sources are immutable snapshots ordered highest to lowest precedence; E13-3 `.env` descriptors snapshot one exact path once with deterministic UTF-8/key/value parsing and no discovery, interpolation, or refresh. `config_get` returns exact-string `some(...)` (including empty) or `none("config-missing")`. `config_get_or` invokes a zero-argument default exactly once only for missing lookup, wraps ordinary defaults in `some(...)`, and preserves default Outcomes. `config_view` and `secret_view` capture an explicit provider plus exact prefix and delegate once per logical-name call; they add no acquisition, defaults, conversion, caching, or ambient lookup. `secret_get`/`secret_get_or` protect successes once, and `protected_match("secret", value)` returns the exact protected subject. Generic carrier operations reject `"secret"`; protected values are not map keys and transport without container taint. Diagnostic rendering substitutes `<protected>`; output and serialization boundaries reject protected leaves before effects. `declassify` requires a host-injected matching authority, audits, and returns an ordinary value. Conversion stays explicit. Annotation injection is not implemented.

For the tested configuration → Template validation → protected match → validated-record aggregation composition, run `examples/r10_validated_pipeline_proving_case.genia`. Classification: **Valid** (directly tested, Experimental integration example). Authority injection and the authorized outbound fixture are Python-reference-host test boundaries.

<!-- [case: core-config-provider-literal] -->
```genia
provider = config_provider([{kind: quote(values), values: {PORT: "8080", TOKEN: "fixture"}}]) |> unwrap_or(none)
token = secret_get(provider, "TOKEN", quote(outbound)) |> unwrap_or(none)
[config_get(provider, "PORT"), config_get_or(provider, "MISSING", () -> "3000"), display(token), protected_match("secret", token) |> some?]
```
Classification: **Valid** (directly tested, Experimental)

Refinement and open structural helpers are Experimental and reuse existing named Templates. Open structural success preserves the complete original map rather than applying nested success payloads as transformations.

Exact structural helpers are Experimental and use the same field-Template protocol. Exact matching requires equal key sets, preserves the original map, and returns distinct missing/extra mismatch Outcomes without nominal Struct values.

<!-- [case: core-json-schema-template] -->
```genia
schema = json_decode("{\"type\":\"integer\"}")
Integer = json_schema(unwrap_or({}, schema)) |> unwrap_or((_) -> none("compile-failed"))
[Integer(7), Integer(1.5)]
```
Classification: **Valid** (directly tested, Experimental)

<!-- [case: core-exact-shape-template] -->
```genia
pattern Present(value) = refinement_match((x) -> x != "", value)
pattern Person(value) = exact_shape_match({name: Present}, value)
[Person({name: "Ada"}), Person({name: "Ada", source: "csv"})]
```
Classification: **Valid** (directly tested, Experimental)

<!-- [case: core-open-shape-template] -->
```genia
pattern Present(value) = refinement_match((x) -> x != "", value)
pattern Person(value) = open_shape_match({name: Present}, value)
Person({name: "Ada", source: "csv"})
```
Classification: **Valid** (directly tested, Experimental)

<!-- [case: core-representation-match] -->
```genia
pattern Json(value) = representation_match("json", value)
read(value) =
  Json({id}) -> id
read(represent("json", {id: 7}))
```
Classification: **Valid** (directly tested, Experimental)

| Matcher form | Meaning |
| --- | --- |
| `value @? matcher` | Applies the matcher; returns `some(value)` on success and preserves `none(...)` and `err(...)` unchanged. Not boolean. |
| `value @! matcher` | Applies the matcher; returns the original value on success and raises on `none(...)` or `err(...)`. |
| `matcher_a & matcher_b` | Composes matcher functions left-to-right, short-circuiting on `none(...)` or `err(...)`. |

## Pipeline Rules

| Rule | Meaning |
| --- | --- |
| `x |> f` | `f(x)` |
| `x |> f(y)` | `f(y, x)` |
| callable rhs | `record |> "name"` behaves like `"name"(record)` |
| none short-circuit | `none(...)` skips remaining stages |
| some lifting | ordinary stages lift over `some(x)` automatically |
| lifted result | non-Option `y` becomes `some(y)`; Option results are preserved as-is |
| explicit option stages | helpers such as `unwrap_or`, `map_some`, `flat_map_some`, and `then_*` still receive Option values directly |

Use explicit Option helpers when you need exact wrap-vs-flat-map control.

## Outcome And Absence

| Constructor / Helper | Shape |
| --- | --- |
| constructors | `some(value)`, `some(value, context)`, `none`, `none(reason)`, `none(reason, context)`, `err(reason)`, `err(reason, context)` |
| predicates | `some?(x)`, `none?(x)`, `is_some?(x)`, `is_none?(x)` |
| map access | `get(key, target)`, `get?(key, target)` |
| option chaining | `map_some(f, opt)`, `flat_map_some(f, opt)` |
| chain helpers | `then_get(key, target)`, `then_first(target)`, `then_nth(index, target)`, `then_find(needle, target)` |
| JSONL record parse | `parse_jsonl_record(line)` → `some(record, ctx)` / `none("blank_line", ctx)` / `err(reason, ctx)` — **Experimental** |
| record validation | `validate_required(field, record)`, `validate_field(field, predicate, expected, record)`, `validate_optional(field, record[, validator])`, `validate_record(record, validators[, context])` — **Experimental** |
| batch validation | `validate_each(source, validator)` — applies a validator to each list or Flow item and returns one Outcome per item — **Experimental** |
| diagnostic maps | `diagnostic_error(index, field, reason, context)`, `diagnostic_skipped(...)`, `diagnostic_reason(diagnostic)`, `diagnostic_field(diagnostic)` — **Experimental** |
| pipeline collection | `collect_validated(results)` — **Experimental** |
| recovery | `unwrap_or(default, opt)`, `or_else(opt, fallback)`, `or_else_with(opt, thunk)` |
| metadata | `absence_reason(opt)`, `absence_context(opt)`, `absence_meta(opt)` |

Outcome values distinguish successful presence (`some(value)`), successful absence (`none(...)`), and recoverable failure (`err(...)`). In pipelines, `none(...)` and `err(...)` short-circuit ordinary stages; err(...) is not converted to `none(...)`.

`validate_required` and `validate_field` are one-record map helpers for minimal Outcome-aware validation. Valid records return `some(record)`; missing or invalid fields return recoverable `err(...)` diagnostics. `field` may be a flat name or simple dot-joined nested path such as `"patient.name"` for validation helper lookup and diagnostic metadata only. Non-callable predicates remain runtime errors.

Validation diagnostic fields are **Experimental** and stable per layer, not as one universal schema. Missing-field helper context has `field` and `reason`; invalid-field helper context also has `expected` and `actual`; either includes `row` only when the input record contains it. A `validate_record` field diagnostic has `field`, `status`, `reason`, and nested `context`, while `collect_validated` adds its separate `index`, `kind`, `reason`, and wrapped `context` aggregation layer.

Field/index diagnostic constructors return ordinary `{index, field, kind, reason, context}` maps and preserve caller values without coercion or context wrapping. `diagnostic_reason` and `diagnostic_field` use existing map lookup behavior. They do not normalize or automatically integrate with the other diagnostic layers.

`validate_optional(field, record[, validator])` (**Experimental**) validates optional record fields: missing field returns `none({field: field, reason: quote(missing_optional_field)})`; present field with no validator returns `some(value, {field: field})`; present field with validator preserves `some(...)`, keeps `err(...)` meaning while prefixing a `field` context entry to the full nested path when applicable, and normalizes validator `none(...)` to `err(quote(optional_field_validator_returned_none), ...)`. Non-map record, non-callable validator, and validator returning non-Outcome are runtime errors.

`validate_record(record, validators[, context])` (**Experimental**) composes field validators over one map record and returns a record-level Outcome. `validators` is a map whose keys are field paths and whose values are callable validators; each validator receives the original `record` and must return an Outcome. `some(...)` field results contribute present values to `clean_record`; `none(...)` means successful absence; `err(...)` results are aggregated into diagnostics; all validators run. Success returns `some(clean_record, context?)`; failure returns `err(quote(record_validation_failed), context_with_diagnostics)`. Non-map record, non-map validators, non-callable validators, and non-Outcome returns are runtime misuse errors. Does not add schema DSL, Sheet behavior, or value-template integration.

`parse_jsonl_record(line)` (**Experimental**) parses one JSONL string into an Outcome for record pipelines. Every recoverable Outcome context includes the exact original input string as `line: <original_line>`. Valid JSON objects return `some(record, context)` with `kind: quote(jsonl_record)`, `status: quote(parsed)`, `reason: quote(parsed)`, `line: <original_line>`. Blank or whitespace-only lines return `none("blank_line", context)` with `reason: quote(blank_line)`, `line: <original_line>` in context. Malformed JSON returns `err(quote(invalid_jsonl_record), context)` with `line: <original_line>`. Valid non-object JSON (array, number, string, boolean, null) returns `err(quote(jsonl_record_not_object), context)` with `line: <original_line>`. Non-string input is a runtime/type misuse error. Does not change `json_parse` behavior.

`collect_validated(results)` (**Experimental**) is an explicit terminal helper for Outcome-aware validated pipelines. It accepts a list or Flow of Outcome items and returns `{clean: [...], diagnostics: [...]}`. `some(value)` contributes `value` to clean; `none(...)` produces a diagnostic with `kind: quote(skipped)`; `err(...)` produces a diagnostic with `kind: quote(error)`. Diagnostics include `index`, `kind`, `reason`, and `context` (`some(ctx)` or `none("nil")`). Does not create Sheets. Does not change Outcome semantics, pipeline short-circuit behavior, or existing helpers. Infinite Flow sources must be bounded before calling `collect_validated`.

`validate_each(source, validator)` (**Experimental**) applies a validator to each item of a list or Flow source and returns one Outcome per item. Each source item is classified before the validator is invoked: upstream `err(...)` and `none(...)` items are preserved unchanged without calling the validator; upstream `some(payload)` items have the validator called with the unwrapped `payload`; plain records and values are passed to the validator directly. List input returns a list of Outcome values; Flow input returns a lazy Flow of Outcome values. `validator` must be callable and must return an Outcome (`some(...)`, `none(...)`, or `err(...)`); non-Outcome validator results are runtime errors; for Flow input, non-Outcome failures occur when the returned Flow is consumed. Output order matches source order. Aggregation remains the job of `collect_validated`. `validate_each/3` is not implemented in this phase.

<!-- [case: core-collect-validated-all-clean] -->
```genia
collect_validated([some(1), some(2)])
```
Classification: **Valid** (directly tested, Experimental)

## Sheet columns

Experimental on the Python reference host. Use `column(name, sheet)` to
read exact cells in row order and `with_column(name, values, sheet)` to
append a distinct column with one value per row. The bounded C++ host
supports them under `sheet_values` (R31 CPP-6, #1330).

<!-- [case: core-r30-sheet-column] -->
```genia
s = sheet([["x", [2, 4]]])
t = s |> with_column("double", [4, 8])
t |> column("double")
```

Classification: **Valid** (Experimental, Python reference host)

## Relational Sheets

Use `sort_rows(before, sheet)` with a Boolean row comparator. Ties stay in input order.
Both the Python reference host and the CPP-7 C++ host implement Experimental relational Sheets.

<!-- [case: core-r31-sort-rows] -->
```genia
s = sheet([["total", [2, 3, 1]]])
before = (a, b) -> row_get(a, "total") < row_get(b, "total")
s |> sort_rows(before) |> column("total")
```

Classification: **Valid** (Experimental, Python reference host and CPP-7 C++ host)

## Representation

| Helper | Shape |
| --- | --- |
| display string | `display(value)` |
| debug string | `debug_repr(value)` |
| template string | `format(template_or_format, values)` |
| experimental format value | `Format(template)` |
| Sheet records | `sheet_records(sheet)` → eager ordered List<Map>; **Experimental, Python reference host**; raw keys/cells preserved, zero-row schema lost; Sheet stays non-Seq; C++ supported under `sheet_values` (#1330) |
| Sheet CSV text | `render_csv(sheet)` — deterministic header/row order; **Experimental** |

`display`, `debug_repr`, and `format` return strings. They do not write output. Representation does not affect value identity. `Format(template)` is Experimental and is for output representation, not value templates. `format` supports named placeholders (`{name}`), field-path placeholders (`{user.name}`, `{user.address.city}`) for dot-separated nested map lookup (Experimental, #290), positional placeholders (`{0}`), debug placeholders (`{name:?}`, `{0:?}`), escaped braces (`{{`, `}}`), and an experimental limited set of field specs (#169): `{field:<N}` left-align, `{field:>N}` right-align, `{field:^N}` center, `{n:.N}` precision, `{n:0N}` zero-pad, `{n:,}` comma-group. Ordinary replacements use display rendering; exact `:?` replacements use debug rendering. Field paths are lookup-only: no expressions, list indexing, optional chaining, or filters.

`render_csv(sheet)` returns CSV text without writing it. It preserves Sheet column/row order, quotes comma/quote/newline/carriage-return fields, and accepts string, symbol, number, boolean, and nil fields; composite and non-nil Outcome fields are errors. Use `write(stdout, render_csv(report))` for explicit output.

<!-- [case: core-format-named] -->
```genia
format("Hello {name}!", {name: "Alice"})
```
Classification: **Valid** (directly tested)

<!-- [case: core-format-positional] -->
```genia
format("Item {0} costs {1}", ["apple", "5"])
```
Classification: **Valid** (directly tested)

<!-- [case: core-format-escaped-braces] -->
```genia
format("{{key}} = {0}", ["value"])
```
Classification: **Valid** (directly tested)

<!-- [case: core-format-tic-tac-toe-row] -->
```genia
format("{0} | {1} | {2}", ["X", "O", "X"])
```
Classification: **Valid** (directly tested)

<!-- [case: core-format-field-path-nested] -->
```genia
format("{user.name} lives in {user.address.city}", {user: {name: "Ada", address: {city: "Bountiful"}}})
```
Classification: **Valid** (directly tested, Experimental #290)

Missing field failure:

```text
format("Hello {name}!", {greeting: "Hi"})
```

Expected stderr:

```text
Error: format missing field: name
```

## List And Sequence Helpers

| Group | Helpers |
| --- | --- |
| construction / shape | `list()`, `empty?(xs)`, `nil?(x)`, `append(xs, ys)` |
| basic | `first(xs)`, `first_opt(xs)`, `last(xs)`, `rest(xs)` |
| indexed / slicing | `nth(index, xs)`, `nth_opt(index, xs)`, `take(n, xs)`, `drop(n, xs)`, `head(flow_or_list)` |
| transforms | `map(f, xs)`, `filter(pred, xs)`, `reduce(f, acc, xs)`, `reverse(xs)` |
| queries | `count(xs)`, `length(xs)`, `any?(pred, xs)`, `find_opt(pred, xs)` |
| ranges | `range(stop)`, `range(start, stop)`, `range(start, stop, step)` |
| aggregate note | `sum(xs)` expects plain numbers; filter or recover Option values first |

`nth` is `nth(index, xs)`.

## String Helpers

| Helper | Shape |
| --- | --- |
| checks | `is_empty(s)`, `contains(s, needle)`, `starts_with(s, prefix)`, `ends_with(s, suffix)` |
| transforms | `concat(a, b)`, `lower(s)`, `upper(s)`, `trim(s)`, `trim_start(s)`, `trim_end(s)` |
| formatting | `format(template, values)` |
| split / join | `split(s, sep)`, `split_whitespace(s)`, `join(sep, xs)` |
| option-returning | `find(s, needle)`, `parse_int(text)`, `parse_int(text, base)` |

## Randomness

Portable R25 `refs` contract, currently implemented and shared-evidenced by the
Python reference host. C++ support is pending E25-1.

| Helper | Shape |
| --- | --- |
| explicit seeded state | `rng(seed)` |
| convenience float | `rand()` |
| seeded float | `rand(rng_state)` |
| convenience int | `rand_int(n)` |
| seeded int | `rand_int(rng_state, n)` |
| delay | `sleep(ms)` |

Use `rng(seed)` plus the seeded overloads when you need reproducible tests or demos.
Use `rand()` / `rand_int(n)` when host-backed nondeterministic convenience is fine.

## Flow (Runtime Value Family)

| Helper | Shape |
| --- | --- |
| source bridge | `lines(source)` |
| experimental source bridge | `evolve(init, f)` |
| split / fan-in | `tee(flow) -> [left_flow, right_flow]`, `merge(flow1, flow2)`, `merge(pair)`, `zip(flow1, flow2)`, `zip(pair)` |
| option keep-only | `keep_some(flow)`, `keep_some(stage, flow)` |
| option routing | `keep_some_else(stage, dead_handler)`, `keep_some_else(stage, dead_handler, flow)` |
| rule stage | `rules(..fns)` |
| effect stage / sinks | `each(fn, source)`, `collect(source)`, `run(source)` for list or Flow |

Flow values are lazy and single-use.
`head` / `take` stop upstream pulling promptly.
`each(fn, source)` returns a lazy Flow stage; effects run when the stage is consumed.
`collect(flow)` and `run(flow)` are explicit Flow boundary consumers; list inputs remain reusable values.
`map` and `filter` are polymorphic: they work on both lists and flows.

The one rule: raw values stay values, flows stay flows, only explicit bridges cross.
See `docs/cheatsheet/piepline-flow-vs-value.md` for the full classification matrix.

## Shell Stage

**Python-host-only pipeline stage** (not part of portable contract):

| Rule | Meaning |
| --- | --- |
| form | `value |> $(command)` executes `command` via the host shell |
| stdin materialization | strings → UTF-8; lists/flows → newline-joined display; numbers/bools → display |
| stdout | captured as UTF-8 string; one trailing newline is stripped |
| empty stdout | returns `none("empty-shell-output")` |
| limits | only valid inside a pipeline; not part of portable Core IR |

[case: core-shell-stage-upper]
```genia
"hello" |> $(tr a-z A-Z)
```
Classification: **Valid** (directly tested)

## Refs

Portable R25 `refs` contract, currently implemented and shared-evidenced by the
Python reference host. C++ support is pending E25-1.

| Helper | Shape |
| --- | --- |
| create | `ref()`, `ref(initial)` |
| read / write | `ref_get(r)`, `ref_set(r, value)` |
| atomic update | `ref_update(r, fn)` |
| check | `ref_is_set(r)` |

`ref_get` and `ref_update` **block** until value is set. No timeout.

## Processes

Portable local R25 `process_primitives` contract, currently implemented and
shared-evidenced by Python. C++ support is pending E25-3. This is not Actor.

| Helper | Shape |
| --- | --- |
| create | `spawn(handler)` |
| send | `send(process, message)` |
| inspection | `process_alive?(process)`, `process_failed?(process)`, `process_error(process)` |

FIFO mailbox, one handler call at a time. Handler exceptions enter fail-stop state.

## Cells

Portable R25 `cell_primitives` contract, currently implemented and
shared-evidenced by Python. C++ support is pending E25-2.

| Helper | Shape |
| --- | --- |
| create | `cell(initial)`, `cell_with_state(ref)` |
| update / read | `cell_send(cell, update_fn)`, `cell_get(cell)`, `cell_state(cell)` |
| lifecycle | `cell_stop(cell)`, `restart_cell(cell, new_state)` |
| inspection | `cell_status(cell)`, `cell_alive?(cell)`, `cell_failed?(cell)`, `cell_error(cell)` |

Cells are serialized mutable state backed by a worker thread.
`cell_send` enqueues an update function `(state) -> new_state`.
`cell_stop` drains queued updates then exits the worker.

## Actors

Python-host-only runtime helpers in the current reference host; not part of the shared portability contract.

| Helper | Shape |
| --- | --- |
| create | `actor(initial_state, handler)` |
| fire-and-forget | `actor_send(actor, msg)` |
| request-reply | `actor_call(actor, msg)` |
| lifecycle | `actor_stop(actor)`, `actor_restart(actor, new_state)` |
| inspection | `actor_state(actor)`, `actor_status(actor)`, `actor_alive?(actor)` |
| health | `actor_failed?(actor)`, `actor_error(actor)` |

Handler shape: `handler(state, msg, ctx) -> ["ok", new_state]`, `["reply", new_state, response]`, or `["stop", reason, new_state]`.
All three shapes work with both `actor_send` and `actor_call`.
`actor_call` with `["ok", new_state]` replies with `new_state`.
`actor_call` with `["reply", new_state, response]` replies with `response`.
`actor_call` with `["stop", ...]` replies with `none("actor-stopped")`.
If the handler throws during `actor_call`, the result is `none("actor-error")`.
Actors are a thin prelude layer over cells, not a BEAM-style actor system.
They are public Python-host behavior in this phase, not a shared cross-host contract surface.

<!-- [case: core-actor-call-reply] -->
```genia
handler(state, msg, _ctx) = ["reply", state + msg, state + msg]
a = actor(0, handler)
actor_call(a, 5)
```
Classification: **Valid** (directly tested)

<!-- [case: core-actor-call-ok] -->
```genia
handler(state, msg, _ctx) = ["ok", state + msg]
a = actor(0, handler)
actor_call(a, 3)
```
Classification: **Valid** (directly tested)

<!-- [case: core-actor-status] -->
```genia
handler(state, _msg, _ctx) = ["ok", state]
a = actor(0, handler)
actor_status(a)
```
Classification: **Valid** (directly tested)

## Modules And Interop

| Feature | Notes |
| --- | --- |
| module import | `import mod`, `import mod as alias` |
| named access | `mod.name`, `map.name` |
| host allowlist | `python`, `python.json` |
| host examples | `python.len`, `python.str`, `pyjson.loads`, `pyjson.dumps` after `import python.json as pyjson` |

## Documentation And Metadata

| Helper | Shape |
| --- | --- |
| doc lookup | `doc("name")` → string or `none("missing-doc", {name: ...})` |
| metadata lookup | `meta("name")` → map or `none("missing-meta", {name: ...})` |
| note | `@doc` metadata takes priority over legacy inline docstrings; last annotation wins for duplicate metadata keys |

Supported built-in metadata annotations are `@doc`, `@meta`, `@since`, `@deprecated`, `@category`, and Experimental `@route`, `@server`, and `@cors`. `@route` requires `{method, path}` on a named one-argument function. `@server` requires an optional `{host, port, max_requests}` map on a top-level assignment. Optional `@cors` requires the existing `{origin, methods, headers}` policy shape on that same assignment. All three remain inert outside Experimental Python-host-only `genia serve <file>`.

### `@doc` Quick Reference

Keep `@doc` short and source-readable.
See `docs/style/doc-style.md` for the canonical style guide.

[case: core-min-annotation-doc]
```genia
@doc "Adds one to x."
inc(x) -> x + 1
doc("inc")
```
Classification: **Valid** (directly tested)

```genia
@doc """
Returns first item.

## Returns
- some(value) when `xs` is non-empty
- none("empty-list") when `xs` is empty
"""
first_or_none(xs) =
  [] -> none("empty-list") |
  [x, .._] -> some(x)
```

## Output And Terminal Helpers

| Helper | Shape |
| --- | --- |
| sink output | `write(sink, value)`, `writeln(sink, value)`, `flush(sink)` |
| representation strings | `display(value)`, `debug_repr(value)`, `format(template, values)` |
| terminal control | `clear_screen()`, `move_cursor(x, y)` |
| grid rendering | `render_grid(grid)` |

Terminal demos can stay simple and deterministic with ordinary CLI flags plus `sleep`.
The ants terminal UI accepts `--seed`, `--ants`, `--steps`, `--delay`, `--size`, and `--mode pure|actor`; it is blocking and does not use `stdin_keys` for pause/step controls.

## Web Helpers

**LANGUAGE CONTRACT:** `import web` and these HTTP helpers are not part of the shared cross-host contract surface.
**PYTHON REFERENCE HOST:** use `import web` and call helpers through module exports. These helpers are Python reference host behavior (**Python-host-only**) in this phase.

| Helper | Shape |
| --- | --- |
| host bridge | `web.serve_http(config, handler)` |
| routes | `web.get(path, handler)`, `web.post(path, handler)`, `web.route_request(routes)` |
| response maps | `web.response(status, headers, body)` |
| response headers | `web.with_headers(headers, response)` — lowercase merge; supplied values win case-insensitive collisions |
| CORS | `web.cors(policy, handler)` — handler wrapper; automatic true preflight; optional `origin`, `methods`, `headers` |
| response helpers | `web.json(body)`, `web.text(body)`, `web.ok(body)`, `web.ok_text(text)`, `web.bad_request(message)`, `web.not_found()` |

Current request maps use `method`, `path`, `query`, `headers`, `body`, `raw_body`, and `client`.
Current response maps use `status`, `headers`, and `body`.
`with_headers` returns a new response and does not mutate either input map.
`cors` returns a handler, answers only complete browser preflight requests itself, and delegates other requests exactly once.

## CLI Entry Modes

| Mode | Command | Behavior |
| --- | --- | --- |
| serve | `genia serve path/to/file.genia` | activate the Experimental Python-host-only server lifecycle without `main` dispatch |
| file | `genia path/to/file.genia` | run source file |
| command | `genia -c 'source'` | run inline source |
| pipe | `genia -p 'stage_expr'` | runs the stage expression over `stdin |> lines`, then consumes the final Flow automatically |
| repl | `genia` | interactive REPL |

Dispatch and mode notes:

- file/command mode dispatch: `main(argv())` first, then `main()` fallback
- runtime entrypoint order is `main/1` first, then `main/0`
- pipe mode bypasses `main`
- in pipe mode, stage helpers still receive a Flow; use `map(...)`, `filter(...)`, `each(...)`, `keep_some(...)`, or `keep_some_else(...)` for per-item work
- use `-c` or file mode for final value reducers that require a list, such as `collect |> sum`; `reduce` and `count` accept Flow directly
- when no `-c`/`-p` mode is selected, the first non-mode argument must be a source file path (`--` stops option parsing for dash-prefixed literals)

## Minimal Valid Snippets

[case: core-min-unwrap-or]
```genia
unwrap_or("unknown", {user: {name: "Genia"}} |> get("user") |> get("name"))
```
Classification: **Valid** (directly tested)

[case: core-min-fields-nth-parse]
```genia
fields("a b c d 5 x") |> nth(5) |> parse_int |> unwrap_or(0)
```
Classification: **Valid** (directly tested)

[case: core-min-keep-some]
```genia
["10", "oops", "20"] |> lines |> keep_some(parse_int) |> collect
```
Classification: **Valid** (directly tested)

[case: core-min-keep-some-else]
```genia
["10", "oops", "20"] |> lines |> keep_some_else(parse_int, log) |> collect
```
Classification: **Valid** (directly tested)

[case: core-min-sum-after-keep-some]
```genia
["10", "oops", "20"] |> lines |> keep_some(parse_int) |> collect |> sum
```
Classification: **Valid** (directly tested)

[case: core-min-flow-tee-zip]
```genia
["a", "b"] |> lines |> tee |> zip |> collect
```
Classification: **Valid** (directly tested)

[case: core-min-flow-evolve]
```genia
inc(n) -> n + 1
evolve(0, inc) |> take(4) |> scan((state, _) -> [state + 1, state + 1], 0) |> collect
```
Classification: **Valid** (directly tested)

[case: core-min-seeded-rand-int]
```genia
pair_left(pair) = ([x, _]) -> x
pair_right(pair) = ([_, x]) -> x

r0 = rng(7)
s1 = rand_int(r0, 10)
r1 = pair_left(s1)
v1 = pair_right(s1)
s2 = rand_int(r1, 10)
[v1, pair_right(s2)]
```
Classification: **Valid** (directly tested)
