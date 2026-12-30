# GENIA AGENTS GUIDE

This document defines how AI agents (Copilot, Codex, ChatGPT) must operate within the Genia repository.

It establishes:
- sources of truth
- architectural boundaries
- required workflow discipline
- rules for safe evolution

---

# 🧭 REPOSITORY ROLE

This repository (`genia-2026`) is the **authoritative implementation and semantics repository** for Genia.

It owns:
- language behavior
- runtime behavior
- CLI behavior
- flow semantics
- concurrency semantics
- Core IR (portability boundary)
- host adapters
- specification and conformance tests

This repository does NOT contain tutorial content, learning content, or external examples.

---

# 📚 SOURCE OF TRUTH (ORDERED)

When sources conflict, resolve in this order:

1. `GENIA_STATE.md` (**FINAL AUTHORITY**)
2. `GENIA_RULES.md`
3. `GENIA_REPL_README.md`
4. `README.md`
5. `spec/*` (behavioral truth via tests)
6. `docs/host-interop/*`
7. `docs/architecture/*`
8. implementation (`src/*`, `hosts/*`)
9. `docs/process/run-change.md` 

Rules:
- Tests must reflect actual behavior
- Implementation must match STATE + RULES
- Docs must describe ONLY what is implemented
- Cross-doc semantic guardrails live in `docs/contract/semantic_facts.json` and `tests/doc/test_semantic_doc_sync.py` (the `mcp_language_profile` registry key is a guarded projection source for `genia_language_profile`, verified by `tests/doc/test_state_anchors_and_registry_sync.py`; STATE stays authority)
“Contract” defines behavior only.
It MUST NOT include tests.

Shared spec YAML files and pytest tests belong to the TEST phase.
---

# 🚫 NON-AUTHORITATIVE SOURCES

The following MUST NOT define behavior:

- external repositories
- design notes not reflected in STATE
- comments in code not reflected in STATE

Rule:
> If it is not in `GENIA_STATE.md`, it is not part of the language.

`GENIA_STATE.md` is the final authority for implemented behavior.

---

# 📖 DOCUMENTATION MODEL

Documentation in this repository must be:

- concise
- implementation-aligned
- test-verifiable

Allowed documentation:

- CLI behavior
- runtime behavior
- host interop
- architectural boundaries
- cheatsheets tied to real behavior

Prohibited:

- speculative features
- tutorial content
- narrative explanation beyond what is required for correctness

## Documentation Truth Model

Truth hierarchy:

1. `GENIA_STATE.md`
2. `GENIA_RULES.md`
3. `GENIA_REPL_README.md`
4. `README.md`
5. `spec/*`
6. `docs/host-interop/*`
7. `docs/architecture/*`
8. implementation (`src/*`, `hosts/*`)

* no doc may claim more than `GENIA_STATE.md`
* examples must include classification
* host-only behavior must be labeled
* contract vs Python reference host wording must be explicit when relevant
* avoid absolute claims without evidence
* test coverage must be described honestly

Banned certainty phrases in docs unless narrowly evidenced:

* `all examples`
* `complete coverage`
* `fully aligned`
* `no drift`

---
## Cross-Tool Instruction Sync

Shared cross-tool LLM guidance lives in `docs/ai/LLM_CONTRACT.md`.
Treat it as the shared cross-tool adapter contract below the main source-of-truth docs, not as a replacement for them.

Protected semantic sync guardrails live in:
- `docs/contract/semantic_facts.json`
- `tests/doc/test_semantic_doc_sync.py`

Tool-specific instruction files (for example GitHub Copilot or editor/task-specific agent files) must remain consistent with:
- `GENIA_STATE.md`
- `GENIA_RULES.md`
- this file
- `docs/ai/LLM_CONTRACT.md`
- relevant shared docs

They must not redefine language semantics or source-of-truth precedence.
Prefer references over duplicated semantic rules.

---

## Risk-based change execution (issue #1321)

Classify **the semantic decision** separately from **implementation of an already approved contract**. High-impact new/changed language semantics, Core IR, protected-data boundaries, concurrency/distribution and cross-host guarantees still require an approved pre-flight, portable contract/design decisions, separately committed failing evidence, truthful implemented-state docs, applicable conformance/host-gap evidence and independent acceptance. Do not silently relabel such decisions medium-risk.

Once those decisions are accepted, a maintainer may **explicitly authorize one bounded implementation slice** (including its RED test commit, GREEN implementation, focused docs sync, testing and final independent review) in one instruction. The agent must preserve the RED commit and failed run before implementation, preserve separate commits for independently auditable artifacts where appropriate, and STOP for a new semantic decision, scope expansion, unaccounted failing test, unapproved host gap or blocking review finding. This is **authorization to execute sequential tasks**, not permission to collapse contract/test/code into one unreviewable change. A single consolidated, verified, top-level GitHub handoff at slice completion can replace intermediate phase comments when the initial authorization names the slice and gates. Independent reviewer must not be the implementer, and must inspect actual code and tests. Any required external CI, portability or release acceptance still applies at merge/release gates.

Low-risk nonsemantic docs/typo/tooling changes use a short prompt, targeted checks and normal PR review; medium-risk bounded work uses preserved RED evidence where behavior changes, focused testing and one independent final review; high-risk unsettled semantics retain separate decision gates. Risk escalates when actual changes exceed the classification. This process flexibility applies prospectively only after the process PR merges; earlier GitHub decisions and unapproved #1250 RED-C/GREEN-C gates are not retroactively waived. See [run-change](docs/process/run-change.md) and [prompt wrapper](docs/process/llm-prompts.md).

## Durable GitHub Phase Handoffs

For an issue-tracked change, use the **task GitHub issue's top-level comments** as the canonical, append-only ledger for intermediate phase results across Claude, Codex, Copilot, ChatGPT and optional OpenClaw coordination. Record execution evidence in the issue ledger or retain it in verified external storage as described in [run-change](docs/process/run-change.md#execution-evidence-and-the-issue-ledger-1363), and keep it out of source Git. Before each authorized phase or bounded slice, read relevant prior comments, acceptance criteria and linked commit/PR evidence; obtain explicit authorization for the phase or the complete bounded slice. Before declaring an authorized phase or bounded slice complete, publish and verify a structured comment including phase/slice and iteration, agent/reviewer, verdict, exact candidate SHA, RED evidence when applicable, checks, blockers and next authorized action. A specifically authorized bounded slice may use one consolidated handoff rather than microphase comments. Explicitly link superseded phase comments on retries. If the comment cannot be published/verified, mark the handoff blocked; local temporary files are scratch only, not authoritative handoffs. Do not publish secrets or protected data. See [the shared prompt wrapper](docs/process/llm-prompts.md). Comments do not supersede `GENIA_STATE.md`, committed contract/spec/test artifacts, or independent review gates.

## Token-Efficient Agent Workflow Pilot

Follow [the token-efficient agent workflow](docs/process/token-efficient-agents.md) to minimize repeated prompts, redundant re-reading, overlapping agents and unnecessary duplicate test runs. The pilot **does not supersede any required pre-flight, test, independent-review, portability, documentation or release gate**. Preserve failed evidence and quantify savings only when actual usage data is available. This is a process-efficiency pilot, not Genia language semantics.

## Temporary Genia Dogfooding Observation Pilot (#1226)

For the **next four eligible, independent substantial Genia development tasks** after the first prospective observation recorded on #1226 (five prospective tasks total), **Codex and Claude** should leave a short, evidence-based post-task observation on [issue #1226](https://github.com/m0smith/genia-2026/issues/1226) whenever they run such a task. This is a **time-limited, non-blocking observation request**, not a new mandatory lifecycle phase, CI gate, or requirement to rewrite working host tooling in Genia. The retrospective five PRs do not count toward the five prospective observations.

At the end of a task, briefly record: task/PR link; Python, Bash, JS, or other support tooling encountered; whether a bounded portion could have been written in **currently implemented** Genia (check `GENIA_STATE.md` and executable evidence); any actual comparison/test, mismatch or limitation; a grounded classification (**A** already fits, **B** awkward ergonomics, **C** missing feature, **D** another tool is better, **E** unknown, or **none**); and review effort/time if measured (otherwise say not measured). Include negative results. Redact credentials, protected data, and private inputs. Do not invent performance savings, unimplemented syntax, or speculative feature tickets. A useful observation can simply say that no Genia substitution was appropriate.

Once #1226 has **five distinct prospective task observations total**, stop this reminder and aggregate the evidence on #1226 for an **ADOPT / REVISE / DO NOT ADOPT** decision. Do not silently make this a permanent policy; any subsequent instruction change requires its own approved follow-up. Keep the source-of-truth and documentation-update rules above unchanged.

## Supported-Host Parity (#1341)

Every portable roadmap feature must have a delivery plan for every supported host (Python and `m0smith/genia-cpp`). Language releases ship on the Python reference host; C++ delivers in its own milestones ([C++ host roadmap](docs/strategy/roadmap/hosts/cpp.md), #1387). Temporary gaps need owner, issue, target host milestone (or a "Later" entry), evidence and removal condition; permanent host-specific features need explicit maintainer authorization. See [policy](docs/strategy/roadmap/multi-host-conformance-policy.md#mandatory-supported-host-parity-issue-1341) and [inventory](docs/strategy/roadmap/host-parity-inventory.md). Planning only; `GENIA_STATE.md` stays authoritative.

**Shared cases for a host milestone may use only constructs that host already runs** (genia-openclaw-team#31). Probe them on the target host with `python -m tools.spec_runner.probe_host --host <adapter> <case files>` while they are written, before their contract merges, and again once the host's milestone basics land. Failures caused by the milestone's own feature are expected; triage the detail line of every other case that doesn't pass (`UNSUPPORTED`, `FAIL`, `PROTOCOL_ERROR` or `CRASH`), and rewrite any that depends on a construct outside the milestone, or record that dependency on the later milestone. In C3, 12 of 37 cases used `map_some` (C5), and this surfaced only at the milestone's last step.

## Product Priority

Before proposing or implementing new feature work, read:
- `docs/strategy/killer-workflow.md`
- `docs/strategy/release-roadmap.md`

Before creating new issues/tickets, also read:
- `docs/process/08-roadmap-ticketing.md`

**R9 — Value Templates & Representations is complete.**
**R10 — Configuration & Secrets is complete.** Its approved contract and E10-1
provider/ordinary acquisition, E10-2 defaults/conversion-validation, E10-3 protected-carrier/matching, E10-4 protected sinks, E10-5 explicit declassification, E10-6 cross-mode hardening, E10-7 composed validated-pipeline proving case, and E10-8 release truth audit are complete. For new Genia work with no release specified,
consult the release roadmap and classify it as a follow-up, a later release,
infrastructure, or parking-lot item; do not expand R10 implicitly. Release
planning never makes candidate syntax or behavior implemented and never skips
contract, design, failing-test, implementation, documentation, or audit phases.
**R11 — AI Composition is complete.** E11-1 through E11-8 are complete. Its Experimental
Python-host boundary provides text and R9-validated JSON `model/4` ordinary-callable
and Outcome behavior through an offline deterministic fixture plus one explicit
Google Gemini direct-REST capability, with shared conformance and cross-mode
fixture hardening, E11-5 application-owned list/Flow `scan` conversation composition, E11-6 Outcome-aware validated-pipeline proving case, E11-7 release truth synchronization, and E11-8 release truth audit/distillation. Follow-ups and later releases
require their own gates. Preserve the ordinary
callable/value/Outcome/R9/R10/Flow boundary recorded in
`docs/design/r11-ai-composition-contract.md`. See `docs/strategy/release-roadmap.md` and
`docs/ai/LLM_CONTRACT.md` for release boundaries.
**R12 — Retrieval & Grounding is complete.** Its approved E12-0 contract and
Experimental E12-1 through E12-8 implementation remain the release boundary. Its ordinary `chunk/2` boundary validates exact
document/span values and owns Unicode-code-point slicing, provenance, and exact
R9 represented metadata preservation without a provider capability. Its
`embed/4` boundary adds explicit chunk/query variants, exact identity-preserving
finite embeddings, R10 `quote(embed_call)` authority, and one deterministic
opaque Python fixture attempt without retry or networking. `index/4` returns an
opaque compatibility-bearing handle, `retrieve/4` consumes an explicit query
embedding and returns exact ordered indexed evidence or no-results absence, and
provider-backed `rerank/4` preserves the exact duplicate-aware evidence/provenance
multiset while changing only order and finite scores. E12-6 adds pure ordinary
grounded context/answer composition with exact ordered evidence, first-occurrence
exact-source deduplication, successful-R11-Outcome gating, and one supplied
unchanged model call; it adds no public grounding builtin or citation policy. E12-7 adds concern-specific R10/cross-mode hardening, bounded-demand and recursive non-leakage proofs, existing parse/Core IR regression coverage, and one complete validated grounded composition without new semantics. E12-8 release-example truth synchronization adds documentation verification only, and E12-9 completes the release truth audit/distillation without runtime behavior. Follow-ups and later releases require their own gates. Preserve the
ordinary value/callable/Outcome/R9/R10/R11 boundary in
`docs/design/r12-retrieval-grounding-contract.md`; do not infer a RAG or
vector-store framework, hidden query embedding, citation rendering semantics,
or later-ticket implementation authority.
**R13 — Configuration Resolution Ergonomics is complete (epic #608); E13-0 is
approved and E13-1 through E13-8 are complete.** Its approved boundary is ordinary callable
configuration/secret views over an explicit R10 provider, explicit program-CLI
adaptation, one narrow `.env` source capability, and deterministic conventional
provider composition. It must preserve R10 Outcomes, immutable snapshots,
protected carriers/sinks/declassification, lexical lookup, and map/module-only
named access. E13-1 adds inert qualified view construction and exact one-call
R10 delegation; E13-2 purely normalizes explicit string arguments into the
existing literal source descriptor without acquiring process state; E13-3 reads one exact explicit path once with deterministic parsing and no discovery, interpolation, or refresh; E13-4 composes the fixed conventional provider; E13-5 verifies cross-mode, diagnostic, protected-boundary, and ordinary-call/Core IR preservation without new semantics; E13-6 proves the Outcome-aware validated-pipeline composition without new semantics; E13-7 release-example truth synchronization adds documentation verification only; and E13-8 completes the release truth audit/distillation without runtime behavior. R13
adds no syntax, Core IR, lifecycle provider binding,
dependency injection, or ambient lookup. See
`docs/strategy/r13-configuration-resolution-ergonomics.md`.
**R14 — Composable Lifecycles is complete (epic #619); E14-0 is approved
and E14-1 through E14-15 are implemented (issues #621, #692,
#693, #694, #622, #623, #624, #625, #626, #627, #695, #628, #696, #629, #630).** R14 is scoped to one lifecycle model with parent/child execution
scopes, deterministic peer lifecycle attachments, repeated element scopes
over eager and lazy pipelines, one explicit R10/R13 provider binding, and
outbound HTTP as the vertical proving consumer. E14-1 implements the
HTTP-free instance/scope core: `lifecycle_scope`, `lifecycle_child`,
`lifecycle_context`, the scope lifetime state machine, and the
entry/work/unwind algorithm with its partial-entry/failure matrix. E14-2
proves that same algorithm at three-or-more-peer breadth (deterministic
enter/reverse-unwind order, every partial-entry/failure-matrix row,
later-only context visibility, peer isolation, and attachment order
independent of ancestor depth) with no runtime-code change — it adds no new
public function. E14-3 adds `lifecycle_repeat(peers, source, element_work)`:
one fresh element scope per consumed List (eager, exhaustive) or Flow (lazy,
no-over-pull, single-use) element, with reserved `quote(element)`/
`quote(index)` context populated before any peer's own `enter` runs, and
early-close cleanup reduced to the existing Flow finalization rule — no new
list/Flow mechanism. E14-4 adds `lifecycle_config(provider)`: a pure
factory validating an already-constructed R10/R13 `GeniaConfigProvider` and
returning one reserved `quote(config)` peer whose `enter` captures (never
acquires) the provider; reserved-name non-shadowing is inherited entirely
from the existing peer-list mechanism, so this adds zero change to
`lifecycle_runtime.py` or `configuration.py`. The record-oriented proving
case (#695) must still show multiple peer lifecycles per element without
adding AWK syntax or replacing Flow/Seq/Outcome transformations. Preserve
the boundaries that lifecycle context is not mutable lexical state,
attachment order is not parentage, expired element context does not leak
through lazy values, annotations remain inert, import/load performs no
lifecycle or network activation, and protected HTTP sinks do not weaken
R10. E14-5 adds `http_operation(method, base_url, path, headers, query,
body)`: one inert, closed `HttpOperation` value with zero network IO,
validating all six fields in declared order (method/base_url/path/
headers/query/body) and injecting an implicit `content-type` header only
when `body` validates and none is already set. This is the first R14-HTTP
ticket and adds no host capability at all — `web.http_send`/transport
remain later tickets. E14-6 adds `send_http_request(request,
transport=None)` in `src/genia/http_transport.py`: one narrow Python-host
capability making exactly one synchronous `urllib.request` attempt, no
redirects/retries, normalizing every failure to a closed
`kind` in `{timeout, connect, tls, dns, other}` with no raw exception text
crossing the boundary. It adds no Genia-visible surface at all — no
builtin, no `import` entry — and is consumed only privately by
`web.http_send`. E14-7 adds `web.http_send(operation, authority,
timeout_ms) -> some(HttpResponse) | err(reason, context)` in
`src/genia/http_client.py`: composes the unchanged E14-1 lifecycle core,
E14-5's `HttpOperation`, and E14-6's transport capability into the first
outbound HTTP call reachable from Genia source. All misuse validation
(operation/authority/timeout_ms shape, protected-header declassification
via the existing `declassify`) runs before any internal lifecycle scope
opens, so misuse raises directly rather than being normalized into an
ordinary failure; only the one transport attempt runs inside the internal
scope. It adds no new lifecycle primitive, protected-value mechanism, or
host capability. E14-8 (#625) proves, with **zero runtime-code change**,
that E14-5's construction-time protection and E14-7's
declassify-immediately-before-transport already satisfy the contract's
"Protected HTTP sinks" section: a header-embedded protected value stays
opaque through `display`/`debug_repr`/`json_encode`, generic
`represent`/`representation_match`/`strip_representation` reject it
exactly like a bare protected value, and a full real
`secret_get`-to-transport round trip reveals the credential only to the
transport with no sentinel leak anywhere — extending
`tests/unit/test_declassification.py`'s and
`tests/unit/test_protected_configuration.py`'s established sentinel-proof
patterns rather than building new mechanism. E14-9 (#626) adds `@get
{path}`/`@post {path}` inert declarative annotations and
`web.send_annotated(fn, base_url, authority, timeout_ms)` — the sole
function binding them to the unchanged `http_operation`/`web.http_send`
surface. Unlike every other R14 ticket, this contract does not lock
E14-9's exact shape (it is named only as a future, unspecified slice in
this contract's own Non-goals); #626 designed the shape itself, following
`@route`'s established annotation-attachment precedent as closely as
possible: annotating a function never changes how it is called (only the
explicit `send_annotated` call performs IO), `@get`/`@post` share one
cardinality slot, and the required evaluator.py dispatch/whitelist change
was the first in this R14 sequence to touch that shared file — the full
existing `@route`/`@server`/`@cors` regression suite was re-confirmed
unaffected. E14-10 (#627) proves, also with **zero runtime-code change**,
that an R8 route handler (an ordinary function) can call
`web.http_send`/`web.send_annotated` any number of times per request
while the server stays active: `server_lifecycle.py` has zero dependency
on `lifecycle_runtime.py` (confirmed architecturally separate by direct
code reading), so composition is already correct — a failed outbound
call normalizes to the existing `err(...)` Outcome the handler itself
handles, and the server's own listener ownership is entirely unaffected.
E14-11 (#695) proves, also with **zero runtime-code change**, the
record-oriented proving case referenced above: one outer pipeline/session
`lifecycle_scope` wraps `lifecycle_repeat`, each element scope carries two
peer `LifecycleDefinition`s, and `record`/`fields`/`nr`/`nf`-style values
are derived by application code reading the reserved
`quote(element)`/`quote(index)` context — no AWK syntax, no cross-element
leakage, and correct cleanup on both a data-level `err(...)` record and a
genuine element work-phase exception, plus bounded Flow-termination
cleanup via the existing `take`.
E14-12 (#628) proves, also with **zero runtime-code change**, the
YouVersion Bible proxy proving application: `config_view`/`secret_view`
resolve base URL/version ID/API credential through the landed R13/R10
model, `http_operation`/`web.http_send` and the protected HTTP header
sink send the credential through the authorized sink, and an R8 `POST
/passages` route handler dispatches outbound child HTTP calls per
canonical reference — no real network or credential dependency exists
in automated tests, and minting a declassification authority remains a
privileged host-side operation never reachable from pure Genia source.
E14-13 (#696) proves, also with **zero runtime-code change**, the
combined cross-cutting hardening gate over all of E14-1 through E14-12:
import/native-test-discovery inertness for modules defining but never
invoking lifecycle/HTTP functions, serve-mode annotation registration
never self-executing, sentinel-free rendering across protected values
and lifecycle context together, a combined multi-peer/multi-exit-failure
matrix, bounded Flow termination with no leak, Python-exception detail
never reaching a portable diagnostic, combined server/request/
outbound-client resilience, and a parse-only regression confirming no
new parser/AST/Core IR node. E14-14 (#629) synchronized every
documentation surface with this fully-landed boundary, adding no
runtime behavior. E14-15 (#630) completed the release-wide skeptical
truth audit with a **PASS** verdict — zero regression to R7/R8/R10/R13,
zero remaining documentation drift.
No R14 behavior beyond
E14-1 through E14-15
is implemented merely because its roadmap, issues, or contract exist.
R14 is release-complete; any further R14-adjacent work is a new,
separately contracted release. See `docs/design/r14-composable-lifecycle-contract.md`,
`docs/strategy/r14-composable-lifecycles.md`, and `GENIA_STATE.md` section
9.8 (digest).

**R23 — Numeric Representation and Interchange is complete (E23-1 through
E23-11).** It implements canonical Integer/Decimal/Rational/Float64
display/debug rendering (fixed/scientific Decimal notation,
`<numerator>/<denominator>` Rational, an explicit
`float64(<shortest-roundtrip-decimal>)` constructor atom), existing
field-format-spec integration against that canonical rendering
(alignment/width, half-up `.n` precision, zero-padding, grouping), a
strict generic JSON boundary (the existing R9 safe-integer interval for
Integer; a `stable_json_decimal` predicate gating Decimal/terminating-
Rational JSON-number encode/decode so no fraction/exponent token is ever
materialized through a host binary float; finite-Float64 encode via its
canonical shortest-roundtrip spelling; NaN/infinity rejected), and
compatibility-JSON reconciliation (`json_parse`/`json_stringify`/
`json_pretty`/`parse_jsonl_record` share the same lexical Decimal
token parser, deliberately without the stability gate, per compatibility
JSON's legacy-tolerance character) plus a full diagnostics-normalization
sweep so no numeric/JSON failure path leaks raw Python exception text or
a raw Python class name. The skeptical release-truth audit gate ran
three independent passes rather than one: E23-7 (issue #931) found one
genuine `"GeniaRational"` class-name diagnostic leak, repaired by E23-8
(#933); E23-9 (#935) found that repair's own `GENIA_STATE.md` edit had
not documented itself, repaired by E23-10 (#937); E23-11 (#939), a third
independent re-audit, passed cleanly. See
`docs/design/r23-numeric-representation-interchange-contract.md`,
`docs/analysis/r23-release-truth-audit.md`, and `GENIA_STATE.md` section
9.32 (digest). Per contract §10, R23 explicitly adds no arbitrary-precision
JSON-number transport, no new JSON dialect, no R22 arithmetic/equality
change, no Rational literal syntax, no Float64 suffix/raw-bit syntax, no
public NaN payload/sign construction semantics, no locale-sensitive
formatting, no new general formatting language, and no C++ host
implementation.

**R24 — C++ Minimal Conforming Host is complete (E24-1 through E24-8).**
The production implementation lives in `m0smith/genia-cpp` and remains
subordinate to this repository's semantic authority. Its deliberately bounded
floor declares parser/AST lowering, command/file CLI, and local open functions
supported; Core IR evaluation, bounded prelude autoload, and shared-runner
participation remain partial. Pinned evidence at
`a2229cb9b079a379a5eeae76a618fe69a2bd6daa` records `755 total / 141 pass /
614 unsupported` with every failure-class count zero. This is a genuine second
production host, not Python feature parity. R25 and later behavior is not
implemented by R24 and must not be inferred from roadmap placement. See
`docs/releases/R24.md` and `docs/analysis/r24-release-truth-audit.md`.

**R25 — C++ Stateful Runtime and Concurrency is complete (E25-0 through
E25-5).** Its bounded C++ additions are independently gated
portable Ref, Cell, and local Process/mailbox support with R16 shared evidence.
Actor/ActorRef, supervision, distribution, placement, scheduler guarantees,
and timing semantics remain excluded; portable actors belong to R38. Do not
infer Python feature parity from the completed bounded C++ floor. See
`docs/releases/R25.md` for the merged release evidence.

**R26 — C++ REPL and Data Bridges is complete** (scripted REPL, Bytes/UTF-8,
strict JSON; see `docs/releases/R26.md`).

**R27 — C++ Flow and Pipe Mode is complete (E27-0 through E27-6).** It
delivers C++ Flow phase 1 (`flow_phase_1`, 37 gated shared cases) and `genia -p`
pipe mode (`cli_pipe_mode`, 16 gated shared cases), all passing, with
`793 total / 257 pass / 536 unsupported` and zero failure-class outcomes
(Python: `775 pass / 18 unsupported`). The HTTP server (E27-3, #1041) and outbound
HTTP (E27-4, #1043) were **deferred**, not partially delivered: both remain
Python-host-only with tracked C++ gaps, and R27 was retitled from "C++ Flow, Pipe
Mode, and HTTP Serving" accordingly. R28 and later behavior is not implemented by
R27 and must not be inferred from roadmap placement. See `docs/releases/R27.md`
and `docs/analysis/r27-release-truth-audit.md`.

**R28 — Genia MCP Server is complete (E28-0 through E28-6, plus follow-up
amendments A6/A7).** A native Genia program (`apps/mcp/mcp.genia`) serves exactly
`genia_capabilities`, `genia_parse`, `genia_run`, and
`genia_language_profile` over local stdio on the Python reference host. The
original three-tool surface was accepted by an authentic VS Code + GitHub
Copilot run (`docs/mcp/acceptance/vscode-copilot-evidence.md`); A6 later added
the assistant-facing language profile so tools learn that Genia branches with
pattern matching, has no `if` expression or loop syntax, and uses recursion for
repetition. A7 (#1086) adds static scoped maturity/gap facts with STATE
section mappings (A8 #1119, A9 #1084, and A10 #1084 bring the catalogue to 15 facts and add the
`pipelines`, `outcomes`, and `flow` idioms); this discovery is curated and grants no authority. R28 adds
no Genia language semantics, no resources or prompts, no HTTP transport, and
no C++ MCP; its execution profile is defense in depth, not a
security sandbox. Agents with an MCP client may prefer it for parsing and running
Genia source (`docs/ai/LLM_CONTRACT.md`); `GENIA_STATE.md` sections 9.49-9.50
and `docs/releases/R28.md` are the implemented truth.

**R31-A accepted.** The CPP-7 integration provides Experimental
`sort_rows/2` and `inner_join/4` on the pinned C++ host. Both hosts passed
the 46 original Sheet cases, 40 relational cases and ten #1347 cases under
normal capability selection. The revised R31 scope is bounded to accepted
R31-A. R43 (#1365) tracks former B1, and R44 (#1366) tracks former B2.
Shared protected-key evidence remains scheduled in R32 under F6.
[Accepted evidence](https://github.com/m0smith/genia-2026/issues/1346#issuecomment-7498165415)
[Release record](docs/releases/R31.md)

Prefer work that strengthens Genia's first killer workflow:
**Outcome-aware validated data pipelines.**

```text
messy records in → clear pipelines → validated shaped output / reports + useful diagnostics
```

If a proposed change does not support that workflow, treat it as parking-lot/future work
unless explicitly approved.

The strategy doc is a prioritization guide, not a language contract.
`GENIA_STATE.md` remains the final authority for implemented behavior.

---

## Non-Negotiable Rule (CRITICAL)

> Any change to language behavior, syntax, runtime semantics, parser rules, or examples MUST also update:
>
> * `GENIA_STATE.md`
> * relevant chapter(s) in `docs/book/`
>
> Documentation must describe **only behavior that is implemented and verified by tests**

No exceptions.

---

--------------------------------
CORE SURFACE FREEZE
--------------------------------

Genia maintains a deliberately small and stable core surface.

New features MUST pass all of the following criteria:

1. Reinforce value templates  
   - The feature strengthens or composes with:
     - refinement
     - shapes (open/closed)
     - variants
     - contracts

2. Reinforce canonical patterns  
   - The feature aligns with and strengthens:
     - pattern matching
     - flow/pipeline model
     - value-first design
   - It must not introduce competing paradigms

3. Reduce ambiguity  
   - The feature makes programs easier to reason about
   - It must not introduce multiple equivalent ways to express the same concept
   - It must not blur existing semantics

--------------------------------
REJECTION CRITERIA
--------------------------------

A feature MUST NOT be added if it:

- duplicates existing capability in a different form
- introduces a second way to express an existing pattern
- adds syntax without increasing clarity
- expands the surface area without strengthening the core model

--------------------------------
INTENT
--------------------------------

The goal is not to prevent growth.

The goal is to ensure that every addition:
- sharpens the language
- reinforces existing mental models
- makes Genia simpler, not broader

---

## Cheatsheet Sync Rule (CRITICAL)

`docs/cheatsheet/*` must remain a truthful quick-reference surface for implemented behavior only.

When language/runtime/API-facing behavior or user-facing examples change, agents must also update relevant cheatsheet pages.

At minimum, review and update as needed:

* `docs/cheatsheet/core.md`
* `docs/cheatsheet/unix-power-mode.md`

Cheatsheets must not include:

* unimplemented helpers/operators
* speculative or planned features presented as available
* call shapes that do not match the current runtime

If cheatsheet content conflicts with source-of-truth docs, `GENIA_STATE.md` remains final authority and cheatsheets must be corrected.

### Cheatsheet Example Validation Rule

Every runnable example added or changed in a cheatsheet **must** include a `[case: <id>]` marker and a matching entry in the sidecar JSON file under `tests/data/`:

| Cheatsheet | Sidecar JSON | Test module |
|---|---|---|
| `docs/cheatsheet/piepline-flow-vs-value.md` | `tests/data/pipeline_flow_vs_value_cases.json` | `tests/test_cheatsheet_pipeline_flow_vs_value.py` |
| `docs/cheatsheet/core.md` | `tests/data/cheatsheet_core_cases.json` | `tests/test_cheatsheet_core.py` |
| `docs/cheatsheet/quick-reference.md` | `tests/data/cheatsheet_quick_reference_cases.json` | `tests/test_cheatsheet_quick_reference.py` |
| `docs/cheatsheet/unix-power-mode.md` | `tests/data/cheatsheet_unix_power_mode_cases.json` | `tests/test_cheatsheet_unix_power_mode.py` |
| `docs/cheatsheet/unix-to-genia.md` | `tests/data/cheatsheet_unix_to_genia_cases.json` | `tests/test_cheatsheet_unix_to_genia.py` |

Marker placement: add `<!-- [case: <id>] -->` on the line immediately before the opening ` ``` ` fence of the runnable snippet.

JSON case entry shape:
```json
{
  "id": "<id>",
  "source": "<genia source>",
  "expected_result": "<display string>",
  "expected_stdout": "<optional stdout string>",
  "stdin_data": ["optional", "lines"]
}
```

Agents must run `uv run pytest tests/test_cheatsheet_*.py` after editing any cheatsheet to catch drift.

---

## Composability Matrix Sync Rule (CRITICAL)

`docs/design/composability-matrix.md` is a very important facet of Genia: it
is the one place that explains, for value templates, refinements, shapes,
representations, and patterns, what composes with what and why — the
mechanism that keeps `secret(x)`, `json(x)`, and `json(Person(x))` legible as
one coherent model instead of unrelated special cases. It is a design aid
(`GENIA_STATE.md` remains final authority), but it must stay accurate.

`tests/doc/test_composability_matrix_sync.py` enforces this automatically: it
re-derives the full Template/representation/matcher family (every `*_match`
helper, plus `represent`, `strip_representation`, `json_decode`,
`json_encode`, and `json_schema`) directly from `src/genia/builtins.py` and
`src/genia/std/prelude/*.genia` — not from a hand-maintained list — and fails
if any member is missing from the matrix, missing from `GENIA_STATE.md`, or
if the matrix mentions a family-shaped name that no longer exists in code.

Agents must:

* run `uv run pytest tests/doc/test_composability_matrix_sync.py` after adding,
  renaming, or removing any Template/representation/matcher-family builtin
  (a `*_match` helper, a new representation/carrier primitive, or a new
  structural-source compiler like `json_schema`), and after editing the
  matrix itself
* when the test reports a missing name, update the matrix's "Current
  foundation" or the relevant release-relationships table (for example "R9
  relationships") to describe how the new/changed builtin composes with
  existing Template, representation, and pattern concepts — not just add the
  bare name
* when a later release changes a composition boundary the matrix already
  documents, review and update the matrix in the same change, per its own
  "must be reviewed whenever a later release changes one of these
  composition boundaries" instruction
* never let the matrix claim to be authoritative; it must keep its
  `PROPOSED / EXPLORATORY` status and `GENIA_STATE.md` is final authority
  disclaimer

This rule exists because the family-derivation test only catches missing or
stale *names* — it cannot verify that the matrix's prose about a builtin is
still correct. Treat a passing test as a floor, not a substitute for reading
the relevant matrix row when composability behavior changes.

---

## SICP Validation Rule (CRITICAL)

`docs/sicp/*` is an executable learning surface when present.

Runnable Genia blocks in SICP chapters must follow the fence/expected-output contract in `docs/sicp/AGENTS.MD` and remain truthful to current implementation.

When editing SICP chapters, agents must:

* keep `docs/sicp/index.md` aligned with the published chapter set
* run `uv run pytest tests/test_sicp_code_blocks.py`

---

## `@doc` Style Validation Rule

`docs/style/doc-style.md` §11–§12 is the source of truth for public function
metadata and documentation coverage. Every public prelude function must carry
both `@doc` and `@category`.

When a public prelude function is added, or its `@doc` or `@meta` changes,
agents must run `python tools/gen_function_docs.py` in the same change and
commit the resulting `docs/reference/**` pages and `mkdocs.yml` navigation.
CI enforces both `tools/gen_function_docs.py --check` and
`tools/lint_doc.py --require-coverage`.

The GitHub Wiki function reference is a generated mirror published by
`tools/publish_wiki.sh`. Never edit the generated Wiki pages by hand.

When editing any of these files:

* `docs/style/doc-style.md`
* `docs/cheatsheet/core.md` (the `@doc Quick Reference` section)
* `docs/cheatsheet/quick-reference.md` (the `@doc Quick Reference` section)
* `docs/book/03-functions.md` (the `Documenting Functions` or `@doc Style Guide` sections)

agents must run:

```
uv run pytest tests/test_doc_style_sync.py
```

This validates that:

* the style guide retains its required sections and examples
* cheatsheet `@doc` sections stay consistent with the style guide
* book `@doc` content matches the style guide's allowed headers and Markdown subset
* the linter's constants match the style guide
* prelude `@doc` strings (when present) pass the linter

---

## Core Philosophy

### 1. Preserve Simplicity

Genia must remain:

* Minimal
* Expressive
* Human-readable
* Easy to implement

Avoid:

* Extra syntax
* Cleverness over clarity
* Hidden behavior

---

### 2. Pattern Matching Is the Core

Genia is a **pattern-matching-first language**.

Agents must not continue into a new semantic decision or an unauthorized phase/slice. An explicit bounded-slice authorization may permit sequential RED, GREEN, docs and review work under the risk-based policy.

Commit prefixes must match the phase:

- `preflight(scope): ... issue #123`
- `contract(scope): ... issue #123`
- `design(scope): ... issue #123`
- `test(scope): ... issue #123`
- `feat(scope): ... issue #123`
- `fix(scope): ... issue #123`
- `docs(scope): ... issue #123`
- `audit(scope): ... issue #123`
- `distillation(scope): ... issue #123`

The `test` phase must commit failing tests before implementation.
The `implementation` phase must reference the failing-test commit SHA.

## Drift-Prevention Rules

- Keep docs, tests, and implementation aligned
- Update documentation when behavior or examples change
- Update tests when behavior, wording, or protected semantic facts change
- Host-only behavior must keep `LANGUAGE CONTRACT:` and `PYTHON REFERENCE HOST:` labels where applicable
- Do not leave deleted-doc references in tests, tooling, or instruction files
- No process artifact may live in docs/ after merge.

## Required Workflow for Any Change

1. update `GENIA_STATE.md`
2. update any other affected core docs, including **MCP language-knowledge impact**: does the
   change affect knowledge an MCP client should know about Genia (`genia_language_profile`)? If
   yes, update the `mcp_language_profile` registry in `docs/contract/semantic_facts.json` (fact
   ids, STATE anchors, evidence) and regenerate `apps/mcp/mcp.genia`; run
   `uv run python tools/gen_mcp_language_profile.py --check`. If no, record why in the pre-flight
3. update implementation only for already-defined behavior
4. update or add tests
5. run the relevant audit/validation

## R26+ Change Pre-Flight Gate

Starting with R26, future agents must complete the
[`GENIA Change Pre-Flight`](.github/ISSUE_TEMPLATE/genia-change-preflight.md)
issue template before implementing new release work, semantic or language
changes, runtime or host behavior changes, conformance/spec changes, or
multi-file changes. Small typo or documentation-only fixes may skip the gate
only when they have no semantic, host, conformance, or process impact. If the
pre-flight cannot be completed, the work is not ready to implement. Follow the
canonical procedure in `docs/process/run-change.md`.

Every pre-flight must identify whether Python, C++, or both are affected. Any
semantic change must land first as a shared contract/conformance change, with
shared spec/conformance tests added or updated where applicable. Python and C++
must then both implement the contract, or the change must document a temporary
host gap before merge. Temporary host gaps recorded in
`spec/known_host_gaps.json` must include a GitHub issue reference, short reason,
affected host, affected tests or spec area, and removal condition. This gate is
a project process control, not a runtime language feature, and is not
retroactive to already-closed releases through R25.

---

# 🚫 HARD CONSTRAINTS

Agents MUST NOT:

- invent behavior not defined in contract
- update docs to describe unimplemented features
- change semantics without updating STATE
- mix design and implementation in a single step
- perform repo-wide renames in a single pass
- redefine language behavior inside host adapters

Parking-lot documents are non-authoritative idea capture only. They must not be treated as implemented behavior or source-of-truth language semantics.

---

# 🔁 RENAME SAFETY RULE

Renames MUST be performed in phases:

1. introduce alias
2. migrate usage incrementally
3. update tests
4. remove old name later

Never:
- rename everything at once

---

# 🌍 MULTI-HOST RULES

Future hosts (Node, Java, Rust, Go, C++):

- MUST follow the shared contract
- MUST NOT redefine behavior
- MUST pass spec tests
- MUST treat Core IR as the portability boundary

Python is the reference host.

Every host, including the Python reference host, MUST stay as small as
possible: anything Genia can express well lives in the shared prelude, and
native host code needs a stated reason (the language core, the outside world,
concurrency, host-boundary safety, the host edge, measured performance, or a
missing language feature with its own issue). See
`docs/architecture/smallest-host.md`.

---

## Future Execution-Realization Guardrail

Read `docs/architecture/execution-realization.md` when designing changes involving:

- Flow / Seq sources or sinks
- concurrency or actors
- lifecycle/resource ownership
- queues, brokers, messaging, or event processing
- remote/distributed execution
- deployment/topology
- host capabilities that could cross process or machine boundaries

Genia's architectural direction distinguishes:

```text
logical computation
execution realization
infrastructure realization
```

Do not implement speculative distributed behavior merely because this direction
exists.

However, when two otherwise reasonable designs are available, prefer the design
that:

- does not unnecessarily assume in-memory/local-only execution
- keeps infrastructure-specific behavior below the language semantic boundary
- makes required semantic guarantees explicit rather than hiding backend differences
- does not treat remote calls as semantically identical to local calls
- preserves the possibility of local and distributed realizations without imposing distributed-system complexity on today's runtime

Do not introduce AWS-, Kafka-, Ansible-, Kubernetes-, or vendor-specific
semantics into Core IR or shared language behavior unless a separately approved
contract explicitly requires them.

---

# 🧠 PROMPT DISCIPLINE

Prompts for undecided semantic contracts and designs must each perform one decision type (Contract, Design, etc.). For an explicitly approved bounded implementation slice, one orchestrated prompt may sequence Test → Implementation → Docs → independent Review; keep evidence and commits distinguishable and stop at semantic or scope changes. Distillation and release acceptance remain separate when required.

---

# 🧾 DOCUMENTATION TRUTH RULE

Docs must:

- describe ONLY implemented behavior
- clearly label partial features
- avoid implying future capabilities
- match testable behavior

---

# 🧪 TESTING RULE

Tests must:

- validate real behavior
- cover edge cases
- fail on regression

No vague assertions.

## Portable-behavior test placement — Genia first

For new or materially changed unit and integration tests, express Genia-facing
behavior in Genia wherever reasonably possible. Select the test boundary by
the observation being asserted:

- Shared executable semantic specs are authoritative for portable observable
  language behavior. Preserve existing shared conformance requirements.
- Prefer native Genia tests for source-level behavior and integration workflows
  that can reasonably be expressed in Genia, including prelude and application
  composition. Native tests are Experimental and Python-host-only today; they
  do not by themselves prove portability or replace shared specs.
- Use host-language tests for distinct host-specific observations or when
  shared specs and native Genia cannot reasonably express the required
  observation. Legitimate examples include host internals, OS and transport
  mechanics, subprocess/threading behavior, exception normalization, host
  adapters, privileged fixture provisioning, and host-specific security.

For mixed integration tests, keep necessary host fixtures and host assertions
in the host, and express Genia-facing assertions in Genia when feasible.
Document a concrete rationale for host-language tests in the test module
docstring (or equivalent coherent test-group documentation); PR review
evidence may supply the rationale where a module-level explanation is
impractical. When a missing Genia testing capability prevents native testing,
identify that capability precisely and link existing tracking or propose a
bounded follow-up where warranted.

Reviewers must check test placement, exception rationale, and equivalence of
observations, not language/file counts. Do not create redundant twins merely
to satisfy placement. Migrate existing tests opportunistically: when a change
touches a host test whose only subject is portable behavior, add a shared-spec
or native twin if equivalent evidence is absent. Do not mass-migrate, delete
a host regression test without demonstrated equivalent coverage of its
observations, or weaken existing CI and conformance gates.

This repository is managed by `uv`. Run pytest as `uv run pytest ...`, never as
bare `pytest ...`; a bare command may select a system environment without the
locked development dependencies. Full regression uses
`uv run pytest -n auto -q`. `pytest-xdist` and PyYAML are declared project
dependencies, so treat them as unavailable only if the corresponding `uv run`
command fails.

In environments that restrict local sockets, full regression is the union of
these two required partitions:

```
uv run pytest -n auto -q -m "not loopback"
uv run pytest -n auto -q -m loopback
```

Run the `loopback` partition with local loopback socket permission. Do not treat
the sandbox-safe partition alone as full regression, and do not convert socket
permission failures into skips.

---

# 🧩 PHILOSOPHY

Genia prioritizes:

- minimalism
- pattern-first design
- explicit behavior
- portability via Core IR
- truth over convenience

---

# 🔒 FINAL RULE

If something is unclear, incomplete, or conflicting:

STOP and resolve truth before proceeding.

Never guess.

---

# ✅ SUMMARY

This repository is:

- the source of truth
- the implementation
- the contract

It is NOT:

- a tutorial
- a learning-content repository
- a teaching resource

---

# 🚀 END

## Maintained code documentation

Follow [the maintained-code documentation contract](docs/contract/code-documentation.md).
The policy covers both repositories, including applications and substantial internal
bindings. New or changed required bindings must be documented in the same change;
legacy baseline entries are temporary debt and cannot be added or refreshed to
hide new gaps. Review accuracy and usefulness as well as checker presence.

## R32 acquisition scope

Keep E32-1 fixture bindings entry-only. Verify acquisition with synthetic credentials, both runner paths and expiry tests. Leave `datastore_core` unsupported until its shared scope passes.
