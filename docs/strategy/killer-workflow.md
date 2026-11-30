# Genia Killer Workflow — Strategy Guide

Status: **Strategy / prioritization guide.**
This document does not define implemented Genia language behavior.
If anything here conflicts with `GENIA_STATE.md`, `GENIA_STATE.md` wins.

---

## First Killer Workflow

Genia's first killer workflow is **Outcome-aware validated data pipelines.**

Core promise:

```
messy records in → clear pipelines → validated shaped output / reports + useful diagnostics
```

## Practical Workflow Shape

1. Read messy records from files or stdin
2. Parse structured data such as CSV, JSON, or JSONL
3. Transform records through clear pipelines
4. Validate with Outcome-aware rules
5. Reshape valid records into Sheets or reportable structures
6. Emit clean output plus useful diagnostics

The R31 proving case follows this workflow on in-memory supplier orders.
It keeps rejected records' diagnostics, converts accepted records into a
Sheet, calculates exact line totals, and joins a warehouse assignment Sheet.
A stable descending sort produces a reproducible CSV while preserving the
order of equally valued rows. [R31 release evidence](../releases/R31.md)

## North-Star Example

> **Not a current behavior contract.** Illustrative only.

```
stdin
|> lines
|> map(parse_csv_row)
|> keep_some(validate_record)
|> map(reshape_for_report)
|> each(print)
```

Current implemented building blocks include `lines`, `map`, `keep_some`, `each`, `print`,
Outcome constructors `some`/`none`/`err`, and Sheet values. Pipeline composition is implemented.
The complete workflow above depends on `parse_csv_row` and `validate_record` being defined by the caller.

## Near-Term Preferred Alignment Areas

Changes that strengthen one or more of these areas are preferred:

- **Flow / Seq** — lazy pull-based ordered processing
- **Outcome** — `some`, `none`, `err` value-level presence/absence/failure
- **Record parsing** — CSV, JSON, JSONL, field extraction from messy input
- **Validation** — Outcome-aware rule application to records
- **Diagnostics** — surfacing which records failed, why, and how
- **Sheets** — immutable columnar output for reportable structures
- **CLI-native data processing** — pipe-mode, file-mode, stdout/stderr discipline
- **Value templates** — when they support validation, contracts, or shapes for record data

## Scale-Up Direction

The first killer workflow should remain useful as data volume and operational
requirements grow.

A validated data pipeline may begin with local files, Lists, or local Flow
sources. Future execution infrastructure may allow compatible logical pipelines
to use durable or distributed sources, workers, transports, or sinks without
rewriting the application-level transformation and validation logic.

This is an architectural direction only. It does not imply that List, Flow,
queues, brokers, or distributed sources have identical semantics.

Near-term designs should therefore:

- keep validation and transformation logic independent of transport where practical
- keep source/sink capabilities explicit
- avoid introducing unnecessary assumptions that all pipeline data is memory-local
- preserve current simple local behavior
- not add distributed machinery until a concrete killer-workflow scaling need requires it

See `docs/architecture/execution-realization.md`.

## Defer / Parking-Lot Areas

Unless explicitly approved, route proposals in these areas to parking lot:

- actors / process-level concurrency
- browser UI / playground
- lifecycle machinery
- ants / teaching demos
- multi-host expansion beyond what the killer workflow needs
- broad runtime architecture not needed for Outcome-aware data pipelines

See `docs/parking-lot/README.md` for the parking-lot process.

## Release Positioning

**R1** proved the killer-workflow foundation end-to-end:

```
messy records in → clear pipelines → Outcome-aware validation → clean records + diagnostics out
```

R1 is complete.

**R2** protects and exercises the R1 surface through native Genia tests.
R2 is complete.

**R3** expanded native Genia test coverage over Genia-facing behavior.
R3 delivered `@test "description"` annotation-driven native test discovery, native test coverage for validation helpers, Outcome constructors/rendering, JSONL helpers, and pipeline examples.
R3 is complete.

**R4** extracts the proven test lifecycle shape into a portable lifecycle contract.
R4 is complete.

**R5** moves appropriate Genia-facing tests into Genia-native tests.
R5 is complete.

**R6** hardens the data workflow with CSV, Sheets, report output, and richer diagnostics.
R6 is complete.

**R7** improves web-serving ergonomics as explicitly approved infrastructure work.
R7 is complete. It does not replace the validated-data-pipeline product north star, and it is not a general web framework, browser-native runtime, or plugin system.

**R8** completed the explicitly approved server-execution-mode infrastructure work.

**R9** completed the value-template and representation work that supports the
validated-data-pipeline direction. **R10** is complete: its approved
configuration/protected-value contract and E10-1 provider/ordinary acquisition,
E10-2 defaults/conversion/Template validation, E10-3 protected-carrier/matching, E10-4 protected-sink safety, E10-5 explicit declassification, E10-6 cross-mode hardening, E10-7 composed validated-pipeline proof, and E10-8 release truth audit are complete. Later work still requires the repository's contract, design, test,
implementation, documentation, and audit gates.

**R11** is complete through E11-8. Its Experimental ordinary model callable,
R9-structured output, R10 credential boundary, application-owned Flow/`scan`
conversation composition, and validated-pipeline proving case are implemented;
E11-7 synchronizes runnable release examples and implemented truth without adding
runtime behavior; E11-8 completes the release truth audit and distillation without
adding runtime behavior.

**R12** is complete through E12-9. E12-1 through E12-7 implement and prove the
Experimental ordinary retrieval/grounding composition used by the validated
grounded pipeline; E12-8 synchronizes runnable examples and implemented truth
without runtime behavior; E12-9 completes the release truth audit and
distillation without runtime behavior.

**R13** is complete through E13-8. E13-1 through E13-6 implement and prove the
Experimental explicit configuration-resolution composition used by validated
pipelines; E13-7 synchronizes runnable examples and implemented truth without
runtime behavior; E13-8 completes the release truth audit and distillation
without runtime behavior.

**R14** is complete through E14-15. It is explicitly approved lifecycle
infrastructure with a direct record-pipeline proving path: multiple lifecycle
concerns may surround each consumed element while existing Flow/Seq and Outcome
transformations remain authoritative. E14-0 through E14-10 (issues #620, #621,
#692, #693, #694, #622, #623, #624, #625, #626, #627) implement and prove the Experimental parent/child
instance/scope core, its horizontal peer-attachment breadth, repeated
element-scoped execution over eager List and lazy Flow sources, a
lifecycle-owned configuration provider binding that promotes an R13
ergonomic gap without ambient lookup or dependency injection, one
common inert `HttpOperation` representation with zero network IO, one
narrow Python-host outbound HTTP transport capability with no Genia-visible
surface of its own, `web.http_send` composing all of the above into
the first outbound HTTP call reachable from Genia source, comprehensive
regression proof that the protected-HTTP-credential-sink contract is
already satisfied with zero additional runtime code, `@get`/`@post`
declarative annotations plus `web.send_annotated` over that same
unchanged surface, and proof that an R8 route handler can create
outbound HTTP client lifecycle instances while the server stays active,
also with zero additional runtime code; E14-11 (issue #695) further proves
that `lifecycle_scope`/`lifecycle_repeat`/`lifecycle_context` already
compose into a repeated record-processing pipeline (deterministic
per-element peer entry/work/unwind, `record`/`fields`/`nr`/`nf`-style
values derived as ordinary data, no cross-element leakage, correct cleanup
on both data-level and genuine work-phase failure, and bounded
Flow-termination cleanup), again with zero additional runtime code;
E14-12 (issue #628) proves the same "already correct, zero runtime-code
change" shape for the vertical HTTP path — `config_view`/`secret_view`,
`http_operation`/`web.http_send`, the protected HTTP header sink, and
`web.serve_http`/`web.route_request` compose into a complete YouVersion
Bible proxy proving application, with no real network/credential
dependency in automated tests; E14-13 (issue #696) proves, at combined
cross-cutting breadth and also with zero additional runtime code, that
this whole surface satisfies the release's hardening gate — import/
discovery inertness, serve-mode annotation non-self-execution,
sentinel-free rendering, combined multi-peer failure ordering, bounded
Flow termination with no leak, Python-exception normalization, and
combined server/request/outbound-client resilience; E14-14 (issue #629)
synchronized every documentation surface with the fully-landed E14-1
through E14-13 boundary, adding no runtime behavior; E14-15 (issue #630)
completed the release-wide skeptical truth audit with a PASS verdict,
confirming zero regression to R7/R8/R10/R13 and zero remaining
documentation drift. R14 is release-complete.

**R15** is complete through E15-9. It extends the completed R9 Value
Template/representation foundation into a practical validated-value toolset
without model instances, implicit coercion, or a second validation/result
system. E15-0 (issue #726) approved the contract; E15-1 through E15-6
(issues #728-#733) implement inert inspectable Template descriptions,
explicit missing-only field defaults, accumulated path-aware validation
diagnostics, faithful Template-to-JSON-Schema generation, structural
discriminated alternatives, and bounded named recursive Template
references — each an ordinary additive builder over the existing
`refinement`/`open_shape`/`exact_shape` family, never a parallel type
system; E15-7 (issue #734) proves, with zero additional runtime code, that
all of the above compose into one messy-record validated-data pipeline
(explicit decode/normalization, a missing-only default, accumulated
diagnostics across independently invalid fields, a discriminated
alternative, a bounded recursive chain, and a faithful JSON Schema
boundary, alongside existing `validate_each`/`collect_validated` pipeline
behavior); E15-8 (issue #735) hardens the complete surface with combined
cross-mode, R10 protected-value non-leakage, bounded-Flow, and
discriminator-determinism regression proof, and also found and repaired
the one genuine runtime defect of the release — `recursive_template`'s
depth bound relied on Python's own call stack and could raise a real
`RecursionError` well under its documented ceiling; the fix reruns that
traversal on an explicit stack with zero change to any documented
Outcome, diagnostic, or schema behavior; E15-9 (issue #736) completed the
release-wide skeptical truth audit with a PASS verdict, confirming zero
regression to R9/R10/R13/R14 and zero remaining documentation drift. R15
is release-complete.

## Using This Document

Agents and contributors should read this document before proposing or implementing new work.

Ask: **Does this change help Genia become excellent at Outcome-aware validated data pipelines?**

- If yes: proceed through the normal phase pipeline.
- If indirectly: document how.
- If no: park it unless explicitly approved.

This document is a compass, not a language contract. It does not add to, remove from,
or override anything in `GENIA_STATE.md`.
