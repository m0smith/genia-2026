# R32 DataStore adapter responsibilities (E32-11)

Status: **guidance, not a contract.** This page restates what the R32 contract
(`docs/design/r32-portable-data-store-contract.md`, v3.16) already requires of anyone who
connects a real data store to a Genia host. It adds no rule. Where it and the contract
disagree, the contract wins and this page is a defect. Section marks (§, A2, V3, …) refer
to the contract.

An **adapter** here means the host code that turns one driver family into a provider
binding: JDBC, ODBC, ADBC (Arrow Database Connectivity), a native client library, or an
embedded engine such as SQLite. R32 ships **no** production JDBC, ODBC or ADBC provider
(§17). The only real provider is the Python host's SQLite proving provider,
`hosts/python/sqlite_datastore.py` (E32-9), which is the worked example throughout.

## 1. The boundary

Only ordinary Genia values cross between a Genia program and an adapter (§1, §2).

| Crosses, as Genia values | Never crosses |
|---|---|
| the DataStore, an opaque value rendering as `<datastore>` | connections, sessions, statements, cursors, result sets, Arrow streams |
| requests: a dialect symbol, a provider-native body, bound parameters (§7) | connection strings, endpoints, host names, file paths chosen by the program |
| `some(value)` items, Sheets, receipts (§6, §8, §12) | driver exceptions, driver messages, SQLSTATE text, stack traces |
| `err(reason, context)` with a §13 reason and a closed, data-free context | credentials, secret key names, the values of bound parameters |
| the closed capability map (§4) | driver handles, host object identities, pointers |

The adapter owns everything in the right-hand column for the DataStore's lifetime and
releases it at the owning peer's `exit` (A2, R4).

## 2. The provider binding

A binding is installed by the host, never constructed by Genia source (§2, A1). It fixes:
- the provider family (the diagnostic `provider` symbol in §4) and its dialect symbols (Q0);
- the endpoint, and every driver option that selects a database;
- the **names** of the secret keys acquisition looks up (A2). Genia source never names them.

There is no generic `quote(sql)` dialect: a JDBC adapter for PostgreSQL offers
`quote(postgres_sql)`, not a JDBC-wide dialect, because two providers never share a dialect
symbol (Q0).

On Python, a binding is a `genia.datastore.Binding(provider, keys, acquire, release, ...)`.
Its constructor takes the callbacks: `acquire(credentials)` opens the session and
`release(session)` closes it; `read`, `get` and `read_sheet` serve reads; `change_data`,
`check_change` and `apply_change` serve writes; `begin`, `commit` and `rollback` serve
transactions; and the optional `retired(session)` is a local flag, never a provider call,
that marks a session the adapter has given up on, so the DataStore stops being live (q-2).
`sqlite_binding(path, *, sheet_row_limit=None)` builds the SQLite one, with the path chosen
by the embedding host.

## 3. Acquisition (A2)

The host, not the adapter, runs the R10 steps; the adapter supplies the last one. At `enter`:
1. `secret_get(config_provider, key, quote(datastore_connect))` for each key the binding fixes;
2. a missing key gives `err("datastore-unavailable", {stage: quote(acquire), cause: quote(config_missing)})` before anything is declassified or contacted;
3. each value is declassified **inside the host**, one audit event per secret;
4. **one** connection attempt by the adapter, returning a session or a §13 failure.

Adapter obligations:
- Use the declassified values only to open the connection. Don't log them, put them in
  error contexts or keep them after connecting (S2, S3).
- Make the one acquisition attempt A2 step 4 describes.
- A failure becomes a normalized §13 `err` with no driver text (A2, §13, S3). On Python the
  shared code reports **every** exception from `acquire` as
  `err("datastore-unavailable", {stage: quote(acquire), cause: quote(unavailable)})`, so a
  Python adapter just raises; it cannot report `datastore-authorization` at acquisition.
- No pooling (§17): the session belongs to this DataStore, and `exit` closes it.

## 4. Capabilities (§4)

The adapter reports the closed map, every key present, **truthful and fixed** for the
DataStore's lifetime. A capability is declared only when the contract's whole meaning for it
can be met; "the driver usually supports it" is not enough.

| Key | Declare `true` only when |
|---|---|
| `read` | the adapter can stream a request's results page by page (R1–R4) |
| `key_lookup` | the provider has a native key lookup (R5) |
| `tabular_read` | it can report a result description **and** guarantee read-only execution inside and outside a transaction (TS1) |
| `submit` | it can run a provider-dialect change set (§8) |
| `atomic_submit` | a whole submission applies or nothing does |
| `transaction` | it can begin, commit and roll back one transaction on the session (§9) |
| `change_feed`, `resume` | never in R32 (D6) |

`values` (V2) states exactly what the store round-trips without loss. For example, SQLite
declares no `rational` and a bounded `integer`; a store with 38-digit numbers declares
`decimal: some({digits: 38})`.

## 5. Values (V1–V6)

- **Exact or explicit failure (V1).** Never widen, narrow, round, coerce or truncate, in
  either direction. A driver that silently turns a `NUMERIC` into a binary double is not
  usable for that type: the adapter reads it exactly or yields an `err` item (V4).
- **Validation before any effect (V3).** The host's shared code runs the security check and
  the kind check. The adapter adds only the **provider range and precision** checks, before
  the value reaches the driver.
- **Nulls (V5).** A provider null is `none("nil")`; an absent field is an absent map key.
- **Reads map totally (V4).** A stored value with no exact Genia equivalent becomes one
  `err("datastore-value-unrepresentable", {path, kind})` item, never a lossy value.

## 6. Reads (R1–R6)

- **Bounded demand (R1).** Fetch no page beyond the one the current pull needs. Use the
  driver's own paging (a fetch size, a cursor, an Arrow record batch), not a full result
  load. Page size is a provider fact.
- **Item shape (R2).** Each item is `some(value)`. A failure during iteration is one final
  `err(reason, context)` item, after which the Flow ends.
- **Finalization (R3, R4).** Close the cursor exactly once: on exhaustion, early stop
  (`take`), error, or the owner's `exit`. At `exit`, discard rows already fetched but not
  pulled. On Python, a cursor's `close()` may run on another thread while `next_page()` is
  running, and `release(session)` may run while `apply_change` is running, when the owning
  scope exits mid-call; the adapter must tolerate both.
- **Expiry.** Every page fetch first checks the DataStore is live; after expiry the next pull
  raises `datastore-expired`.

## 7. Requests (§7)

- **Parameters are bound, never interpolated (Q1).** Every application value reaches the
  driver through its native binding (JDBC `PreparedStatement`, ODBC `SQLBindParameter`, ADBC
  statement binding, SQLite `?` or `:name`). A dialect without native parameters is not
  offered.
- **No translation (Q3).** The body is passed to the driver as written. The adapter never
  rewrites, parses for meaning or optimizes it.
- **No read-only promise on `datastore_read` (Q4).** Only `datastore_read_sheet` guarantees it.

## 8. Writes (§8)

- One submission is **one** provider call, applied in order (w-1, w-8).
- With `atomic_submit`, wrap the change set so it applies wholly or not at all. Without it,
  a partial failure is `err("datastore-partial", {applied: n})`.
- Conditions are provider-dialect; a failed condition or constraint is `datastore-conflict` (W2).
- One attempt; no automatic retries (W3).
- The receipt holds no keys, values or provider data (w-2).

## 9. Transactions (§9)

- `begin`, `commit` and `rollback` are each one provider call on the DataStore's own session
  (x-6), and they are what T2 to T4 and x-5 rely on: work runs inside the transaction and
  nothing is visible outside it until commit. How the driver does that is its business:
  the SQLite provider keeps the connection in autocommit mode (`isolation_level=None`) and
  issues an explicit `BEGIN`.
- No nesting, savepoints or isolation levels (T5). The adapter never opens a savepoint to
  emulate nesting; the shared code refuses a nested transaction before calling the adapter.
- A failed commit is reported, never treated as success (T3). Commit and rollback failure
  contexts are `{}` (x-7): no driver text.
- Provider limits (a statement count or size cap, a `BUSY` lock) surface as
  `datastore-limit` or `datastore-conflict`, never as silent splitting (T6).

## 10. Sheet reads (§12)

Declare `tabular_read` only if both hold:
- **Result description (TS2).** Column names and order come from the driver's result
  metadata (`cursor.description`, JDBC `ResultSetMetaData`, ODBC `SQLDescribeCol`, an Arrow
  schema), including for a zero-row result. A repeated name is
  `datastore-columns-ambiguous` (TS3); never rename.
- **Guaranteed read-only execution (TS1).** The request must be refused **before any
  effect** if it would change data, transaction state or session state. A driver's
  "read-only hint" that the server may ignore is not a guarantee. SQLite meets this with two
  mandatory layers, an allow-list authorizer and `PRAGMA query_only = ON`, both restored on
  every exit path; see TS1 for the exact rules, including the restore order and retiring the
  DataStore when restoration fails. An adapter that cannot give an equivalent guarantee does
  not declare `tabular_read`; programs then use the streaming route (R6).

The call is eager and finite (TS4). A host row limit returns `err("datastore-limit",
{limit: quote(sheet_rows)})`, never a truncated Sheet.

## 11. Errors (§13, S3)

- Every failure the provider reports becomes a §13 reason with a **closed context**. Map
  driver error codes (SQLSTATE classes, SQLite result codes, vendor codes) to the §13 reason
  that fits; `datastore-other`, with a closed `provider_code` symbol when known, is for what
  fits none (§13, S3). The SQLite provider maps busy, locked and constraint codes to
  `datastore-conflict`, full and too-big codes to `datastore-limit`, a read refused by its
  read-only guard to `datastore-request-invalid` with `cause: quote(not_read_only)`, and
  everything else to `datastore-request-invalid` with `cause: quote(body)`. That last
  catch-all suits a proving provider; an adapter for a server would map I/O,
  unavailability and permission codes to the reasons that fit them.
- **Drop driver messages.** They can contain SQL text, parameter values or keys (S3). The
  SQLite provider reads message text, on any Python version, only to choose a reason, and
  never returns it.
- Raised errors are only the §13 identifiers. A raised message is exactly the identifier and
  operation (S3).

## 12. Security (§11)

- The shared code runs the S1 security check on bodies, parameters, keys, change data and
  the acquisition path before the adapter sees anything. The adapter adds no path around it.
- Credentials flow only through A2 (S2). The adapter never accepts a credential from a
  request, a body or a parameter.
- Nothing secret appears in renderings, capabilities, receipts, Sheets or `err` contexts (S2,
  S5). Don't add driver-supplied fields to any of them.

## 13. Conformance

- An adapter's DataStore must pass the shared cases its declared capabilities gate, on the
  same terms as the fixture. A shared case that passes only because of one host's behaviour
  is a contract defect (§14).
- A real provider gets its own provider-tagged manifest capability, as `datastore_sqlite`
  does, and its own tests (E13 shows the SQLite read-only proof). It does not change the
  meaning of `datastore_core` or `datastore_tabular`.
- Until a host supports a capability, it lists the gap in `spec/known_host_gaps.json` with
  an owner and a removal condition (§14).

## 14. Checklist

- [ ] The binding fixes family, endpoint and secret key names; Genia source supplies none.
- [ ] Acquisition makes one attempt and keeps no credential after connecting.
- [ ] Every capability flag is true only when the contract's whole meaning holds.
- [ ] Values round-trip exactly or fail explicitly; nulls follow V5.
- [ ] Reads fetch one page per demand, close once, and expire at `exit`.
- [ ] Parameters are bound natively; bodies pass through untranslated.
- [ ] A submission is one call; atomicity is real if declared.
- [ ] Transactions use the DataStore's own session, with no savepoints or retries.
- [ ] `tabular_read` is declared only with a read-only guarantee, restored on every path.
- [ ] Driver messages never reach Genia; contexts are closed.
- [ ] No connection, cursor, statement, exception or credential crosses the boundary.
