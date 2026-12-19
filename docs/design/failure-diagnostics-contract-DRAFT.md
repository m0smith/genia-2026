# Failures as diagnostics: proposed contract (Draft 1)

Status: **DRAFT — DECISIONS F1 TO F3 APPROVED — NOT IMPLEMENTED**. The maintainer
approved F1, F2 and F3 on 2026-12-18. The full text is awaiting independent review.

Tracking: [#1399](https://github.com/m0smith/genia-2026/issues/1399).
Related: [#1274](https://github.com/m0smith/genia-2026/issues/1274) (structured
diagnostics, R33), [#1396](https://github.com/m0smith/genia-2026/issues/1396)
(R14 malformed outcomes), [#1018](https://github.com/m0smith/genia-2026/issues/1018)
(C++ lifecycle).

This draft describes proposed behavior only. GENIA_STATE.md remains the
authority on what is implemented.

## 1. Purpose

The maintainer's direction (2026-12-18): failures should not be lost, and error
handling should feed diagnostics rather than surface as an exception, possibly
through a Flow.

This draft applies that to R14 lifecycle scopes first, because they already
record several failures in one result and lose them in only a few places.

## 2. Decisions

| ID | Question | Decision |
|---|---|---|
| **F1** | Does a malformed `enter` or `exit` outcome still raise? | **Approved: no.** Record it as an ordinary failure in the `LifecycleResult`. This replaces the "raises" rule approved for #1396; the cleanup rules stay. |
| **F2** | Do diagnostics need a new Flow? | **Approved: no.** The result holds the record. Existing Lists and Flows are enough to stream it (section 5). |
| **F3** | What if a failure's own message cannot be read? | **Approved:** record the failure with the fixed reason `"lifecycle-failure"`, and finish the unwind. |
| **F4** | Should an interrupt run the remaining `exit` calls? | **Open**, to be decided separately. It depends on the host, and needs its own rule for an `exit` that blocks. |
| **F5** | Should a scope notice that work returned a failed inner result? | **Deferred.** See section 7. |

F1 differs from the recommendation first posted on #1399, where misuse still
raised and carried the other failures with it. Section 3 shows why recording it
is simpler and loses less.

## 3. Evidence

Run on the Python reference host at 542f6f40.

| Program | Today |
|---|---|
| Work raises `1 / 0`; a peer's `exit` returns `err("close-failed", {})` | Both failures are kept: primary `"exact division by zero"`, cleanup `["close-failed"]`. |
| Work raises `1 / 0`; a peer's `exit` returns `42` | The scope raises. The division by zero is lost. |
| `lifecycle_repeat` over `[1, 2, 3]`; element 2's `exit` returns `err("close-failed", {})` | Three results: `ok`, `error`, `ok`. |
| `lifecycle_repeat` over `[1, 2, 3]`; element 2's `exit` returns `42` | The whole call raises. All three results are lost, including element 1's, which had finished. |

R14 already keeps every failure when a peer reports it properly. Only the
raise loses them, so removing the raise needs no new result shape.

## 4. F1: a malformed outcome is a recorded failure

"Malformed" keeps its R14 meaning: neither `some(...)` nor `err(...)`, or an
`err(...)` whose context is present but is not a map.

A malformed outcome produces this `failure_value`:

```text
{
  peer: some(name),
  phase: quote(enter) | quote(exit),
  reason: "lifecycle-malformed-outcome",
  context: {cause: quote(not_outcome) | quote(context_not_map)}
}
```

- **Placement** follows the existing R14 rules for an `err` from the same peer
  and phase. A malformed `enter` is the primary failure. A malformed `exit` is
  primary only if nothing failed earlier; otherwise it is appended to
  `cleanup_failures` in exit-call order.
- **Cleanup** is unchanged from #1396: every entered peer's `exit` is attempted
  exactly once, with the same summaries.
- **The returned value is not included**, because it could be protected or
  large. For `context_not_map`, the `err`'s own reason is also left out, since
  the outcome as a whole is untrusted.
- **No host type or exception is named.**

Misuse found before any peer enters still raises: an invalid peer list, a
duplicate or reserved name, an expired handle, or a source of the wrong kind.
No work has run in that scope and no earlier failure exists there to lose.

### Worked example

```genia
bad = {name: quote(b), enter: (s) -> some(1), exit: (s, r) -> 42}
lifecycle_scope([bad], (t) -> 1 / 0)
```

Today this raises `lifecycle exit for peer 'b' must return some(...) or
err(...)`. Proposed:

```text
{
  status: error, state: failed, scope: root,
  phase: work, peer: none("lifecycle-no-peer"),
  result: none("lifecycle-no-result"),
  primary_failure: {
    peer: none("lifecycle-no-peer"), phase: work,
    reason: "exact division by zero", context: {}
  },
  cleanup_failures: [{
    peer: some(b), phase: exit,
    reason: "lifecycle-malformed-outcome", context: {cause: not_outcome}
  }]
}
```

### Cost

A bug in a peer no longer stops the program by itself. A program that ignores
`status` will not notice it. That is already true of every other lifecycle
failure, so this makes the rule uniform, but it does remove a loud signal.

## 5. F2: where a Flow fits

A Genia Flow is lazy and single-use. If diagnostics lived only in a Flow, they
would vanish when nobody read it. So the result is the record, and a Flow is
one way to read it:

- `primary_failure` and `cleanup_failures` are ordinary data and can be read any
  number of times.
- `cleanup_failures` is a List, which existing pipeline stages accept.
- `lifecycle_repeat` over a Flow already returns a Flow of results. Once F1
  holds, each element's failures travel in its own result, and one bad element
  no longer ends the stream. That is the diagnostics Flow.

No unbounded buffer is introduced. A scope records at most one primary failure
and one cleanup failure per entered peer.

## 6. F3: recording a failure cannot lose it

When a raised failure is recorded, R14 reads its message. If reading the
message itself fails, the host uses the reason `"lifecycle-failure"`, which it
already uses for an empty message, with an empty context. The unwind continues.

## 7. Left for later

- **Failed inner results (F5).** If work returns an inner scope's failed result
  as its value, the outer scope reports `ok`. R14 says `result` is never
  inspected, so changing this would give one map shape a special meaning. A
  separate, explicit way to propagate it would be safer.
- **Richer failures.** Stable codes, source locations and causes belong to
  #1274. This draft keeps `failure_value` unchanged so that work can extend it
  once.
- **DataStore failures.** R32 deliberately drops provider messages (S3).
  Recording that detail was withheld would amend the R32 contract.
- **Raises outside lifecycle scopes,** including pipeline stages, where one
  failing element ends the pipeline.

## 8. Security

R10 protection and R32 S3 are unchanged. The new failure carries only the peer
name, the phase and two fixed identifiers. It never carries the malformed value.

## 9. Compatibility and evidence

- **Changed:** programs that relied on a malformed outcome raising. The four
  `r14-malformed-*` shared cases and the #1396 unit tests need new expected
  results; their cleanup expectations stay.
- **Unchanged:** well-formed outcomes, the `LifecycleResult` and `failure_value`
  shapes, and misuse found before any peer enters.
- **C++:** it has no lifecycle support yet, so nothing regresses. The targets
  listed on #1018 would be updated.
- **Documents:** the R14 "Malformed outcomes" amendment, GENIA_RULES section 26
  and GENIA_STATE section 9.8.

Failing tests come first, and should cover:

1. the worked example;
2. a malformed `enter` after an entered peer;
3. a malformed `exit` after successful work, where it becomes primary and
   `result` keeps the work value;
4. `lifecycle_repeat` over a List and over a Flow, with one malformed element;
5. both causes;
6. an unreadable failure message (host test);
7. a protected value returned as a malformed outcome, which must not appear.

## 10. Non-goals

- Changing Outcome propagation, pipelines or `collect_validated`.
- Automatic conversion of raises outside lifecycle scopes.
- A new diagnostic type, Flow type or reporting sink.
