# Host Capability Matrix

Status legend:

- `Implemented` = working in this repo today
- `Python-host-only` = working only in the Python reference host today and not part of the shared portability contract
- `Scaffolded` = docs/placeholder layout exists, but no host implementation yet
- `Planned` = intended future work only

Python is the full-language reference host. C++ is the bounded R27 production
host; all other hosts below are placeholders for planned work.
`hosts/python/` is also a placeholder directory for the future monorepo layout; the live Python implementation remains in `src/genia/`.

For the formal per-capability contract (name, Genia surface, input/output shapes, normalized error behavior, and portability status), see `capabilities.md`.
For the three-dimensional architecture classification, see
`../architecture/host-capability-taxonomy.md`. External direct process
execution (`execution.process`) is now implemented in the Python
reference host (row below) and registered as `execution_process` in
`spec/manifest.json`; its architecture boundary is recorded in
`../architecture/external-process-execution.md`, its approved contract is
`../design/execution-process-contract.md`, and its implementation design
is `../design/execution-process-design.md`. It has a **portable semantic
contract**, but its R16 `supported` self-declaration is not yet exercised
by any shared-spec case — see `capabilities.md`'s `execution.process`
entry for the runtime-implementation-vs-conformance-evidence distinction.

Browser playground adapter note:

- documentation scaffold exists under `docs/browser/`
- this is not an implemented browser runtime host capability yet
- `spec/manifest.json` records no implemented browser runtime adapter hosts in this phase
- browser execution is planned to use the Python reference host on a backend service before any browser-native host exists

| Capability | Python | Node.js | Java | Rust | Go | C++ | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| parser | Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Implemented (R24 floor + Model B Slice A) | Python parser/lowering live in `src/genia/interpreter.py`; C++ also parses/lowers the bounded Model B Slice A syntax |
| AST lowering | Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Implemented (R24 floor + Model B Slice A) | Both lower through the portable Core IR boundary; C++ validates the new Slice A carriers |
| minimal portable Core IR contract | Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Implemented (R24 floor + Model B Slice A) | Frozen in `docs/architecture/core-ir-portability.md`; C++ supports the new Slice A carriers, not their execution |
| Core IR eval | Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Partial (R24 floor) | Python remains the full semantic reference host |
| CLI file mode | Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Implemented | `genia path/to/file.genia` |
| `-c` | Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Implemented | command mode |
| `-p` | Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Implemented | pipe mode; C++ (R27 E27-2) passes the 16 `requires: [cli_pipe_mode]` shared cases, with no trailing script arguments and no config/model/Template/`json_compat` pipelines |
| REPL | Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Implemented | portable `repl` contract in `../design/r26-cpp-repl-contract.md`; C++ implements the scripted-session observations, including complete semicolon-separated submissions without implicit main dispatch, and declares `repl` supported; interactive terminal mechanics remain host-local |
| Sheet values / `sheet_values` | Implemented (Experimental) | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Implemented (Experimental) | Immutable Sheets, pure eager `sheet_records/1`, `column/2` and `with_column/3` are implemented on the Python reference host. C++ (R31 CPP-6, #1330) declares `sheet_values` supported and passes all 46 shared cases that require it (44 `[sheet_values]`, 2 `[flow_phase_1, sheet_values]`, including 11 R30 cases) through normal capability selection; no C++ gap entry remains. See the [R29 release record](../releases/R29.md) and [R31 release record](../releases/R31.md). Sheet record conversion loses schema at zero rows. Sheet stays non-Seq, with no implicit Flow conversion. |
| Relational Sheets / `sheet_relational` | Implemented (Experimental) | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Implemented (Experimental) | Python and C++ pass the 40 cases for `sort_rows/2` and `inner_join/4`, including the validated report. All 40 require both Sheet capabilities. F6 places protected-key evidence on the Python host until R32. [R31 release evidence](../releases/R31.md#c-relational-sheets-cpp-7) |
| Flow phase 1 | Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Implemented | lazy pull-based single-use Flow; C++ (R27 E27-1, E27-5) passes the 37 `requires: [flow_phase_1]` shared cases; `tee`/`merge`/`zip`, `rules`/`refine`, list-form `scan` and Flow display are not implemented in C++ |
| configuration environment snapshot | Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Implemented (Experimental) | Python snapshots `os.environ` only during explicit immutable provider construction; portable hosts may report capability unavailable; E13-7 verifies public portability wording; C++ (R32 E32-CP) snapshots the process environment the same way and answers `unsupported` for a snapshot containing malformed UTF-8; hermetic shared cases use the C3 `config_snapshot` fixture (`spec/eval/c3-config-*.yaml`, `../design/c3-configuration-snapshot-conformance.md`); C++ declares it supported since genia-cpp #111 (C3) and passes all of them |
| configuration `.env` snapshot | Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Implemented (Experimental) | Python reads bytes from one exact explicit path once during provider construction; portable hosts may report capability unavailable; E13-7 verifies public portability wording; C++ (R32 E32-CP) reads the exact path once and rejects malformed UTF-8 as `config-source-invalid`, as Python does; hermetic shared cases use the C3 `config_snapshot` fixture (`spec/eval/c3-config-*.yaml`, `../design/c3-configuration-snapshot-conformance.md`); C++ declares it supported since genia-cpp #111 (C3) and passes all of them |
| deterministic model fixture | Python-host-only | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Offline E11-1/E11-4 fixture injected only for explicitly selected shared eval/error/Flow/CLI spec and test environments; E11-7 verifies its public runnable examples; no real provider or ambient binding |
| Gemini model REST adapter | Python-host-only | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | E11-3 explicit host factory; direct standard-library unary REST, one attempt, fake transport in automated tests, no ambient binding or general HTTP API |
| deterministic embedding fixture | Python-host-only | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Offline E12-2 fixture explicitly injected only by Python tests; exact chunk/query identity, one attempt, no network adapter or ambient binding |
| deterministic indexing fixture / opaque handle | Python-host-only | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Offline E12-3 fixture; explicit injection, one attempt, private compatibility/corpus state, opaque non-serializable handle, no public vector-store API |
| deterministic paired retrieval fixture | Python-host-only | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Offline E12-4 fixture paired with indexing; explicit query embedding, identity/space/dimension checks, exact indexed provenance, no hidden embedding or networking |
| deterministic reranking fixture | Python-host-only | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Offline E12-5 fixture; empty zero-attempt path, duplicate-aware evidence/provenance preservation, finite reranker-native scores, no normalization or networking |
| HTTP serving | Python-host-only | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | synchronous blocking HTTP bridge with exact-path routing, response-header composition, CORS preflight, and request/response maps |
| HTTP outbound transport | Python-host-only | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | R14 E14-6 private capability, no Genia surface; one synchronous `urllib.request` attempt, no redirects/retries, closed timeout/connect/tls/dns/other failure kind; consumed internally by `web.http_send` (E14-7) and, through it, `web.send_annotated` (E14-9) |
| refs | Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Implemented | Portable R25 contract; Python and C++ pass shared evidence |
| cell primitives | Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Implemented | Portable R25 `cell_primitives` contract; Python and C++ pass shared evidence |
| process primitives | Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Implemented | Portable local R25 contract; Python and C++ pass shared evidence; not Actor or external `execution.process` |
| bytes/UTF-8 | Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Implemented | Bytes value + `utf8_encode`/`utf8_decode`; portable `bytes_utf8` contract in `../design/r26-cpp-data-bridge-contract.md`; C++ (R26-2) implements `utf8_decode` for well-formed input and `<bytes N>` display alongside R24 E24-3's Bytes value + `utf8_encode`, declares `bytes_utf8` supported, and passes the shared evidence |
| JSON (strict) | Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Implemented | `json_decode`/`json_encode`; portable `json_strict` contract in `../design/r26-cpp-data-bridge-contract.md`; C++ (R26-2) widens R24 E24-7's scalar-numeric slice to the full grammar (objects, arrays, strings/Unicode, booleans, null, nesting/duplicate-key limits, deterministic sorted-key/indented encode layout), declares `json_strict` supported, and passes the shared evidence |
| JSON (compatibility) | Python-host-only | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | `json_parse`/`json_stringify`/`json_pretty`/`parse_jsonl_record`; decided not portable in `../design/r26-cpp-data-bridge-contract.md` section 5 |
| resource-io | Python-host-only | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | `fs` backend only; `import resource as res`; ResourceRef `{uri, backend}` pattern |
| allowlisted host interop | Python-host-only | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | current Python host exposes only `python` / `python.json` with explicit conversion rules |
| debugger stdio | Python-host-only | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Python debug adapter mode documented today |
| prelude autoload | Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Partial (bounded R24 prelude) | public stdlib surface is prelude-centered |
| doc/help support | Python-host-only | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | `help()` / `help("name")` in Python host |
| shared spec runner support | Partial | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Partial | generic runner evidence covers the declared R24 floor; pinned totals are in `docs/releases/R24.md` |
| shell pipeline stage `$(...)` | Python-host-only | N/A | N/A | N/A | N/A | N/A | Python-host-only; not part of portable Core IR |
| external process execution `execution.process` | Python-host-only | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Portable semantic contract (`docs/design/execution-process-contract.md`), implemented only by the Python reference host today. Registered as `execution_process` in `spec/manifest.json`'s `optional_capabilities` (self-declared `supported` by the Python protocol adapter, matching `shell_stage`/`debugger_stdio`'s existing name-only registration precedent); no shared-spec case requires it yet, since no host-neutral capability-provisioning fixture mechanism exists — see `docs/host-interop/capabilities.md`'s entry for the runtime-implementation-vs-conformance-evidence distinction. Distinct from `$(...)`: structured argv, no shell, no `PATH` search. See `GENIA_STATE.md` section 9.40. |
| open functions (R20) | Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Implemented (local only) | C++ supports the R24 local grouped/repeated evidence; cross-module contribution remains gated by unsupported `multi_file_eval`; the host has no tail-call optimization (call-depth limit 300), so deep mutual-tail-call cases report unsupported; a grouped open clause that freely captures a header name (contract section 3.3) is refused as unsupported, not diagnosed |
| multi-file eval fixture (R16/#836) | Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Optional protocol-v1 `eval.input.modules` transport, advertised as `multi_file_eval`; independent of `open_functions`, and never sent to a host that does not claim it supported |
| JSON diagnostics `diagnostics_json` (R33) | Implemented (Experimental) | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | `--error-format=json` `genia.diagnostic.v1` records and diagnostic codes on the parse protocol (`GENIA_STATE.md` structured CLI diagnostics); C++ does not declare it: documented known gap (#1280, host milestone C5) |
| diagnostic locations `diagnostic_locations` (R33) | Implemented (Experimental) | Not Implemented | Not Implemented | Not Implemented | Not Implemented | Not Implemented | runtime error codes, spans and the human `-->` location line; C++ does not declare it: documented known gap (#1280, host milestone C5) |

### C++ integration source revision

The host-parity and Docker development-environment workflows select
`0af53b54082a670358d8cd1fae68fef57b3ad6a4` (genia-cpp #111 merge). Against this
repository's spec it passes 604 shared cases, fails 0 and reports 913 unsupported
(1517 in all). It declares `configuration_environment_snapshot` and
`configuration_dotenv_snapshot` supported, which completes C3 (genia-cpp #110): all 37
hermetic `c3-config-*` cases pass. The previous pin,
`fa3d2e0b25fc16c23ef3b9e59d7425f2fee408a6` (genia-cpp #105 merge), declared R14
`lifecycle` supported, which completed C2 (genia-cpp #99): child and repeated scopes,
recorded failures and `lifecycle_require`. The R14 repeated-record CLI proving case stays
unsupported until C5, because its program also needs `@doc`, a module docstring, `split`
and no-match errors. Before that, the pin was
`623cb923f77b3a7267ca6cc39243f8a0b720f59c` (genia-cpp #98 merge), added the six portable
failure-text cases (genia-cpp #85). Since #76 that pin added genia-cpp #77 to #98: root lifecycle
scopes (#79), host-backed built-ins (#81), `keep_some` (#89) and Cell/Process repairs. The
previous pin, `8ac25c0354507e9f9dc7d7d437635a3e329109cc` (genia-cpp #76 merge), contains R32 E32-CP
(genia-cpp #72), which adds configuration and protected values and passes the
38 `config_protected` and four R31 F6 shared cases. It also adds unary `!` and
stops expressions continuing across a newline next to a binary operator other
than `|>` (genia-cpp #75 and #76). Both Sheet capabilities are supported. The C++ adapter
declares authority revision `974e2dc6f6e03654b7fb31be96182fc2cad528c7`.
The runner classifies a checkout at that revision as `current` and a
descendant as `resolvable_ancestor`.

The pinned adapter retains the [#1347](https://github.com/m0smith/genia-2026/issues/1347)
ordinary-call `none(...)` behavior, including the local unguarded fixed-arity
`none(reason)` declaration subset. The ten shared cases cover propagation,
none-aware dispatch, pipeline input, raw argument delivery and ordinary Err
handling. `default_open_functions` remains a tracked gap.
[R31 release evidence](../releases/R31.md#c-relational-sheets-cpp-7)

#### Historical Slice A evidence

The catalogue update builds on the Model B Slice A parser/lowering revision
`0a119f67d92cb08c2feaf975610722a2fa7555c8`
(reviewed PR head `0502d436286c110b19ebbeb796f07ed4119fb06f`). It builds on the reviewed
[genia-cpp #60](https://github.com/m0smith/genia-cpp/pull/60) guard/capture follow-up
(merge `fef41e58dcd3b80aaedcac98c92943fcfbfd1945`, source
`1f33886606fc94dadab679ed56182a15ca503a4b`), which includes the earlier #59/#58 work.
The historical Slice A tree parses, lowers and validates Slice A carriers, executes none
of them, and accepts annotations only on those carriers. It preserves the earlier
Cell/Process quiescence correction, function/REPL repairs and parser-depth safety.
No Model B execution capability is declared.

That Slice A source declares contract revision
`d005c89f852ee2d27682dade272eabfd158adf12`. At that revision, 41 of 43
`model-b-a-*` cases PASS; two eval cases remain UNSUPPORTED because they require
the separate, unimplemented `nil` literal. The full shared corpus is 1,146 total /
335 PASS / 0 FAIL / 811 UNSUPPORTED. CTest is 9/9 PASS; exact reviewed-head
hosted CI and code-documentation workflows both completed SUCCESS. These are
syntax/IR-projection results only. Unsupported is not PASS, and no C++ Model B
execution parity is claimed.

Owner: m0smith integration owner and C++ implementer, tracked in
[genia-cpp #50](https://github.com/m0smith/genia-cpp/issues/50) under #1250.
The parser/lowering boundary was met at merged revision `0a119f67d92cb08c2feaf975610722a2fa7555c8`. The pinned adapter still lacks immutable-binding execution, general default-open
dispatch, closed publication and ordinary cross-module linking. Python implements explicit ordinary
linking; closed publication executes on Python only (Experimental
`closed_functions`); C++ declares it `unsupported`, a listed known gap.

### Model B declarations: parser/lowering, immutable-binding and default-open boundary

Python-private E2.2 guarded provisional slots and name reservations have host-local
tests only; they activate no closed source execution or publication and add no
capability or cross-host claim.

Python D1 completion captures private detached ordinary clauses/provenance and
three independent B1 metadata observations before atomic cache publication.
Re-exports reuse exact original completion associations; escaped values without
one remain normal exports. Python D2 source `extend`/`use` selects frozen ordinary
views via existing capabilities, with cross-unit validation and checked publication.
Ordinary doc/meta/help use independent frozen channels; explicit-R20 reflection
stays unchanged. C++ gaps remain; private Python tests do not prove parity.

Python parses and lowers `=:` declarations, atomic closed groups and ordinary
pattern/guard headers using `IrImmutableBind`, `IrClosedFuncDef` and
`IrPatternFuncDef`. Python evaluation executes `IrImmutableBind` (optional
capability `immutable_bindings`, shared evidence `spec/*/model-b-b-*`) and
`IrPatternFuncDef` as default-open ordinary function clauses (optional capability
`default_open_functions`, shared evidence `spec/*/model-b-c-*`, which the in-process
runner executes against the Python reference host), and evaluates `IrClosedFuncDef`
groups (Experimental, optional capability `closed_functions`, shared evidence
`spec/*/model-b-closed-*` plus the transitioned `model-b-c-stage-closed-rejected`). The Python
protocol adapter advertises `default_open_functions` and `closed_functions` as `supported`; the 143
`model-b-c-*` cases (52 existing-behavior guards plus 91 gated cases) and the 64
`model-b-closed-*` cases pass through that adapter, and the 18 Python-host-only
fixture/debug cases remain the only `unsupported` results of the external Python run.
C++ does not claim `immutable_bindings`, `default_open_functions` or `closed_functions`: each is a listed
gap in `spec/known_host_gaps.json` (tracking `genia-2026#1261`, `genia-2026#1269` and
`genia-2026#1250`; parser/lowering owned by genia-cpp #50). Every `closed_functions`
case is `unsupported` there, never PASS; no C++ parity is claimed.

Python details (`GENIA_STATE.md` section 3 is authoritative): diagnostics are
`Cannot assign to immutable binding: x`, `Cannot rebind immutable binding: x` and
`Cannot declare immutable binding x: name is already bound in this scope` /
`name is reserved by the runtime`. Import, `open` and `use` targets are checked
before loading or linking. Direct route/server/CORS discovery rejects closed and
pattern carriers and a `=:` annotated `@route`/`@server`/`@cors`; an ordinary `=:`
is a plain statement there. Earlier statements' effects stand before a
rejected declaration.

The historical C++ Slice A baseline (genia-cpp #50, declared contract
`d005c89f852ee2d27682dade272eabfd158adf12`) parses and lowers the Slice A carriers.
That includes `IrImmutableBind`, `IrClosedFuncDef`, `IrPatternFuncDef`, prefix
annotations on those carriers, and `IrPatErr`/`IrPatNamed` in every position, with
`IrPatSome.context` serialized only in headers. It reports the contract SyntaxErrors.
Of the 43 `model-b-a-*` cases, 41 PASS and 2 are UNSUPPORTED. Those two are eval
cases that contain no Model B syntax and need the unimplemented `nil` literal. The
full shared suite gives 1146 total / 335 PASS / 0 FAIL / 811 UNSUPPORTED.
At that baseline, evaluation refused every Model B carrier.
`spec/known_host_gaps.json` admits only optional-capability gaps, and an
`unsupported` response remains an unmet obligation, not a passing diagnostic.

Owner: m0smith integration owner and C++ implementer, tracked in
[genia-cpp #50](https://github.com/m0smith/genia-cpp/issues/50) under #1250.
The pinned adapter retains that parser/lowering boundary and executes the local
absence-pattern subset described above. General default-open dispatch and
ordinary cross-module linking remain unsupported on C++. Python implements
explicit ordinary linking. Closed publication executes on Python only (Experimental
`closed_functions`); C++ declares it `unsupported`, a listed known gap.

### Standalone core library gap

Experimental `map2/3` is implemented on the Python reference host. The pinned
C++ adapter reports all 14 standalone shared cases as unsupported, including
the unshadowed alias.
The core-library lane tracks C++ delivery for R33 under #1018.

## R32 acquisition

Python supports R14 `lifecycle` and, from E32-7, `datastore_core`. E32-9 adds Python `datastore_tabular` support. The Python protocol adapter runs the core and tabular cases with the isolated fixture. The [SQLite proof](https://github.com/m0smith/genia-2026/blob/main/tests/unit/test_datastore_sqlite_e32_9.py) exercises real connections separately. C++ reports both DataStore capabilities as unsupported. C++ configuration (R32 E32-CP), lifecycle (C2, genia-cpp #99) and configuration snapshot (C3, genia-cpp #111) parity are in place; C++ DataStore work is C8.
