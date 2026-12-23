# LLM Contract

This document is the shared cross-tool LLM contract for Genia.

Its job is to keep Codex, GitHub Copilot, and other tool-specific instruction files aligned without creating a second semantic spec.

## Precedence

Instruction precedence for repository work is:

1. active system / developer / user instructions for the current tool/session
2. `GENIA_STATE.md`
3. `GENIA_RULES.md`
4. `AGENTS.md`
5. `docs/ai/LLM_CONTRACT.md`
6. tool-specific instruction files

If these disagree about implemented behavior, `GENIA_STATE.md` is the final authority.

## What This Contract Does

- defines the shared cross-tool alignment rules
- points tool-specific instruction files back to canonical docs
- prevents tool-specific files from drifting into their own semantic constitution

This contract does not redefine Genia language semantics.

## Cross-Tool Rules

All LLM-facing tool instruction files must:

- reference:
  - `GENIA_STATE.md`
  - `GENIA_RULES.md`
  - `AGENTS.md`
  - `docs/ai/LLM_CONTRACT.md`
- treat `GENIA_STATE.md` as the final authority for implemented behavior
- avoid redefining language semantics, runtime behavior, or source-of-truth precedence locally
- prefer references over duplicated semantic rules
- remind agents to update docs and tests with behavior/code changes
- stay consistent with the source-of-truth precedence and workflow rules in `AGENTS.md`

## Semantic Scope

Canonical semantic rules live in:

- `GENIA_STATE.md`
- `GENIA_RULES.md`
- relevant implementation-aligned docs
- relevant specs and runtime docs when present

Tool-specific files may add workflow guidance, editor-specific reminders, or task-shaping advice, but they must not redefine protected topics such as:

- Option / absence semantics
- pipeline semantics
- pattern matching semantics
- Core IR or portability boundaries
- host/runtime behavior

When a protected semantic fact already has short canonical wording in the authoritative docs, prefer referencing that wording instead of restating it in tool-local instructions.

## Documentation And Example Discipline

Tool-specific instruction files must reinforce the repository rule that:

- any change to language behavior, syntax, runtime semantics, parser rules, or examples must update the authoritative docs
- examples must stay truthful, runnable where appropriate, and synchronized with actual implementation

## Prompting Rule

When creating Codex or Copilot task prompts for repository work, include instructions to:

- read the authoritative docs first
- keep `GENIA_STATE.md` and relevant core docs up to date
- keep tests synchronized with behavior changes

## Product Priority / Killer Workflow

Before proposing major new work, read:
- `docs/strategy/killer-workflow.md`
- `docs/strategy/release-roadmap.md`

Before creating new issues or tickets, also read:
- `docs/process/08-roadmap-ticketing.md`

Agents must:

- read the killer workflow strategy and release roadmap before proposing or implementing major new work
- explicitly classify each change's relationship to the killer workflow
- classify each proposed ticket as: current release, next release, infrastructure, follow-up, or parking lot
- prefer changes that strengthen Outcome-aware validated data pipelines
- route unrelated ideas to parking lot unless explicitly approved
- avoid treating `docs/strategy/killer-workflow.md` or `docs/strategy/release-roadmap.md` as implemented behavior — they are strategy and planning guides, not language contracts

The strategy and roadmap docs do not define implemented behavior. `GENIA_STATE.md` remains final authority.

## Release Position: R9, R10, R11, R12, R13, and R14 Complete

R14 is complete; its E14-0 contract is approved and
E14-1 through E14-15 (issues #621, #692, #693, #694,
#622, #623, #624, #625, #626, #627, #695, #628, #696, #629, #630) are implemented — see the R14 entry below.

**R9 — Value Templates & Representations and R10 — Configuration & Secrets are complete. R10 delivered its approved E10-1 through E10-7 behavior/proving slices and E10-8 release truth audit. Its APIs remain Experimental and only the Python reference host is implemented.**

**R11 — AI Composition is complete; E11-1 through E11-8 are complete.** The Experimental
Python reference-host boundary adds text and R9-validated JSON `model/4` as an ordinary callable
over an explicitly injected deterministic fixture plus one explicit Python-host
Google Gemini direct-REST capability, existing R10 credentials, and existing
Outcomes. It adds no general HTTP/provider framework. Later work is
limited to the ordinary callable/value/Outcome/R9/R10/Flow composition in
`docs/design/r11-ai-composition-contract.md`.

R7 (Web Serving Ergonomics) is complete. It delivered explicitly approved Python-reference-host infrastructure without changing the validated-data-pipeline product north star.

When an LLM agent is asked for new Genia work:

1. Consult the roadmap and classify the work as a follow-up, later release,
   infrastructure, or parking-lot item; do not expand the completed R10
   configuration/protected-value boundary implicitly.
2. Preserve the completed R7 boundary: `with_headers` is the sole response-header composition mechanism and `cors` is the sole CORS handler wrapper.
3. R8 is complete; preserve its binding to the landed R7 primitives and do not introduce a second routing, CORS, header-composition, or HTTP-serving mechanism.
4. Keep Python-host-only web behavior outside shared semantic-spec categories unless a later approved contract changes that boundary.
5. Preserve the completed R9 Template/representation boundary and completed
   R10 provider/defaulting/protected-carrier/sink/declassification/cross-mode/composed-proof boundary; follow-up behavior remains unimplemented until separately contracted, designed, tested, and implemented.
6. Describe R11 E11-1 through E11-8 as complete; E11-7 is documentation and runnable-example truth synchronization only, and E11-8 is audit/distillation only. Do not create AI value/class
   hierarchies or an agent executor, or infer a separate AI schema/repair system,
   provider registry, general HTTP surface, streaming, retry, tools, conversations,
  or retrieval behavior. E11-5 is application-owned ordinary state over existing
  list/Flow `scan`, not a conversation runtime; E11-6 is one existing-mechanism
  validated-pipeline proof, not a framework; follow-ups and later releases require their own phase gates.
7. R12 is complete through E12-9; E12-1 through E12-8 are implemented as
   Experimental ordinary value/callable/Outcome behavior with exact closed
   document/span validation, Unicode-code-point slicing, source-owned
   provenance, and exact R9 represented metadata preservation. E12-2 adds one
   explicit opaque deterministic Python fixture, exact corpus/query variants,
   identity-preserving finite embeddings, R10 `quote(embed_call)` authority,
   and one-attempt/no-retry normalization. E12-3 adds an opaque index handle,
   E12-4 checks explicit retrieval capability/space/dimensions and returns exact
   ordered indexed evidence or no-results absence, and E12-5 provider-backed
   `rerank/4` preserves the exact duplicate-aware chunk/provenance multiset while
   changing only order and finite scores. E12-6 adds pure application-owned
   grounded context/answer assembly with exact evidence order, first-occurrence
   exact-source deduplication, non-success Outcome propagation, and one supplied
   unchanged R11 model call. E12-7 adds cross-mode hardening and one complete
   grounded proving case without new semantics; E12-8 adds documentation and
   runnable-example verification only, and E12-9 is audit/distillation only.
   Its APIs remain Experimental, Python remains the only implemented host, and
   shared/multi-host conformance remains Partial. Preserve opaque index/retrieval compatibility, the
   provider-backed `rerank/4` versus ordinary pure-function distinction, and
   unchanged R11 `model/4`. Do not infer a RAG/vector-store framework, hidden
   query embedding, score normalization, citation rendering, retries,
   streaming, syntax, Core IR, or lifecycle expansion.
8. R13 is complete (epic #608): E13-0 is approved and E13-1 through E13-8 are complete. Preserve its boundary: views explicitly
   capture an R10 provider and prefix/purpose; explicit program arguments,
   process environment, one narrow `.env` capability, and optional overrides
   compose in deterministic order; R10 Outcomes, snapshots, protected values,
   sinks, and declassification remain unchanged. Do not broaden map/module-only
   named access, add syntax/Core IR, bind providers through lifecycle, introduce
   dependency injection, or infer later lifecycle composition from the
   implemented slices. E13-2 purely normalizes an explicit string list into the
   existing R10 literal descriptor; E13-3 snapshots one exact path with no discovery,
   interpolation, or refresh; E13-4 provides fixed conventional composition; E13-5 adds cross-mode, diagnostic, protected-boundary, parse, and Core IR proof without new semantics; and E13-6 proves the Outcome-aware validated-pipeline composition without new semantics.
   E13-7 adds documentation and runnable-example verification only; E13-8 is audit/distillation only and adds no runtime behavior. Follow `docs/strategy/r13-configuration-resolution-ergonomics.md`.
9. R14 is complete (epic #619), its E14-0 contract is approved, and
   E14-1 (#621, parent/child instance/scope core), E14-2 (#692, peer
   attachment breadth over that same core, with no runtime-code change),
   E14-3 (#693, `lifecycle_repeat` over eager List and lazy Flow
   sources with reserved element/index context, composed from the
   unchanged algorithm plus existing Flow finalization), E14-4 (#694,
   `lifecycle_config` — a pure factory binding an already-constructed
   provider as one reserved peer, with zero change to the algorithm), and
   E14-5 (#622, `http_operation` — one inert closed `HttpOperation` value
   with zero network IO, adding no host capability), E14-6 (#623, one
   narrow Python-host outbound HTTP transport capability —
   `send_http_request`, one synchronous `urllib.request` attempt, closed
   timeout/connect/tls/dns/other failure kind, adding no Genia-visible
   surface), and E14-7 (#624, `web.http_send(operation, authority,
   timeout_ms)` — composing the unchanged E14-1 core, E14-5, and E14-6
   into the first outbound HTTP call reachable from Genia source, with
   all misuse validation happening before any internal lifecycle scope
   opens so it raises rather than normalizing into an ordinary failure),
   E14-8 (#625, protected HTTP credential sinks — comprehensive
   regression proof, with **zero runtime-code change**, that E14-5's
   construction-time protection and E14-7's declassify-immediately-
   before-transport already satisfy the contract's "Protected HTTP
   sinks" section), and E14-9 (#626, `@get`/`@post` declarative
   annotations plus `web.send_annotated(fn, base_url, authority,
   timeout_ms)` — composing the unchanged `http_operation`/
   `web.http_send` surface; unlike every other R14 slice, this contract
   does not lock E14-9's exact shape, so #626 designed it itself,
   following `@route`'s established annotation precedent: annotating a
   function never changes how it is called, only the explicit
   `send_annotated` call performs IO), and E14-10 (#627,
   server/request/outbound-client composition — proof, with **zero
   runtime-code change**, that an R8 route handler can call
   `web.http_send`/`web.send_annotated` any number of times per request
   while the server stays active; `server_lifecycle.py` and
   `lifecycle_runtime.py` remain architecturally separate, confirmed by
   direct code reading, not merged or rewired), and E14-11 (#695,
   repeated record lifecycle proving case — proof, with **zero
   runtime-code change**, that `lifecycle_scope`/`lifecycle_repeat`/
   `lifecycle_context` already compose into a record-processing pipeline
   with `record`/`fields`/`nr`/`nf`-style values derived as ordinary data
   from the reserved `element`/`index` context, no AWK syntax, no
   cross-element leakage, and correct cleanup on both data-level and
   genuine work-phase element failure), and E14-12 (#628, YouVersion
   Bible proxy proving application — proof, with **zero runtime-code
   change**, that `config_view`/`secret_view`, `http_operation`/
   `web.http_send`, the protected HTTP header sink, and
   `web.serve_http`/`web.route_request` already compose into a complete
   end-to-end proving application with no real network/credential
   dependency in automated tests; minting a declassification authority
   remains a privileged host-side operation never reachable from pure
   Genia source), and E14-13 (#696, cross-mode lifecycle and HTTP
   hardening — proof, with **zero runtime-code change**, that the
   combined E14-1 through E14-12 surface satisfies every cross-cutting
   hardening criterion: import/discovery inertness, serve-mode
   annotation non-self-execution, sentinel-free rendering, a combined
   multi-peer failure matrix, bounded Flow termination with no leak,
   Python-exception normalization, combined server/request/
   outbound-client resilience, and parse/Core IR regression),
   E14-14 (#629, documentation and implemented-truth synchronization
   only, no runtime behavior), and E14-15 (#630, release truth audit
   with a **PASS** verdict and distillation only, no runtime behavior)
   are implemented. R14 is release-complete; any further R14-adjacent
   work is a new, separately contracted release.
   Do not infer any verb beyond `get`/`post`, concurrent serving
   guarantees, or a literal nested-scope rewire of the server lifecycle
   from the
   roadmap or contract — those remain planned or explicitly rejected. Preserve the
   implemented/planned
   boundary: one lifecycle model, no global mutable current lifecycle,
   attachment order distinct from parentage, scoped context distinct from
   lexical bindings, no lazy escape of expired element context, Flow/Seq/Outcome
   transformations unchanged, inert annotations (including `@get`/`@post`,
   which never trigger IO merely by existing or being loaded), no
   import/load activation,
   R10/R13 configuration and protection unchanged, R7/R8 server/routing/CORS
   behavior unchanged, and the outbound
   transport/client/annotation capability limited to the narrow mechanism
   E14-6/E14-7/E14-9
   implemented (no retries, redirects, pooling, further verbs, or
   a second server/routing mechanism). The AWK-like record example is a
   future-regret pressure test, not approval for `$1`, `NR`, or an AWK mode.
   Follow `docs/design/r14-composable-lifecycle-contract.md` and
   `docs/strategy/r14-composable-lifecycles.md`.

R7 is not a general web framework, browser-native runtime, server execution mode, plugin system, or broad runtime rewrite. R8 subsequently delivered the narrowly scoped server execution mode; the other boundaries remain excluded or assigned to later releases unless explicitly promoted.

The completed R7 boundary excludes:
- general web or middleware framework
- browser-native runtime
- server execution mode and lifecycle-activated annotations (delivered separately by R8)
- path-parameter routing (#528 closed not-planned pending evidence)
- concurrent serving (#529 closed not-planned pending measurements)
- credentials/cookies policy, dynamic origin reflection, per-route CORS overrides, authentication, or authorization
- parser, lexer, Core IR, or unrelated host-adapter changes
- unapproved optional or deferred candidates from `docs/strategy/release-roadmap.md`

## Supported-host parity (#1341)

Plan every portable roadmap feature for every supported host; language releases ship on the Python reference host and C++ delivers in its own milestones (`docs/strategy/roadmap/hosts/cpp.md`); treat host capability differences as scheduled temporary gaps (owner, issue, target host milestone or "Later" entry, evidence, removal condition) unless an explicit maintainer-authorized exception exists. Do not label new work Python-only by default. See `docs/strategy/roadmap/multi-host-conformance-policy.md` and `docs/strategy/roadmap/host-parity-inventory.md`.

## Genia MCP server (R28)

R28 delivered a local stdio MCP server for Genia (`apps/mcp/mcp.genia`; `GENIA_STATE.md` section 9.49; `docs/releases/R28.md`),
accepted by an authentic VS Code + GitHub Copilot run (`docs/mcp/acceptance/vscode-copilot-evidence.md`).

When an MCP client is available and the repository's `.mcp.json` server `genia` is enabled, Genia development agents should
prefer it for parsing and running Genia source instead of reconstructing behavior from Python implementation details:

- `genia_parse` for structured parse output or a normalized diagnostic;
- `genia_run` for the rendered value, program stdout, and program stderr, separately, under the governed source-only profile;
- `genia_capabilities` to confirm the tool set and profile;
- `genia_language_profile` (no arguments) to learn the language model before writing source: branching is pattern matching and there is no `if` or loop, repetition is recursion, and multi-clause functions with a literal first parameter are ordinary clauses that run in declaration order (`open` is optional), and (A8) validated data pipelines use `|>` with `lines`, `map`, `keep_some`, and `some`/`none`/`err` Outcomes (Experimental; callers define the parse and validate functions), and (A9) Outcome propagation: in `|>` pipelines ordinary stages lift over `some` while `none` and `err` skip later stages unchanged, `err` is not absence, a direct call receives the Outcome itself, except that a `none` argument short-circuits the call unless the callee explicitly handles absence (such as `unwrap_or`), and recovery wraps the whole expression (`unwrap_or(0, parse_int(s))`) instead of being a later stage. and (A10) Flow: Flow is lazy, pull-based, and single-use (a second consumption is an error); `collect` returns a list and `run` consumes the Flow and returns `nil`; `lines` takes a list of strings (or `stdin`), not a bare string or non-strings; unbounded sources such as `evolve` are bounded with `take`; `stdin` is a host input adapted with `stdin |> lines`. It is an adapter affordance, not a language rule. Its static `discovery` catalogue provides 15 scoped maturity/gap facts mapped to STATE; separate support status from maturity, and do not infer exhaustive coverage or execution authority.

Boundaries: it is optional (agents without an MCP client keep using the normal CLI and test workflow); it is a defense-in-depth
profile, not a security sandbox; it grants no file, environment, configuration, secret, network, process, or import authority; a
failed run returns a fixed message and no diagnostic text; and it defines no Genia semantics (use `GENIA_STATE.md`). Prerequisites,
setup, and troubleshooting: `docs/mcp/demo.md` and `docs/mcp/stdio-development.md`.

## Validation

Repository tooling may validate tool-specific instruction files against this contract.
Repository tooling may also validate a small machine-readable semantic-facts surface against the authoritative docs.

Protected semantic facts currently live in:

- `docs/contract/semantic_facts.json`
- `tests/doc/test_semantic_doc_sync.py`

The `mcp_language_profile` key of `docs/contract/semantic_facts.json` is a guarded
projection source for `genia_language_profile`; `GENIA_STATE.md` remains authority.
Every semantic change must evaluate **MCP language-knowledge impact** (does it affect
knowledge an MCP client should know about Genia?) and, if so, update that registry and
regenerate `apps/mcp/mcp.genia` with `tools/gen_mcp_language_profile.py`.

That validation should enforce:

- required canonical references
- no conflicting authority claims
- no semantic redefinition in tool-local files
- reminders to update docs and tests

## Maintained code documentation

Follow [the maintained-code documentation contract](../contract/code-documentation.md).
The policy covers both repositories, including applications and substantial internal
bindings. New or changed required bindings must be documented in the same change;
legacy baseline entries are temporary debt and cannot be added or refreshed to
hide new gaps. Review accuracy and usefulness as well as checker presence.

## Code Maintainability Review Gate

For implementation changes following the full lifecycle (high-risk, unsettled semantics), run the explicit **Code Quality & Human-Maintainability Review** after implementation and before documentation sync. Follow [`docs/process/code-maintainability-review.md`](../process/code-maintainability-review.md) and `docs/process/run-change.md`; inspect actual changed code, record findings with locations and an explicit verdict, and re-review blocking fixes. **FAIL** blocks progression; tracked non-blocking findings may proceed. This review does not replace tests, portability evidence, documentation updates, or the final skeptical audit. Tool-specific prompts must retain this phase rather than collapsing it into implementation or audit.

**Bounded-slice exception** (see the risk-based policy in `AGENTS.md`, `docs/process/run-change.md` and `docs/process/llm-prompts.md`): when a maintainer explicitly authorizes one bounded implementation slice of an already approved contract, the maintainability review may be combined with the behavior/truth review into **one independent final review** that follows the slice's RED and GREEN commits and focused docs sync. The combined review must still cover every maintainability checklist area and truth check, inspect the actual diff and tests, be performed by someone other than the implementer, and record a PASS / PASS WITH NON-BLOCKING FINDINGS / FAIL verdict in the slice's consolidated handoff; FAIL blocks merge until corrected and freshly reviewed. Outside an explicit bounded-slice authorization, the separate-phase rule above is unchanged, and the separate final truth audit remains required for high-risk semantic decisions and release acceptance.
