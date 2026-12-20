# Stop requests during lifecycle scopes (F4): proposal

Status: **DRAFT — DECISIONS I1 TO I6 APPROVED 2026-12-19 — NOT IMPLEMENTED**. Not
independently reviewed yet. This answers F4 of the
[failure diagnostics contract](failure-diagnostics-contract.md).

Tracking: [#1399](https://github.com/m0smith/genia-2026/issues/1399). It takes a first step
from section 7 of the unapproved
[application lifecycle draft](application-lifecycle-contract-DRAFT.md) (decision D4,
[#1271](https://github.com/m0smith/genia-2026/issues/1271)), so public scopes do not have
to wait for that larger work. The approved decisions settle those parts of D4.

**Maintainer direction (2026-12-19):** follow the usual best practice for processes. Section 6
states that practice for POSIX systems, and the decisions in section 5 follow it.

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

A **stop request** asks the program to end and lets it clean up first. There are two kinds:
an **interrupt** from a user, such as Ctrl-C, and a **termination request** from another
program, such as a service manager. Both are handled the same way. A **forced kill** is
not a stop request: the program never sees it, so nothing can be promised.

1. **The scope stops and cleans up.** Later peers are not entered and work does not
   continue. Every entered peer's `exit` still runs once, in the usual order.
2. **The request counts as a failure where it arrives,** under the existing
   first-failure rule. So later exits see `error`, and a transaction rolls back.
3. **The program still stops.** After cleanup the request continues outward, through
   every enclosing scope, which cleans up in the same way. No scope returns a result for
   it, so a program cannot swallow it by accident.
4. **A second request stops at once,** without further cleanup. This is the way out of
   an `exit` that never finishes. The language sets no time limit on cleanup; service
   managers set their own, then force a kill.
5. **The program ends as stopped, not as failed or successful.** Whoever started it can
   tell that it ended because of the request.
6. **A request the program was started to ignore stays ignored.**
7. **Failures are not lost.** Failures recorded in a scope that the request ends are
   reported on standard error when the program stops.

### Where the request arrives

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

The first line is always the request: `interrupted` or `terminated`. Each recorded failure follows, in the order it
happened. With nothing recorded, only the first line is printed. The exact layout can
change when structured diagnostics (#1274) arrive. Section 6 gives the exit status.

## 3. Limits

- **No promise is made after** a forced kill, a crash, or a second request. A service manager
  that waits only a few seconds may force a kill during cleanup, so exits should be quick.
- **A commit that is interrupted has an unknown outcome.** The peer must not report
  success, and the program must not assume a rollback.
- **A small gap can remain.** If a request lands after a peer's `enter` has finished but
  before the scope has recorded it, that peer may not be exited. A host should delay the
  request past that point. If it cannot, it must document the gap.
- **Work that cannot be interrupted** is not stopped early. The request takes effect when
  the host can deliver it.
- **A partly finished `enter`** must release what it took itself, as it must today when it
  raises.

## 4. Scope of the rule

- Interrupts and termination requests are covered.
- Work that asks the process to exit from host code, and a crash, are not stop requests.
- A host that cannot catch them says so in its documentation and keeps today's behavior.
- A long-running service may give a request its own meaning, such as finishing current
  requests first. That belongs to the server lifecycle and #1271.
- There is no new syntax, value or function. Programs cannot raise or detect a stop request.

## 5. Decisions

| ID | Question | Decision (approved 2026-12-19) |
|---|---|---|
| **I1** | Run the remaining exits on a stop request? | **Yes** |
| **I2** | Record the request and return a result, or keep stopping? | **Keep stopping.** Returning a result would let a program ignore Ctrl-C, and `lifecycle_repeat` would carry on |
| **I3** | What does a second request do? | **Stop at once.** The D4 draft ignores it by default and allows this as an option |
| **I4** | Report failures from stopped scopes? | **Yes,** on standard error |
| **I5** | Treat termination requests like interrupts? | **Yes.** The D4 draft makes this optional; best practice does not |
| **I6** | How does the program end? | **By the same signal,** after cleanup, where the system has signals |

I3 trades safety for control: an impatient second Ctrl-C can skip a rollback. Without it,
a stuck `exit` could only be ended by a forced kill, which skips the rollback as well.

## 6. POSIX systems

Host guidance rather than portable language behavior.

| Signal | Usual source | Handling |
|---|---|---|
| `SIGINT` | Ctrl-C | Interrupt: clean up, then stop |
| `SIGTERM` | `kill`, service and container managers | Termination request: the same |
| `SIGHUP` | The terminal closed | The same as `SIGTERM` |
| `SIGKILL` | `kill -9`, or a manager whose wait ran out | Cannot be caught. No cleanup |

- **The signal handler only notes the request.** Cleanup never runs inside the handler.
- **After cleanup** the host restores the default action and sends itself the same signal.
  A shell then reports 130 for `SIGINT`, 143 for `SIGTERM` and 129 for `SIGHUP`, and a
  script that ran the program can stop too.
- **The second request** gets the default action, which ends the process immediately.
- **A signal that was ignored at startup stays ignored,** as `nohup` and some background
  jobs rely on.

The D4 draft proposes a plain exit status of 130 for an interrupt and 1 for other requests.
Ending by the signal gives the same 130 in a shell, and 143 instead of 1.

**Python reference.** It could either hold the request until a safe point, or catch it around
each callback. The first closes the gap in section 3, but long-running work must check for
it. The D4 draft recommends the first. The choice should follow a small experiment, since
blocking calls such as `sleep` must still stop promptly.

**C++** does not handle these signals today, so each ends the process without cleanup. It
would document that under section 4 until it does.

## 7. Evidence

Run on the Python reference at `943e61b5`:

- A real interrupt during work printed only `[a, "enter"]` and `working`, and the process
  ended by the interrupt. No `exit` ran. Nested scopes behaved the same at both levels.
- An injected interrupt during `enter` or work ran no exits. During the second of three
  exits, it skipped the last one. The handle's state stayed `active` or `exiting`.
- A `SIGTERM` during work also ended the process by that signal, with no exits.
- In both cases the process already ends by the signal, as section 6 asks. Only the cleanup
  is missing.
- `SIGHUP` was not tested.

An interrupted DataStore transaction was not tested, because transactions do not exist yet.
Failing tests come first, as host tests with injected requests plus real signals, covering
each position, a second signal, the exit status and a signal ignored at startup. There are
no portable shared cases, because a program cannot cause a stop request.
