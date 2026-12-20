# C++ Host Roadmap

Status: **DRAFT — PLANNING ONLY — NOT AUTHORITATIVE.** `GENIA_STATE.md` remains final
authority for implemented behavior. The maintainer decided on 2026-12-20 that Python and
C++ releases are separate from now on ([#1387](https://github.com/m0smith/genia-2026/issues/1387)).
The milestones below are a proposal and need approval.

## The rule

1. **A language release (R-number) ships on the Python reference host.** It is accepted when
   its shared specs pass there and every gap it leaves in C++ has an issue and a C++
   milestone.
2. **C++ ships in its own milestones (C-numbers).** A milestone is done when `genia-cpp`
   declares its capabilities `supported` and the parity gate reports `PARITY_OK`.
3. **Neither waits for the other** unless a contract or acceptance record names the other
   explicitly.

**What does not change.** C++ still gives the same result as the reference or answers
`unsupported`. `unsupported` is never a pass. Every gap keeps an owner, an issue, evidence
and a removal condition. Only its target changes, from an R-release to a C-milestone.

## R32

R32 is accepted on Python. The one C++ piece its contract requires (decision D10) is E32-CP,
protected values, which is done. R32's other C++ rows move to the milestones below, as does
C++ support for the data store itself.

## Proposed milestones

In order of dependency. The old target is from
[`host-parity-inventory.md`](../host-parity-inventory.md). Case counts are from that
inventory's baseline and need refreshing when a milestone starts.

| Milestone | Work | Old target | Status |
|---|---|---|---|
| **C1** | Protected values (`config_protected`, 38 cases) | R32 | **Done** (E32-CP, genia-cpp #72) |
| **C2** | Lifecycle, including child and repeated scopes, recorded failures and `lifecycle_require`; correct cells and processes (genia-cpp #82 to #85) | R32 | In progress (genia-cpp #79, #81) |
| **C3** | Configuration snapshots, `resource_io`, `read_file` and `write_file` | R32 | Not started |
| **C4** | Templates and validation (199 cases), the `json_strict` partial, `flow_ext` (10) | R32 | Not started |
| **C5** | Core library and patterns (137), format strings (73), `doc_help`, file-mode arguments, `debugger_stdio` | R33 | Not started |
| **C6** | Immutable bindings, default-open and closed functions | R43 | Not started |
| **C7** | Multi-file programs, prelude autoload, remaining open functions | R44 | Not started |
| **C8** | Data store (`datastore_core`, `datastore_tabular`) | R32 | Not started; needs C1 and C2 |
| **Later** | AI and retrieval, host interop, processes and shell, HTTP, test runner, simulation | R34 to R39 | Not scheduled |

Permanent exceptions, such as `json_compat`, stay in the inventory's exception register.

## Questions for the maintainer

| ID | Question | Recommendation |
|---|---|---|
| **H1** | Is the order C2 to C8 right? | Yes. It follows the dependencies, and puts the largest block of everyday programs (C4, C5) before newer language features |
| **H2** | Should the R43 and R44 C++ rows move here too? | Yes, for the same reason as R32's. Any Python or contract work in those releases stays there |
| **H3** | Does the C++ data store need its own milestone? | Yes. R32's contract says it cannot start before protected values and lifecycle pass |

## If approved

- `spec/known_host_gaps.json` entries name a C-milestone instead of an R-release.
- [`multi-host-conformance-policy.md`](../multi-host-conformance-policy.md): a gap needs a
  target host milestone, not a target release.
- `host-parity-inventory.md` and `cpp-host-gap-burndown.md` point here for targets and stay
  as evidence.
- R32, R43 and R44 planning text stops listing C++ rows.
