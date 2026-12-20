# Passing a nested scope's failure outward (F5): proposal

Status: **DRAFT — DECISIONS N1 TO N7 APPROVED — IMPLEMENTED ON THE PYTHON REFERENCE**. The maintainer approved
the direction (an explicit helper, nothing automatic) on 2026-12-18 as F5 of the
[failure diagnostics contract](failure-diagnostics-contract.md), and the decisions in
section 6 as recommended on 2026-12-19. An independent review of Draft 1 returned FAIL on
wording and gaps. The review of Draft 2 returned FAIL on one false claim, that `err` skips a
lifecycle call; Draft 3 corrected it and passed review. The maintainer confirmed the
rules added since, N5 to N7, on 2026-12-19.

Tracking: [#1399](https://github.com/m0smith/genia-2026/issues/1399). Needed before
DataStore transactions (E32-7).

## 1. The problem

A scope does not inspect what work returns. If work returns a failed inner result, the
outer scope succeeds, and an outer transaction commits (R32 T4).

```genia
lifecycle_scope([tx], (s) -> lifecycle_child(s, [], (t) -> 1 / 0))
```

Today the outer `status` is `ok` and `tx` sees `ok` on exit.

Work can fail the outer scope by raising, but the language has no general way to raise
with information. `assert_true(inner.status == quote(ok))` records only `assert_true
failed`, so the inner error is lost.

## 2. The helper

```text
lifecycle_require(result) -> value
```

| Argument | Result |
|---|---|
| A result whose `status` is `ok` | The value inside its `result` |
| A result whose `status` is `error` | Raises a nested failure (section 3) |
| A List of results | A List of the values if all are `ok`. Otherwise raises one nested failure that holds **every** failed result |
| Anything else, including `none(...)` and `err(...)` | Raises misuse |

```genia
lifecycle_scope([tx], (s) -> lifecycle_require(lifecycle_child(s, peers, risky)))
```

Call it directly, as here. Section 4 explains why a pipeline is weaker.

Now the outer scope fails and `tx` sees `error`, so a transaction rolls back.

- **The value is returned as it is.** If inner work returned `none("q")`, so does the helper.
- **A failed inner `exit` counts,** even when inner work succeeded and produced a value.
- **A program that wants to handle the inner failure** does not call the helper.
- **It works anywhere.** Outside a scope, an uncaught nested failure is an ordinary error.
- **An empty List** returns an empty List.
- **A Flow is misuse.** Pulling it all could be unbounded; the program collects it first.

## 3. What is recorded

The enclosing scope records an ordinary `failure_value`:

```text
{
  peer: none("lifecycle-no-peer"), phase: work,
  reason: "lifecycle-nested-failure: exact division by zero",
  context: {nested: [
    {scope: child, primary_failure: {...}, cleanup_failures: [...]}
  ]}
}
```

- **`reason`** is `lifecycle-nested-failure: ` followed by the first failed result's
  primary reason.
  - A string is used as it is. Any other value is written as the language displays it, so a
    protected one appears only as its marker. An empty one gives the identifier alone,
    without `: `.
  - If that failure is itself a nested failure, its reason is reused, so the prefix is not
    repeated. "Nested" is judged by its context having a non-empty `nested` List whose
    entries have the shape below, not by its text. A peer can still build such a context by
    hand. That only removes the prefix; nothing is lost.
- **`context.nested`** has one entry per failed result, in order, with that result's
  `scope`, `primary_failure` and `cleanup_failures` unchanged. For a List argument each
  entry starts with `index`, counting from 1, and an item that is not a result also has an
  entry (section 4).
- **Nothing is lost.** Deeper nesting keeps each level inside the one above it.
- Successful values and `result` are not copied into the failure.
- **The phase is wherever the raise happened.** The example shows work. A raise in a peer's
  `enter` or `exit` is recorded with that peer and phase, and as a cleanup failure if an
  earlier failure is already primary. The context is kept in every case.

### This amends F6

F6 says a recorded raise always has an empty context. This is the one exception: the
failure raised by `lifecycle_require` carries the context above. It is the language's own
failure, built from data already recorded, not a host exception's attributes. All other
raises keep F6.

### Through a pipeline

A pipeline stage normally adds its text and rebuilds the error, which would drop the
context. A nested failure passes through every stage unchanged, as fused callback errors
already do. The inner reasons keep their own stage text.

## 4. Misuse

The argument must be a `LifecycleResult`, or a List of them. A value counts as one if it is
a map with exactly the eight result fields and either:

- `status` is `ok`, `result` is `some(...)` and `primary_failure` is `none(...)`; or
- `status` is `error`, `primary_failure` is a map with exactly the four `failure_value`
  fields, and `cleanup_failures` is a List.

Otherwise the helper raises `lifecycle_require expected a lifecycle result or a list of
them`. The message never shows the value. The check is on shape only, because results are
ordinary maps that a program can build by hand.

**A List with a failed result and something else in it** raises the nested failure, so the
real failure is not lost. The other item gets its own entry, `{index, cause:
quote(not_result)}`. If nothing in the List failed, it is misuse.

### `none` can skip the helper

A lifecycle call given `none(...)` as an argument does not run. Like other calls, it returns
that value:

```genia
lifecycle_child(s, none("no-config"), risky)      # none("no-config")
```

- **A direct call catches this.** `lifecycle_require(none("no-config"))` is misuse, so the
  outer scope fails. The helper must therefore accept `none` as an argument, which most
  functions do not.
- **A pipeline does not.** In `lifecycle_child(...) |> lifecycle_require`, the pipeline stops
  at the `none`. The helper never runs, the outer scope succeeds, and a transaction commits.

The same happens inside a program's own function: if `none` is passed to a function that
wraps both calls, that function does not run either.

The documentation must recommend the direct call and show this case.

**`err(...)` as an argument does not have this problem.** As the handle, the peers or a
repeat source, it is misuse and the outer scope fails. (`lifecycle_repeat` checks its peers
only when there is an element, so an empty source still returns an empty List.) As the work,
it gives a failed child result, which the helper reports.

**In a pipeline, `err` skips the helper just as `none` does,** whichever earlier stage it
comes from:

```genia
load() |> run(s) |> lifecycle_require      # load() returns err: the outer scope is ok
lifecycle_require(load() |> run(s))        # misuse: the outer scope fails
```

`some(result) |> lifecycle_require` follows the ordinary lifting rule: the value is wrapped
in `some` again unless it is already a `some`, `none`, `err` or Flow.

## 5. Security

The helper copies only failures that were already recorded, so it reveals nothing new.
But it moves them outward, where they may be stored or sent. The contract's warning about
`reason` applies to the nested failures too. Protected values stay protected.

## 6. Decisions

| ID | Question | Decision (approved 2026-12-19) |
|---|---|---|
| **N1** | Name | `lifecycle_require`. Alternatives: `lifecycle_value`, `lifecycle_unwrap` |
| **N2** | Keep inner failures in `context`, amending F6? | **Yes.** Text alone would lose cleanup failures and everything after the first |
| **N3** | Accept a List of results? | **Yes.** With `map`, the first failure would hide the rest |
| **N4** | Reason text | The prefix plus the inner reason, so an uncaught failure still says what went wrong |

Added from the review and confirmed by the maintainer on 2026-12-19:

| ID | Rule |
|---|---|
| **N5** | Recommend the direct call, because a pipeline can skip the helper |
| **N6** | In a mixed List, keep the real failure and record the other item as `not_result` |
| **N7** | Reasons that are empty or not strings, as in section 3 |

### Considered and not recommended

- **Marking the outer scope failed when work returns a failed result.** F5 already rules
  this out: it would fail programs that handle the inner failure on purpose.
- **A general `raise(reason, context)` function.** Useful, but it is a larger language
  decision that belongs with #1274. The helper would not change if it arrived later.

## 7. Evidence

Run on the Python reference at `943e61b5`:

- The example in section 1 gives an outer `ok`, and a peer whose `exit` records its
  summary sees `ok`.
- A throwaway prototype of the helper gave the records shown in section 3, for a direct
  call, a pipeline, two levels of nesting, a failed inner `exit` and a List with two
  failures out of four. The outer peer then saw `error`.
- `none("x") |> helper` left the outer scope `ok`, even with a helper that accepts `none`.
- `lifecycle_child(s, none("no-config"), work)` returned `none("no-config")` without running
  work. Piped onward, the outer scope was `ok` and `tx` saw `ok`.
- The prototype did not cover N6 or N7.

The implementation is covered by seven shared cases, `spec/eval/r14-require-*.yaml`, and
`tests/unit/test_r14_lifecycle_require_1399.py`, including a protected value in an inner
failure. C++ answers unsupported until it supports child scopes.

## 8. Documents to update

F6 in the failure diagnostics contract, R14, GENIA_RULES section 26, GENIA_STATE section 9.8,
the function's reference documentation, R32 T4 (how to roll back after a nested failure) and
the C++ targets on #1018.
