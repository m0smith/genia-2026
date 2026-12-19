# Interrupts during lifecycle scopes (F4): proposal

Status: **DRAFT — NOT APPROVED — NOT IMPLEMENTED**. This answers F4 of the
[failure diagnostics contract](failure-diagnostics-contract.md).

Tracking: [#1399](https://github.com/m0smith/genia-2026/issues/1399). It takes a first step
from section 7 of the unapproved
[application lifecycle draft](application-lifecycle-contract-DRAFT.md) (decision D4,
[#1271](https://github.com/m0smith/genia-2026/issues/1271)), so public scopes do not have
to wait for that larger work. Approving this would settle those parts of D4.

## 1. The problem

Today, interrupting a program skips every `exit`:

```text
[a, "enter"]
working                  <- the user interrupts here
```

Peer `a` is never exited, so whatever it holds is left to the operating system. A
transaction is neither committed nor rolled back by its peer. Errors already recorded in
the scope are lost, and the scope's handle still counts as active.

An interrupt during one `exit` also skips all the exits after it.

## 2. Proposal

An **interrupt** is a user's request to stop the program, such as Ctrl-C.

1. **The scope stops and cleans up.** Later peers are not entered and work does not
   continue. Every entered peer's `exit` still runs once, in the usual order.
2. **The interrupt counts as a failure where it arrives,** under the existing
   first-failure rule. So later exits see `error`, and a transaction rolls back.
3. **The program still stops.** After cleanup the interrupt continues outward, through
   every enclosing scope, which cleans up in the same way. No scope returns a result for
   it, so a program cannot swallow it by accident.
4. **A second interrupt stops at once,** without further cleanup. This is the way out of
   an `exit` that never finishes. There is no time limit on cleanup.
5. **Failures are not lost.** Failures recorded in a scope that the interrupt ends are
   reported on standard error when the program stops.

### Where the interrupt arrives

| During | Entered peers | Summary seen by later exits |
|---|---|---|
| A peer's `enter` | That peer is not entered and is not exited. Earlier peers exit | `error`, `enter`, that peer |
| Work | All exit | `error`, `work`, no peer |
| A peer's `exit`, no earlier failure | That `exit` is not retried. The remaining peers exit | `error`, `exit`, that peer |
| Any `exit`, after an earlier failure | As above | Unchanged: the first failure |

Handles expire when their scope ends, as they do after any failure.

### What the user sees

```text
Error: interrupted
  work: exact division by zero
  exit a: late
```

The first line is always the interrupt. Each recorded failure follows, in the order it
happened. With nothing recorded, only the first line is printed. The exact layout can
change when structured diagnostics (#1274) arrive. The exit status is the host's normal
one for an interrupt.

## 3. Limits

- **No promise is made after** a forced kill, a crash, or a second interrupt.
- **A commit that is interrupted has an unknown outcome.** The peer must not report
  success, and the program must not assume a rollback.
- **A small gap can remain.** If an interrupt lands after a peer's `enter` has finished but
  before the scope has recorded it, that peer may not be exited. A host should delay the
  interrupt past that point. If it cannot, it must document the gap.
- **Work that cannot be interrupted** is not stopped early. The interrupt takes effect when
  the host can deliver it.
- **A partly finished `enter`** must release what it took itself, as it must today when it
  raises.

## 4. Scope of the rule

- Only an interrupt is covered. A host may treat another stop request, such as a service
  manager's, the same way if it documents that. None is required.
- A request to exit the process from host code, and a crash, are not interrupts.
- A host that cannot catch an interrupt says so in its documentation and keeps today's
  behavior.
- There is no new syntax, value or function. Programs cannot raise or detect an interrupt.

## 5. Decisions

| ID | Question | Recommendation |
|---|---|---|
| **I1** | Run the remaining exits on an interrupt? | **Yes** |
| **I2** | Record the interrupt and return a result, or keep stopping? | **Keep stopping.** Returning a result would let a program ignore Ctrl-C, and `lifecycle_repeat` would carry on |
| **I3** | What does a second interrupt do? | **Stop at once.** The D4 draft ignores it by default and allows this as an option |
| **I4** | Report failures from interrupted scopes? | **Yes,** on standard error |
| **I5** | Cover service-manager stop requests too? | **Not yet.** Leave to #1271 |

I3 trades safety for control: an impatient second Ctrl-C can skip a rollback. Without it,
a stuck `exit` could only be ended by a forced kill, which skips the rollback as well.

## 6. Reference host notes

Not part of the contract. The Python reference could either hold the interrupt until a
safe point, or catch it around each callback. The first closes the gap in section 3, but
long-running work must check for it. The D4 draft recommends the first. The choice should
follow a small experiment, since blocking calls such as `sleep` must still stop promptly.

C++ does not handle interrupts today, so one ends the process. It would document that
under section 4.

## 7. Evidence

Run on the Python reference at `943e61b5`:

- A real interrupt during work printed only `[a, "enter"]` and `working`, and the process
  ended by the interrupt. No `exit` ran. Nested scopes behaved the same at both levels.
- An injected interrupt during `enter` or work ran no exits. During the second of three
  exits, it skipped the last one. The handle's state stayed `active` or `exiting`.
- A service-manager stop request also ended the process with no exits.

An interrupted DataStore transaction was not tested, because transactions do not exist yet.
Failing tests come first, as host tests with injected interrupts plus one real one per
position. There are no portable shared cases, because a program cannot cause an interrupt.
