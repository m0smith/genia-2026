# Smallest Host Principle

Status: Architecture principle. Maintainer decision, 2026-12-28
([genia-openclaw-team#19](https://github.com/m0smith/genia-openclaw-team/issues/19)).
It governs where new and existing behavior is implemented. It does not change
any implemented Genia behavior. `GENIA_STATE.md` remains final authority for
what Genia does, and the shared specs remain the test of it.

## The principle

**Every host is as small as it can be.** Anything that can be expressed well in
Genia is written in Genia, in the shared prelude, so that every host runs the
same code. A host implements natively only what Genia cannot express, or cannot
express well enough. This applies to every host, including the Python reference
host.

It builds on the governing rule of
`docs/analysis/python-to-genia-meaningful-migration-review.md`: Genia owns
portable policy, composition, validation, transformation, orchestration,
comparison, aggregation and reporting; hosts own privileged capabilities,
bootstrap, OS integration, external-protocol adapters and the machinery
required to implement Genia itself.

**Scope.** The principle covers each host's runtime: its interpreter or compiler,
its built-ins and its protocol adapter. It does not cover development tooling
under `tools/`. In particular, the independent Python oracle that checks Genia
tools is deliberate duplication (migration review, guardrail 6). Moving policy under
`tools/` into Genia is governed by the migration review, not by this principle.

## What may be native

A native built-in, or native host code, needs one of these reasons:

| Reason | Examples |
|---|---|
| **The language core** | Lexing, parsing, lowering to Core IR, evaluation, pattern matching, value representation and equality |
| **The outside world** | Files, processes, the network, the clock, terminals, environment and argv |
| **Concurrency** | Threads, cells, processes and refs, and their scheduling and locking |
| **Host-boundary safety** | Protected values and declassification, capability checks, the host interop allowlist |
| **The host edge** | Bootstrap and prelude loading, CLI entry and mode dispatch, exit status, the REPL loop, external-protocol adapters (the spec-runner adapter, MCP, Jupyter, debugger transport), turning host exceptions into Genia errors, and diagnostics reporting that must work when evaluation fails |
| **Measured performance** | A hot path where a Genia version was measured and found too slow for a stated workload |
| **A missing language feature** | Only temporarily, with an issue that names the missing feature (below) |

Anything else belongs in the prelude: public helpers and the policy,
composition, validation, transformation and formatting of ordinary values
above the host edge.

**"Expressed well" has a test.** A Genia version expresses the behavior well
when it keeps diagnostics at least as good (migration review, guardrail 2),
needs no one-off host API added only to make the move (guardrail 1), and does
not recreate a parser in Genia (guardrail 9).

## Rules

1. **New behavior starts in the prelude.** It moves native only when one of the
   reasons above applies, and the PR states which one.
2. **Prefer a thin native primitive behind a Genia wrapper** to a thick native
   built-in. The primitive does only what needs the host; the policy around it
   is Genia. A thin primitive like this is not debt (see
   `docs/analysis/python-to-genia-meaningful-migration-review.md`, guardrail 10).
3. **Performance needs a measurement, not an expectation.** A performance reason
   names the workload and the measured numbers.
4. **A missing feature is a design signal.** When a built-in is native only
   because Genia lacks something, such as a construct, a library function or a
   performance property, open an issue for the missing feature and link it
   from the code. Fixing the language is preferred to keeping the workaround.
5. **Moving a built-in into the prelude must not change behavior.** Every host
   must keep giving the same observable results, including error text and
   diagnostics, as shown by shared cases passing on every host that supports
   them. If a shared case does not exist yet, add one before the move (test
   first).
6. **Hosts do not duplicate prelude logic.** A host does not reimplement a
   prelude function natively unless one of the reasons above applies.
7. **Size is reviewed, but lines are not the goal.** Reviews ask whether new
   host code could be Genia. A move is justified by the shared code and policy
   it gives to Genia, never by the host lines it removes (migration review,
   governing rule and guardrail 10). Line counts are context, not progress.
   Whether a budget ever blocks CI is still open under genia-openclaw-team#19.

## Measuring host size

`tools/host_size` measures the Python host (`src/genia/**/*.py`), the shared
prelude (every `*.genia` file under `src/genia/std/prelude/`) and the C++ host (genia-cpp `src/`)
straight from git refs, with lines counted like `wc -l`. Its first measurement
is committed as `docs/architecture/host-size-baseline.json`, which records each
commit and the script version.

The `Host size` workflow reports each PR's change in its job summary. It
measures the PR's head against its merge-base with `main`, so commits that
landed on `main` later are not counted. It reads the baseline from that base
commit, and it flags any PR that changes the baseline, the tool or the
workflow, since the PR's own copies of those run in the job. It is report-only: it never fails a PR
except on a tool error. By maintainer decision (2026-12-28, issue #1471):

- **A PR that grows the Python or C++ host states its reason** on one line of
  the PR body, for example `Host growth: outside world, file handles for #1234`.
  The reason comes from the list above. Without it, or with a line that says
  `none`, the job adds a warning.
- **The Python baseline is a ceiling.** Passing it warns even with a reason.
  A PR that leaves Python above a ceiling that `main` had already passed, without
  growing it, gets a note instead.
- **C++ may grow with a reason,** because it still has shared cases to pass.
  Its lines per passing shared case is reported as context, never as a budget.
- **Prelude growth is informational.** Growing the prelude is how behaviour
  leaves the hosts.

A holistic evaluation of bloat is a later, separate project.

## Relationship to other rules

- `docs/host-interop/HOST_PORTING_GUIDE.md` defines what a conforming host
  provides, what must stay portable, and what may differ internally. This
  principle adds where behavior should live.
- Shared specs and shared docs still win over host-local convenience. A move
  into the prelude that would change user-visible behavior is not made as part
  of the move; any behavior change goes through the normal contract gates.
