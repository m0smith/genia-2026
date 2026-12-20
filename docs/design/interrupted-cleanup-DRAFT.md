# Stop requests during lifecycle scopes (F4): proposal

Status: **DRAFT — DECISIONS I1 TO I10 APPROVED — NOT IMPLEMENTED**. An
independent review of Draft 1 returned FAIL on gaps. Its review of Draft 2 returned PASS for
this document with two points to settle, and Draft 3 passed. The maintainer approved I1 to
I9 on 2026-12-19 and I10 on 2026-12-20. I11, from the third review, awaits confirmation. This answers F4 of the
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
   first-failure rule. So later exits see `error`, and a transaction whose peer has not yet
   exited rolls back.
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
| Just before an `enter` | That `enter` does not run. Earlier peers exit | `error`, `enter`, that peer |
| Just before work | Work does not run. All exit | `error`, `work`, no peer |
| Just before an `exit`, no earlier failure | That `exit` and the rest still run | `error`, `work`, no peer |
| Just before an `exit`, after an earlier failure | As above | Unchanged: the first failure |
| After the last `exit` | Nothing is left to do | The scope's outcome is unchanged, and the request continues outward |

- **A request held back until a callback returns** counts as arriving just
  before the next one. No peer is blamed for a request that arrived around its `exit`.
- **An enclosing scope** records the request in whichever of its own callbacks was running,
  usually work.
- **`lifecycle_repeat`** stops. The current element cleans up and no later element starts. A
  request between elements, or while reading the source, has no element to clean up. Results
  already finished in a List run are not returned; their failures are reported like others.

Handles expire when their scope ends, as they do after any failure.

### What the user sees

```text
Error: interrupted
  work: exact division by zero
  exit a: late
```

- **The first line is the request:** `interrupted` or `terminated`. With nothing recorded, it
  is the only line. The request's own entry in a scope is not printed again below it.
- **Then one line per failure** recorded in the scopes the request ended, in the order they
  happened: two spaces, the phase, the peer if there is one, a colon and the reason.
- **A nested failure (F5)** prints its own line, then one line for each failure inside it,
  indented two more spaces. Its own line shows only `nested failure` if its reason is exactly
  the one F5 would build from those entries, since that repeats the first inner one. Any
  other reason is printed in full, so a peer's own text is never hidden. An item that was not a result prints as
  `item <index>: not a lifecycle result`.

```text
Error: terminated
  work: nested failure
    work: exact division by zero
    exit db: late
```

- **Newlines and control characters in a reason are escaped,** so a reason cannot imitate
  another failure line.

The layout can change when structured diagnostics (#1274) arrive.

**These lines can be sensitive.** A reason can contain unprotected arguments, as the failure
diagnostics contract warns, and standard error is often kept in logs. The context is not
printed, except for nested reasons. Protected values stay protected. An ordinary uncaught
error already prints its message there, so this adds no new kind of exposure, but it can print more messages.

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
- **An interactive session** stops the current entry, cleans up, and returns to the prompt.
  A second request during cleanup abandons that cleanup. Each entry starts afresh, so an
  interrupt of one entry never counts as the first request for the next. A termination
  request always ends the session, after cleanup, even inside the one-second window (I11).
- **Scopes running on background workers** are not covered: whether they clean up is left
  open, and must be documented by each host.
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

Added from the review and confirmed by the maintainer on 2026-12-19:

| ID | Question | Decision |
|---|---|---|
| **I7** | What counts as a second request? | Any stop request that arrives **at least one second** after the first. Earlier ones are treated as the same request |
| **I8** | What if the process cannot end itself by the signal? | Exit at once with status 128 plus the signal number |
| **I9** | Where this differs from D4 | In D4 an earlier failure stays first and gives status 1. Here the request always comes first and decides how the program ends. This replaces D4 on that point |

Found by the second review and confirmed by the maintainer on 2026-12-20:

| ID | Question | Decision |
|---|---|---|
| **I10** | If the second request is a different kind, which one decides how the program ends? | **The second,** because it is the one that ends the program. `SIGINT`, then `SIGTERM` five seconds later, ends as 143. A request inside the one-second window is treated as part of the first, and the first decides |

Found by the third review, for the maintainer to confirm:

| ID | Question | Recommendation |
|---|---|---|
| **I11** | In an interactive session, what if a termination request follows an interrupt within one second? | **The session ends,** after cleanup. Otherwise I7 would treat both as one interrupt, and the session would return to its prompt |

**Why I7:** one stop can deliver two signals. A wrapper may pass on a Ctrl-C the program also
received directly, and some service managers send `SIGHUP` straight after `SIGTERM`. Without a
short gap, cleanup would be skipped although nobody asked twice.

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

- **The signal handler does little:** it notes the request and may break off a blocking call,
  or it ends the process for a second request. Cleanup never runs inside it.
- **After cleanup** the host restores the default action and sends itself the same signal.
  A shell then reports 130 for `SIGINT`, 143 for `SIGTERM` and 129 for `SIGHUP`, and a
  script that ran the program can stop too.
- **Output is flushed first,** or text still in a buffer would be lost.
- **A second request** (I7) ends the process immediately, without cleanup. A repeat inside the
  one-second window must do nothing: it must not break off an `exit`.
- **As the first process in a container,** a program is not ended by the default action of a
  signal from inside the container. The host must then use I8, for the first request after
  cleanup and for the second one.
- **A signal that was ignored at startup stays ignored,** as `nohup` and some background
  jobs rely on.

The D4 draft proposes a plain exit status of 130 for an interrupt and 1 for other requests.
Ending by the signal gives the same 130 in a shell, and 143 instead of 1.

**Python reference.** It could either hold the request until a safe point, or raise it from
the handler and catch it around each callback. The first closes the gap in section 3, but
long-running work must check for it, and a blocking call such as `sleep` resumes unless the
handler raises. The D4 draft recommends the first. A mix is possible: raise during a
callback, hold between callbacks. The choice should follow a small experiment.

The Python MCP host already handles `SIGTERM` and `SIGHUP` itself and exits with 128 plus the
signal number, to clean up its worker. This proposal leaves that as it is, as an
exception to I6. Scopes in the host process itself are not cleaned up there.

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
- `SIGHUP`, containers, wrappers and interactive sessions were not tested. The container and
  double-signal points come from documented system behavior.

An interrupted DataStore transaction was not tested, because transactions do not exist yet.
Failing tests come first, as host tests with injected requests plus real signals, covering
each position, a second signal, the exit status and a signal ignored at startup. There are
no portable shared cases, because a program cannot cause a stop request.

## 8. Documents to update

F4 in the failure diagnostics contract, R14, GENIA_RULES section 26, GENIA_STATE section 9.8,
R32 T2 and T3, the host and command-line documentation, and D4 in the application lifecycle
drafts.
