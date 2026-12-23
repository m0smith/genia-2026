# Genia — Compiler & Language Invariants (Current)

These are implementation invariants that contributors should preserve.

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
but not used, and no clause is added through any binding. See `GENIA_STATE.md` Model B declarations. Python
supports explicit completed ordinary-base `extend`/`use`. Explicit R20 views
share cross-unit validation and canonical ordering; reflection stays unchanged. C++ supports guards inside ordinary grouped bodies (with header capture) and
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


Python D1 module completion owns private detached ordinary clause/provenance
snapshots. B1 captures the original local-slot metadata/doc with the original
callable's inline fallback, separately from its shared help. Exact original
completion witnesses support re-export reuse; owner text alone confers none.
D1 snapshots stay private; D2 explicitly selects ordinary linked views from
these witnesses. Closed groups are not link targets.

## 1) Expression vs case grammar separation

- Case syntax (`->`, `?`, `|`) is not a normal infix-expression system.
- Parser must only parse case arms in explicit case contexts.

## 2) Case placement (hard constraint)

Case expressions are valid only:

- as full function bodies
- as the final expression in a block

Parser must reject case syntax in subexpressions, call arguments, list elements, and non-final block positions.

## 3) One case expression per block

- A block may include zero or more ordinary expressions.
- If a case expression appears, it must be the final expression.

## 4) Full tuple match model

Pattern matching always targets the full argument tuple.

- `f(x)` still matches a one-item tuple target.
- Multi-arg functions are tuple-pattern sugar, not a separate mechanism.
- Lambda parameter patterns also match the full argument tuple, but lambdas remain single-arm.

## 5) Arrow disambiguation by parse context

`->` means:

- lambda arrow in expression parsing
- case arm mapping in case parsing

Do not resolve this via precedence hacks.

## 6) Pattern validity rules

Supported patterns:

- literal
- glob string pattern (`glob"..."`)
- Outcome constructor pattern (`some(pattern)`, `none(...)`, `err(reason)`, context-aware forms)
- variable binding
- wildcard `_`
- tuple pattern
- list pattern with optional rest
- map pattern (string-keyed entries; partial-by-default)
- named reusable pattern (`Name(inner_pattern)`) — Experimental

Required constraints:

- list rest pattern (`..name` / `.._`) is valid only in final list-pattern position
- map pattern shorthand is valid only for identifier keys (`{name}`), not string keys (`{"name"}` requires `:`)
- parser ignores newlines between list-pattern delimiters and items
- duplicate names in a pattern require equality at match time
- lambda parameter position may use existing pattern forms; it must not introduce multi-arm lambda syntax
- glob patterns match only string values and must match the entire string
- glob pattern syntax supports only:
  - `*`, `?`, `[abc]`, `[a-z]`, `[!abc]`
  - escapes: `\*`, `\?`, `\[`, `\]`, `\\`
- malformed glob classes must raise deterministic syntax errors

## 6.1) Named reusable pattern invariants (Experimental)

- `pattern Name(value) = body` declares a named pattern at top level with exactly one matcher parameter
- `pattern Name() = body` and `pattern Name(a, b) = body` must fail at parse time (arity error)
- `Name(inner_pattern)` in pattern position is the use form; only one nested pattern argument is supported
- `Name()` and `Name(a, b)` in pattern position must fail at parse time (use arity error)
- `some`, `none`, and `err` in pattern position remain built-in Outcome constructor patterns; named pattern resolution does not apply to them
- the matcher body must return one of `some(...)`, `none(...)`, or `err(...)`; any other return value is a runtime error
- `some(payload, context?)` means match success; the pattern engine continues matching `inner_pattern` against `payload`
- `none(reason, context?)` means pattern miss; dispatch tries the next arm
- `err(reason, context?)` must NOT be treated as a miss; it surfaces as the dispatch result without trying later arms
- a name bound to an ordinary function used in named-pattern position must fail with a deterministic runtime error
- an unknown name used in named-pattern position must fail with a deterministic runtime error
- named pattern declarations bind `Name` in the normal lexical environment; no separate pattern namespace is introduced
- named patterns are valid in the same pattern positions as other implemented pattern forms
- recursive named pattern definitions are not supported in this phase

## 6.2) Template invariants (Experimental)

- a Template is an ordinary callable value accepting one subject and returning an Outcome; it does not create a separate runtime category or namespace
- a named reusable pattern value is directly callable and may be stored, passed, returned, imported, and used by higher-order functions
- direct calls return `some(...)`, `none(...)`, or `err(...)` unchanged; in particular, a transformed `some(payload)` remains observable
- direct calls returning a non-Outcome must fail with `named pattern <Name> returned non-Outcome value`
- ordinary call arity rules apply to direct Template calls
- matcher operators keep their section 9.7 behavior: `@?` and `@!` retain the original subject on success, and `&` applies both matchers to the original subject
- named-pattern use keeps section 6.1 behavior and matches its nested pattern against the `some(...)` payload
- `refinement_match(predicate, value)` returns `some(value)` only when its callable predicate returns `true`; `false` returns `none("refinement-mismatch")`, and a non-boolean predicate result is misuse
- `open_shape_match(fields, value)` requires an ordinary string-keyed map of callable Templates; declared fields are required, extras are allowed and preserved, and success returns the original complete map
- open-shape specification validation and field matching follow specification insertion order; non-map and missing-field mismatches are `none`, while nested Template `none`/`err` values propagate unchanged
- `exact_shape_match(fields, value)` uses the same field-Template specification but requires equal candidate/specification key sets; it returns distinct `none` mismatches for non-map, first missing, and first extra fields
- exact matching validates the specification first, checks missing fields in specification order, checks extras in candidate order, and only then invokes field Templates in specification order; equal key sets match regardless of insertion order
- a nested field Template success payload establishes compatibility but never transforms the subject
- open and exact structural helpers are distinct: open allows extras, exact rejects them; neither adds nominal identity, copying, layout, or positional/labeled shapes
- `json_schema(schema)` requires one outer `json`-represented schema map and returns an Outcome containing an ordinary callable Template; the supported vocabulary is closed to required `type`, plus type-appropriate `properties`, `required`, `items`, and boolean `additionalProperties`
- compiled schema Templates preserve the original subject on success; object checks run required names, forbidden extras, then present declared properties in their defined orders, and array checks run by increasing index
- unsupported schema keywords and malformed supported-keyword shapes are deterministic compile-time `err` Outcomes; schema compiler input-shape/facet violations are runtime misuse, and unsupported keywords are never ignored
- no implicit Template application, structural declaration syntax, nominal shape category, or representation behavior is introduced

### 6.2.1) Inert inspectable Template descriptions (Experimental, R15 E15-1)

- `refinement(predicate)`, `open_shape(fields)`, and `exact_shape(fields)` are curried one-argument Template builders; each validates its argument eagerly (the same validation `refinement_match`/`open_shape_match`/`exact_shape_match` perform) and returns a new one-argument Template whose direct-call behavior is identical to calling the corresponding two-argument `*_match` helper with the same argument
- a Template built by `refinement`, `open_shape`, `exact_shape`, or produced by `json_schema` carries an immutable, inert, host-independent description; every other callable Template (arbitrary callables and named patterns declared with `pattern Name(value) = ...`, even when the body calls `refinement_match`/`open_shape_match`/`exact_shape_match` directly) remains a fully valid but opaque Template with no description
- `template_description(template)` requires a callable Template and returns `some(description)` for an inspectable Template or `none("opaque-template")` for an opaque one; a non-callable argument is misuse
- description shapes: `refinement` -> `{kind: quote(refinement)}` (the predicate is never introspected or exposed); `open_shape`/`exact_shape` -> `{kind: quote(open_shape)|quote(exact_shape), fields: {name: field_description_or_quote(opaque), ...}}` in the fields map's insertion order; a `json_schema`-compiled Template's scalar node -> `{kind: quote(json_schema_scalar), type: quote(<type>)}`, object node -> `{kind: quote(json_schema_object), properties: {...}, required: [...], additional: bool}`, array node -> `{kind: quote(json_schema_array), items: description}`
- descriptions do not participate in equality, hashing, callable identity, pattern identity, matching, dispatch, or original-subject semantics; two Templates built from equal specifications are distinct callables with equal-shaped descriptions
- construction and inspection perform no effects: no user-data validation, no arbitrary callable execution, no config/lifecycle lookup, no filesystem/network IO, and no import-time activation
- no protected or represented payload can appear inside a description; field/property descriptions contribute only their own description shape or the `quote(opaque)` marker

### 6.2.2) Explicit missing-only field defaults (Experimental, R15 E15-2)

- `default_field(default, template)` wraps a field Template with an explicit missing-only default for use inside `open_shape(fields)` / `exact_shape(fields)`; `template` must be Template-callable, checked eagerly
- a present field is validated by `template` exactly as an ordinary field entry and never falls back to `default`, including a present invalid value
- a missing field validates `default` (not the missing value) through `template`; success inserts the field into the result, failure propagates as that field's own mismatch/error rather than a missing-field diagnostic
- zero applied defaults return the exact original subject unchanged (identity-preserved); one or more applied defaults return a new map extending the subject with the inserted fields in specification order
- `open_shape_match`/`exact_shape_match` are unmodified and do not recognize `default_field`; only the E15-1 curried `open_shape`/`exact_shape` builders do
- `template_description` of a `default_field`-wrapped Template is `{kind: quote(field_default), has_default: true, template: inner_description_or_quote(opaque)}`; the literal default value is never included
- a default applied inside a nested structural Template establishes that nested value's own compatibility only and does not transform the enclosing field, per the existing nested-Template "compatibility only" invariant
- explicit normalization is ordinary pipeline composition (`record |> normalize_fn |> Shape`); no coercion builtin is introduced

### 6.2.3) Accumulated path-aware validation diagnostics (Experimental, R15 E15-3)

- `accumulate(template, value)` validates `value` against an inspectable Template (`refinement`/`open_shape`/`exact_shape`/`default_field`/`json_schema`), collecting every independent failure instead of short-circuiting; a non-callable or opaque `template` is misuse
- deep recursion covers only `open_shape`/`exact_shape` (including nested shapes and `default_field`); other inspectable Templates are one leaf check
- `exact_shape` diagnostics replicate its own phase order: missing-without-default (spec order), extras (candidate order), then per-field validation (spec order, depth-first); `open_shape` replicates its single interleaved pass
- diagnostic shape: `{path: [...], kind: quote(mismatch)|quote(error), reason: <reason>}`; `path` segments come only from the Template's own specification, never candidate data; `reason` forwards the underlying Outcome's `reason` only, never its `context`
- zero diagnostics returns the real `template(value)` result unchanged (default insertion stays authoritative); one or more returns `err(quote(accumulated-validation-failed), {diagnostics: [...]})`
- `accumulate` touches no Flow/Seq state itself; composed inside `map` over a lazy Flow it preserves existing bounded-demand/no-over-pull/single-use semantics
- no change to named-pattern, `@?`/`@!`/`&`, case-arm, or first-match dispatch; no new `ValidationResult` type

### 6.2.4) Faithful Template to JSON Schema generation (Experimental, R15 E15-4)

- `template_schema(template)` generates JSON Schema through pure inspection over `template_description` data only — it never invokes `template`, never invokes a nested field Template, and never executes a callable refinement predicate; a non-callable `template` is misuse
- faithfully convertible: a `json_schema`-compiled Template's own description; `open_shape`/`exact_shape` whose every field recursively converts, mapping to `{type: object, properties, required: <all field names>, additionalProperties: <open vs exact>}`
- deterministically unsupported (never approximated): opaque Templates, bare `refinement` (predicate never introspected, so no derivable type), and `default_field` (JSON Schema `default` is an annotation, not an insertion transform)
- failure: `err(quote(unsupported-template), {path: [...], kind: quote(opaque)|quote(refinement)|quote(default_field)|quote(unsupported_kind)})`; success: `some(represent("json", schema_map), context)`
- round-trip claims are limited to the tested faithful subset (accept/reject equivalence, not object identity or non-schema metadata preservation)
- no change to `json_schema`/`open_shape`/`exact_shape`/`refinement`/`default_field`/`accumulate`/`template_description` direct-call behavior

### 6.2.5) Structural discriminated alternatives (Experimental, R15 E15-5)

- `alternatives(discriminator_field, branches)` selects exactly one branch by reading an explicit non-empty string discriminator field, then validates only that branch against the full original value; ordinary map/value payloads only, no nominal variant object
- resolution order: non-map subject -> `none("alternative-mismatch")`; missing discriminator -> `none("alternative-missing-discriminator", {field})`; present non-string discriminator -> `none("alternative-invalid-discriminator", {field})`; unknown discriminator value -> `none("alternative-unknown-discriminator", {field, value})`; otherwise the resolved branch's own Outcome surfaces unchanged
- exactly one branch is ever validated; no try-every-branch semantics, no discriminator inference from payload shape; the discriminator field is not stripped before branch validation
- `template_description` -> `{kind: quote(alternatives), discriminator, branches: {tag: branch_description_or_quote(opaque)}}`; `accumulate` recurses depth-first into the resolved branch, with discriminator-resolution diagnostics path-pointed at the discriminator field; `template_schema` is deterministically unsupported (`kind: quote(alternatives)`) since E15-4's closed schema vocabulary has no discriminated-union primitive
- composes with named patterns, `@?`/`@!`/`&`, and `Name(inner)` automatically — no pattern-dispatch change
- issue #92 disposition: only structural discriminator-directed validation is absorbed; nominal variant identity, constructors, sealed hierarchies, and exhaustiveness remain deferred

### 6.2.6) Bounded named recursive Template references (Experimental, R15 E15-6)

- `recursive_template(name, build_fn, max_depth)` builds a self-recursive Template through one explicit named reference; `name` non-empty string, `build_fn` Template-callable, `max_depth` a positive integer capped at 100
- `build_fn(ref)` runs exactly once at construction; `ref(name)` returns a self-reference Template, `ref(other_name)` always fails with `err("recursive-template-unresolved-reference", {name: other_name})`
- reference resolution is closed entirely over the one construction-time triple — no mutable global registry, configuration, or lifecycle context participates; depth is tracked per instance via a dedicated `contextvars.ContextVar` created fresh per call, reset to 0 on every top-level call, never shared or exposed
- exceeding `max_depth` returns `err("recursive-template-depth-exceeded", {limit: max_depth})` before invoking the wrapped structure; only self-recursion is proven (not unrestricted mutual recursion), and subjects are walked as tree-shaped ordinary data, never as runtime object graphs
- `template_description` -> `{kind: quote(recursive_template), name, max_depth, template: <...>}`; `accumulate`/`template_schema` treat it as one leaf check at every level (documented boundary, not a gap); `template_schema` is therefore always deterministically unsupported for it
- no change to `open_shape`/`exact_shape`/`refinement`/`default_field`/`alternatives`/`json_schema`/`accumulate`/`template_schema`/`template_description` direct-call behavior; no pattern-dispatch change

## 6.3) Carrier representation invariants (Experimental)

- `represent(facet, value)` requires a non-empty string and adds exactly one outer facet without mutating the carried value
- facets are ordered nested layers; order and duplicate layers participate in equality
- represented values are unequal to their unrepresented carried values
- a represented map key is supported only when its carried value is supported by ordinary map-key rules; its frozen key remains distinct from the carried key
- `representation_match(facet, value)` returns `some(carried)` for the exact outer facet and `none("representation-mismatch")` for an ordinary value or another outer facet; it never searches inner layers
- a named Template returning `representation_match(...)` composes through existing `Name(inner)`, `@?`, `@!`, and `&` rules; nested pattern matching consumes only the explicitly matched layer
- `strip_representation(facet, value)` removes one exact outer layer; non-represented input and wrong outer facets are runtime misuse
- assignment, argument passing, return, collection/Sheet storage, pipeline transport, and Seq/Flow transport preserve the represented value unchanged
- operations deriving new values do not copy carrier facets unless their own separately approved contract says so
- generic represented values render as `<represented>` for both display and debug; facet names and carried payloads are not exposed
- carrier representation is distinct from the existing rendering/Format system and introduces no JSON, secret protection/declassification, new syntax, or Core IR node

## 7) Spread semantics

- list literal spread requires list value at runtime
- call argument spread requires list value at runtime
- spreading non-list values must raise `TypeError`

## 8) Function resolution invariants

- fixed-arity match is preferred over varargs match
- varargs ambiguity (eligible varargs clauses with more than one distinct minimum) must raise `TypeError("Ambiguous function resolution")`; the larger minimum is never chosen
- named-function groups may carry one canonical docstring:
  - no docstrings => undocumented
  - one docstring total => valid
  - repeated identical docstrings => valid
  - conflicting docstrings => clear `TypeError`

## 8.1) Named function docstring parse invariant

- parser may treat a string literal as function docstring metadata only for named function definitions after `=`
- supported docstring string literals include ordinary quoted strings and triple-quoted multiline strings
- the docstring is metadata, not a runtime expression
- after docstring metadata, the function body may be either a normal expression or the same parenthesized case-expression form accepted for ordinary function bodies
- lambdas do not support docstrings
- docstring text is interpreted as Markdown for `help(...)` display with lightweight formatting only (no full Markdown engine)

## 8.1.1) Prefix annotation parse invariant

- prefix annotation syntax is:
  - `@name value`
  - `@name "string"`
  - `@name """multiline string"""`
- annotation values are parsed as ordinary expressions in this phase
- one or more consecutive top-level prefix annotation lines attach to the next bindable top-level form only
- currently supported annotation targets are:
  - named function definitions
  - top-level simple-name assignments
- annotations not followed by one of those bindable forms must raise a parse error
- parser must not silently drop parsed annotations
- parsed annotations are represented explicitly in the AST as:
  - `Annotation(name, value)`
  - `AnnotatedNode(annotations, target)`
- annotation metadata behavior is currently implemented only for:
  - `@doc`
  - `@meta`
  - `@since`
  - `@deprecated`
  - `@category`
  - `@test`
  - `@route` (Experimental, inert R8 descriptor metadata)
  - `@server` (Experimental, inert R8 server-configuration metadata)
  - `@get` / `@post` (Experimental, inert R14 outbound HTTP descriptor metadata)
- no annotation introduces macros, compile-time transforms, or syntax rewriting in this phase

## 8.1.2) Prefix annotation runtime semantics

- annotations attach to the binding name, not to an anonymous raw value detached from that binding
- annotated targets still evaluate normally first; annotation metadata is attached after the binding is created or updated
- `@doc`:
  - evaluates its value expression after the target binding exists
  - the resulting value must be a string
  - stores metadata under key `"doc"`
- `@meta`:
  - evaluates its value expression after the target binding exists
  - the resulting value must be a map
  - merges all map entries into the binding metadata
- `@since`:
  - evaluates its value expression after the target binding exists
  - the resulting value must be a string
  - stores metadata under key `"since"`
- `@deprecated`:
  - evaluates its value expression after the target binding exists
  - the resulting value must be a string
  - stores metadata under key `"deprecated"`
- `@category`:
  - evaluates its value expression after the target binding exists
  - the resulting value must be a string
  - stores metadata under key `"category"`
- `@test`:
  - evaluates its value expression after the target binding exists
  - the resulting value must be a string
  - stores metadata under key `"test"`
  - marks the annotated zero-argument function for native test discovery in native test mode
  - has no effect on language evaluation behavior outside native test mode
  - annotated functions with one or more parameters are a discovery error, not an evaluation error
  - duplicate native-test names across `@test` annotated functions and explicit `test(name, body)` registrations are discovery errors in native test mode
- `@route`:
  - evaluates its value expression after the target binding exists
  - is valid only on a top-level named function
  - requires the exact closed descriptor map and handler shape defined in section 25
  - stores the validated map under metadata key `route`
  - remains inert; evaluation and discovery do not start a listener or invoke the handler
  - may not repeat on one declaration or replace existing `route` metadata through annotated rebinding
- `@server`:
  - evaluates its value expression after the target assignment exists
  - requires a top-level simple-name assignment target
  - validates and normalizes the closed optional `host`, `port`, and `max_requests` configuration map recorded in `GENIA_STATE.md` section 9.7
  - attaches inert metadata under the canonical `server` key; the assignment value is not configuration
  - may not repeat on one declaration or replace existing `server` metadata through annotated rebinding
- `@cors`:
  - evaluates its value expression after the target assignment exists
  - requires a top-level simple-name assignment target and the closed optional `origin`, `methods`, and `headers` policy recorded in `GENIA_STATE.md` section 9.7
  - attaches inert metadata under the canonical `cors` key and must share the selected entry-file `@server` owner
  - uses the existing R7 `cors` policy validation/default contract and may not repeat on one declaration or replace existing `cors` metadata through annotated rebinding
- `@get` / `@post`:
  - evaluates its value expression after the target binding exists
  - valid only on a top-level named function with a fixed zero-argument arm; `path` must be a non-empty string starting with `/`
  - `@get` and `@post` share one cardinality slot per declaration: at most one of either may appear, combined
  - stores the validated `{verb, path}` descriptor under metadata key `http_annotation`; `method` is never a descriptor field, it is implied by the annotation's own name
  - remains inert; annotating a function never changes how it is called, and loading/importing/evaluating a declaration carrying `@get`/`@post` performs zero network IO — only the separate, explicit `web.send_annotated(fn, base_url, authority, timeout_ms)` call does
  - may not repeat on one declaration or replace existing `http_annotation` metadata through annotated rebinding
- native test metadata keys and values must be strings; non-string metadata keys or values in a `TestUnit` are discovery errors reported before test body execution; diagnostics use Genia runtime type names; existing `TestUnit.location` is appended to diagnostic text when available
- multiple annotations merge from top to bottom
- last annotation wins for duplicate metadata keys, except annotated rebinding cannot replace an existing canonical R8/R14 descriptor key such as `route`, `server`, `cors`, or `http_annotation`
- rebinding without annotations preserves existing binding metadata
- rebinding with annotations merges new metadata over existing metadata for that binding
- `doc("name")` returns the current doc string for a bound name or `none("missing-doc", {name: ...})`
- `meta("name")` returns the current metadata map for a bound name
- annotations not in the supported list above must fail clearly at runtime
- annotation metadata is ordinary runtime metadata only in this phase:
  - no macros
  - no compile-time transforms
  - no evaluator special forms beyond metadata attachment


## 8.2) Module import + module value invariants (phase 1)

- supported import forms are exactly:
  - `import mod`
  - `import mod as alias`
- imports bind only the module value in the current environment (no export splatting)
- module values are runtime namespace values distinct from maps
- module resolution is:
  - file-based for ordinary modules
  - allowlisted host-backed for the current Python host namespace (`python`, `python.json`)
- module loads are cached by module name (`loaded_modules`); duplicate imports/aliases must reuse the same module value instance
- top-level named assignments/functions from the module file are exported
- missing module files must raise a deterministic `FileNotFoundError("Module not found: <name>")`
- disallowed host module names must raise a deterministic `PermissionError("Host module not allowed: <name>")`
- module resolution order for user modules:
  - (1) requester-relative — `<requester-dir>/<mod>.genia` when the importing source has a known filesystem path
  - (2) BASE_DIR-relative — `<BASE_DIR>/<mod>.genia`
  - (3) packaged stdlib — bundled `std/prelude/<mod>.genia`
  - (4) raise `FileNotFoundError("Module not found: <mod>")`
- requester-relative resolution is skipped when the importing source filename is `<memory>` or `<command>`; when the filename is `<pipe>`, resolution proceeds from the current working directory
- import cycle detection must raise `RuntimeError("Module import cycle detected while loading <mod>")`; the cycling module must not be committed to the cache

## 8.2.1) Python host interop invariants (phase 1)

- Python host interop reuses the existing module system and narrow dot export access.
- There is no additional member-access syntax for host interop in this phase.
- supported host modules are currently allowlisted:
  - `python`
  - `python.json`
- current Python root host exports are:
  - `open`
  - `read`
  - `write`
  - `close`
  - `read_text`
  - `write_text`
  - `len`
  - `str`
  - nested `json` submodule
- current `python.json` exports are:
  - `loads`
  - `dumps`
- host module exports participate in ordinary calls and pipelines through the existing callable model.
- boundary conversion rules in this phase are:
  - Genia string/number/bool -> Python scalar
  - Genia list -> Python list (recursive)
  - Genia map -> Python dict (recursive)
  - Genia `some(x)` -> converted host value for `x`
  - Genia `none(...)` -> Python `None`
  - Python `None` -> Genia `none("nil")`
  - Python list/tuple -> Genia list (recursive)
  - Python dict -> Genia map (recursive)
- host resource results that cannot be represented as plain Genia data may appear as opaque Python handle values.
- host exceptions must not be silently converted to success values.
  - ordinary host failures currently propagate as explicit Python-host errors
  - host `None` results are the only automatic none-mapping path in this phase
- current normalized bridge example:
  - `python.json/loads` raises `ValueError("python.json/loads invalid JSON: ...")` for invalid JSON text
- pipeline interaction at the bridge still uses ordinary pipeline semantics:
  - `some(x) |> python.len` passes `x` into the host export through ordinary host-boundary conversion
  - `none(...) |> python.len` skips the host export and preserves the same `none(...)`
  - Flow does not implicitly cross the bridge; passing a Flow to a host value export remains a type error unless an explicit Flow stage has already materialized ordinary values
- unrestricted host import, arbitrary attribute access, and arbitrary code execution are not part of this phase.

## 8.2.2) Autoload loading path invariants

- autoload loading is a separate loading path from user module imports
- autoloads are keyed by `(name, arity)` and triggered lazily on first name lookup miss in the root environment
- loaded exports bind directly into the root environment; no module value is created and no module cache entry is written
- autoload deduplication uses a separate file-key set, independent of the `loaded_modules` cache
- autoload cycle detection must raise `RuntimeError("Autoload cycle detected while loading <key>")`
- a cycle is a file that needs itself while loading on the same thread; another thread that needs the file waits until the load ends and never sees part of a file that is still loading; a load that fails is undone before any other thread can look: its names, clauses added to existing functions, metadata and contributions are all removed, so a later use tries the file again and reports the same error or succeeds; another thread that writes to the shared root during a load waits for it to end, so the undo never removes that write; a file that finished loading inside the failed one is kept (#1412, #1415). A function value another thread already holds can still see clauses a load adds while that load runs (#1439)
- autoloads are stdlib-internal infrastructure; they are not accessible through module named access (`mod.name`) and are not part of the user-facing module system

## 8.3) Assignment invariants

- `name = expr` defines or rebinds a lexical name.
- If `name` already exists in the reachable lexical environment chain, assignment updates the nearest existing binding.
- Otherwise assignment creates `name` in the current scope.
- Function parameters are ordinary assignable lexical bindings.
- Closures observe rebinding through captured lexical environments.
- Assignment targets are identifier tokens; historical ordinary `=` dotted names remain literal bindings, not property writes.
- Invalid targets such as `(a + b) = 3` must raise `SyntaxError("Assignment target must be a simple name")`.
- Module evaluation keeps its own module environment boundary, so module top-level assignment must not rebind names in the importing root environment.
- Builtin/root names are not protected from rebinding inside the same root environment in the current implementation.
- PYTHON REFERENCE HOST (F2/P2): on host-constructed entry paths module code does not see the entry program's own bindings, and `doc`/`meta`/`help` resolve in the scope where they are evaluated. A module identifier read of an entry binding is the ordinary `Undefined name` error, and no environment switch changes this. One exception, temporary and Python-host-only (STATE section 9): entry definitions of runtime-owned names stay visible to modules and the prelude.

## 8.3.1) Named function definition surface forms

- named function definitions currently accept:
  - `name(args) = expr`
  - `name(args) -> expr`
  - `name(args) { ... }`
- only the `=` form may carry named-function docstring metadata in this phase

## 8.4) Core IR portability invariants

- Core IR is the semantic portability boundary, while parser AST shape is host-local.
- The frozen minimal portable Core IR contract is documented in `docs/architecture/core-ir-portability.md`.
- AST->IR lowering output must stay inside the frozen portable `Ir*` node families.
- Host-local post-lowering optimized nodes (for example `IrListTraversalLoop`) are allowed only after host-local optimization passes and are not part of the minimal shared Core IR contract.
- Dot is the canonical named-access separator: `lhs.name` lowers as `IrBinary(op=SLASH, named_access=true)`. `named_access=true` is part of the portable Core IR contract and is emitted in normalized shared IR. Ordinary slash/division lowers as `IrBinary(op=SLASH)` without `named_access`. This is narrow named access, not general field-path lookup, and hosts must not introduce a separate access node. Legacy `lhs/name` compatibility has been removed.
- `none(reason, ctx)` lowers as `IrOptionNone`; the reason argument is wrapped in `IrQuote` (not evaluated) — bare `none` produces `reason=null`.
- `IrAssign` appears directly in `IrBlock.exprs`; it is not wrapped in `IrExprStmt`.

## 8.5) R20 open functions and extensible pattern dispatch invariants (Experimental)

- `open`, `extend`, and `use` are soft keywords recognized only as the first
  token of a fresh top-level statement (exactly like `import`/`pattern`
  already are); they remain ordinary identifiers everywhere else.
- Explicit `open` still declares an R20 interface that other modules may
  extend with `extend`/`use`. Since Model B Slice C an ordinary pattern- or
  guard-headed clause for a name not declared `open` no longer fails: it is a
  default-open clause of the module's ordinary function group (not an `open`
  interface, never an `extend`/`use` target), and R20 adds no new error path
  for it.
- `open`/repeated clauses for one interface must form one contiguous run of
  top-level statements in a module; interleaving unrelated statements does not
  merge across the gap. `extend` clauses are different: all of a module's
  `extend` clauses for one target interface, through any alias and in any
  number of runs, accumulate in source order into that module's one unit for
  the target (contract §4.2), held in a table and never as an export.
- A grouped case-with-`|` body is flattened into per-arm clauses only when
  the clause header is a plain-identifier (optionally varargs) pattern and
  the body is exactly one `CaseExpr` or a single-expression `{ }` block
  containing one; this is the only place grouped and repeated local syntax
  must normalize identically (contract §3.1). The header names are not
  bindings: a free reference in an arm's guard or result to one the arm's
  pattern does not bind is a parse-stage `open-function-header-capture`
  rejection (contract §3.3, `src/genia/open_header_capture.py`).
- Nested/local-scope `open` declarations are rejected; R20 has no local
  open-interface scoping.
- `extend <alias>.<name>(...)` requires `<alias>` to already be a bound
  import alias in the *contributing* module's own scope and `<alias>.<name>`
  to spell exactly two dot-separated segments; a doubly-qualified or
  unqualified target is a parse-time rejection, not a guess.
- `use <name> from <alias> with <alias1>, <alias2>, ...` always requires an
  explicit, non-empty `with` list — there is no implicit or wildcard
  contribution selection, and the linked view always binds under the
  interface's own exported name (no renaming on `use`).
- Explicit-R20 interface/contribution identity is the pair (canonical cached module
  identity, exported name) recovered from `Env.module_identity()`/module
  cache keys — never an import alias, filesystem path, or Python object
  address. Two aliases of one cached module are one identity for both
  interface lookup and duplicate-selection detection.
- Dispatch (contract §5) and duplicate-clause detection (contract §6) are
  implemented once in `src/genia/callable.py` (`_dispatch_open`,
  `OpenClauseRecord.dispatch_key`) and reused identically for a base-only
  open function and a linked cross-module view — there is no second
  dispatch algorithm for the cross-module case.
- Open interfaces and linked views have no tail-call mechanism of their own:
  a tail call out of a selected clause (to any callable, including itself)
  continues in the one shared `eval_with_tco` trampoline, so the ordinary
  constant-stack tail-call guarantee holds for self and mutual recursion
  across open interfaces, linked views, and ordinary functions (contract §5.1).
- Automatic `none`/`some` propagation for an open interface or linked view
  is decided in `invoke_callable` over the clause records of the shape
  stratum selected by the call's argument count (`_open_stratum_records`),
  across the base and every selected unit, with the same predicates as an
  ordinary function; clauses of other shapes never affect it (contract §5.2).
- Open-function diagnostics are specified by identity and context, not
  wording: a span names the entry source label or an imported module's
  identity (never a path), an arity miss lists the available shapes, and a
  redeclaration or ordinary definition names what already holds the name
  (contract §8). `use` over an ordinary function replaces it undiagnosed, a
  recorded compatibility decision (contract §4.2).
- Interface metadata is `@doc`/`@meta` on the `open` declaration only: the
  interface is its single immutable owner, a duplicate of either is rejected
  before anything runs, and annotations on repeated, `extend`, or `use`
  clauses are rejected (contract §7.2.1). `doc`/`meta`/`help` read the
  interface's own metadata, so a linked view reports its base's.
- Declaration, import, and `use` are inert with respect to R20-added
  effects: no clause body executes and no lifecycle/resource/network
  activation occurs merely because an `open`/`extend`/`use` statement is
  evaluated.

## 8.5.1) Default-open ordinary function invariants (Model B Slice C; Python reference host)

LANGUAGE CONTRACT (shared cases `model-b-c-*`, optional capability `default_open_functions`): an
ordinary `name(header) = body` declaration is open by default. The header is an identifier/rest
parameter list or any R20 tuple pattern with an optional `? guard`.

- Same-scope same-name declarations, also noncontiguous ones, accumulate in declaration order into one
  group that aliases share; a clause is visible once its statement has run; `open` is optional.
- Dispatch: if any clause has fixed arity `n`, only those clauses are candidates (varargs never backs
  up a fixed miss); otherwise the eligible varargs clauses must share one minimum, else `Ambiguous
  function resolution`; no eligible shape is `No matching function: f/N. Available: ...`. The first
  clause in declaration order whose pattern and guard match runs. Patterns and guards run once per
  attempted clause, in order; nothing after a match or an error is evaluated.
- An identifier header always matches; a miss in its grouped body, or exhausting the candidates, is
  the terminal `No matching case for function f/N with arguments [...]`. A matcher `err(...)`
  Outcome is the call's value; matcher, guard and body errors propagate. Tail calls use the shared
  trampoline.
- A grouped body `f(x) = (0) -> x | (n) -> n + x` is one declaration with one key; its arms see the
  header bindings and are not independent clauses.
- Duplicates are rejected when declared (the group is unchanged): same shape and equal
  pattern/guard keys up to bound-variable spelling, including immutable declarations inside guard blocks
  (initializer keyed before the binder enters scope, annotations and later expressions after it;
  shadowing and free references stay distinct). Keys are typed (`true`, `1`, `1.0` differ), quoted
  syntax is data, only active unquotes are references, lambda parameters in a guard are
  alpha-normalized. Two identifier headers keep `Duplicate function definition: f/N`; any other
  duplicate is `open-function-duplicate-clause`. Fixed `f(a)` and varargs `f(a, ..r)` are distinct
  shapes within a unit; cross-unit fixed/varargs conflicts are rejected at selection.
- Ownership: a declaration whose name resolves in the current scope to a group declared by another
  binding or module fails with `function-declaration-not-owner` before annotations run and installs
  nothing; the diagnostic names only the declared name, the owning name and, for a foreign owner, the
  canonical module identity. Declaration over a lambda, builtin, immutable or explicit-open target
  keeps its existing diagnostic. Exported ordinary functions with original-module
  completion witnesses support explicit `extend`/`use`; local/uncompleted/failed
  origins, lambdas, builtins and views remain ineligible.
- Metadata: binding annotations, inline documentation and effective help stay separate channels. The
  clause is installed before its annotations run; a failing annotation keeps the clause and the prior
  metadata, earlier annotation effects persist, later annotations do not run. A conflicting inline
  docstring fails before installation. The string after a pattern header's `=` is the body.
- Consumers: route, outbound-HTTP and `@test` discovery need exactly one identifier-header clause;
  lifecycle binding accepts any group; `help` lists every declared shape (`h/1, 2, 3+`).
- `none` arguments propagate unless a clause in the selected candidate set handles absence; clauses of
  other arities are not consulted.
- `main` is auto-run only when its whole group is identifier-header clauses with distinct required
  arities; otherwise the source result is kept silently. REPL declarations never run `main`.
- The list-traversal rewrite is admitted only when the guard-free function has exactly three arms in this
  order: an empty-list arm with a wildcard/binder counter returning `nil`, a literal-`0` head arm
  returning the head, and a recursive arm `(n, [_ or fresh head, ..rest]) -> f(n - 1, rest)` (Integer
  literal `1`; `n - 1.0` is not admitted) whose
  binders are pairwise distinct; neither the arm binders nor the parameters shadow `f`. Anything else keeps the ordered
  clauses. An admitted function retains its grouped case; the fast path runs only for an Integer
  counter (Float64, Decimal, Rational and Boolean counters run the retained case, preserving mixed-domain
  type errors and resource limits), a list, and a recursion that still resolves `f` to a group whose sole arity-2
  candidate is this declaration; otherwise the retained case runs. Evidence is the optimizer-on/off
  comparisons in `tests/unit/test_model_b_slice_c_optimizer_equivalence.py`, not a general proof.
- Implementation: `GeniaFunctionGroup` holds ordered records, the arity table is a derived index, an
  `(module identity, defining name)` owner identifies the declaring binding, and
  `src/genia/structural_key.py` is the one pure key walker. Application lifecycle is not implemented.

### Ordinary linked views (D2; Python reference host)

- `extend alias.name(...)` requires an exported ordinary G with an exact original
  completion witness; aliases/re-exports and replaced defining slots preserve G.
  Units accumulate under the binding lock shared with module completion capture;
  failures leave the prior unit intact. Clauses retain contributor closures.
- `use f from base with ext` binds the exported name f, never a renamed name.
  A dotted module alias is one literal binding, not a split-qualified target.
  Imports do not select contributions. Views freeze base/selected records and
  the completed B1 metadata projection; later additions and views are non-retroactive.
- Both ordinary and explicit-R20 views validate canonical unit pairs before one
  checked publication: equal keys give `open-function-cross-unit-duplicate-clause`;
  cross-unit fixed n vs varargs minimum m<=n gives `open-function-shape-conflict`.
  This rejects even never-called conflicts. Same-unit mixing and distinct varargs
  minima retain their dispatch rules. Distinct overlapping keys still produce
  call-time ambiguity. Errors preserve prior bindings/tables and permit valid retry.
- Ordinary view `doc(name)` uses projected doc, `meta(name)` defining-slot metadata,
  and `help(value)` independent G help plus canonical module/annotation-inclusive
  provenance. Alias annotations cannot overlay them. Explicit-R20 reflection
  precedence is unchanged. View calls share matcher Outcome/stratum awareness and
  TCO; group-only prelude-name awareness and Flow-fusion special cases do not apply.
  Shared view dispatch does not pass debug hooks/internal_access into pattern-header
  bodies; identifier-header records retain their own hooks.

## 8.6) R21 numeric source classification invariants (Experimental)

- `DIGIT+` classifies as Integer source; `DIGIT+ "." DIGIT+`, `DIGIT+`
  exponent (`e`/`E`, optional `+`/`-` sign, `DIGIT+`), and
  `DIGIT+ "." DIGIT+` exponent all classify as Decimal source.
- Leading-dot (`.5`) and trailing-dot (`5.`) forms are not R21 numeric
  literals; a malformed exponent (`1e`, `1e+`, no digits after the
  marker) is a deterministic `SyntaxError`.
- Decimal source classification/normalization is lexical/base-10 and must
  never construct a host binary float; equivalent Decimal spellings
  (`1.0`, `1.00`, `100e-2`) normalize to the same canonical payload while
  Decimal kind is retained even when the mathematical value is integral.
- The source sign is not part of the numeric token: `-1.25` remains
  ordinary unary minus applied to the positive Decimal literal.
- Numeric source lowers through the existing `IrLiteral` Core IR node
  with a canonical tagged payload — `{kind: "integer", digits: <canonical
  unsigned decimal text>}` or `{kind: "decimal", coefficient: <canonical
  text>, exponent: <canonical text>}` — never a bare host number and
  never a new numeric Core IR node family. `/` remains ordinary
  `IrBinary(op=SLASH)`.
- This boundary itself implements no Decimal/Rational/Float64 runtime
  arithmetic, equality, or map-key behavior; see `GENIA_STATE.md` section
  9.21 and `docs/design/r21-numeric-source-portable-representation-contract.md`.
  R22 (below) builds runtime numeric semantics on top of this frozen
  boundary without reopening it.

## 8.7) R22 exact numeric runtime invariants (Experimental)

- The runtime numeric kinds are Integer (arbitrary-precision, R17,
  unchanged), Decimal (`GeniaDecimal`, exact base-10,
  coefficient × 10^exponent), Rational (`GeniaRational`, exact reduced
  ratio of Integers, denominator always > 1), and Float64 (a bare host
  `float`, an explicit separate approximate domain — not the top of the
  exact promotion lattice). Booleans are not numbers.
- Exact-family `+`, `-`, `*` promote over `Integer < Decimal < Rational`;
  Decimal participation retains Decimal kind even for a mathematically
  integral result; a Rational result with reduced denominator `1`
  collapses to Integer.
- Exact `/` and `%` have their own promotion/termination rules (contract
  sections 7–8): pure Integer/Integer division is Integer-or-Rational
  only, never Decimal, even when the quotient terminates in base 10;
  Decimal participation stays Decimal only when the quotient terminates in
  base 10, otherwise Rational. `%` is floor remainder using the same
  exact-family promotion rule before denominator-one collapse.
- Arithmetic mixing Float64 with any exact-family operand is rejected in
  both operand orders; the caller must choose a domain explicitly with
  `float64(...)` or `exact(...)` first. This never happens implicitly.
- Integer, Decimal, and Rational compare by mathematical value for `==`,
  `!=`, `<`, `<=`, `>`, `>=`. A finite Float64 bridges to an exact value by
  its own exact represented dyadic value (never by rounding the exact
  operand to Float64) for equality/comparison only — this bridge never
  authorizes mixed-domain arithmetic. This is the single R18 equality/
  map-key relation; no second, approximate equality is introduced. NaN
  remains unequal to everything including itself and is not a legal map
  key, matching R18 unchanged.
- Division/remainder by exact or Float64 zero, invalid `rational`/
  `float64`/`exact` arguments, and mixed-domain arithmetic are
  deterministic numeric misuse with a clean diagnostic — never raw host
  exception text. A private, non-public `numeric-resource-limit` bound
  guards `GeniaDecimal`/`GeniaRational` construction only; it is a host/
  test implementation detail that shared conformance never depends on, and
  it never applies to R17 plain Integer arithmetic. Rendering an Integer
  past the host's own int-to-text limit fails with the same
  `numeric-resource-limit` text, never host text: rendering raises it, and
  `json_stringify` returns its usual `json-stringify-error` none with it as
  the message (#1418). Host interop such as `python.str` is host-local and
  keeps the host's own errors.
- Quoted/quasiquoted/metacircular-eval'd numeric literals preserve the
  same Decimal/Rational kind and value ordinary evaluation produces;
  literal-pattern matching uses the same mathematical equality relation as
  `==`.
- Canonical display/debug spelling, field-format presentation, JSON
  numeric transport policy, new numeric literal syntax, and transcendental
  APIs are explicitly out of scope; see `GENIA_STATE.md` section
  9.21, `docs/releases/R22.md`, and
  `docs/design/r22-exact-numeric-runtime-contract.md`.

## 9) Operator model

Implemented operators are limited to:

- unary: `-`, `!`
- binary: `+ - * / % < <= > >= == != && ||`
- pipeline: `|>`
- named accessor form: canonical `lhs.name` (RHS bare identifier only)
- matcher operators (Experimental): `@?`, `@!`, `&` — see section 9.7

Pipeline invariant:

- `|>` is a dedicated pipeline evaluation form in this phase
- AST lowering keeps pipelines explicit in Core IR as one source plus an ordered stage list
  - pipelines are not lowered into nested ordinary call nodes
- ordinary call shape is preserved:
  - `x |> f` calls `f(x)`
  - `x |> f(y)` calls `f(y, x)` (append source value as final arg)
  - `x |> expr` calls `expr(x)` when `expr` is valid in ordinary call-callee position
  - example: `record |> "name"` behaves like `"name"(record)`
- chaining is left-associative
- newlines may appear immediately before `|>` and immediately after `|>` in ordinary expression parsing
- Option propagation is part of pipeline evaluation:
  - if a stage input is `none(...)`, the remaining stages do not execute and that same `none(...)` is returned
  - if a stage input is `some(x)` and the stage is not explicitly Option-aware, the stage receives `x`
- when that lifted stage returns a non-Option value `y`, the pipeline wraps it back as `some(y)`
- when that lifted stage returns `some(...)` or `none(...)`, that Option result is used as-is


## 9.6) Value equality invariants (R18)

Genia has exactly one semantic equality relation. `==` denotes it; `!=` is
exactly its logical negation.

- `==` is permanently **not user-overloadable**. No function, Template, matcher,
  provider, token, or future open-function mechanism may supply, replace, extend,
  or intercept it. Programs may define ordinary predicates for approximate,
  case-insensitive, or domain-specific equivalence; such predicates can never
  redefine `==`, literal-pattern equality, duplicate-binding consistency, or
  map-key identity.
- Literal patterns, repeated pattern bindings, `assert_eq`, map-key identity, and
  Sheet column-name identity do **not** get separate equality rules. For the same
  operands each answers exactly as `==` does.
- No surface may answer a semantic sameness question using host-language equality
  or a host container's key rules.
- Values of different semantic kinds are unequal, and a kind difference yields
  `false` rather than an error. The integer/float bridge is the only cross-kind
  exception: booleans are a distinct kind and never equal a number.
- Equality is pure. It performs no IO, acquires nothing, declassifies nothing,
  invokes no function/Template/matcher/provider/issuer/user callback, consumes no
  Seq or Flow, dereferences no Ref, inspects no Cell/Process/provider/handle
  state, and mutates neither operand.
- Identity-bearing runtime values, opaque semantic tokens, and protected carriers
  are terminal: structural comparison stops at them and never follows referenced
  runtime state.
- Protected-value equality observes carrier identity only and must never disclose
  whether two independently acquired carriers hold equal payloads, through any
  observable including diagnostics.
- Every legal map key satisfies `k == k`; NaN, and any otherwise-legal key
  containing NaN at any depth, is illegal.
- Map iteration order is a separate observable from map equality; the R17 order
  contract is unchanged.

See `GENIA_STATE.md` "Portable value equality" for implemented behavior and
`docs/releases/R18.md` for the release summary.

## 9.7) Matcher operator invariants (Experimental)

These operators apply Outcome matcher functions. A matcher function is a callable value that accepts one argument and returns an Outcome (`some(...)`, `none(...)`, or `err(...)`).

### `@?` invariants

- `value @? matcher` calls `matcher(value)`; if result is `some(...)` → returns `some(value)` (original subject); if result is `none(...)` or `err(...)` → returns it unchanged
- `@?` must not coerce the Outcome to boolean
- `@?` must not expose the matcher's success payload; the original subject is the success value
- `@?` must not raise merely because the matcher returned `none(...)` or `err(...)`
- right operand not callable → runtime error
- matcher returns non-Outcome → runtime error

### `@!` invariants

- `value @! matcher` calls `matcher(value)`
- if result is `some(...)` → evaluates to `value` (original subject); matcher success payload is not exposed
- if result is `none(...)` → runtime error (`@! assertion failed: matcher returned none`)
- if result is `err(reason[, ctx])` → runtime error preserving reason (`@! assertion failed: matcher returned err: <reason>`)
- right operand not callable → runtime error
- matcher returns non-Outcome → runtime error

### `&` matcher composition invariants

- `matcher_a & matcher_b` evaluates to a new callable matcher function
- the composed matcher applies `matcher_a` first; if that succeeds, applies `matcher_b` to the original subject (not the matcher payload)
- if `matcher_a(value)` returns `none(...)` → return that `none(...)` without calling `matcher_b`
- if `matcher_a(value)` returns `err(...)` → return that `err(...)` without calling `matcher_b`
- if `matcher_a(value)` returns `some(...)` → call `matcher_b(value)` (original subject); if result is `some(...)` → return `some(value)`; propagate `none(...)` or `err(...)` unchanged
- composition is left-to-right and deterministic
- context merging across composed success is not implemented in this phase
- either operand not callable → runtime error at composition time
- either matcher returns non-Outcome at invocation time → runtime error
- `&` for matcher composition is distinct from `&&` (boolean and); non-matcher operands are a runtime error


## 10) Observable Spec Contract (Current Implemented Scope)

- Shared semantic-spec cases define observable behavior only for categories and scope implemented and recorded in `GENIA_STATE.md` (currently: `eval`, `ir`, `cli`, first-wave `flow`, initial `error`, and initial `parse` are active; focused core stdlib list/Flow coverage for `map`, `filter`, `first`, `last`, and `nth` is included in the eval and flow categories)
- Current shared eval and cli cases assert:
  - `stdout`
  - `stderr`
  - `exit_code`
- Current shared cli cases cover deterministic non-interactive file, command, and pipe modes, plus three capability-gated `requires: [repl]` whole-session REPL cases (issue #1023); every other REPL scenario remains uncovered by shared executable specs
- Portable REPL support is the bounded whole-session contract in
  `docs/design/r26-cpp-repl-contract.md`: one persistent top-level
  environment across complete submissions, canonical debug echo of each
  non-empty successful result (including `none("nil")`) to `stdout`, existing
  normalized `Error: ...` diagnostics to `stderr` with later-submission
  recovery, successful EOF termination, and no implicit `main` dispatch.
- REPL banner/prompts, line editing/history, parser-completeness heuristics,
  signals, Python `:help`/`:env`/`:quit`, and cross-stream timing are
  host-local. Shared REPL cases must use the existing `cli` category and
  declare `requires: [repl]`; the Python reference host now suppresses
  banner/prompt output when `stdin` is not an interactive tty so this
  host-local cosmetic never leaks into the portable observation.
- Structured diagnostics (R33, Experimental, Python reference host; `GENIA_STATE.md` structured CLI diagnostics):
  - a diagnostic `code` is a stable identity; tools match on `code` and `params`, never on `message`, which is for people and may change
  - a diagnostic never contains `null`: an unknown span, param or help is omitted
  - human `Error: ...` lines stay byte-identical except parse messages; JSON output changes neither stdout nor exit codes
  - shared cases that assert a `code` or span declare `requires: [diagnostics_json]` or `requires: [diagnostic_locations]`
- Current shared ir cases compare normalized portable Core IR
- Determinism in the current shared semantic-spec scope means:
  - eval and cli asserted outputs must match exactly after newline normalization
  - the runner must not trim or reinterpret meaningful whitespace
- Expanding shared semantic-spec coverage beyond that scope requires implementation plus `GENIA_STATE.md` updates first
- Flow remains explicit:
  - pipeline evaluation does not create implicit Value→Flow conversions
  - flow values still come from explicit bridge/stage functions such as `lines`, `evolve`, `collect`, and `run`
  - tail position propagates through the final pipeline stage, except a stage lifted over `some(...)`
  - a failure inside a final stage in tail position reports the same stage text as in any other position (#1404)


Slash accessor invariants (phase 1):

- `lhs.name` is canonical narrow named access, not general member access or field-path lookup
- legacy `lhs/name` compatibility has been removed
- only module values and map values are valid LHS kinds
- for maps: missing key returns `none("missing-key", {key: <name>})`
- for modules: missing export raises a clear error
- non-identifier RHS forms are invalid for named access
- arithmetic division `/` remains available and unchanged for ordinary arithmetic contexts

No additional member/index/flow operators should be introduced without explicitly updating state/rules docs and tests.

## 9.1) Tail-call guarantee

- Genia guarantees proper tail-call optimization for function calls in tail position.
- A tail-position call must execute in constant stack space.
- Current runtime implementation uses an explicit trampoline in the evaluator rather than relying on Python recursion.
- Tail position currently includes:
  - the direct result of a function body
  - the result expression of a selected case arm
  - the final expression in a block
  - the final pipeline stage after `|>` lowering, unless that stage is lifted over `some(...)`
- A stage lifted over `some(...)` is not a tail call, because its result is classified and rewrapped after the call; recursion through a lifted final stage is not guaranteed constant stack space.
- The depth of non-tail recursion is host-specific. Each host may stop it at a depth of its own choosing, and that depth can vary with the kind of code. Programs must not rely on reaching a particular depth, or on failing at one; use tail calls for recursion whose depth depends on input.
- Two hosts may therefore differ on the same deep non-tail program: one may return a value where another fails, including a failure recorded by a lifecycle scope. This is not a conformance difference, and shared cases must not depend on it.

## 9.2) Symbols and quote

### Explicit configuration acquisition (Experimental)

- `config_args`, `config_provider`, `config_standard`, `config_get`, `config_get_or`, `config_view`, `secret_get`, `secret_get_or`, `secret_view`, and `protected_match` are ordinary calls; they add no syntax, annotation behavior, or Core IR node.
- `config_args(args)` requires an explicit plain list containing only strings and never reads `argv()` itself. Before the first standalone `--`, every token pair is `--name` followed by one exact string value; the terminator and later strings are ignored.
- A configuration argument name is ASCII letter-led alphanumeric segments separated by single hyphens. Normalization replaces hyphens with underscores and uppercases ASCII letters; unknown valid names are accepted, and a normalized key may occur only once.
- `config_args` success is `some({kind: quote(values), values: normalized_map})`. Malformed string-list data fails atomically as `err("config-source-invalid", {source_kind: quote(arguments), stage: quote(parse)})`; non-list or non-string-member input is runtime misuse.
- `config_args` accepts no short/grouped option, flag without a value, equals form, underscore/non-ASCII name, positional token before `--`, schema, boolean encoding, implicit conversion, or host acquisition.
- source descriptor kinds must be explicit symbols produced with `quote(values)`, `quote(environment)`, or `quote(dotenv)`; no corresponding global binding is introduced.
- a `.env` descriptor is exactly `{kind: quote(dotenv), path, required}` with a non-empty NUL-free string path and boolean `required`; invalid descriptors are runtime misuse before host acquisition.
- `.env` snapshots use the implemented deterministic UTF-8/BOM, line, comment, ASCII-key, whitespace, quoting, and escape grammar; duplicates and malformed input fail atomically, with no interpolation, expansion, multiline, discovery, or refresh behavior.
- `config_standard(overrides, args)` and `config_standard(overrides, args, dotenv_path)` compose fixed sources at indices 0 through 3: overrides, normalized explicit arguments, environment, and `.env`. The two-argument form uses optional `.env`; an explicit path is required. Malformed arguments short-circuit host acquisition, and the exact existing provider Outcome is returned.
- `sources` must be an explicit list ordered highest to lowest precedence; the first snapshot containing the key wins.
- provider construction must validate every descriptor and every literal key/value before acquiring any host-backed snapshot.
- literal and host-backed sources must be copied during construction; providers are immutable and lookup must not access or refresh host state.
- configuration keys must be non-empty strings containing no NUL; acquired values are exact strings and empty is present.
- found returns `some(exact_string)`; absent returns `none("config-missing")` without context.
- `config_get_or` returns a found `some(...)` unchanged, including `some("")`; only `none("config-missing")` invokes its zero-argument default, exactly once.
- an ordinary default result is wrapped once in `some(...)`; a default Outcome is preserved unchanged. Non-callable or wrong-arity defaults are runtime misuse only when missing selects the default branch.
- conversion is explicit through an ordinary Outcome-returning callable; validation uses existing callable Templates and existing Outcome-aware pipeline propagation.
- `secret_get(provider, key, purpose)` requires a non-empty purpose symbol and protects a found exact string, including empty, in exactly one reserved `secret` carrier.
- `secret_get_or(provider, key, purpose, default)` invokes the default exactly once only for missing; ordinary/`some` successes are protected once, `none`/`err` are preserved, and a success already containing protection is runtime misuse.
- `config_view(provider, prefix)` and `secret_view(provider, prefix, purpose)` validate and capture an explicit provider and exact prefix without lookup or host effects; an empty prefix is valid and NUL is invalid.
- each view accepts one non-empty NUL-free logical-name string, concatenates `prefix + logical_name` exactly, performs one existing `config_get` or `secret_get`, and returns its exact Outcome; secret identity, purpose, carrier, sinks, authority, audit, and declassification remain unchanged.
- views add no cache, fallback, precedence, default, conversion, Template validation, ambient lookup, named access, syntax, Core IR, lifecycle binding, or host capability; misuse diagnostics must not expose captured or requested names, identity, purpose, or values.
- `protected_match("secret", value)` returns `some(value)` with the exact protected subject; ordinary/non-secret values return `none("representation-mismatch")`; other facets are runtime misuse.
- generic `represent`, `representation_match`, and `strip_representation` must reject the reserved `secret` facet.
- Protected equality observes carrier identity only: aliases of the same carrier compare equal, while independently acquired carriers compare unequal even with the same provider/purpose and equal payloads. Ordinary equality never compares protected payloads; protected values must not be map keys.
- transport preserves exact protected leaves without tainting containers; unsupported ordinary derivation uses existing type failure.
- diagnostic renderers recursively substitute exactly `<protected>`; this redaction does not authorize output.
- Format replacements, output sinks, JSON encoding, Sheet CSV rendering, resource writes, HTTP responses, and ordinary host conversion must reject recursively before effects; `json_encode` returns `err("protected-value", {operation: "json-encode"})`.
- Outbound HTTP request headers (`http_operation`'s `headers` field) are an authorized sink, not a rejecting one: a protected value may be placed there and stays protected through construction, storage, and any inspection or serialization; it is revealed only inside `web.http_send`'s private implementation, immediately before the one transport attempt, through the existing `declassify` operation — the same authorized-sink shape R11's `model` credential argument already uses.
- `declassify(authority, protected_value)` is the sole reveal operation; authority must be host-injected, match provider identity, and allow the protected purpose.
- successful declassification removes one protected layer, audits before returning, and yields an ordinary value without hidden taint; failed matching reveals nothing.
- declassification authority is opaque, noncopyable, nonserializable, and rejected from ordinary output, storage, process, and host-data boundaries.
- unavailable environment capability returns `err("config-source-unavailable", {source_index})`; its acquisition failure returns `err("config-provider-failure", {source_index})`.
- unavailable `.env` capability returns `config-source-unavailable`; required absence/read failure returns `config-provider-failure`; invalid UTF-8/grammar returns `config-source-invalid`. Context is limited to source index, `dotenv` source kind, and acquire/decode/parse stage; optional absence contributes an empty fixed-position source.
- normalized acquisition failures and runtime misuse must not include the key, source contents, raw value, or raw host failure.
- providers are opaque identity values: display/debug is `<config-provider>` and ordinary map-key, host-conversion, and serialization boundaries reject them.
- execution modes must not construct an ambient provider or authority; file, command, pipe, import, native-test, and serve-entry evaluation preserve the same explicit values and Outcomes as ordinary evaluation.
- imports acquire configuration only when evaluated module code explicitly constructs and uses a provider; annotations do not acquire or inject configuration.
- serve startup must finish entry evaluation and explicit snapshot construction before listener activation; request handling performs no automatic refresh.
- R13 E13-5 verifies these existing mode, normalized-diagnostic, protected-boundary, and ordinary-call/Core IR rules without adding semantics; successful host-local declassification audits retain the existing non-sensitive purpose field while excluding protected payload and raw host detail.
- E13-6 proves the existing Outcome-aware validated-pipeline composition, E13-7 changes no semantics while verifying runnable release examples and synchronizing implemented truth, and E13-8 changes no semantics while completing audit/distillation. R13 is release-complete and remains Experimental.
- there is no ambient lookup or implicit environment fallback. Implicit conversion/coercion, new Template/validation semantics, and annotation injection remain unimplemented.

### AI model invocation, Flow conversation, and validated-pipeline composition (Experimental R11 E11-1 through E11-8)

- `model(provider, config, credential, authority)` is an ordinary call and returns an ordinary one-argument callable; it adds no syntax, annotation behavior, AST form, or Core IR node.
- `provider` must be an opaque host-injected model-provider capability, `credential` must be protected, and `authority` must be a declassification authority. `config` must be exactly `{id, timeout_ms}`, with a nonempty string id and an integer timeout in `1..300000`.
- Calling the model requires exactly `{messages, output}`. Messages must be a nonempty list of exact `{role, content}` maps; roles are `system`, `user`, or `assistant`, and request content is exactly `{kind: quote(text), text: string}`. Output is exactly `{kind: quote(text)}` or `{kind: quote(json), schema, template}`.
- Structured `schema` must have one outer R9 `json` representation and be accepted by existing `json_schema`; `template` must be an explicit callable one-argument Outcome Template. Both are validated before declassification or an attempt.
- Request validation, including recursive protected-value rejection, occurs before declassification, audit, or provider attempt. Construction performs none of those effects.
- After validation, the protected credential is declassified with the supplied authority and must reveal a string. The provider is then attempted synchronously exactly once. No retry, fallback, queue, or timeout executor is implied.
- Accepted success is `some` of exact `{message, finish_reason, usage}`: assistant message; finish reason `stop|length|filtered|other`; and either `some({input_tokens, output_tokens, total_tokens})` with nonnegative integers whose total is the sum, or context-free `none("model-usage-unavailable")`. Text output keeps text content. JSON output strictly decodes the single provider text through existing `json_decode`, applies the Template once to the carried ordinary value, and retains the original represented value as `{kind: quote(json), value}`; a Template success payload does not transform it.
- Accepted absence is context-free `none("model-no-response")`.
- Accepted errors are exact: `model-timeout` with `{timeout_ms}` equal to config; `model-rate-limited` with `{retry_after_ms: some(nonnegative integer)|none("model-retry-after-unavailable")}`; `model-rejected` or `model-transport-failure` with `{kind: authentication|permission|policy|request|unavailable|other}`; `model-response-invalid` with `{stage: message|finish_reason|usage|provider_response}`; and `model-structured-output-invalid` with `{stage: json_decode|template, outcome: original none|err}`.
- A structured Template returning a non-Outcome is runtime callback misuse. Structured processing performs no repair, extraction, coercion, second parse, reprompt, partial acceptance, or retry.
- Malformed observations normalize to response-invalid; provider exceptions normalize to transport-failure/other and their text must not escape.
- E11-3 also permits one explicitly host-constructed Python Gemini REST capability. It uses direct standard-library `v1beta models.generateContent`, sends the declassified credential only as `x-goog-api-key`, refuses redirects, and makes one attempt with the configured timeout; provider wire details are not portable semantics.
- Automated Gemini adapter tests use an injected fake transport. No provider SDK, ambient binding, source-visible factory, general HTTP API, provider discovery, retry/fallback, tools, agents, streaming, conversation runtime, or retrieval is implemented.
- Shared eval, error, Flow, and CLI cases may explicitly select the private deterministic `r11_model` test fixture. That harness selection is not a CLI flag or runtime binding; ordinary command, file, pipe, import, native-test, and serve execution remain without ambient model capabilities.
- E11-5 conversation state is an exact ordinary map with ordered `messages`, nonnegative `turn`, `active|stopped|failed` status, and the exact last Outcome. Input is an exact ordinary user-message or stop map supplied by an external list or Flow.
- An application step over active message input appends the user message, invokes `prompt(messages)` and the model once, increments the turn, preserves the exact model Outcome, and appends one assistant message only for `some(response)`. Existing `apply_raw` is required when application code intentionally dispatches a `none` Outcome as data instead of allowing ordinary Option short-circuiting.
- Active stop and all later stopped/failed inputs make no model call. Stop preserves turn/history and records `none("conversation-stopped", {reason})`; terminal states remain unchanged.
- Existing `scan` is the sole composition mechanism: list and Flow inputs produce equivalent consumed state sequences, Flow remains lazy/single-use, and the initial state is not emitted. No conversation runtime, input producer, hidden memory, retry/reprompt/tool loop, or new Flow termination helper is added.
- E11-6 composes existing JSONL parsing and record validation before the ordinary model stage, so malformed/blank/invalid records create existing diagnostics and make no model attempt. Structured successes retain one R9 `json` representation and existing `collect_validated` separates them from existing normalized diagnostics.
- The proving case uses explicit ordinary model configuration and explicitly injected R10 protected credential/authority/provider values. At most one attempt occurs for each valid invocation; normalized failure, invalid structured output, Template mismatch, and protected-boundary failure add no retry, repair, reprompt, fallback, or new error/diagnostic shape.
- E11-7 changes no semantics; it verifies runnable public examples and synchronizes the implemented E11-1 through E11-6 behavior, maturity, portability, and exclusions.
- E11-8 changes no semantics; it completes the release truth audit and distillation. R11 is release-complete, while these APIs remain Experimental, Python remains the only implemented host, and shared/multi-host conformance remains Partial.

### Document chunking and exact provenance (Experimental R12 E12-1)

- `chunk(chunker, document)` is an ordinary two-argument call and adds no syntax, annotation, AST/Core IR node, capability, or pipeline rule.
- `document` must be exactly `{id, text, meta}`: nonempty string id, string text, and one outer `json` representation carrying an existing R9 JSON-domain ordinary object. Missing/extra keys or malformed fields are runtime misuse.
- `chunker` must be callable. After document and callability validation it is invoked exactly once with `document.text`; an exception propagates as callback misuse and a non-list result is callback-contract misuse.
- Every returned list item must be exactly `{offset, length}`. Both values are integers excluding booleans; offset is nonnegative, length is positive, and `offset + length` may not exceed the original text's Unicode-code-point length.
- The first malformed or out-of-bounds span returns `err("chunk-invalid", {stage: quote(span), index})` with its zero-based list index; no partial success list is returned.
- Successful chunks preserve span order and are exactly `{text, source, meta}`. Text is the original code-point slice, source is exactly `{doc_id: document.id, offset, length}`, and meta is the exact represented document value without unwrap, copy, merge, augmentation, or rewrap.
- Overlapping and repeated spans are valid. Any valid document may return zero chunks as `some([])`; no positive-length span is valid for empty text.
- The chunker cannot provide text, document identity, source, or metadata. No provider call, credential, authority, declassification, embedding, indexing, retrieval, reranking, grounding, or citation behavior participates.

### Unified corpus/query embedding (Experimental R12 E12-2)

- `embed(provider, config, credential, authority)` returns an ordinary one-argument callable. Construction validates and captures values but performs no declassification, audit, or provider attempt.
- Config is exactly `{id, space, timeout_ms}` with nonempty string id/space and a non-boolean integer timeout in `1..300000`.
- Input is exactly `{kind: quote(chunk), chunk}` or `{kind: quote(query), text}`. Query text is nonempty; chunk is the exact E12-1 value. Queries never fabricate chunk provenance.
- Locally invalid public shapes and protected ordinary input fields are runtime misuse and make no attempt. A malformed nested chunk returns `err("chunk-invalid", {stage: quote(document)})` before declassification or attempt.
- A valid call declassifies the captured protected string immediately before one synchronous attempt through the exact matching R10 `quote(embed_call)` authority. There is no retry, fallback, hidden batching, stream, cache, or background work.
- Success corresponds exactly to input kind and preserves the exact original chunk/text. Embeddings are exactly `{vector, dims, space}` with a nonempty finite-number vector excluding booleans, positive non-boolean dims equal to vector length, and exact configured space.
- Malformed provider success/observations normalize to exact non-sensitive `embed-response-invalid` stages; approved embed timeout/rate-limit/rejection/transport errors use the R12 contract contexts. Provider exceptions become one `embed-transport-failure` with `kind: quote(other)`.
- The deterministic Python fixture is explicit, opaque, offline, non-ambient, and source cannot construct it. No network embed adapter, retrieval, reranking, grounding, implicit query embedding, persistence, or provider registry is implemented; indexing is the separate E12-3 boundary below.

### Indexing capability and opaque handle (Experimental R12 E12-3)

- `index(provider, config, credential, authority)` returns an ordinary one-argument callable. Construction validates exact `{id, timeout_ms}` config and captured capability/protected credential/authority without declassification, audit, or attempt.
- Invocation requires a nonempty list of exact embedded chunks. Every vector must be valid, and all embeddings must share exact `dims` and `space`; mixed values return exact `index-embedding-incompatible` errors before declassification.
- A valid call declassifies immediately before one synchronous attempt through exact matching R10 `quote(index_call)` authority. There is no retry, fallback, exposed batching, stream, cache, or background work.
- Success is only `some(index_handle)`. The opaque host-produced handle renders `<index-handle>` and cannot be constructed, inspected, compared, keyed, copied, serialized, or persisted by source.
- Provider errors normalize to the exact R12 index families without provider bodies or identities. The deterministic Python fixture is offline, explicit, non-ambient, and introduces no vector database or public storage API.
- Retrieval and provider-backed reranking are implemented separately by E12-4/E12-5; grounding, persistence, networking, provider registry, and source-visible compatibility identity remain unimplemented.

### Retrieval capability and compatibility guards (Experimental R12 E12-4)

- `retrieve(provider, config, credential, authority)` returns an ordinary three-argument callable. Construction validates exact `{id, timeout_ms}` config and captured capability/protected credential/authority without declassification, audit, or attempt.
- Invocation requires one host-produced index handle, one exact explicit query embedding `{text, embedding}`, and non-boolean integer `k` in `1..1000`. Query embedding is never implicit.
- Local checks occur before declassification in exact handle/capability identity, embedding `space`, then embedding `dims` order. Mismatches return the exact `retrieve-capability-incompatible` or `retrieve-embedding-incompatible` Outcome and make zero attempts.
- A valid call declassifies immediately before one synchronous attempt through exact matching R10 `quote(retrieve_call)` authority. There is no retry, fallback, stream, cache, background work, networking, or hidden embedding.
- Nonempty success is at most `k` exact indexed chunks with finite opaque backend-native scores in provider best-first order. Retrieval cannot replace chunk text, source, or represented metadata; valid empty success is exact `none("retrieval-no-results")`.
- Provider errors normalize to the exact R12 retrieve families without provider bodies or identities. The paired deterministic Python fixture is offline, explicit, non-ambient, and introduces no vector database or public storage API.

### Provider reranking and provenance integrity (Experimental R12 E12-5)

- `rerank(provider, config, credential, authority)` returns an ordinary two-argument callable. Construction validates exact `{id, timeout_ms}` config and captured capability/protected credential/authority without declassification, audit, or attempt.
- Invocation validates a nonempty query and a list of exact finite-scored retrieved chunks before declassification. Valid empty evidence returns `some([])` without declassification or attempt; nonempty evidence uses exact `quote(rerank_call)` authority immediately before one synchronous attempt.
- Successful output preserves the exact multiset of exact input chunk values, including repeated occurrences. It may reorder occurrences and replace scores with finite numbers only; output order is authoritative and scores have no normalization or cross-reranker comparability guarantee.
- Added, dropped, duplicated, replaced, or mutated chunks/provenance and malformed/non-finite results normalize to `rerank-response-invalid/{stage: quote(result)}`. Other provider failures use the exact non-sensitive R12 rerank families; no retry, fallback, stream, cache, background work, or provider detail retention occurs.
- The deterministic Python fixture is explicit, opaque, offline, non-ambient, and source cannot construct it. Pure local reranking remains ordinary application/library code under names other than `rerank/4`; no local reranking runtime API, grounding, citation, persistence, networking, or provider registry is added.
- Grounding/model invocation is implemented separately by E12-6; persistence, networking, provider registry, score normalization/thresholds, and citation rendering remain unimplemented.

### Grounded context and answer composition (Experimental R12 E12-6)

- Grounding remains ordinary application/library composition. The example module validates exact closed grounded-context and grounded-answer shapes through private host bridges; it adds no public builtin, capability, provider adapter, syntax, or Core IR node.
- Context assembly requires a nonempty unprotected question, exact R11 content, and exact E12 retrieved evidence. It preserves the exact evidence list/order and makes no provider or model attempt.
- Answer assembly accepts only the exact context and an existing R11 Outcome. `some(response)` supplies the exact answer content; `none(...)` and `err(...)` propagate unchanged without constructing an answer.
- Sources are exact chunk-source values visited in evidence order. Retain the first exact `{doc_id, offset, length}` occurrence and remove only later exact duplicates; do not deduplicate by document identity alone.
- The application-owned generation wrapper validates context, constructs one existing text request, invokes its supplied unchanged R11 model callable once, and performs no retry, repair, fallback, hidden retrieval, or second model call.
- Provenance/evidence is implemented substrate, not citation presentation. Citation labels, prose spans, validation, numbering, and rendering remain application-owned and unstandardized.

### Cross-mode grounded proving (Experimental R12 E12-7)

- E12-7 changes no E12-1 through E12-6 rule. It proves their existing validation-before-declassification, exact-purpose authority, zero-or-one synchronous attempt, Outcome, compatibility, order, provenance, and non-leakage obligations across applicable eval/Flow/error/CLI observations.
- Provider work remains explicitly demand-driven in Flow composition: bounded downstream consumption does not invoke an unconsumed provider stage. Compatible capability replacement preserves the same ordinary constructor/call/value contract, not identical results.
- The complete proving example owns orchestration as ordinary application code. Only successful validated inputs reach provider stages, every provider stage is explicit, and no retrieval/model failure fabricates a grounded answer.
- E12-8 changes no semantics; it verifies runnable release examples and synchronizes implemented truth. E12-9 changes no semantics; it completes the release truth audit and distillation. R12 is release-complete while its APIs remain Experimental, Python remains the only implemented host, and shared/multi-host conformance remains Partial.

- symbols are runtime values distinct from strings
- `quote(expr)` is a special form, not an ordinary function call
- `quote(expr)` must not evaluate `expr`
- `quote(expr)` currently converts syntax to data with these core rules:
  - identifier -> symbol
  - number / string / boolean / `nil` / `none` -> corresponding literal runtime value
  - list literal -> pair chain ending in `nil`
  - map literal -> map of quoted keys and quoted values
  - unary / binary / call forms -> tagged application pair chain `(app <operator> <arg1> ...)`
- quoted identifier map keys remain symbols; quoted string map keys remain strings
- symbol values print as bare names and are stable map keys
- there is no `'x` quote sugar in this phase

## 9.2.1) Quasiquotation

- `quasiquote(expr)` is a special form that constructs the same runtime data shapes as `quote(expr)`.
- `quasiquote(expr)` must not eagerly evaluate ordinary subexpressions.
- `unquote(expr)` evaluates `expr` and inserts the result at the nearest active quasiquote depth.
- Nested quasiquote depth is significant:
  - nested `quasiquote(...)` increases depth
  - `unquote(...)` only activates at the nearest surrounding quasiquote
- `unquote_splicing(expr)` is implemented only in quasiquoted list literal contexts.
- `unquote_splicing(expr)` currently accepts:
  - ordinary list values
  - `nil`
  - nil-terminated pair chains
- invalid splice values must raise clear `TypeError`
- `unquote(...)` and `unquote_splicing(...)` outside quasiquote must raise clear runtime errors
- `quasiquote(unquote_splicing(...))` is invalid because splicing requires a quasiquoted list context

## 9.2.2) Programs-as-data helpers

- Genia provides a small stdlib helper layer for inspecting quoted expressions.
- These helpers operate on the same runtime data representation produced by `quote(expr)` and `quasiquote(expr)`.
- the host-backed substrate in this phase remains intentionally small:
  - parser/lowering/quote representation
  - symbol/self-evaluating runtime shape detection
  - metacircular pattern-lowering support used by evaluator internals
- language-visible selectors, structural helpers, and branch/match glue over quoted forms should prefer prelude/Genia code.
- Current stabilized quoted tags are:
  - `(quote <expr>)`
  - `(quasiquote <expr>)`
  - `(app <operator> <operand1> <operand2> ...)`
  - `(assign <name-symbol> <value-expr>)`
  - `(lambda <params-structure> <body-expr>)`
  - `(block <expr1> <expr2> ...)`
  - `(match (clause <pattern> <result>) ...)`
  - `(match (clause <pattern> <guard> <result>) ...)`
- Current helper surface includes:
  - predicates: `self_evaluating?`, `symbol_expr?`, `tagged_list?`, `quoted_expr?`, `quasiquoted_expr?`, `assignment_expr?`, `lambda_expr?`, `application_expr?`, `block_expr?`, `match_expr?`
  - selectors: `text_of_quotation`, `assignment_name`, `assignment_value`, `lambda_params`, `lambda_body`, `operator`, `operands`, `block_expressions`
  - match selectors: `match_branches`, `branch_pattern`, `branch_has_guard?`, `branch_guard`, `branch_body`
- Selectors must raise clear `TypeError` when used on the wrong expression kind.
- Application expressions are represented explicitly as `(app ...)`.
- Ordinary quoted pair/list data remain plain pair/list data and must not be classified as applications.
- `operands(expr)` returns the operand tail of the tagged application as a pair-chain sequence.
- `match_branches(expr)` returns the branch tail of `(match ...)` as a pair-chain sequence.
- `branch_guard(branch)` raises a clear `TypeError` when the branch is not guarded.

## 9.2.3) Metacircular evaluation

- Genia provides a minimal phase-1 metacircular evaluator over quoted expressions.
- evaluator dispatch and helper glue are exposed through prelude in this phase, while host code keeps the metacircular environment/runtime substrate.
- Public evaluator/environment names are:
  - `empty_env`
  - `lookup`
  - `define`
  - `set`
  - `extend`
  - `eval`
  - `apply`
- `eval(expr, env)` currently supports only:
  - self-evaluating literals
  - symbol expressions
  - quoted expressions
  - assignment expressions
  - lambda expressions
  - match/case expressions
  - application expressions
  - block expressions
- `eval(expr, env)` must follow current lexical scoping rules through metacircular environments:
  - `define` binds in the current frame
  - `set` rebinds the nearest existing lexical name or creates in the current frame when missing
  - `extend` creates a child lexical environment
  - closures capture the defining environment
- metacircular compound procedures are represented as tagged pair data:
  - `(compound <params> <body> <env>)`
- metacircular matcher procedures are represented as tagged pair data:
  - `(matcher <match-expr> <env>)`
- `apply(proc, args)` must preserve current ordinary callable behavior and additionally apply metacircular compound procedures and metacircular matcher procedures.
- current limitations:
  - the evaluator is only defined for the supported expression families above
  - unsupported quoted forms must fail clearly instead of pretending broader evaluator coverage

## 9.3) Pairs

- pairs are immutable two-field runtime values created with `cons`
- `car` returns the head field
- `cdr` returns the tail field
- `pair?(x)` reports whether a value is a pair
- `null?(x)` reports whether a value is the normalized empty-pair terminator (`none("nil")`, including legacy `nil`)
- pair equality is structural
- lists built from pairs are chains of pairs ending in `nil`
- ordinary list literals remain list values in this phase; they do not lower to pairs

## 9.4) Promises

- `delay(expr)` is a special form, not an ordinary function call.
- `delay(expr)` must not evaluate `expr` eagerly.
- `delay(expr)` creates a promise value that captures the current lexical environment in the same way closures do.
- `force(value)` forces a promise once and memoizes the successful result.
- `force(value)` returns non-promise values unchanged.
- If promise forcing raises, the promise remains unforced and later `force(...)` calls retry evaluation.
- Promises are ordinary delayed values and are separate from Flow.
- Promise forcing is explicit only; no automatic forcing is introduced in this phase.

## 9.5) Streams

- Streams are a stdlib abstraction, not a runtime value family.
- A stream node is built from Pair + Promise:
  - `cons(head, delay(tail_expr))`
  - prelude construction is exposed as `stream_cons(head, tail_fn)`
- Stream tails are forced explicitly with `stream_tail(s)` / `force(cdr(s))`.
- Current public stream helpers are `stream_cons`, `stream_head`, `stream_tail`, `stream_map`, `stream_take`, and `stream_filter`.
- `stream_take(n, s)` materializes the first `n` items as an ordinary list.
- Streams remain distinct from Flow:
  - streams are pure delayed data
  - Flow is the runtime pipeline/IO model

## 9.6) Option / absence semantics

This section is the complete contract for how absence values behave in Genia.

### 9.6.1) Outcome forms

The Outcome value family has three forms:

- `some(value)` / `some(value, context)` — a present value with optional context metadata
- `none(reason)` / `none(reason, context)` — a structured absence
  - bare `none` and legacy `nil` both normalize to `none("nil")`
  - `reason` is always a string
  - `context` is an optional map of metadata about the absence
  - metadata inspection helpers are:
    - `absence_reason(none(...))` -> `some(reason)`
    - `absence_context(none(...))` -> `some(context)` when present, otherwise `none("nil")`
    - `absence_meta(none(...))` -> `some({reason: ..., context: ...?})`
- `err(reason)` / `err(reason, context)` — a recoverable value-level failure (Experimental)
  - `err(...)` is not a runtime error; it is a normal Genia value
  - `err(...)` is not absence; `none?(err(...))` returns `false`
  - existing absence helpers do not treat `err(...)` as `none(...)`

### 9.6.2) Outcome propagation in pipelines (invariants)

- if a stage input is `none(...)`, the stage does not execute and the same `none(...)` is returned
- if a stage input is `err(...)`, the stage does not execute and the same `err(...)` is returned; `err(...)` is never automatically converted to `none(...)`
- if a stage input is `some(x)` and the stage is not explicitly Option-aware, the stage is invoked with `x`
- lifted stage results follow this rule:
  - non-Option result `y` becomes `some(y)`
  - Option/Outcome results (`some(...)` / `none(...)`) are propagated unchanged
- when lifting `some(x, context)`, context metadata is preserved in the result: `some(result, context)`
- if a stage produces a `none(...)` result, remaining stages do not execute
- structured none metadata (reason string + context map) passes through every skipped stage unchanged
### 9.6.3) Structured-none metadata invariant

Agents and implementations must preserve structured none metadata:

- `none("missing-key", { key: "user" }) |> f` → `none("missing-key", { key: "user" })` (not `none("missing-key")`)
- every stage skip must return the exact same `none(...)` value, not a new one

### 9.6.4) None-awareness: when a function receives none

- ordinary functions short-circuit on `none(...)` arguments (the call does not execute)
- a function explicitly handles absence when:
  - it is in `_NONE_AWARE_PUBLIC_FUNCTIONS`, or
  - at least one pattern arm matches `none(...)` or `none(reason, ctx)`, or
  - it is registered with `__genia_handles_none__ = True`
- handlers such as `some?`, `none?`, `unwrap_or`, `or_else`, `map_some`, `flat_map_some`, and all `then_*` helpers are explicitly none-aware

### 9.6.4.1) Explicit raw invocation: `apply_raw`

`apply_raw(f, args)` is a language-contract host primitive that calls `f` with the elements of list `args` as positional arguments without triggering the automatic `none(...)` short-circuit.

- `f` may be any Genia callable (named function, lambda, builtin)
- `args` must be a Genia list; a non-list second argument raises `TypeError`
- none values in `args` are delivered to `f` unchanged — the body executes
- exceptions raised inside `f` propagate through `apply_raw` unchanged
- the return value of `f` is returned as-is; no coercion or wrapping is applied
- `apply_raw` itself is subject to ordinary none-propagation: `apply_raw(f, none("x"))` short-circuits before `apply_raw` runs because `none("x")` is a direct argument to `apply_raw`
- use case: implementing higher-order functions (`reduce`, `map`, `filter`) that must deliver `none(...)` list elements to their callback

### 9.6.6) Debugging structured absence

Use structured none metadata directly instead of exceptions.

Examples:

- parse failure with reason-only metadata:
  - `none("parse_error")`
  - `absence_meta(none("parse_error"))` -> `some({reason: "parse_error"})`
- missing key with context metadata:
  - `none("missing_key", { key: "user" })`
  - `absence_meta(none("missing_key", { key: "user" }))` -> `some({reason: "missing_key", context: {key: "user"}})`
- pipeline propagation keeps metadata unchanged:
  - `none("index_out_of_bounds", { index: 9, length: 2 }) |> parse_int`
  - result is the same `none("index_out_of_bounds", { index: 9, length: 2 })`

### 9.6.5) Applying functions to Option-wrapped values

In direct calls, `some(x)` is still a normal value and is passed explicitly.
In pipelines, ordinary stages lift over `some(x)` automatically unless they are explicitly Option-aware.
Use explicit helpers when you want exact wrap/flat-map control regardless of stage detection:

| Goal | Helper |
|---|---|
| Apply plain `f` to inner value | `map_some(f, opt)` |
| Chain an Option-returning `f` | `flat_map_some(f, opt)` |
| Get a key from a map-or-Option | `then_get(key, target)` |
| Get first element of a list-or-Option | `then_first(target)` |
| Get nth element of a list-or-Option | `then_nth(index, target)` |
| Find substring in a string-or-Option | `then_find(needle, target)` |
| Recover with a default at pipeline end | `unwrap_or(default, opt)` |
| Recover with a fallback value | `or_else(opt, fallback)` |
| Recover with a lazy thunk | `or_else_with(opt, thunk)` |

Canonical pipeline patterns:

```
some("42") |> parse_int
```

Result: `some(42)` (stage receives `"42"`, result is already Option so it is preserved).

```
some(4) |> ((x) -> x + 1)
```

Result: `some(5)` (lifted stage result wraps back into `some(...)`).

```
some(4) |> unwrap_or(0)
```

Result: `4` (explicitly Option-aware stage receives the Option directly).

### 9.6.6) Some-lifting safety invariant

Automatic lifting applies only to pipeline stages that are not explicitly Option-aware.
Stages that explicitly handle Option values keep receiving Option values unchanged.
This protects helper-based and pattern-based Option handling from silent semantic drift.

## 10) Ref + concurrency runtime guarantees

R25 promotes the exact Ref, Cell, and local Process observations below to
portable capability contracts over opaque ordinary runtime values. Capability
gates are `refs`, `cell_primitives`, and `process_primitives`; none implies
another. Python currently implements all three. C++ support is claimed only
after the matching R16 shared evidence passes. Actor remains Python-host-only
and belongs to R38, not R25. Host thread/lock/queue identity, scheduling,
fairness, wake latency, thread count, mailbox capacity, and backpressure are
not language semantics. See
`docs/design/r25-stateful-runtime-concurrency-contract.md`.

- refs are synchronized host objects
- public ref helper names are exposed through thin prelude wrappers in `src/genia/std/prelude/ref.genia`
- public process helper names are exposed through thin prelude wrappers in `src/genia/std/prelude/process.genia`
- those wrappers are the canonical user-facing API surface for `help(...)` and higher-order use
- underlying ref/process behavior remains host-backed in this phase; wrappering does not change semantics
- process mailbox handling is FIFO per process
- one handler invocation at a time per process
- concurrency remains host-backed (threads), not language-scheduled
- cell helpers are runtime-backed in this phase and expose these public names:
  - `cell(initial)` / `cell_with_state(ref_value)`
  - `cell_send(cell, update)`
  - `cell_get(cell)` / `cell_state(cell)`
  - `cell_failed?(cell)` / `cell_error(cell)`
  - `restart_cell(cell, new_state)`
  - `cell_status(cell)` / `cell_alive?(cell)`
- cell invariants:
  - updates are asynchronous and serialized one at a time
  - last successful state is preserved
  - failed updates must not change state
  - failed updates mark the cell failed and cache an error string
  - failed cells reject future `cell_send` and `cell_get` with `RuntimeError`
  - queued updates after a failure are discarded
  - `restart_cell` clears failure, installs new state, and discards queued pre-restart updates in this phase
  - nested `cell_send` calls issued during an update are staged and are committed only if that update succeeds

## 11) Host-backed persistent map invariants

- persistent map runtime is shared by both map builtins and map literal/pattern syntax
- public map helper names are exposed through `src/genia/std/prelude/map.genia`
- those helper names are the canonical user-facing API surface for `help(...)` and higher-order use
- underlying persistent map runtime remains host-backed in this phase; helper exposure does not change semantics
- required builtins: `map_new`, `map_get`, `map_put`, `map_has?`, `map_remove`, `map_count`
- map values are opaque runtime wrappers, not exposed host objects
- `map_put` / `map_remove` must return new map values (no mutation of prior values)
- unsupported map input types and unsupported key types must raise clear `TypeError`
- `pairs(xs, ys)` is a public stdlib helper whose observable contract is independent of the persistent map runtime:
  - it accepts two list values
  - it returns a list of two-element list values `[x, y]`
  - it preserves input order
  - it stops at the shorter input
  - it returns `[]` when either input list is empty
  - first-argument non-list values must raise `TypeError("pairs expected a list as first argument, received <type>")`
  - second-argument non-list values must raise `TypeError("pairs expected a list as second argument, received <type>")`
  - it must not return host tuples, Pair values, Flow values, padded rows, or Option wrappers

## 11.1) Callable-data invariants (phase 1)

- ordinary call syntax may target map values and string values in these exact forms only:
  - `m(key)` / `m(key, default)` where `m` is a map value
  - `"key"(m)` / `"key"(m, default)` where first arg is a map value
- map-call and string-projector-call arity is restricted to 1 or 2; other arities raise clear `TypeError`
- missing map keys return `none("missing-key", {key: key})` unless an explicit default is provided in arity-2 form
- string projector with non-map target raises clear `TypeError`
- this does not add parser syntax, call operators, or user-defined callable-data protocols

## 11.2) Option invariants (phase 3 canonical access)

- primitive option values are:
  - `none`
  - `none(reason)`
  - `none(reason, context)`
  - `some(value)`
- public option helper names are exposed through thin prelude wrappers in `src/genia/std/prelude/option.genia`
- those wrappers are the canonical user-facing API surface for `help(...)` and higher-order use
- underlying option behavior remains host-backed in this phase; wrappering does not change semantics
- all `none...` forms belong to one absence family; reason/context are metadata, not a separate result kind
- `none` is shorthand for `none("nil")`
- legacy surface `nil` also evaluates to `none("nil")`; it is not a separate runtime absence value
- `reason` must be a string
- `context` must be a map when present
- key presence, not value truthiness, determines `some(...)` vs `none...`
  - key mapped to legacy `nil` still returns `some(none("nil"))`
- `get(key, target)` is the canonical maybe-aware lookup helper in this phase
- `get?(key, target)` is defined exactly as:
  - `get?(key, none) -> none`
  - `get?(key, none(reason)) -> none(reason)`
  - `get?(key, none(reason, context)) -> none(reason, context)`
  - `get?(key, some(map)) -> get?(key, map)`
  - `get?(key, map) -> some(value)` when key exists
  - `get?(key, map) -> none("missing-key", { key: key })` when key is missing
- `get(key, target)` has the same runtime behavior as `get?(key, target)`
- canonical list access helpers:
  - `first(list) -> some(value)` or `none("empty-list")`
  - `last(list) -> some(value)` or `none("empty-list")`
  - `nth(index, list) -> some(value)` or `none("index-out-of-bounds", { index: i, length: n })`
- canonical string search helper:
  - `find(string, needle) -> some(index)` or `none("not-found", { needle: needle })`
- canonical integer parsing helper:
  - `parse_int(string) -> some(int)` or `none("parse-error", context)`
  - `parse_int(string, base) -> some(int)` or `none("parse-error", context)`
- `find_opt(predicate, list)` is the canonical maybe-aware predicate-search helper for lists in this phase
- ordinary function calls propagate structured absence directly:
  - if any evaluated argument is `none(...)`, the call returns that same `none(...)`
  - the callee body is not evaluated unless the callee explicitly handles absence
- pattern matching supports:
  - literal `none`
  - structured none patterns `none(reason)` and `none(reason, context)`
  - constructor destructuring for `some(...)` with one inner pattern or `some(value, context)` context-aware form
  - `err(reason)` and `err(reason, context)` constructor patterns (Experimental)
  - context-aware patterns match only Outcome values that carry context
- in `none(reason)` and `none(reason, context)` patterns, the reason position matches the reason value directly; the context position uses normal pattern matching rules
- in `err(reason)` and `err(reason, context)` patterns, the reason position binds as a pattern variable
- `unwrap_or(default, opt)` accepts option values only
- `is_some?(opt)` / `some?(opt)` and `is_none?(opt)` / `none?(opt)` report option shape
- `or_else(opt, fallback)` returns the wrapped value for `some(value)` and the fallback for any `none...` form
- `or_else_with(opt, thunk)` returns the wrapped value for `some(value)` and calls `thunk()` only for `none...`
- `absence_reason(opt)` returns `some(reason)` for any `none...` value
  - because plain `none` normalizes to `none("nil")`, `absence_reason(none)` returns `some("nil")`
- `absence_context(opt)` returns `some(context)` only when context metadata is present
- `some?` / `none?` and `is_some?` / `is_none?` have the same runtime truth values; the shorter `some?` / `none?` names are preferred in docs/examples
- `map_some(f, opt)`:
  - returns `some(f(value))` for `some(value)`
  - returns the original `none...` unchanged for any absence value
- `flat_map_some(f, opt)`:
  - returns `f(value)` for `some(value)`
  - requires `f(value)` to be an Option value
  - returns the original `none...` unchanged for any absence value
- direct pipelines propagate `none(...)` automatically and lift ordinary stages over `some(...)`
- those helpers remain distinct for explicit wrap/flat-map control, higher-order use, and non-pipeline composition
- `then_get(key, target)` is a thin maybe-aware chaining helper over `get`
- `then_first(target)` is a thin maybe-aware chaining helper over `first`
- `then_nth(index, target)` is a thin maybe-aware chaining helper over `nth`
- `then_find(needle, target)` is a thin maybe-aware chaining helper over string `find`
- propagation helpers preserve the original structured `none(...)` unchanged unless they are explicit recovery/defaulting helpers
- expected absence remains data, not an exception
- runtime failures are not silently converted into `none(...)`
- new `?`-suffixed APIs must be boolean-returning
- maybe-returning APIs should prefer Option values and should not use `?`
- compatibility aliases retained in this phase:
  - `get?` for `get`
  - `first_opt` for `first`
  - `nth_opt` for `nth`
- compatibility aliases are expected to preserve the same outward behavior as their canonical target
- migration status labels used in docs:
  - `canonical`: preferred public API for new code
  - `compatibility alias`: thin wrapper/alias kept for migration stability
  - `compatibility surface`: behavior still supported but is no longer the preferred teaching path when a clearer helper exists
- book/readme/repl examples should prefer canonical maybe-aware access and direct absence-aware pipelines over helper-heavy chaining and compatibility lookup surfaces
- `get?` remains the current compatibility exception to that naming rule; `get` is preferred for new maybe-aware code
- pipeline behavior is now Option-aware directly
- canonical safe-chaining is therefore direct:
  - `record |> get("user") |> get("address") |> get("zip")`
  - `data |> get("items") |> then_nth(0) |> then_get("name")`
  - the first structured `none(...)` is preserved unchanged until an explicit recovery/defaulting helper wraps the final pipeline result
- explicit helpers such as `map_some`, `flat_map_some`, and `then_*` remain useful for direct Option values, higher-order code, and non-pipeline composition
- compatibility lookup surfaces now also return structured `none(...)` for missing results
- developer-facing presentation is separate from semantics:
  - REPL/debug output should preserve structured absence syntax and context metadata visibly
  - clearer rendering does not change evaluation behavior, matching rules, or error behavior

## 11.3) String builtin invariants

- public string helper names are exposed through thin prelude wrappers in `src/genia/std/prelude/string.genia`
- those wrappers are the canonical user-facing API surface for `help(...)` and higher-order use
- underlying string behavior remains host-backed in this phase; wrappering does not change semantics
- `find(string, needle)` returns:
  - `some(index)` when the substring exists
- `none("not-found", { needle: needle })` when the substring is missing
- `parse_int(string)` returns `some(int)` or `none("parse-error", context)`
- `parse_int(string, base)` does the same with explicit base in `2..36`
- `parse_int` ignores surrounding whitespace and supports leading `+` / `-`
- invalid integer text must return `none("parse-error", context)`
- non-string input must raise clear `TypeError`
- invalid base type must raise clear `TypeError`
- out-of-range base must raise clear `ValueError`

## 12) Error behavior

- unmatched function/case dispatch should raise deterministic runtime errors
- invalid grammar forms should fail during parse with syntax errors
- type-invalid builtins (e.g., non-list spread) should raise clear `TypeError`
- value-invalid builtins should raise clear `ValueError` where appropriate (e.g., `rand_int(0)`, `sleep(-1)`, invalid parse bases)

## 13) Simulation primitive builtins

- supported public randomness surface:
  - `rng(seed)`
  - `rand()`
  - `rand(rng_state)`
  - `rand_int(n)`
  - `rand_int(rng_state, n)`
  - `rand_flow(seed)` (experimental)
  - `rand_int_flow(seed, n)` (experimental)
- `sleep(ms)` remains a host-backed blocking builtin
- `rng(seed)` requires a non-negative integer seed and returns an explicit RNG state value
- `rand()` returns a host-RNG float in `[0, 1)` for convenience use
- `rand(rng_state)` returns `[next_rng_state, float]` deterministically from the explicit RNG state
- `rand_int(n)` requires a positive integer `n`, returns an integer in `[0, n)` for convenience use
- `rand_int(rng_state, n)` requires a valid RNG state and positive integer `n`, returns `[next_rng_state, int]` with the integer in `[0, n)`
- explicit seeded randomness is state-threaded and deterministic; the same seed must yield the same sequence
- the current Python host uses a simple fixed 32-bit LCG for the explicit seeded RNG
- `rand_flow(seed)` returns a lazy single-use Flow of floats in `[0, 1)`; seed must be a non-negative integer; raises `TypeError` for non-integer seed, `ValueError` for negative seed; Flow is unbounded
- `rand_int_flow(seed, n)` returns a lazy single-use Flow of integers in `[0, n)`; seed must be a non-negative integer and `n` a positive integer; invalid seed raises through `rng(seed)` at call time; invalid `n` raises through `rand_int(rng_state, n)` when the Flow is pulled; Flow is unbounded
- both `rand_flow` and `rand_int_flow` are pure Genia prelude wrappers; they obey the standard single-use Flow contract
- these are intentionally small runtime primitives only: no scheduler, no async/await, no event loop, no new syntax

## 14) Bytes / JSON / ZIP bridge invariants (host-backed only)

- bytes are runtime wrapper values (not string/list aliases)
- zip entries are runtime wrapper values with name + bytes payload
- required builtins:
  - `utf8_decode`, `utf8_encode`
  - internal JSON bridge primitives: `_json_parse`, `_json_stringify`
  - internal portable JSON boundary primitives: `_json_decode`, `_json_encode`, `_json_schema`
  - `zip_entries`, `zip_write`
  - `entry_name`, `entry_bytes`, `set_entry_bytes`, `update_entry_bytes`, `entry_json`
- public JSON helpers are prelude-backed wrappers in `src/genia/std/prelude/json.genia`:
  - `json_decode(string_or_bytes)` returns `some(represent("json", ordinary_value), context)` or a normalized `err(reason, context)` (**Experimental**)
  - `json_encode(value)` returns `some(deterministic_json_text, context)` or a normalized `err(reason, context)` (**Experimental**)
  - `json_schema(json_represented_schema)` returns `some(template, context)` or a normalized schema `err(reason, context)` (**Experimental**)
  - `json_parse(string)`
  - `json_stringify(value)`
  - `json_pretty(value)` compatibility alias for `json_stringify(value)`
- `zip_entries(path)` returns an eager list in this phase (not lazy flow semantics)
- `zip_write` preserves the order of entries it receives
- `json_parse` returns runtime map values for JSON objects
- JSON parse/stringify failures return structured `none(...)` values:
  - parse failures: `none("json-parse-error", context)`
  - stringify failures: `none("json-stringify-error", context)`
- the portable JSON boundary rejects duplicate object names, integers outside the exact interoperable range `[-9007199254740991, 9007199254740991]`, non-finite/overflow binary64 numbers, non-scalar Unicode, invalid UTF-8 byte input, and nesting beyond 128 containers
- `json_encode` supports ordinary JSON-domain values or exactly one outer `json` representation; it sorts object names, preserves list order, uses two-space indentation, and never silently strips another facet or coerces an unsupported value
- portable JSON data failures are `err`; `json_decode` input types other than string/bytes are runtime misuse; legacy `json_parse`/`json_stringify`/`json_pretty`/`parse_jsonl_record` are unchanged by R9 -- R23 E23-5 (issue #923) later gave them the same lexical (never host-float-mediated) fraction/exponent Decimal decode and canonical-text Decimal/Rational/Float64 encode as the strict boundary, while keeping their `none(...)` failure shape and legacy-tolerant (non-stability-gated) numeric acceptance distinct from `json_decode`/`json_encode`'s `err(...)` shape
- this bridge does not introduce a generalized Flow system

## 15) Documentation + tests as contract

When changing syntax/semantics/runtime behavior, update together:

- `GENIA_STATE.md`
- `GENIA_RULES.md`
- `GENIA_REPL_README.md`
- `README.md` for user-visible behavior
- corresponding tests under `tests/`

## 16) Conditional model invariant

- Genia has no conditional keyword (`if` or `switch`)
- branching is expressed only through pattern matching

## 17) CLI args + parsing invariants (runtime-only, list-first)

- raw process args are exposed via `argv()` as a list of strings (no `$1`/`$2` syntax)
- public CLI helper names are exposed through thin prelude wrappers in `src/genia/std/prelude/cli.genia`
- those wrappers are the canonical user-facing API surface for `help(...)` and higher-order use
- underlying host support is intentionally narrow in this phase:
  - raw `argv()`
  - spec normalization/validation
  - token character decomposition
  - deterministic CLI-specific error raising
- CLI parsing remains runtime/library behavior, not parser syntax
- `cli_parse` returns `[opts_map, positionals_list]` where `opts_map` is persistent (`map_put` semantics, last write wins)
- `cli_parse(args, spec)` accepts minimal map spec keys only:
  - `flags` (list of strings)
  - `options` (list of strings)
  - `aliases` (map of string->string)
- invalid CLI arg/spec/value types raise clear deterministic `TypeError`; ambiguous grouped short-option-with-value specs raise deterministic `ValueError`

## 18) Program entrypoint invariant (runtime convention only)

- `main` is not a keyword and introduces no parser syntax
- automatic entrypoint execution applies only in file mode and `-c` command mode
- entrypoint resolution order is exact arity:
  - prefer exact `main/1` and call it with `argv()`
  - else use exact `main/0`
  - else do nothing
- no partial matching/coercion is performed by the entrypoint selector

## 19) Flow runtime invariants (phase 1)

- pipeline operator semantics are Option-aware, but Flow remains explicit and runtime-level
- `stdin` may be used as a source value in pipelines; `input()` remains interactive-only
- public flow helper names are exposed through thin prelude wrappers in `src/genia/std/prelude/flow.genia`
- those wrappers are the canonical user-facing API surface for `help(...)` and higher-order use
- the host Flow kernel remains intentionally small in this phase:
  - lazy pull-based consumption
  - single-use enforcement
  - source-bound stdin/runtime integration
  - sink/materialization boundaries
- language-visible `rules` orchestration, defaulting, and most contract validation now live in prelude/Genia code
- the host rules kernel consumes normalized rule output from prelude and must not provide user-visible rule-result defaults itself
- phase-1 flow builtins:
  - sources/transforms: `lines`, `evolve(init, f)`, `map`, `filter`, `take`, `rules`
  - stdlib aliases over `take`: `head(flow)`, `head(n, flow)`
  - Seq-compatible sinks/materialization: `each`, `run`, `collect`, `reduce`, `count` accept list or Flow; non-list/non-Flow inputs fail with a Seq-compatible diagnostic
  - Seq-compatible transforms: `map`, `filter`, `take`, `drop` accept list or Flow and produce Seq-compatible diagnostics for invalid inputs; `scan` accepts list or Flow (`scan(list)` returns list, `scan(Flow)` returns Flow)
- flows are single-use:
  - first consumption succeeds
  - second consumption must raise `RuntimeError("Flow has already been consumed")`
- `take(n, flow)` must stop upstream pulling immediately after producing `n` items
- `evolve(init, f)` must emit `init` first and then call `f(previous_value)` only when downstream pulls later items
- `stdin |> lines` must remain lazy; binding the source must not force a full stdin read up front
- reaching EOF or a `take`/`head` limit is normal completion (not an error)

## 19.1) Seq compatibility invariants

- Seq is a semantic compatibility category for ordered value production, not a public runtime value, type constructor, syntax form, helper, or Core IR node.
- In this phase, only lists and Flow are Seq-compatible public values.
- Lists are eager and reusable.
- Flow is lazy, pull-based, source-bound, and single-use.
- Iterators and generators are host implementation details, not portable Genia values.
- Python reference-host internal lifecycle helpers for Seq-compatible sources must not create a public Seq surface.
- Seq compatibility does not change pipeline call shape.
- Seq compatibility does not change Option-aware pipeline behavior.
- No implicit list-to-Flow conversion is introduced.
- No implicit Flow-to-list conversion is introduced.
- Matching a Flow as a list requires explicit materialization first.
- `each(fn, source)` accepts list or Flow and returns a lazy Flow stage that applies effects only when consumed.
- `collect(source)` accepts list or Flow and returns a list.
- `run(source)` accepts list or Flow and returns `nil` without printing by itself.
- `reduce(f, acc, source)` accepts list or Flow and returns the final accumulator after folding all items left-to-right; `none(...)` as initial accumulator is not short-circuited; consuming a Flow with `reduce` constitutes single-use consumption.
- `count(source)` accepts list or Flow and returns the number of items; built on `reduce`.
- `_seq_reduce(f, acc, source)` is a Python reference-host internal kernel primitive; called from `reduce`'s catch-all prelude arm; handles both list and Flow; raises Seq-compatible diagnostic for non-list/non-Flow input.
- `_seq_transform(initial_state, step, source)` is a Python reference-host internal kernel primitive over Seq-compatible public sources:
  - `source` must be a list or Flow
  - list sources return lists; Flow sources return Flows
  - `step` is called as `step(state, item)`
  - `step` must return a map with optional `state`, `emit`, and `halt`
  - omitted `state` keeps the current state; omitted `emit` defaults to `[]`; omitted `halt` defaults to `false`
  - `emit` must be a list and emits zero, one, or many values in order
  - `halt: true` emits the current result and stops the whole transform without pulling later source items
  - invalid result shape, invalid `emit`, and invalid `halt` raise runtime errors prefixed with `invalid-seq-transform-result:`
- `_seq_transform` must not introduce syntax, a Core IR node, a public Seq value/type/helper, implicit list-to-Flow conversion, or implicit Flow-to-list conversion.
- `_seq_transform`, `_seq_reduce`, and related underscore sequence kernels must not be ordinary user-callable Genia names; public code uses prelude helpers such as `map`, `filter`, `take`, `scan`, `each`, `collect`, `run`, `reduce`, `count`, `evolve`, and `as_seq`.
- `as_seq(value)` is the only public explicit adapter for converting values into Seq-compatible ordered sources; strings remain atomic and are not implicitly Seq-compatible; `as_seq` does not introduce a `Char` type, scalar auto-lifting, or a public Seq runtime value beyond itself.

## `rules(..fns)`

`rules(..fns)` is a Flow-stage function that applies rule functions to each incoming flow item.

It is a library/runtime abstraction, not special syntax.

### Rule shape

Each rule must be a function with the shape:

```genia
(record, ctx) -> none(...) | some(result)
```

Plain `none` is also valid and means the same no-effect result as `none(reason)` / `none(reason, context)`.

Where `result` is a map that may contain:

* `emit`: a list of values to emit to the output flow
* `record`: a replacement current record for subsequent rules on the same input item
* `ctx`: a replacement running context carried to later rules and later input items
* `halt`: when true, stop evaluating remaining rules for the current input item

### Defaults

If a matching rule returns `some(result)` and a field is missing:

* `emit` defaults to `[]`
* `record` defaults to the current record unchanged
* `ctx` defaults to the current ctx unchanged
* `halt` defaults to `false`

### Evaluation semantics

The running `ctx` starts as `{}` before the first input item.

For each input item:

1. Initialize `record` to the current input item
2. Reuse the current running `ctx`
3. Evaluate rules from left to right
4. If a rule returns `none(...)` (including plain `none`), it has no effect
5. If a rule returns `some(result)`:

   * append `result.emit` to the output stream
   * replace `record` if `result.record` is present
   * replace `ctx` if `result.ctx` is present
   * stop evaluating later rules for this item if `result.halt` is true
6. After the last applicable rule, continue to the next input item using the final `ctx`

### Output semantics

A single input item may produce:

* zero output values
* one output value
* many output values

`rules(..fns)` may therefore filter, transform, expand, or suppress items.

### Identity case

`rules()` with zero rules acts as an identity flow stage.

### Errors

It is a runtime error if:

* a rule does not return `none(...)` or `some(...)`
* a matching rule returns `some(result)` where `result` is not a map-like structure
* `emit` is present but is not a list
* `halt` is present but is not a boolean

Rule-contract violations raise runtime errors prefixed with `invalid-rules-result:` so tooling can detect them reliably.

### Notes

* `rules(..fns)` works on any incoming flow, not only `stdin`
* `rules(..fns)` does not change the semantics of `|>`
* `record` is the current item being transformed
* `ctx` is persistent rule-processing state across items
* in this phase, the host runtime keeps the lazy Flow kernel while `src/genia/std/prelude/flow.genia` handles most user-visible rule semantics
* the host rules kernel expects normalized prelude output with `emit` and `ctx` already present

## `keep_some_else(stage, dead_handler[, flow])`

`keep_some_else(...)` is an explicit Flow-stage helper for Option-returning stages.

It is a library/runtime abstraction, not special syntax.

### Evaluation semantics

For each incoming flow item `x`:

1. Evaluate `stage(x)`
2. If the result is `some(v)`:
   * emit `v` on the main output flow
3. If the result is `none(...)`:
   * emit nothing on the main output flow for that item
   * call `dead_handler(x)` with the original input item
4. If the result is not an Option:
   * raise a clear user-facing error

### Notes

* this helper is explicit local dead-letter routing
* it does not change the semantics of `|>`
* ordinary pipelines still preserve `none(...)` short-circuit and metadata
* `dead_handler` is a handler call, not a second live flow output in this phase
* `none`, `none(reason)`, and `none(reason, meta)` are all treated as dead-letter results

## 20) Output sink invariants (host-backed phase 1)

- `display` and `debug_repr` are the first concrete public entry points of the planned Representation System (#166)
- these names must be treated as Representation System surface area, not standalone utility helpers
- `display(value)` and `debug_repr(value)` return strings and must not write to `stdout` or `stderr`
- `display(value)` and `debug_repr(value)` must render Outcome values directly, including `none(...)`; ordinary none propagation must not bypass these representation entry points
- output operations remain separate:
  - `print(...)` writes to `stdout`
  - `log(...)` writes to `stderr`
  - `write(sink, value)` and `writeln(sink, value)` write to explicit sinks
- #185 must not define the full Representation System
- #166 owns the broader representation model, naming boundaries beyond `display` / `debug_repr`, extension points, user-defined representations, registry/strategy behavior, and cross-host handling of opaque runtime values
- #185 must not introduce alternate public representation terminology such as `render`, `view`, or `repr`
- if #166 later changes the canonical names, #185 behavior must migrate through the alias-safe rename sequence: introduce alias, migrate usage incrementally, update tests, then remove the old name later

- `stdout` and `stderr` are runtime capability values, not parser syntax
- public sink helper names are exposed through thin prelude wrappers in `src/genia/std/prelude/io.genia`
- those wrappers are the canonical user-facing API surface for `help(...)` and higher-order use
- underlying sink behavior remains host-backed in this phase; wrappering does not change semantics
- required output builtins:
  - `write(sink, value)`
  - `writeln(sink, value)`
  - `flush(sink)`
- `print(...)` writes to `stdout`
- `log(...)` writes to `stderr`
- `input()` remains independent from `stdin` / Flow source behavior
- broken pipe on `stdout` output in CLI/file/command execution is normal downstream termination and must not surface as a Python traceback
- broken pipe on `stderr` should be handled best-effort without recursive noisy failures

## 21) Pipe command mode invariants (runtime-only)

- `-p` / `--pipe` are CLI-only runtime flags, not parser syntax
- pipe mode runs the provided source over `stdin |> lines`, then consumes the final Flow automatically
- the provided source must be a single stage expression
- explicit `stdin` and explicit `run` in pipe mode are rejected with a clear error
- pipe mode diagnostics should stay Genia-facing rather than exposing internal IR/runtime node names
- if a user gives a value helper or reducer where a Flow stage is expected, the error should point toward Flow stages such as `map(...)`, `filter(...)`, `each(...)`, `keep_some(...)`, or toward `-c` / file mode for final value reducers such as `sum` / `count`
- ordinary `-c` command mode remains unchanged and evaluates exactly what the user wrote
- pipe mode bypasses the `main` convention; file mode and `-c` mode keep existing `main/1` then `main/0` behavior
- pipeline operator semantics are unchanged; this does not add a new operator or runtime meaning for `|>`

## 22) Sheet invariants (Experimental)

- A `GeniaSheet` is an immutable, columnar, named-column runtime value.
- `sheet(columns)` accepts a list of `[name, values]` two-item pairs; column values must be lists; column names must be unique; all columns must have equal length.
- `shape`, `columns`, `select`, `where`, `derive`, and `rows` must reject non-Sheet values with a clear `TypeError`.
- `select(names, sheet)` returns a new Sheet with requested columns in requested order; duplicate or missing names must fail clearly; input Sheet is never mutated.
- `where(predicate, sheet)` returns a new Sheet containing rows where predicate returns `true`; predicate receives each row as a list of `[name, value]` pairs; non-boolean predicate results must fail clearly.
- `derive(name, function, sheet)` returns a new Sheet with a new column appended; an existing column name must fail clearly; the row function receives each row as a list of `[name, value]` pairs.
- `row_get(row, column_name)` (Experimental, issue #363) returns the value paired with `column_name` in a row — a plain `list` of `[name, value]` pairs, not a Sheet. It uses the same column-name identity rules as `sheet`/`select`, performs a first-match scan, never mutates its input, and must reject a non-`list` row, a malformed row entry, or a missing column with a clear `TypeError`. It introduces no new syntax and does not change the `where`/`derive`/`rows` row representation.
- All Sheet operations return new `GeniaSheet` values; tuple-backed canonical column storage must not be mutated.
- `some(...)`, `none(...)`, and `err(...)` values are stored as ordinary cell values; no implicit Outcome propagation is introduced across columns or rows.
- `sort_rows(before, sheet)` returns a fresh Sheet with stable row order for a strict weak ordering. The raw comparator receives two fresh rows with fresh pairs and exact stored cells, and must return a Boolean. It is never invoked for fewer than two rows.
- `inner_join(left_key, right_key, right, left)` uses legal map-key equality. It preserves left columns and the left key, appends right non-key columns, and emits every match in left-then-right row order. Empty results keep the output schema. Validate both Sheets, each key name and lookup left first, then output column uniqueness, then key cells left first in row order. Within each key cell, protection takes precedence over legality. Non-key cells stay exact.
- The relational operations follow ordinary outer `none` propagation. They are Experimental on both hosts. C++ passes the 40 original shared cases requiring `sheet_relational` and `sheet_values` (R31 CPP-7, #1346). The four F6 protected-key shared cases (`r31-inner-join-protected-*`) also require both, and C++ passes them (R32 E32-CP).
- Marked Sheet errors set `_genia_preserve_pipeline_error = True` to preserve the error and its existing cause through pipelines.
- Sheets are not Seq-compatible sources and must not be passed to `each`, `collect`, `run`, `map`, `filter`, or `reduce` without explicit conversion in this phase.
- `collect_sheet(records)` (Experimental, issue #395) is the one explicit Seq-to-Sheet conversion: it accepts a finite list or Flow of map records, uses the first record's key order as column order, and requires every later record's key set to exactly match the first record's — no union, padding, or dropped fields. Non-map items and shape mismatches must fail clearly with the offending row index. It does not read or unwrap Outcome values; a bare `some`/`none`/`err` item is rejected as a non-map record.
- `render_csv(sheet)` (Experimental, issue #396) is a pure Sheet-to-string operation: header order must match Sheet column order, data order must match Sheet row order, and comma/quote/newline/carriage-return fields must use deterministic CSV quoting with doubled embedded quotes. A zero-column Sheet returns an empty string; every record of a non-zero-column Sheet ends with `\n`.
- `render_csv` accepts string, symbol, Integer, Decimal, Rational, Float64, boolean, and nil headers/cells only; numbers use their existing scalar text rendering without coercion. It must reject composite values and non-nil Outcome values with a clear zero-based location error, must not mutate the Sheet, perform I/O, make Sheet Seq-compatible, or unwrap Outcomes.
- `sheet_records(sheet)` is a pure eager Sheet-to-List<Map> conversion implemented on the **Python reference host** with **Experimental** maturity. See the [R29 release record](https://github.com/m0smith/genia-2026/blob/main/docs/releases/R29.md). Each row gets a distinct Map in row/column order with exact raw keys/cell references; no mutation, coercion, Outcome unwrapping, callbacks or IO occurs.
- Zero rows return `[]` and lose schema; r zero-column rows produce r distinct empty Maps. Unchanged nonempty records round-trip through `collect_sheet`; zero-row column schema does not. Non-Sheet input raises marked `TypeError("sheet_records expected a Sheet")`; arity, alias, module, parameter and entry runtime-name reservation follow existing callable rules.
- The reusable List is fully eager, so later Flow bounds do not reduce conversion allocation. Sheet remains non-Seq with no implicit Flow bridge. Existing protected-value sinks, validation and lifecycle envelopes are unchanged; C++ `sheet_values` is **SUPPORTED** for the 46 shared cases that require it (R31 CPP-6, `m0smith/genia-2026#1330`).
- `column(name, sheet)` extracts the exact cells in a fresh List. `with_column(name, values, sheet)` adds a canonically distinct column after existing columns and preserves the stored row count, including zero-column shapes. Both are Experimental on the Python reference host; the bounded C++ host supports them under `sheet_values` (R31 CPP-6, #1330).
- `map2(f, xs, ys)` validates an ordinary callee and two equal-length Lists before invoking the callback in index order. It passes exact elements through raw invocation, retains returned Outcomes, and stops on callback failure with preceding effects retained. Ordinary outer `none` propagation applies. Experimental on the Python reference host; C++ tracked under #1018 for R33.
- No new syntax, parser changes, or Core IR nodes are introduced by Sheet.

## 23) Web response-header composition invariants (Python-host-only, Partial)

- `web.with_headers(headers, response)` is the single public response-header composition operation; response is last for pipeline use.
- It requires map inputs, a response containing `status`, `headers`, and `body`, a map-valued `response.headers`, and string header names and values.
- It returns a new response and a new header map; inputs are not mutated and all non-header response entries are preserved.
- Output header names are lowercase. Collisions are case-insensitive, later entries within one map win, and supplied headers win existing response headers.
- Programmer misuse raises the deterministic `TypeError` behavior recorded in `GENIA_STATE.md`; it does not return an Outcome.
- It performs no I/O and adds no CORS, preflight, route, middleware, parser, Core IR, shared-spec, or cross-host behavior.

## 24) CORS handler-wrapper invariants (Python-host-only, Partial)

- `web.cors(policy, handler)` is the single public CORS operation and returns a handler; there is no header-map-only CORS API or public `options(...)` route.
- The closed policy has optional `origin`, `methods`, and `headers` fields with the exact defaults and validation behavior recorded in `GENIA_STATE.md`.
- True preflight requires method `OPTIONS` plus `origin` and `access-control-request-method` request headers; it returns a bodyless `204` response without invoking the wrapped handler.
- Other requests, including incomplete `OPTIONS` requests, invoke the wrapped handler exactly once.
- Ordinary responses receive configured CORS headers solely through `with_headers`; configured CORS values win collisions while application status, body, unrelated headers, and additional fields are preserved.
- Inputs are not mutated. Programmer misuse raises deterministic `TypeError`; no Outcome, middleware framework, parser/Core IR/shared-spec behavior, or cross-host claim is introduced.

## 25) R8 server execution invariants

- Only explicit `genia serve <file>` activation may enter the dedicated server lifecycle. Load, import, parse, evaluation, and discovery remain inert in every other mode.
- `@server`, `@route`, and `@cors` each take one ordinary map expression through the existing prefix-annotation grammar. No parser or Core IR extension is permitted.
- Exactly one `@server` is required on a top-level assignment. At most one `@cors` may appear, on that same assignment. `@route` is valid only on a top-level named function exposing exactly one fixed request argument.
- Server config binds exactly to `serve_http`; route descriptors bind in source order exactly to `route_request`; application CORS binds exactly once to `cors`, whose header behavior remains owned by `with_headers`. R8 must not duplicate or loosen those operations.
- Discovery is entry-file-only and occurs after successful evaluation. Descriptor diagnostics precede conflicts; route conflicts use exact `(method, path)` equality and are reported in source order. Any discovery diagnostic prevents listener activation.
- The dedicated phase order is `startup -> request* -> shutdown`. Server and request scopes have explicit entry and ownership boundaries; an owned listener receives exactly one cleanup opportunity after normal completion or failure.
- The first non-cleanup failure remains primary. Cleanup failures never replace or hide it. Startup failure skips requests, request failure skips later requests, and owned cleanup still runs.
- The lifecycle core must be callable without CLI parsing or live sockets and must return the deterministic result shape defined in `GENIA_STATE.md` section 9.7.
- Descriptor and result data shapes are host-independent. R8 execution is Python-reference-host-only and adds no shared host-adapter capability or cross-host server guarantee.
- The dedicated lifecycle core and inert `@route`, `@server`, and `@cors` metadata/discovery/binding are implemented in the Python reference host, together with explicit `genia serve <file>` activation. Serve mode evaluates exactly one entry file without ordinary `main` dispatch and keeps the descriptors inert in every other mode.

## 26) R14 composable lifecycle and outbound HTTP invariants

- `lifecycle_scope(peers, work)`, `lifecycle_child(scope_handle, peers, work)`, and `lifecycle_repeat(peers, source, element_work)` are ordinary calls; no parser, Core IR, or new syntax exists for lifecycle scopes. Every scope operation returns the same closed `LifecycleResult` shape defined in `GENIA_STATE.md` section 9.8.
- A scope's `peers` list enters in list order and unwinds in strict reverse order. Attachment order is not parentage: a peer cannot mutate another peer's owned context/state/resources, and only successfully entered peers/scopes ever receive an `exit` call.
- The first entry/work/exit failure encountered is the scope's primary failure; every later `exit` failure is a cleanup failure appended in exit-call order and never replaces or hides the primary failure.
- A malformed `enter`/`exit` outcome (neither `some(...)` nor `err(...)`, or an `err(...)` whose present context is not a map) is recorded as that peer's failure with reason `"lifecycle-malformed-outcome"` and context `{cause: quote(not_outcome) | quote(context_not_map)}`; the returned value is never included (#1399).
- A raise during `enter`, work or `exit` is recorded with an empty context and the raise's message, as it reaches the callback, as `reason`; an empty or unreadable message gives `"lifecycle-failure"`. The message can contain unprotected arguments, so treat `reason` as sensitive before storing or sending it (#1399).
- A scope never fails because work returned a failed result. `lifecycle_require(result)` returns a successful result's value unchanged; for a failed one it raises `"lifecycle-nested-failure: <inner reason>"`, recorded with context `{nested: [{scope, primary_failure, cleanup_failures}]}`. This is the only raise recorded with a context, and pipeline stages never change it. A List of results gives a List of values, or one failure holding every failed result with its 1-based `index`; an item that is not a result is then recorded as `{index, cause: quote(not_result)}`. Any other argument, including `none(...)`, `err(...)` and a Flow, is misuse (#1399).
- Call `lifecycle_require` directly. `lifecycle_child(s, none("x"), work)` returns `none("x")` without running, and a pipeline then skips the helper, so the enclosing scope succeeds. The same holds for an `err(...)` from any earlier stage, and for a program's own function that is given `none(...)`.
- Context exposed by a peer's `enter`, or by the reserved `element`/`index`/`config` bindings, is read only through the explicit `lifecycle_context(scope_handle, name)` accessor — never injected into lexical bindings. A handle used outside its scope's active lifetime raises the existing Flow-style already-consumed error. Reserved names (`element`, `index`, `config`) cannot be shadowed by an application peer.
- `lifecycle_repeat` over a `List` source is eager and exhaustive: every element is processed regardless of an individual element's result, exactly like `map`. Over a `Flow` source it is lazy and single-use: pulling one item pulls exactly one source element, fully enters and unwinds that element's scope, then yields — bounded early termination (`take`, a manual break) never leaves a scope partially entered.
- Experimental Python E32-1 requires an explicit host binding. Construction validates the authority's provider and purpose, and every binding key, before lookup. Entry resolves every binding-fixed key before declassifying any secret and audits each declassification before acquisition. A missing key gives `datastore-unavailable` with cause `config_missing`, a lookup `err` gives `config_error`, and a failing audit recorder gives `audit_error`, each before any provider call; a lookup that raises gives `datastore-misuse` with no other message. Exit invalidates the handle before release, including failed release. Entry raises `datastore-misuse` before any lookup unless the scope is entering a descriptor whose `enter` and `exit` are both the peer's own, on the thread performing that entry.
- `lifecycle_config(provider)` binds one already-constructed R10/R13 configuration provider as a reserved, non-shadowable, inward-only peer. It performs no acquisition, refresh, or ambient lookup, and changes no R10/R13 Outcome or protection semantics.
- `http_operation(method, base_url, path, headers, query, body)` builds one inert closed value with zero network IO. `web.http_send(operation, authority, timeout_ms)` makes exactly one synchronous transport attempt per call, treats any received HTTP status as an ordinary successful response (never a raised error), and normalizes any transport failure to `err("http-transport-failure", {kind})` — the underlying Python exception's own message/type never crosses this boundary.
- A protected value placed in `http_operation`'s `headers` field (never `query`, which is rejected outright) is the one authorized outbound-HTTP sink already stated in section 9.2's protected-value rule above: it stays opaque through construction, storage, `display`/`debug_repr`/`json_encode`, and generic representation operations, and is revealed only inside `web.http_send`'s private implementation, immediately before the one transport attempt, through the existing `declassify` operation with a matching authority.
- Minting a declassification authority (`create_declassification_authority`) is a privileged host-side operation with no Genia-callable constructor — an ordinary Genia program can resolve and hold a protected value but can never mint the authority needed to declassify it; only privileged host-side code (a test harness, a deployment bootstrap) can supply one.
- `@get {path}` / `@post {path}` are inert descriptor metadata exactly like `@route`/`@server`/`@cors` (section 8.1.2): annotating a function never changes how it is called, and loading, importing, or evaluating a declaration carrying them performs zero network IO. Only the explicit `web.send_annotated(fn, base_url, authority, timeout_ms)` call reads the descriptor and performs IO, composing the unchanged `http_operation`/`web.http_send` surface.
- An R8 route handler is an ordinary function: it may call `web.http_send`/`web.send_annotated` any number of times per request, each running its own independent lifecycle instance. `server_lifecycle.py` (R8) and `lifecycle_runtime.py` (R14) remain architecturally separate — composition is behavioral, not a nested object-graph rewire — and a contained outbound failure never stops the server from completing further requests.
- Importing, loading, parsing, evaluating, or discovering (native-test mode) source that merely defines lifecycle/HTTP/annotated functions performs zero lifecycle activation and zero outbound IO, exactly like every other R14/R8 descriptor — activation always requires an explicit call (`lifecycle_scope`/`lifecycle_child`/`lifecycle_repeat`, `web.http_send`, `web.send_annotated`, or `genia serve <file>`).
- R14 adds no new `map`/`filter`/`scan`/`rules` mechanism, no AWK language mode or `$0`/`$1`/`NR`/`NF` syntax, no dependency injection or service container, and no second server/routing/CORS/configuration system. All of the above is Python-reference-host-only; shared/multi-host conformance remains Partial.

## 27) `execution.process` direct-execution invariants

- `execution.process(capability, request)` is capability-mediated: `capability` is an opaque, host-created value with no Genia-callable constructor, no ambient/global instance, and no `host.supports(...)` operation. `request.executable` is a provider-bound symbolic identity resolved through that capability's own private bindings, never a portable `PATH` search and never an OS path/command string supplied directly by Genia source.
- Direct execution is structured-argv only, never shell-string execution: each `request.args` element becomes exactly one child argv element after `executable`, with no quoting, splitting, glob expansion, variable interpolation, or command substitution performed by any layer. This is a permanently separate surface from the Python-host-only shell pipeline stage (`$(...)`, section 3 above): neither wraps or is implemented in terms of the other.
- A completed child's nonzero exit status is ordinary result data (`some({exit_code, stdout, stderr})`), never a failure Outcome; only an inability to complete the attempt at all is `err(...)`. `stdout`/`stderr` are opaque bytes, independently bounded at `1,048,576` bytes each, never implicitly decoded or truncated without an error.
- A request value that recursively contains a protected leaf is rejected (reusing the existing R10 `contains_protected`/`reject_protected` machinery) before any resolution or provider effect; there is no process declassification sink and no authority argument in this phase, unlike the authorized R14 protected-HTTP-header sink.
- Recoverable failures use only the closed taxonomy documented in `GENIA_STATE.md` section 9.40; no raw Python exception detail, native executable path, or process identifier crosses into a returned context. `execution.process` adds no new Core IR node and no R35/R36 portable storage or location-independent execution semantics. This is Python-reference-host-only in this phase; shared/multi-host conformance evidence does not yet exist for this capability.
