# Passing a nested scope's failure outward (F5): proposal

Status: **DRAFT — DECISIONS N1 TO N4 APPROVED — NOT IMPLEMENTED**. The maintainer approved
the direction (an explicit helper, nothing automatic) on 2026-12-18 as F5 of the
[failure diagnostics contract](failure-diagnostics-contract.md), and the decisions in
section 6 as recommended on 2026-12-19. Not independently reviewed yet.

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
| Anything else | Raises misuse |

```genia
lifecycle_scope([tx], (s) -> lifecycle_child(s, [], risky) |> lifecycle_require)
```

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

- **`reason`** is `lifecycle-nested-failure: ` followed by the first failed result's own
  primary reason. The prefix is not repeated when scopes nest more than once.
- **`context.nested`** has one entry per failed result, in order, with that result's
  `scope`, `primary_failure` and `cleanup_failures` unchanged. For a List argument each
  entry starts with `index`, counting from 1.
- **Nothing is lost.** Deeper nesting keeps each level inside the one above it.
- Successful values and `result` are not copied into the failure.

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

The argument must be a map with exactly the fields of a `LifecycleResult`, with `status`
`ok` or `error`. Otherwise the helper raises `lifecycle_require expected a lifecycle
result or a list of them`. The message never shows the value.

The check is on shape only, because results are ordinary maps. A program can build one
by hand, as it can today.

**`none` and `err`.** A direct call with `none(...)` or `err(...)` is misuse. But in a
pipeline, `none(...) |> lifecycle_require` never calls the helper, because pipelines stop
at `none` and `err`. The outer scope then succeeds. Lifecycle operations always return a
result, so this needs a program that looked the result up and found nothing. The
documentation must warn about it.

`some(result) |> lifecycle_require` works by the ordinary lifting rule and returns
`some(value)`.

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

No shared cases exist yet. Failing tests should come first and cover each row and bullet
in sections 2 to 4, with a protected value in an inner failure. C++ answers unsupported
until it supports child scopes.
