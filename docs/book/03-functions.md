# Function declaration boundary

Concise implementation reference; `GENIA_STATE.md` section 3 is authoritative.

Ordinary unguarded identifier headers execute through the existing `IrFuncDef`
path. Explicit R20 `open` functions retain their implemented dispatch behavior.

Model B declarations lower to three nodes: immutable bindings use
`IrImmutableBind`, guarded/pattern-headed declarations use `IrPatternFuncDef`,
and consecutive same-name closed clauses use one `IrClosedFuncDef`.
`IrClosedFuncDef` executes on the Python host (Experimental, issue #1250): the
name, annotation names and whole group validate before any annotation runs, and
one sealed callable publishes atomically; see `GENIA_STATE.md` section 3.
`IrPatternFuncDef` executes on the
Python host as a default-open ordinary function clause: clauses of one name in one scope
accumulate in declaration order and the first matching clause runs; see
`GENIA_RULES.md` section 8.5.1. `IrImmutableBind`
(`name =: expr`) executes on the Python host as a fresh, shallow-immutable
binding; see `GENIA_STATE.md` section 3.
Pattern headers use R20 grammar, have no inline docstring position, and reject
arrows and grouped case bodies. Legacy identifier headers retain grouped bodies
and inline documentation. Comments/blank lines/per-clause annotations do not
split a closed group; unrelated statements and completed REPL submissions do.

Classification: Python-host immutable bindings, default-open pattern/guard
clauses and closed groups execute with shared evidence. Successful Python module completion privately snapshots ordinary
clauses/provenance and B1's separate defining-slot map/doc and callable help.
Re-exports reuse only exact original completion witnesses. This does not freeze
live callable values or expose a snapshot API. Python explicit `extend`/`use`
selects frozen ordinary views, validating cross-unit keys/shapes before checked
publication; no rename-on-use. Python publishes a closed group through private provisional slots and a transaction that
publishes or fails it with terminal bindings and owner cleanup; one fault in a
publication step is recovered. C++ support remains unimplemented.

Historical ordinary `=` dotted targets remain literal binding names (including
function declaration targets), not property writes. New `=:` targets and new
pattern/guard declaration targets require simple names.

## Bounded C++ host compatibility

The C++ host repairs for genia-cpp #53–#57 preserve ordinary grouped-body header
capture, fixed-arity accumulation and duplicate rejection, and short inline
same-line docstrings as metadata. Explicit-open header capture retains its
separate R20 restriction. These repairs do not implement default-open ordinary
functions, `doc_help`, annotations, or cross-module linking in C++.

## Pairwise List callbacks and Sheet columns

On the Python reference host, Experimental `map2(f, xs, ys)` validates both
List lengths before calling `f`, then calls it once per pair in index order.
Callbacks receive Outcome elements unchanged and may return Outcome elements.
An outer `none` argument still follows ordinary call propagation before
`map2` runs. Use `column(name, sheet)` to obtain a List and
`with_column(name, values, sheet)` to attach an explicitly computed List of
the stored row count to a fresh Sheet. The bounded C++ host supports these
Sheet operations under `sheet_values` (R31 CPP-6, #1330); standalone C++
`map2` delivery is tracked for R33 (#1018).

## Ordering and joining Sheets

On the Python reference host, Experimental `sort_rows(before, sheet)` takes
an ordinary comparator over two rows. Read each row with `row_get` and return
a Boolean. For a strict weak ordering, rows that tie keep their input order.

Experimental `inner_join(left_key, right_key, right, left)` matches by legal
map-key equality. It retains left columns and appends right non-key columns.
Duplicate matches appear in left-then-right input order. Empty results keep
their schema. Either operation can be a data-last pipeline stage. Both
operations are Experimental on Python and the CPP-7 C++ host.

The validated report example keeps bad quantities in the diagnostic list and
uses `map2` to compute exact totals from the clean Sheet's quantity and price
columns. Compute the total across accepted orders before enrichment, since a
warehouse with two assignments produces two report rows for one order. A
strict descending comparison by line total keeps both the assignment order
and the input order of tied orders. Run the tested workflow with
`genia examples/r31_relational_validated_report.genia`. [R31 release evidence](../releases/R31.md)

## Structured diagnostics in a validated pipeline

PYTHON REFERENCE HOST: `examples/r33_diagnostics_proving_case.genia` validates
records from an unbounded `evolve` source bounded by `take(4)`. Each handled
validation failure stays an Outcome value, and the program writes its item index
and reason to stderr itself. Its `main` returns the clean count. With the program
argument `fail`, it also calls `sum` on the records, and `--error-format=json`
reports that one failure as a single structured diagnostic with its span. The
shared cases `spec/cli/r33-proving-validated-pipeline-*.yaml` pin both runs.
Structured diagnostics are Experimental and do not establish C++ host parity; see
the [diagnostics guide](../cheatsheet/diagnostics.md).

## Python-host callback failures

PYTHON REFERENCE HOST: when a host callback raises an exception whose attributes cannot be read, a pipeline still adds its stage diagnostic and keeps the exception's own message and original cause (#1414). A readable truthy preservation marker still keeps the original exception unchanged. This does not establish C++ host parity.
