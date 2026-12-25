# Note: Examples in this cheatsheet are validated by the Semantic Spec System where covered. Active shared semantic spec categories: parse, ir, eval, cli, flow, error. Coverage is partial and experimental; Python is the full-language reference host and C++ is the bounded R24 production host. See GENIA_STATE.md for authoritative status.
# Genia Quick Reference

Implemented features only.

Validation: runnable snippets include `[case: <id>]` markers and are executed by pytest. Examples are classified as **Valid** if directly tested, **Likely valid** if not directly tested, **Illustrative** if not runnable, or **Invalid** if contradicted by implementation.

## Evaluation Model

- expression-oriented
- immutable by default
- pattern matching is primary branching
- pipeline operator: `|>`
- explicit Outcome values: `some(...)`, `none(...)`, `err(...)`
- Flow values are lazy, pull-based, single-use

## Core Syntax

[case: quick-core-syntax]
```genia
inc(x) = x + 1
(x) -> x + 1
x = 10
```
Classification: **Valid** (directly tested)

Pattern examples:

```genia
sum([]) = 0
sum([x, ..rest]) = x + sum(rest)
head([x, .._]) = x
```

Experimental carrier representations reuse named Templates:

[case: quick-representation-match]
```genia
pattern Json(value) = representation_match("json", value)
read(value) =
  Json({id}) -> id
read(represent("json", {id: 7}))
```
Classification: **Valid** (directly tested, Experimental)

`representation_match` returns `none("representation-mismatch")` for an
ordinary mismatch. `strip_representation` explicitly removes one matching
outer layer. Generic represented values render as `<represented>`.

## Outcome / Absence

Outcome values distinguish successful presence (`some(value)`), successful absence (`none(...)`), and recoverable failure (`err(...)`). err(...) is not converted to `none(...)`.

[case: quick-option-constructors]
```genia
some(42)
none
none("missing-key")
none("missing-key", {key: "name"})
```
Classification: **Valid** (directly tested)

Pipeline rule reminder:

- `none(...)` short-circuits and preserves reason/context metadata
- ordinary stages lift over `some(x)` automatically
- lifted non-Option results are wrapped back into `some(...)`; Option stage results are preserved as-is
- err(...) is not converted to `none(...)`; it short-circuits ordinary stages
- direct calls still receive explicit `some(...)` values unchanged
- explicitly Option-aware helpers (`unwrap_or`, `map_some`, `flat_map_some`, `then_*`) still receive Option values directly

Common helpers:

- `get(key, target)` / `get?(key, target)`
- `map_some(f, opt)`
- `flat_map_some(f, opt)`
- `then_get`, `then_first`, `then_nth`, `then_find`
- `unwrap_or(default, opt)`

## Relational Sheets

Use `inner_join(left_key, right_key, right, left)` to keep all matches in left-then-right order.
Both the Python reference host and the CPP-7 C++ host implement Experimental relational Sheets.

<!-- [case: quick-r31-inner-join] -->
```genia
left = sheet([["id", [2, 1]]])
right = sheet([["key", [1, 2, 2]], ["label", ["one", "two", "second two"]]])
left |> inner_join("id", "key", right) |> column("label")
```

Classification: **Valid** (Experimental, Python reference host and CPP-7 C++ host)

## Lists

`map2(f, xs, ys)` applies a callback to corresponding elements of equal-length
Lists in order. Experimental on the Python reference host. C++ is tracked
under #1018.

<!-- [case: quick-r30-map2] -->
```genia
map2((q, p) -> q * p, [2, 4], [3, 1/2])
```

Classification: **Valid** (Experimental, Python reference host)

- `first(xs)`, `last(xs)`, `rest(xs)`
- `map(f, xs)`, `filter(pred, xs)`, `reduce(f, acc, xs)`
- `count(xs)`, `length(xs)`
- `nth(index, xs)` / `nth_opt(index, xs)`

Correct `nth` shape:

[case: quick-lists-nth]
```genia
nth(2, [10, 20, 30])
```
Classification: **Valid** (directly tested)

## Maps

```genia
m = {a: 1, b: 2}
get("a", m)
m."a"        # invalid (rhs must be bare identifier)
m.a          # dot named access
```

Callable map projection:

[case: quick-maps-callable-projection]
```genia
{a: 1} |> "a"
```
Classification: **Valid** (directly tested)

## Flow

Core helpers:

- `lines(source)`
- `tee(flow)`
- `merge(flow1, flow2)`
- `merge(pair)`
- `zip(flow1, flow2)`
- `zip(pair)`
- `keep_some(flow)`
- `keep_some(stage, flow)`
- `keep_some_else(stage, dead_handler, flow)`
- `rules(..fns)`
- `each(fn, source)` for list or Flow
- `collect(source)` for list or Flow
- `run(source)` for list or Flow

Aggregation reminder:

- `sum(xs)` expects plain numbers, not raw Option values
- use `keep_some(...)`, `keep_some_else(...)`, or per-item `unwrap_or(...)` before `collect |> sum`
- Flow values are single-use, and `head` / `take` stop upstream pulling promptly
- `collect` and `run` are the explicit bridge points out of Flow

Examples:

[case: quick-flow-keep-some]
```genia
["10", "oops", "20"] |> lines |> keep_some(parse_int) |> collect
```
Classification: **Valid** (directly tested)

[case: quick-flow-keep-some-else]
```genia
["10", "oops", "20"] |> lines |> keep_some_else(parse_int, log) |> collect
```
Classification: **Valid** (directly tested)


## CLI

```bash
genia -c '1 + 2'
cat file.txt | genia -p 'head(5) |> each(print)'
```

- file/`-c` mode dispatch: call `main(argv())` when `main/1` exists, else call `main()` when `main/0` exists
- pipe mode bypasses `main`, runs the stage expression over `stdin |> lines`, then consumes the final Flow automatically
- in `-p`, use Flow stages such as `map(...)`, `filter(...)`, `each(...)`, `keep_some(...)`, or `keep_some_else(...)` for per-item work
- use `-c` or file mode for final collected values such as `sum` or `count`
- when no `-c`/`-p` mode is selected, the first non-mode argument must be a source file path (`--` stops option parsing for dash-prefixed literals)
- errors print `Error: <message>`, plus a `  --> <file>:<line>:<column>` line for classified errors with a known span; `--error-format=json` writes one `genia.diagnostic.v1` JSON line per error to stderr instead, with a stable `code` to match on (Experimental, Python reference host; see `docs/cheatsheet/diagnostics.md`)

[case: quick-cli-main-argv]
```genia
main(args) = args
main(argv())
```
Classification: **Valid** (directly tested)

## Actors

- `actor(initial_state, handler)` — create a message-passing actor
- `actor_send(actor, msg)` — fire-and-forget
- `actor_call(actor, msg)` — synchronous request-reply
- `actor_stop(actor)`, `actor_restart(actor, new_state)` — lifecycle
- `actor_state`, `actor_status`, `actor_alive?`, `actor_failed?`, `actor_error` — inspection

Handler returns `["ok", new_state]` or `["reply", new_state, response]`.

[case: quick-actor-call]
```genia
handler(state, msg, _ctx) = ["reply", state + msg, state + msg]
a = actor(0, handler)
actor_call(a, 5)
```
Classification: **Valid** (directly tested)

## Web

**LANGUAGE CONTRACT:** `import web` and the HTTP helper surface are not part of the shared portability contract.
**PYTHON REFERENCE HOST:** `import web` exposes the current phase-1 HTTP helper surface, and `web.serve_http(config, handler)` starts the current blocking phase-1 HTTP server bridge (**Python-host-only**).
- `web.get(path, handler)` and `web.post(path, handler)` create exact-path routes
- `web.route_request(routes)` builds a handler from those routes
- `web.response(status, headers, body)` builds a response map directly
- `web.with_headers(headers, response)` returns a new response with lowercase merged names; supplied headers win case-insensitive collisions
- `web.cors(policy, handler)` wraps a handler with configured CORS headers and automatic true-preflight responses
- `web.json(body)`, `web.text(body)`, `web.ok(body)`, `web.ok_text(text)`, `web.bad_request(message)`, and `web.not_found()` build response maps
- request maps currently include `method`, `path`, `query`, `headers`, `body`, `raw_body`, and `client`
- response maps currently include `status`, `headers`, and `body`
- `with_headers` preserves non-header fields and does not mutate its inputs
- `cors` accepts only optional `origin`, `methods`, and `headers` policy fields and delegates incomplete `OPTIONS` requests
- R14 (Python-host-only, Experimental): `http_operation(method, base_url, path, headers, query, body)` builds one inert closed value with zero network IO; `web.http_send(operation, authority, timeout_ms)` makes exactly one synchronous outbound attempt and normalizes any transport failure to `err("http-transport-failure", {kind})`. `@get {path}`/`@post {path}` are inert descriptor metadata — annotating a function never changes how it is called — and `web.send_annotated(fn, base_url, authority, timeout_ms)` is the sole call that reads the descriptor and performs IO. An R8 route handler is an ordinary function, so it may call either any number of times per request while the server stays active. See `docs/releases/R14.md` and `GENIA_STATE.md` sections 9.8-9.20.
- External direct process execution (Python-host-only, Experimental): `import execution` then `execution.process(capability, request)` where `capability` is an opaque host-created value (no Genia constructor) and `request` is `{executable: symbol, args: [string, ...], timeout_ms: integer}`. No shell, no `PATH` search; nonzero exit is `some({exit_code, stdout, stderr})`, never a failure; `stdout`/`stderr` are independently bounded `Bytes` at `1,048,576` bytes each; a protected request value is rejected before any attempt (no declassification sink). See `GENIA_STATE.md` section 9.40.

## `@doc` Quick Reference

Use `@doc` for short binding contracts, not long essays.
Canonical formatting rules live in `docs/style/doc-style.md`.

[case: quick-doc-single-line]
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

## Operators

- arithmetic: `+ - * / %`
- compare: `== != < <= > >=`
- boolean: `&& || !`
- pipeline: `|>`

Outcome matcher operators:

A named reusable pattern is also an Experimental first-class Template value: an ordinary one-argument Outcome matcher. Direct calls return its `some(...)`, `none(...)`, or `err(...)` unchanged; `@?` and `@!` retain the original subject on success.

| Form | Meaning |
| --- | --- |
| `value @? matcher` | Applies the matcher; returns `some(value)` on success and preserves `none(...)` and `err(...)` unchanged. Not boolean. |
| `value @! matcher` | Applies the matcher; returns the original value on success and raises on `none(...)` or `err(...)`. |
| `matcher_a & matcher_b` | Composes matcher functions left-to-right, short-circuiting on `none(...)` or `err(...)`. |

## Shell Stage (Python-host-only)

**LANGUAGE CONTRACT:** `$(...)` is not part of the portable Core IR contract.
**PYTHON REFERENCE HOST:** `value |> $(command)` executes a shell command in a pipeline. This is **Python-host-only** and only valid inside a pipeline.

## Code-as-Data

[case: quick-code-as-data]
```genia
quote(x + 1)
quasiquote([1, unquote(x)])
```
Classification: **Valid** (directly tested)

## Common Gotchas

- `none` in arithmetic propagates absence
- `stdin |> lines` alone has no effect until consumed
- `nth` requires two arguments

Use:

[case: quick-gotcha-consume-stdin]
```genia
stdin |> lines |> each(print) |> run
```
Classification: **Valid** (directly tested)
