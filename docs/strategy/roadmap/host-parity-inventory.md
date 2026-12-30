# Supported-Host Parity Inventory and Schedule (R30–R39, R43–R44)

Status: **Planning record — non-authoritative.** `GENIA_STATE.md` remains final
authority for implemented behavior. This file schedules parity work; it
implements nothing, approves no syntax, and adds no release. Policy:
[`multi-host-conformance-policy.md`](multi-host-conformance-policy.md).
Tracking issue: [#1341](https://github.com/m0smith/genia-2026/issues/1341).

**C++ targets moved (2026-12-20, #1387).** C++ work is now scheduled in
[`hosts/cpp.md`](hosts/cpp.md). The release targets below are the historical record.

## Evidence base (exact revisions)

| Item | Revision / value |
|---|---|
| `genia-2026` inventoried checkout | `794e6816f40e6ef5d7dc40f9c26a0905af547b82` (current `main` at inventory time) |
| `genia-cpp` inventoried checkout | `0a119f67d92cb08c2feaf975610722a2fa7555c8` (`main`, merge of genia-cpp#61) |
| `genia-cpp` pinned contract revision (CI/README) | `d005c89f852ee2d27682dade272eabfd158adf12` |
| Pinned evidence (`genia-cpp/evidence.json`) | total 1146: pass 335, unsupported 811, all failure classes 0, classification `current` |
| Current-main run (this inventory; local Release build, `tools.spec_runner --host`) | total 1162: pass 335, unsupported 827, all failure classes 0, classification `resolvable_ancestor` |

Supported hosts: Python reference host (`src/genia`) and `m0smith/genia-cpp`.
`spec/manifest.json` lists node/java/rust/go only as *planned* hosts and the
browser runtime adapter as *scaffolded*; they are out of this schedule until a
host exists.

**Verification limits (explicit unknowns).** Classification below is by shared
spec `requires:` tags plus case-id family for the 493 ungated unsupported
cases; individual case root causes were not each re-diagnosed. The inventory is
evidence-bounded, not exhaustive: Python-host behavior with *no* shared spec
(for example interactive REPL prompt/history, `serve` mode, MCP, the native
test runner, host-interop module allowlists) can only be inventoried from
`GENIA_STATE.md` and source, and no C++ evidence exists for it either way.
Python-side unsupported cases (Python declares every capability supported in
its evidence run) were not re-run here.

## Disparity categories

- **Missing behavior** — C++ returns `unsupported` for portable behavior.
- **Hidden partial** — capability declared `supported`/`partial`, but cases
  whose every `requires:` tag is satisfied remain unsupported (not visible in
  capability flags or `spec/known_host_gaps.json`).
- **Missing evidence** — behavior exists on Python but no shared spec can
  observe it on any host.
- **Implementation detail (not a gap)** — host-local freedom, e.g. REPL
  prompt/banner/history, build system, internal data structures.

## Inventory and release assignments

Owner for every C++ delivery row is the `genia-cpp` host lane under the named
release umbrella; tracking issue is the existing issue shown (no new tickets
created). "Removal condition" for every capability row is: `genia-cpp`
declares the capability `supported`, applicable shared cases pass, and the
host parity gate reports `PARITY_OK` (see `cpp-host-gap-burndown.md`).

### A. Registered capability gaps (`spec/known_host_gaps.json`)

| Capability | Current-main unsupported (cases whose only unmet tags include it) | Tracking | Target release |
|---|---|---|---|
| `immutable_bindings` | 24 sole + 8 combined | #1261 | R43 (#1365) |
| `default_open_functions` | 78 sole + 54 combined | #1269 | R43 (#1365) |
| `closed_functions` | 42 sole + 23 combined | #1250 | R43 (#1365) |
| `multi_file_eval` | 18 sole + 55 combined | #1018 | R44 (#1366) |
| `sheet_values` (inventory baseline: not declared by C++ at all) | 35 | #1330 | R31-A (D7: R30 Python-first; R31 Sheet parity commitment, #1340; #1346 M7). **Closed by R31 CPP-6:** gap entry removed; see [R31 CPP-6 evidence](#r31-cpp-6-sheet-values-evidence). |
| `resource_io` | 0 shared cases observed | #1018 | R32 |
| `configuration_environment_snapshot`, `configuration_dotenv_snapshot` | requires-gated config cases | #1018 | R32 |
| `debugger_stdio` | debugger cases + `cli/debug_stdio_suppression` | #1018 | R33 |
| `model_deterministic_fixture`, `model_gemini_rest` | AI cases | #1018 | R34 (separately gated workstream, D-D) |
| `embedding_/indexing_/retrieval_/reranking_deterministic_fixture` | retrieval cases | #1018 | R34 (separately gated workstream, D-D) |
| `allowlisted_host_interop` | interop cases | #1018 | R35 (allowlist contents are host-local; the capability is not) |
| `execution_process`, `shell_stage` | process/shell cases | #1018 | R36 |
| `http_server`, `http_outbound_transport` | 1 combined; no dedicated shared specs | #1041, #1043 | R37 |
| `json_compat` | 8 | #1024 | **Permanent host-local exception** (see register) |

### B. Capability-flag partials and required-capability gaps (not in the gap registry)

| Item | Evidence | Tracking | Target |
|---|---|---|---|
| `doc_help` (a *required* manifest capability) declared `unsupported` by C++ | 17 sole + 29 combined unsupported | #1018 | R33 |
| `prelude_autoload` `partial` | 7 combined unsupported | #1018 | R44 (#1366; prerequisite for core-library rows below) |
| `core_ir_eval` `partial`, `shared_spec_runner` `partial` | umbrella flags; resolved by rows in C | #1018 | closes when C rows close |
| `open_functions` hidden partial | 25 cases tagged only `open_functions` remain unsupported (26 in the earlier inventory): `extend`/`use` selection, mutual tail calls, Option-aware strata, varargs precedence, help provenance, grouped-header capture errors | #1018 | R44 (#1366; five `r20-option-*` cases remain after #1347) |
| `json_strict` hidden partial | `flow/json-representation-template-flow` | #1018 | R32 (with Templates), unless demonstrated to be an R31 prerequisite or separately approved earlier |

### C. Ungated shared cases unsupported on C++ (493; no capability flag)

Exact per-case assignment: [`host-parity-ungated-cases.json`](https://github.com/m0smith/genia-2026/blob/main/docs/strategy/roadmap/host-parity-ungated-cases.json)
(every case in exactly one family; ordered case-id rules, first match wins).
Under D-A, any case in these rows that the R31 pre-flight demonstrates to be an
actual Sheet prerequisite moves to R31; all others keep the target shown.

| Family (JSON key) | Cases | Target |
|---|---:|---|
| Templates, representations, refinement, named patterns, open/exact shapes, schema, validation, diagnostics, `collect_validated`, `parse_csv`, R9/R15 cross-mode (`template_validation`) | 199 | R32 |
| Format strings (`format`) | 73 | R33 |
| Core stdlib and patterns: Option/Outcome, `apply_raw`, `as_seq`, seq-compatible, map/pair helpers, glob/list patterns, quote/quasiquote/`delay`, unary ops, call spread, varargs, imports, annotated funcdef IR, R18 equality, R19 Unicode, R21 parse errors, R22 exact-numeric errors, Model B (`core`) | 137 | R33 |
| Configuration resolution and protected values, R10/R13 (`config_protected`) | 38 | R32 |
| AI/retrieval cross-release: model fixture, R11, R12, `chunk` (`ai_retrieval`) | 24 | R34 (separately gated workstream, D-D) |
| Flow beyond phase 1: `tee`/`zip`, `rules`/`refine`, Flow `reduce` (`flow_ext`) | 10 | R32 |
| CLI file-mode argv/`--`/`main(argv)`, debug-stdio suppression (`cli_argv`) | 4 | R33 |
| Native test runner CLI (`native_test`) | 3 | R39 |
| Lifecycle, R14 (`lifecycle`) | 2 | R32 |
| `rand` simulation flows (`simulation`) | 2 | R36 |
| `pipe_mode_record_pipeline_collect_validated_boundary_error` (`compat_pipe`) | 1 | D-C: separate test-only change re-expressing it with strict JSON (#1018) |
| **Total** | **493** | |

**Reconciliation of the 827 current-main unsupported cases:** 307 with at
least one unmet `requires:` tag (sections A/B; their sole/combined figures
count a case once per unmet tag) + 27 hidden partials whose tags are all
declared supported (26 `open_functions`, 1 `json_strict`) + 493 untagged
(this section) = 827.

### D. Python surfaces without shared evidence (missing evidence)

| Surface | Target | Note |
|---|---|---|
| Annotations (`@route`, `@cors`, …) and `serve` CLI mode | R33 (CLI/annotations); serving R37 | needs shared evidence route first |
| ZIP (`zip_entries`/`zip_read`/`zip_write`) | R35 | contract-first; no capability name yet (#1024) |
| Web helpers (R7 routing/CORS wrappers) | R37 | |
| Actors (Python-host-only per STATE) | R38 | |
| Native test runner and Genia MCP server (`apps/mcp/mcp.genia`) | R39 | |
| `read_file`/`write_file` legacy bare-name helpers | R32 (with `resource_io`) | D-B: no exception |
| Interactive REPL prompt/banner/history | not a gap | host-local by R26 contract |

## R30 incremental evidence

The earlier tables retain the inventoried baseline. The follow-up tested the
authoritative shared corpus at `45f77fe72adb679568b8cd913de106ce3498b30b`:

| C++ revision | PASS | UNSUPPORTED | FAIL |
|---|---:|---:|---:|
| Previous CI pin `0a119f67d92cb08c2feaf975610722a2fa7555c8` | 335 | 850 | 1 |
| Catalogue candidate `6c88ef858a25172281e908f891ac7fdfa6748df3` | 335 | 851 | 0 |

Both runs classified 1,186 cases. Every other failure-class count was zero.
Only `r30-map2-global-alias` changed classification. The pin returned
`Error: Undefined name: map2` on the unshadowed alias. The catalogue candidate
reports all 24 R30 cases unsupported, including that alias. The genuine
undefined-name control still passes. The R30 CI pin was `0c4dbb1c1ee290d41777bcf52c68e62a7a22e059`
([genia-cpp #62](https://github.com/m0smith/genia-cpp/pull/62)). The merge tree
matches the reviewed head `5d00e181f3eddc51f4e4e080631065b65bac29cd`.

| C++ gap | Owner lane | Track | Target | Removal condition |
|---|---|---|---|---|
| `sheet_values` (11 additional shared cases, 46 total) | genia-cpp Sheet | #1330 | R31 | Met by R31 CPP-6 and removed from `spec/known_host_gaps.json`; see [R31 CPP-6 evidence](#r31-cpp-6-sheet-values-evidence). |
| Standalone `map2` (14 cases) | genia-cpp core stdlib | #1018 | R33 per D-A | Every case passes on C++ without a `map2` exclusion and parity reports `PARITY_OK`. |

Standalone `map2` cases have no `sheet_values` requirement. R31 can take
`map2` only if its pre-flight demonstrates an actual Sheet prerequisite.

### Relational Sheets

Python and the pinned CPP-7 C++ host implement Experimental `sort_rows/2`
and `inner_join/4`. All 40 shared relational cases, including the validated
report, require both Sheet capabilities. At R31 the consumer workflows selected
`37e21d31be029114c3b29852b0c835aebf872d71` (genia-cpp #70 merge)
and removed the `sheet_relational` gap together. R32 E32-CP moved the pin to
`965b346d0a51069ac984c216d60c1f95d09273da` (genia-cpp #72 merge), and the newline and
unary operator fixes moved it to
`8ac25c0354507e9f9dc7d7d437635a3e329109cc` (genia-cpp #76 merge), and the portable
Cell/Process failure text (genia-cpp #85) moved it to
`623cb923f77b3a7267ca6cc39243f8a0b720f59c` (genia-cpp #98 merge), and declaring R14
`lifecycle` (C2, genia-cpp #99) moved it to
`fa3d2e0b25fc16c23ef3b9e59d7425f2fee408a6` (genia-cpp #105 merge), and declaring both configuration
snapshots (C3, genia-cpp #110) moved it to
`0af53b54082a670358d8cd1fae68fef57b3ad6a4` (genia-cpp #111 merge). The 46 earlier
Sheet cases retain their existing selection and pass on both hosts.
Under F6, Python host tests cover protected-key precedence. The four shared
F6 cases (#1397) pass on C++ since the E32-CP pin, with the 38 `config_protected` cases.
[R31 release evidence](../../releases/R31.md#c-relational-sheets-cpp-7)

### R31 CPP-6 Sheet values evidence

At CPP-6, the host-parity and Docker workflows pinned genia-cpp
`838746d830886b6ec37e5cab18d6c14c4b2cc61f`, the merge of
[genia-cpp #69](https://github.com/m0smith/genia-cpp/pull/69) (reviewed head
`9707635f8210462e3abe7d9a95bfc98afd57ba1c`, identical tree), which
declares `sheet_values` supported. It keeps the contract revision
`8ad371551b0de2ada39bf39266066e918b966200`, which holds all 46 original
cases unchanged. Of those cases, 44 require `[sheet_values]` and 2 require
`[flow_phase_1, sheet_values]`.

| Corpus | Before (`c5f0dfc`) pass / unsupported | CPP-6 pass / unsupported | Failure classes |
|---|---:|---:|---:|
| C++ at contract pin `8ad3715` (1,197) | 404 / 793 | 450 / 747 | 0 |
| C++ at provider `86e8ae3` (1,237) | 404 / 833 | 450 / 787 | 0 |
| Python reference at `86e8ae3` (1,237) | 1,219 / 18 | unchanged | 0 |

Exactly the 46 original Sheet identities move from capability-gated
unsupported to pass. No other case changes. The 40 relational cases stay
capability-gated unsupported on C++. In the parity gate, `sheet_values`
moves from `KNOWN_GAP` to `PARITY_OK`, `sheet_relational` stays `KNOWN_GAP`
(#1346, #1330), and the overall result is `OK`. Only the `sheet_values`
entry was removed from `spec/known_host_gaps.json`; every other gap entry is
unchanged.

### Sheet extraction and attachment

- `spec/error/r30-sheet-attach-not-sheet.yaml`
- `spec/error/r30-sheet-column-not-sheet.yaml`
- `spec/error/r30-sheet-duplicate.yaml`
- `spec/error/r30-sheet-long.yaml`
- `spec/error/r30-sheet-missing.yaml`
- `spec/error/r30-sheet-not-list.yaml`
- `spec/error/r30-sheet-reserved.yaml`
- `spec/error/r30-sheet-short.yaml`
- `spec/eval/r30-sheet-columns.yaml`
- `spec/eval/r30-sheet-empty-shapes.yaml`
- `spec/eval/r30-sheet-validated-report.yaml`

### Standalone List computation

- `spec/error/r30-map2-arity.yaml`
- `spec/error/r30-map2-callback-failure.yaml`
- `spec/error/r30-map2-callback-first.yaml`
- `spec/error/r30-map2-first-list.yaml`
- `spec/error/r30-map2-mismatch.yaml`
- `spec/error/r30-map2-noncallable.yaml`
- `spec/error/r30-map2-reserved.yaml`
- `spec/error/r30-map2-second-list.yaml`
- `spec/eval/r30-map2-callables.yaml`
- `spec/eval/r30-map2-closed.yaml`
- `spec/eval/r30-map2-global-alias.yaml`
- `spec/eval/r30-map2-outcomes.yaml`
- `spec/eval/r30-map2-results.yaml`
- `spec/eval/r30-map2-zip.yaml`

## Dependency check and maintainer decisions

The [remaining-work assessment](https://github.com/m0smith/genia-2026/issues/1346#issuecomment-7499584211) records the current R43/R44
findings, including existing correctness defects and incomplete evidence.
The [co-tagged metadata](https://github.com/m0smith/genia-2026/blob/main/docs/strategy/roadmap/host-parity-cotagged-cases.json)
assigns current targets over historical case IDs and baseline results.
Refresh those observations before F3 removal.

Dependencies checked: R31 Sheet parity depends on whichever template,
validation, prelude and core-library cases the `sheet_values` shared cases
actually exercise. R32 configuration snapshots depend on protected values;
outbound HTTP (R37) depends on protected values (R32) and `import`; serving
(R37) depends on annotations/`serve` (R33); R34 AI/retrieval depend on R32
protected values and the R31/R32 template rows. R44 depends on R43 where cases share prerequisites. R32 follows its own prerequisites under the revised R31 scope.

Maintainer decisions recorded on #1341 (2026-11-24):

- **D-A — approved, committed targets** ([decision](https://github.com/m0smith/genia-2026/issues/1341#issuecomment-7139205101)).
  R30 is unchanged (Python-first Sheet shaped computation). R31 carries its
  existing parity commitments plus only section-C cases the R31 pre-flight
  *demonstrates* are actual Sheet prerequisites; it is not enlarged by the 409
  `template_validation`/`format`/`core` cases. Remaining template/validation
  parity is R32; remaining format-string, core-stdlib and pattern parity is
  R33. These targets change only by a later explicit maintainer decision.
- **D-B — `read_file`/`write_file`** parity is scheduled with R32 `resource_io`.
  No new permanent exception.
- **D-C — the pipe-mode case requiring `json_compat`** is re-expressed with
  portable strict JSON in a separate test-only change that preserves the
  original pipe-mode error contract (not part of this planning PR).
- **D-D — AI/retrieval parity keeps the R34 target** as a separately gated
  workstream; it does not expand R34's performance-optimization scope.
- **D-E — #1018 stays the tracking umbrella**; split only when a release
  pre-flight needs a separately actionable issue.

Maintainer decisions recorded on [#1346](https://github.com/m0smith/genia-2026/issues/1346) (2026-11-26; contract `1d82be1b303a90462cd1da3de71f72858192b580`, design `0932542b6f67478e955aa74a7206f74836b70b67`):

- **Historical M7 — original R31 acceptance gates.** The [scope reset](https://github.com/m0smith/genia-2026/issues/1346#issuecomment-7499507910) supersedes the completion schedule. [R31-A is accepted](https://github.com/m0smith/genia-2026/issues/1346#issuecomment-7498165415) and is the full revised R31 scope. The remaining obligations are tracked in R43 and R44. Original decision follows. **R31-A**: relational operations, the C++ Sheet lane (#1330, 46 cases and its demonstrated prerequisites), C++ relational parity (new optional capability `sheet_relational`, provisional name; a temporary gap entry is added with the Python RED commit and removed within R31-A) and defect #1347. **R31-B1**: #1261, #1269, #1250. **R31-B2**: #1018 `multi_file_eval`, `prelude_autoload` partial, hidden `open_functions` partial. R31-A may be accepted independently; R31 is complete only when all three gates are accepted unless a later explicit maintainer decision revises these targets. No commitment is removed or deferred by this split.
- **F1 — `r30-sheet-reserved`.** The prerequisite is a declaration-time runtime-owned-name rejection for entry-scope `IrClosedFuncDef` (slice CPP-5 under #1330), not general annotation evaluation; #1261 moves to R31-B1. General annotation evaluation remains #1018 debt (the 20 annotation-using `doc_help` cases, R33).
- **F3 — removal condition of `default_open_functions` and `closed_functions`:** every listed case whose other required capabilities genia-cpp supports must pass. Every remaining co-tagged case is accounted under its outstanding capability, with owner, issue, target, evidence and removal condition, in [`host-parity-cotagged-cases.json`](https://github.com/m0smith/genia-2026/blob/88e8575ad4f83b77d6ad002c9aeda55dee47a47e/docs/strategy/roadmap/host-parity-cotagged-cases.json) (82 cases at the baseline).
- **F6 — protected-key evidence.** R31 protected-key and precedence observations are Python host-specific tests; the shared evidence is deferred to R32 under the `config_protected` family tracking.

## Exception register

| Surface | Kind | Authorization | Scope / reason |
|---|---|---|---|
| `json_compat` (`json_parse`/`json_stringify`/`json_pretty`/`parse_jsonl_record`) | **Permanent host-specific feature** | `docs/design/r26-cpp-data-bridge-contract.md` §5, #1024; reaffirmed in #1341 | Legacy compatibility JSON API; strict JSON (`json_strict`) is the portable surface |
| REPL prompt/banner/history, build tooling, internal representations, host-interop allowlist contents, CI vendor mechanics | Host implementation freedom (not a feature exemption) | R26 REPL contract; R16 policy | Observable portable semantics still required |

Audit result: no other historical "Python-host-only" label (shell stage,
host interop, actors, HTTP, `read_file`/`write_file`, MCP) carries an explicit
permanent-exception authorization; each is scheduled above. None is grandfathered.

## R32 lifecycle reconciliation

The historical two-case lifecycle family remains frozen. E32-1 gates the repeated-record case on `lifecycle`. YouVersion exercises configuration and protected display, so count it as supplemental evidence alongside the 38 original configuration cases. See #1393 and m0smith/genia-cpp#71.

C2 closed on 2026-12-28 (genia-cpp #99): C++ declares `lifecycle` and passes all 32 R14 eval
cases. By maintainer decision the repeated-record CLI proving case moves to C5 and stays
honestly unsupported: besides lifecycle, its program needs `@doc` annotations, a module
docstring, `split` and no-match errors. genia-cpp carries a test of the same program, with
the docstring and `@doc` lines removed and `split` replaced by a fixed lookup, whose output
matches the reference.
