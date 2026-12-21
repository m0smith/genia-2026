# Python Host

Python is the full-language reference host. C++ is implemented externally in
`m0smith/genia-cpp` for the bounded R24 floor.

Python host status:

- implemented
- current reference host/prototype

This directory status:

- scaffolded documentation for the future monorepo layout
- working protocol adapters, fixtures and host-specific provider bindings

Current reality in this phase:

- the working Python host still lives at `src/genia/`
- the current runtime entrypoint is `src/genia/interpreter.py`
- the package script entrypoint is `genia = genia.interpreter:_main`
- `hosts/python/sqlite_datastore.py` implements the experimental E32-9 binding
- the current Python host also implements the allowlisted host interop bridge described in the shared docs:
  - `import python`
  - `import python.json`
- the current Python host also implements the phase-1 synchronous HTTP serving bridge described in the shared docs:
  - `serve_http(config, handler)` via public prelude helpers in `src/genia/std/prelude/web.genia`

Rules:

- Python remains the semantic reference host until another host exists with matching shared spec coverage
- host-local convenience must not override shared semantics
- updates that change shared behavior must also update the shared docs/spec artifacts

Known commands:

- setup: `uv sync --dev`
- run REPL: `python3 -m genia.interpreter`
- run CLI entrypoint: `genia -c "1 + 2"`
- lint: `uv run ruff check .`
- tests: `uv run pytest -q -vv --maxfail=1`
- tests with coverage: `uv run pytest --cov=genia --cov-report=term-missing`

## SQLite DataStore

Use this proving provider from a source checkout. The Python wheel packages
`src/genia` only. The embedding host selects a trusted database and provisions its schema. Each
peer entry opens its own connection. The binding has no secret keys and installs
no application functions. Neither the CLI nor the MCP worker grants database
access by default.

```python
import genia
from genia.values import GeniaConfigProvider
from hosts.python.sqlite_datastore import sqlite_binding

env = genia.make_global_env([])
env.set_host("db_binding", sqlite_binding(":memory:"), visibility="entry-only")
env.set_host("db_config", GeniaConfigProvider(()), visibility="entry-only")
report = genia.run_source("""
p = apply_raw(datastore_peer, [quote(db), db_binding, db_config, nil])
o = lifecycle_scope([p], (s) -> {
  d = unwrap_or(nil, lifecycle_context(s, quote(db)))
  q = unwrap_or(nil, datastore_request(quote(sqlite_sql), "SELECT ? AS id WHERE 0", [7]))
  sh = unwrap_or(nil, datastore_read_sheet(d, q))
  [columns(sh), shape(sh)]
})
o.result
""", env)
```

The result is `some([["id"], [[rows, 0], [columns, 1]]])`. Use `apply_raw`
so the keyless peer receives `nil` without ordinary absence propagation.

- Bind a positional List or a named Map of scalar parameters. SQLite NULL,
  text, blobs, signed 64-bit integers and finite Float64 values map to Genia
  nil, String, Bytes, Integer and Float64. Use a schema that preserves the
  intended SQLite storage classes. SQLite applies its own column affinity.
- `datastore_read` fetches up to 64 rows at a time on demand. Use unique
  result names. `datastore_read_sheet` eagerly uses the cursor description,
  reports duplicate names and accepts an optional host limit set with
  `sqlite_binding(path, sheet_row_limit=n)`. Key lookup is unsupported.
- Submit one parameterized statement per request. A successful submission
  counts one statement. A savepoint protects earlier work from partial updates.
  Use a transaction peer to group submissions. An ignored Sheet error is data,
  so propagate failures from work when rollback is required.
- The provider restricts SQL operations on its private connection. It guards
  reads with an authorizer and `query_only`, restores the authorizer first,
  and retires the connection if restoration fails. Only give this binding to
  programs trusted to read and change the selected database.
