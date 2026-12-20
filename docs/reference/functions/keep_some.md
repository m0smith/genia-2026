# `keep_some`

**Category:** `flow` &nbsp;|&nbsp; **Arity:** 1, 2

```genia
keep_some(flow)
keep_some(stage, flow)
```

Keep only successful Option values from a flow.

`keep_some(flow)` filters a Flow that already holds Option items.
`keep_some(stage, flow)` applies an Option-returning `stage` to each item inline.

## Arguments
- `stage`: optional Option-returning function applied to each item before filtering
- `flow`: the input Flow

## Returns
- a lazy Flow of the values inside each `some(value)`

## Errors
- an `err(...)` item, or any item that is not an Option, raises `keep_some expected items to be some(...) or none(...), received KIND`, where KIND names the item's kind; with a stage, the message is `keep_some expected stage(item) to return some(...) or none(...), received KIND`
- the raise is deliberate: a Flow that ends with a failure is never silently treated as complete, so inside a lifecycle scope it fails `work`

## Notes
- `some(value)` is unwrapped to `value`; `none(...)` items are dropped
- with a stage, an item is dropped when `stage` returns `none(...)`
- to handle a failure yourself, `map` with a pattern-clause function over `some(v)` and `err(r, c)`, or use `keep_some_else` with a stage that turns `err` into `none(...)`
- lazy and pull-based

---

_Source: `std/prelude/flow.genia` &middot; category `flow`. Generated from canonical metadata by `tools/gen_function_docs.py`._

[<- Back to the Function Reference](../index.md)
