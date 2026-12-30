# C++ Host Roadmap

Status: **APPROVED 2026-12-20 — PLANNING ONLY — NOT AUTHORITATIVE.** `GENIA_STATE.md` remains final
authority for implemented behavior. The maintainer decided on 2026-12-20 that Python and
C++ releases are separate from now on ([#1387](https://github.com/m0smith/genia-2026/issues/1387)).
The maintainer approved the milestones and their order the same day.

## The rule

1. **A language release (R-number) ships on the Python reference host.** It is accepted when
   its shared specs pass there and every gap it leaves in C++ has an issue and is in the
   table below: in a C++ milestone, or under "Later" until it is scheduled (decision H4).
2. **C++ ships in its own milestones (C-numbers).** A milestone is done when every shared
   case listed for it passes on C++, `genia-cpp` declares its capabilities `supported`, and
   the parity gate reports `PARITY_OK`. The gate alone is not enough: it skips required
   capabilities and cannot see cases that name no capability. A case that also needs a
   capability from a later milestone, or from "Later", moves there, and the move is recorded.
3. **Neither waits for the other** unless a contract or acceptance record names the other
   explicitly.

**What does not change.** C++ still gives the same result as the reference or answers
`unsupported`. `unsupported` is never a pass. Every gap keeps an owner, an issue, evidence
and a removal condition. Only its target changes, from an R-release to a C-milestone or "Later".

## R32

R32 will be accepted on Python. The one C++ piece its contract requires (decision D10) is E32-CP,
protected values, which is done. R32's other C++ rows move to the milestones below, as does
C++ support for the data store itself.

## Milestones

In working order; C8 needs C1, C2 and one item of C4. The old target is from
[`host-parity-inventory.md`](../host-parity-inventory.md). Case counts are from that
inventory's baseline and need refreshing when a milestone starts.

| Milestone | Work | Old target | Status |
|---|---|---|---|
| **C1** | Protected values (`config_protected`, 38 cases) | R32 | **Done** (E32-CP, genia-cpp #72) |
| **C2** | Lifecycle, including child and repeated scopes, recorded failures and `lifecycle_require`; correct cells and processes (genia-cpp #82 to #86) | R32 | **Done** 2026-12-28 (genia-cpp #99: #79, #81, #100 to #104, #105). The R14 repeated-record CLI proving case moved to C5 |
| **C3** | Configuration snapshots (`configuration_environment_snapshot`, `configuration_dotenv_snapshot`), with hermetic shared cases (`docs/design/c3-configuration-snapshot-conformance.md`) | R32 | **Done** 2026-12-30 (genia-cpp #110: #111; genia-2026 #1484, #1486). Both capabilities declared; the 37 hermetic `c3-config-*` cases pass on both hosts. Run as the genia-openclaw-team#19 Phase 3 pilot, with the C++ slice by Codex. `resource_io`, `read_file` and `write_file` moved to Later on 2026-12-29 (see below) |
| **C4** | Templates and validation (199 cases), the `json_strict` partial, `flow_ext` (10), the `keep_some` raise on `err` (3 cases, genia-cpp #88; R32 D3) | R32 | Not started |
| **C5** | Core library and patterns (137), including the prelude files they need; standalone `map2` (14); format strings (73); `doc_help`; file-mode arguments; `debugger_stdio`; C++ structured-diagnostic parity ([#1280](https://github.com/m0smith/genia-2026/issues/1280)); the R14 repeated-record CLI proving case, moved from C2 (needs `@doc`, a module docstring, `split` and no-match errors) | R33 | Not started |
| **C6** | Immutable bindings, default-open and closed functions | R43 | Not started |
| **C7** | Multi-file programs, the rest of prelude autoload, remaining open functions | R44 | Not started |
| **C8** | Data store (`datastore_core`, `datastore_tabular`) | R32 | Not started; needs C1, C2 and the `keep_some` raise from C4 (genia-cpp #88) |
| **Later** | AI and retrieval; host interop; resource I/O, `read_file` and `write_file` (after R35, #1485); ZIP; processes and shell; simulation; HTTP, web helpers, web annotations (`@route`, `@cors` and similar) and `serve`; actors; test runner and MCP server | R33 to R39 | Not scheduled |

- **Annotations.** C5 includes general annotations such as `@doc`. Only the web ones wait.
- **C5 before C7.** C5's cases need some prelude files, so C5 brings those and C7 finishes
  the rest. Imports and `doc_help` cases that need C6 or C7 move there under rule 2.
- **AI and retrieval** lose their R34 target (D-D in the inventory) for C++. They stay
  separately gated.
- **`pipe_mode_record_pipeline_collect_validated_boundary_error`** is in no milestone. It
  needs a test change in this repository (D-C in the inventory).
- **`core_ir_eval` and `shared_spec_runner`** are partial until the other rows are done.

Permanent exceptions, such as `json_compat`, stay in the inventory's exception register.

## Decisions

| ID | Question | Decision (approved 2026-12-20) |
|---|---|---|
| **H1** | Is the order C2 to C8 right? | Yes. It follows the dependencies, and puts the largest block of everyday programs (C4, C5) before newer language features |
| **H2** | Should the R43 and R44 C++ rows move here too? | Yes, for the same reason as R32's. Any Python or contract work in those releases stays there |
| **H3** | Does the C++ data store need its own milestone? | Yes. R32's contract says it cannot start before protected values and lifecycle pass |
| **H4** | Can C++ work wait without a milestone? | Yes, under "Later". Each entry keeps an owner, an issue and a removal condition. The list is reviewed whenever a language release is accepted. Adding an entry needs maintainer approval |

## Later reviews (H4)

| Date | After | Result |
|---|---|---|
| 2026-12-29 | C3 scoping (maintainer decision) | `resource_io`, `read_file` and `write_file` moved from C3 to Later, to follow R35 (Portable Storage and Resource Semantics). They are Python-host-only today, and R35 replaces that model (`Store`, `Revision`, no ambient filesystem), so porting it now would be undone. The `resource_io` gap entry keeps its removal condition, gains the owner "genia-cpp port lane", and moves to area issue #1485. |
| 2026-12-26 | R33 accepted | Nothing moved into a milestone: R33 was Python-only and touched none of these areas. Each of the 11 Later gap entries in `spec/known_host_gaps.json` now records an owner (genia-cpp port lane) and points at an open area issue: [#1462](https://github.com/m0smith/genia-2026/issues/1462) AI and retrieval (6), [#1463](https://github.com/m0smith/genia-2026/issues/1463) host interop, shell stages and process execution (3), [#1464](https://github.com/m0smith/genia-2026/issues/1464) HTTP (2). Before, two pointed at closed issues (#1041, #1043) and nine at the gate's pre-flight (#1018). |

## Follow-up

Done on 2026-12-23 (R33 kickoff; the maintainer asked that R33 stay Python-focused):

- `spec/known_host_gaps.json` entries carry a `host_milestone` (a C-milestone, `Later`, or
  `Exception` for `json_compat`).
- `host-parity-cotagged-cases.json` targets and `host-parity-ungated-cases.json` family keys
  name C-milestones instead of R-releases.
- R32 and R33 planning text no longer lists C++ rows; R33 says its C++ work is C5.
- `AGENTS.md`, `docs/ai/LLM_CONTRACT.md`, `docs/process/08-roadmap-ticketing.md` and the
  pre-flight template ask for each host's target milestone instead of a target release.

Still open:

- R43 and R44 are mostly C++ work (C6, C7). The maintainer decides whether they close or
  keep only their Python and contract work.
- The accepted R32 contract still mentions the inventory's old `lifecycle|R32` family key
  (now `lifecycle|C2`). It is a historical reference; contract edits need approval.
