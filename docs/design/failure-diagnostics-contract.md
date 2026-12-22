# Failures as diagnostics: contract

Status: **ACCEPTED 2026-12-19 — implemented on the Python reference**. The maintainer approved decisions
F1, F2, F3, F5 and F6, confirmed that F6 replaces R14's rule for raised failures
(section 6, "What F6 replaces"), and accepted this contract after an independent review
returned PASS. F4 was later decided in [its own proposal](interrupted-cleanup-DRAFT.md) (I1 to I11 approved 2026-12-19 and 2026-12-20, not yet implemented). The questions in section 7 remain open.

Tracking: [#1399](https://github.com/m0smith/genia-2026/issues/1399).
Related: [#1274](https://github.com/m0smith/genia-2026/issues/1274) (structured
diagnostics, R33), [#1396](https://github.com/m0smith/genia-2026/issues/1396)
(R14 malformed outcomes), [#1018](https://github.com/m0smith/genia-2026/issues/1018)
(C++ lifecycle).

GENIA_STATE.md remains the authority on what is implemented. "Today" below means before
this contract.

## 1. Purpose

The maintainer's direction (2026-12-18): failures should not be lost, and error
handling should feed diagnostics rather than surface as an exception, possibly
through a Flow.

This contract applies that to R14 lifecycle scopes first, because they already
record several failures in one result and lose them in only a few places.

## 2. Decisions

| ID | Question | Decision |
|---|---|---|
| **F1** | Does a malformed `enter` or `exit` outcome still raise? | **Approved: no.** Record it as an ordinary failure in the `LifecycleResult`. This replaces the "raises" rule approved for #1396; the cleanup rules stay. |
| **F2** | Do diagnostics need a new Flow? | **Approved: no.** The result holds the record. Existing Lists and Flows are enough to stream it (section 5). |
| **F3** | What if a failure's own message cannot be read? | **Approved:** record the failure with the fixed reason `"lifecycle-failure"`, and finish the unwind. |
| **F4** | Should an interrupt run the remaining `exit` calls? | **Decided separately** in [the stop-request proposal](interrupted-cleanup-DRAFT.md): decisions I1 to I11 approved on 2026-12-19 and 2026-12-20, **not yet implemented**. |
| **F5** | How does a nested scope's failure reach the enclosing scope? | **Approved:** through an explicit helper, `lifecycle_require` ([rules](nested-failure-helper-DRAFT.md)), implemented on the Python reference. Nothing is propagated automatically. |
| **F6** | What is the `reason` of a raised failure? | **Approved:** the raise's message as it reaches the scope's callback (section 6). Unless a pipeline stage outside the scope adds text, that is what the uncaught raise prints, without `Error: `. This is today's behavior on the reference, and it replaces a different rule in R14 (section 6). |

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
`err(...)` whose context is present but is not a map. Only an omitted context is
absent, so `err("e", none("x"))` is malformed, as it is today.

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
- **Summaries.** Until a failure is recorded, each `exit` receives `{status:
  quote(ok), phase: quote(work), peer: none("lifecycle-no-peer")}`. Afterwards it
  receives `quote(error)` with the primary failure's `phase` and `peer`. Cleanup
  failures never change it.
- **Field order** in every map is the order shown in this document and in R14.
- **The returned value is not included**, because it could be protected or
  large. For `context_not_map`, the `err`'s own reason is also left out, since
  the outcome as a whole is untrusted.
- **No host type or exception is named.**

### Misuse that still raises

F1 covers only the value an `enter` or `exit` returns. Other misuse still raises:

- **Invalid peers** raise when a scope starts, before any peer in it enters.
  `lifecycle_repeat` checks them for each element, so an empty source does not raise.
- **An expired or invalid handle,** and a source of the wrong kind, raise where
  they are used.
- **A raise inside an enclosing callback is recorded by that scope,** as today.
  For example, `lifecycle_child` misuse inside work is the parent's work failure.
- **A raise from the Flow source itself** belongs to no element and still ends
  the stream.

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

**A bug in a peer no longer stops the program by itself.** A program that ignores
`status` will not notice it, as with every other lifecycle failure today.

**An enclosing scope no longer fails by itself.** Today a malformed outcome in a
nested scope raises into the outer work, so the outer scope fails. Under F1 the
nested scope returns a failed result, and the outer scope succeeds if work returns
normally. With an outer peer `tx` whose `exit` records its summary:

| Nested peer's `enter` returns | Outer `status` | `tx` exit summary |
|---|---|---|
| `42`, today | `error` | `error`, `work` |
| `err("x", {})`, today; and `42` under F1 | `ok` | `ok`, `work` |

An outer peer that commits on `ok` and rolls back on `error` therefore rolls back
today and would commit under F1. This is already the rule for a proper `err`, and
R32 T4 says a transaction commits when work returns normally. F1 extends it to
malformed outcomes. To fail the outer scope, work calls the F5 helper,
`lifecycle_require`.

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

## 6. Raised failures

### Which raises are recorded

A raise from `enter`, work or `exit` is recorded, as the reference does today:

- **`enter`:** the primary failure. That peer is not entered, later peers and work
  are skipped, and entered peers unwind.
- **Work:** the primary failure.
- **`exit`:** treated like an `err` from that `exit`. The remaining exits still run.

This contract does not change **what** the reference records. It records every
ordinary host exception, including running out of recursion depth and internal
faults. Portable tests cover only raises the language defines. Another host must not
present an operation it does not support as a failure; it reports the program as
unsupported. Interrupts are F4.

Only raises **during** the callback are recorded. If work returns a Flow that nobody
has pulled, the scope succeeds, and a later raise belongs to whoever pulls it.

### F6: the reason text

The `reason` is the raise's message **when it reaches the scope's callback**. The
`context` is an empty map. This holds for `enter`, work and `exit`, even if the host
exception carries its own reason or context.

- Text added by a pipeline stage **inside** the callback is part of the reason.
- A stage **outside** the scope adds nothing, because the raise never reaches it.
- Except where F3 supplies the fixed reason, and with no stage outside the scope, the
  reason equals what command or file mode
  prints for the same raise, without `Error: ` and the final newline.

| Program, with `f` dividing by zero | `reason` |
|---|---|
| Work runs `5 \|> f` | `pipeline stage 1 failed in Value mode at f [<command>:2]: stage received int; exact division by zero` |
| A stage runs a scope whose work is `1 / 0` | `exact division by zero` |

Stage text includes the source name, so portable tests must fix it. A host that
cannot produce the same text must report the program as unsupported.

Some messages name a host type today, such as `received int`. This rule keeps them;
changing them belongs to #1274.

### What F6 replaces

R14's work phase says a raise is normalized "the same way R8 normalizes lifecycle
exceptions (`reason`/`context` from the exception when it supplies them, otherwise a
non-sensitive default)". The R8 reference code records the exception's message, so the
two halves of that sentence disagree. The R14 reference records the message and an
empty context. F6 replaces the whole sentence.

The parenthetical and F6 differ in what they reveal. Read literally, the parenthetical
would record only a fixed default for `1 / 0`, which loses the diagnostic. Under F6 it records `exact division by
zero`, but an unmatched call also records its unprotected arguments. F6 chooses the
diagnostic. Section 8 states the risk, and protected values stay protected.

### The one exception to F6

The failure raised by `lifecycle_require` is recorded with the inner failures in its
context (decision N2). Every other raise has an empty context.

### F3: recording a failure cannot lose it

The host obtains the reason once. If that fails, or the text is empty, the reason
is `"lifecycle-failure"`. Any other text is kept unchanged, including spaces and
newlines. Recording one failure never replaces another, and never stops the unwind.

## 7. Left for later

- **Nested failures (F5).** If work returns an inner scope's failed result
  as its value, the outer scope reports `ok`. R14 says `result` is never
  inspected, so detecting this automatically would give one map shape a special
  meaning and would fail programs that handle the inner failure on purpose.
  F5 approves an explicit helper that returns a completed scope's value, and
  otherwise raises so that the enclosing scope fails. This is now
  [`lifecycle_require`](nested-failure-helper-DRAFT.md).
- **Richer failures.** Stable codes, source locations and causes belong to
  #1274. This draft keeps `failure_value` unchanged so that work can extend it
  once.
- **DataStore failures.** R32 deliberately drops provider messages (S3).
  Recording that detail was withheld would amend the R32 contract.
- **Questions R14 leaves open,** found by the C++ check and not changed here:
  - an earlier peer's `exit` can read a later peer's context, although R14 says a
    later peer's context is never visible to an earlier one;
  - whether `exit` may return `some` of something other than `"nil"`;
  - when a peer's callback types and argument counts are checked;
  - whether an ordinary peer may be named `config`.
- **Reasons that are not strings.** `err(quote(x))` stores a symbol as `reason`,
  although R14 documents a string. This draft does not change it.
- **Other messages that name host types,** such as the one for invalid peers.
- **Raises outside lifecycle scopes,** including pipeline stages, where one
  failing element ends the pipeline.

## 8. Security

R10 protection and R32 S3 are unchanged. The new failure carries only the peer
name, the phase and two fixed identifiers. It never carries the malformed value.

**A recorded raise becomes ordinary data.** Recording does not change its text, but a
program can now store or send it, so it may reach places error output does not. It
may contain unprotected arguments, source text and file paths. For example, an
unmatched call records `No matching case for function g/1 with arguments
[["customer-123"]]`. Programs must treat `reason` as sensitive before storing or
sending it. This is already true today. R32 S3 covers only DataStore errors; it does
not cover a stored value that was read and then appears in a later raise.

Protected values stay protected. On the reference, a protected argument in an
unmatched call, a wrong-type call and a pipeline stage appears only as `<protected>`
or `protected`.

## 9. Compatibility and evidence

- **Changed results:** programs that relied on a malformed outcome raising, and
  enclosing scopes as described in section 4.
- **Changed cleanup:** cleanup within each scope stays. `lifecycle_repeat` now
  continues to later elements, so more `enter` and `exit` calls run. On an
  unbounded Flow, a peer that is always malformed yields failed results until the
  consumer stops.
- **Tests to update:** the four `r14-malformed-*` shared cases, the #1396 unit
  tests and three older unit tests that expect the raise. The shared cases wrap the failing scope in an outer one, so their outer
  status changes from `error, work` to `ok, exit`, and the element case's log gains
  its second element.
- **Unchanged:** well-formed outcomes, and the `LifecycleResult` and
  `failure_value` shapes.
- **C++:** it has no lifecycle support yet, so nothing regresses.
- **Documents to update:** the R14 "Malformed outcomes" amendment, the raise rule in
  R14's entry, work and unwind algorithm (F6 and F3), GENIA_RULES
  section 26, GENIA_STATE section 9.8 and the C++ targets listed on #1018. The
  unapproved application-lifecycle drafts propose that public misuse keeps raising
  (D3) and use the identifier `lifecycle-peer-protocol-invalid`; they need a note
  that this contract supersedes them on that point.

Failing tests come first, and should cover:

1. the worked example;
2. a malformed `enter` after an entered peer;
3. a malformed `exit` after successful work, where it becomes primary and
   `result` keeps the work value;
4. a malformed `enter` followed by a malformed `exit`, and two malformed exits,
   checking order;
5. the exact summary each `exit` receives in cases 1 to 4;
6. `lifecycle_repeat` over a List and over a Flow, with later elements still run;
7. the nested case in section 4, including the outer `exit` summary;
8. both causes;
9. an unreadable failure message in `enter`, work and `exit`, with the remaining
   exits still run (host tests);
10. a protected value returned as a malformed outcome, which must not appear;
11. raised reasons with a fixed source name: a plain raise, a stage inside the
    scope, and a scope inside a stage;
12. a protected argument in an unmatched call, which must not appear in the reason;
13. work that returns an unpulled Flow which would raise: the scope succeeds;
14. a host exception that carries its own `reason` and `context`: the message is
    recorded and the context is empty (host test).

The revised `r14-malformed-*` cases must inspect the inner failure record, not only
the outer status. Otherwise a host could lose the failure and still pass.

## 10. Non-goals

- Changing Outcome propagation, pipelines or `collect_validated`.
- Automatic conversion of raises outside lifecycle scopes.
- A new diagnostic type, Flow type or reporting sink.
