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
express well enough.

## What may be native

A native built-in, or native host code, needs one of these reasons:

| Reason | Examples |
|---|---|
| **The language core** | Lexing, parsing, lowering to Core IR, evaluation, pattern matching, value representation and equality |
| **The outside world** | Files, processes, the network, the clock, terminals, environment and argv |
| **Concurrency** | Threads, cells, processes and refs, and their scheduling and locking |
| **Host-boundary safety** | Protected values and declassification, capability checks, the host interop allowlist |
| **Measured performance** | A hot path where a Genia version was measured and found too slow for a stated workload |
| **A missing language feature** | Only temporarily, with an issue that names the missing feature (below) |

Anything else belongs in the prelude. That covers public helpers, composition,
validation, formatting and policy.

## Rules

1. **New behavior starts in the prelude.** It moves native only when one of the
   reasons above applies, and the PR states which one.
2. **Prefer a thin native primitive behind a Genia wrapper** to a thick native
   built-in. The primitive does only what needs the host; the policy around it
   is Genia. A thin primitive like this is not debt (see
   `docs/analysis/python-to-genia-meaningful-migration-review.md`, rule 10).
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
7. **Size is reviewed.** Reviews ask whether new host code could be Genia. How
   host size is measured and budgeted, and whether a budget blocks CI, is still
   to be decided under genia-openclaw-team#19.

## Relationship to other rules

- `docs/host-interop/HOST_PORTING_GUIDE.md` defines what a conforming host
  provides, what must stay portable, and what may differ internally. This
  principle adds where behavior should live.
- Shared specs and shared docs still win over host-local convenience. A move
  into the prelude that would change user-visible behavior is not made.
