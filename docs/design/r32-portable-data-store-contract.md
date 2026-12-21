# R32 Portable Data Store Contract — E32-0 v3.17 (accepted v3.6, amended)

Status: **ACCEPTED — IMPLEMENTED on the Python reference (every slice except E32-8, which D6 dropped; Experimental). R32 was accepted as a release by the maintainer on 2026-12-21 ([record](https://github.com/m0smith/genia-2026/issues/1393#issuecomment-7929984914); [release record](../releases/R32.md)).** Accepted by the maintainer on 2026-12-17 ([#1371 comment 7816753878](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7816753878)) at commit `d9294b5d873f5e19d62216198e3e8a6db7da6b7d`, where this file was `docs/design/r32-portable-data-store-contract-DRAFT.md`. The accepted text is v3.6; since that commit only this title, this status paragraph, the approved E32-1 staging clarification in §14 (#1393), amendment v3.7 (the §3 audit-failure cause, maintainer decision [7854147701](https://github.com/m0smith/genia-2026/issues/1393#issuecomment-7854147701)), amendment v3.8 (§9 T4, rolling back after a nested failure, approved 2026-12-20), amendment v3.9 (§5 error context and admission details m-1 to m-6, approved 2026-12-20), amendment v3.10 (§6, §7 and §14 read details r-1 to r-5, approved 2026-12-21), amendment v3.11 (§12 and §14 Sheet read details s-1 to s-7, approved 2026-12-21), amendment v3.12 (§12 Sheet read expiry and wording, approved 2026-12-21), amendment v3.13 (§8 write details w-1 to w-9, approved 2026-12-21), amendment v3.14 (§9 transaction details x-1 to x-10, approved 2026-12-21), amendment v3.15 (q-1 through q-5, approved 2026-12-21), amendment v3.16 (z-1, the authority-rejection identifier, approved 2026-12-21), and amendment v3.17 (e-1 to e-3, approved 2026-12-21) have changed. The eighth independent challenge passed v3.6 ([7816747649](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7816747649)). Its minor items q-1 to q-5 are listed in the acceptance record; any change to the accepted text is an amendment needing maintainer approval. The E32-S plan (§15 item 1) is approved, and each slice was authorized separately. On the Python host, E32-1 to E32-7 implement the DataStore, acquisition, capabilities, value mapping, reads, requests, key lookup, Sheet reads, submission and transactions on the fixture; E32-9 adds the SQLite proving provider, a host test provider with no manifest capability; E32-10 to E32-12 add the fixture proof, the adapter guide and the truth audit. Python supports `datastore_core` and `datastore_tabular`. Change feeds (§10, E32-8) do not exist. The C++ host implements none of the DataStore surface; its gaps are recorded in `spec/known_host_gaps.json`. `GENIA_STATE.md` remains final authority for implemented behavior. Operation names are **provisional**: they make the semantics concrete and are not an API freeze. Error identifiers are portable names; how a host raises them is host-specific.

**Baselines:**
- genia-2026 `cdc53dedc2c274e5bf03a93c96f48d6ce9d13b86`
- genia-cpp `37e21d31be029114c3b29852b0c835aebf872d71`

**History:**
- v1: [#1371 comment 7794446008](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7794446008).
- Independent challenge, BLOCKED with 18 findings: [7794663261](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7794663261).
- v2: [7811152557](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7811152557), addressing the 18 findings.
- Second challenge, BLOCKED with new findings N1–N8 and five v1 findings partial: [7811331986](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7811331986).
- v3: [7811454398](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7811454398), addressing N1–N8.
- Third challenge, PASS for D1–D11, with M-A and m1 to fix before §19 step 1, and m2 and m3 optional: [7811561530](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7811561530).
- v3.1: [7811622071](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7811622071), fixing M-A, m1, m2 and m3.
- Maintainer decisions D1–D11, 2026-12-17: [7814173541](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7814173541). Follow-ups: #1385 (D4), #1386 (D11), #1387 (host roadmaps).
- v3.2: [7814539494](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7814539494), applying those decisions.
- Fourth challenge, BLOCKED with M1, M2 and m1–m6, D9 and D10 partial: [7814636120](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7814636120).
- v3.3: [7814677798](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7814677798), fixing those findings, with the maintainer's choice for D9's SQLite proof.
- Fifth challenge, BLOCKED with N-M1 and n1–n5, m2 partial: [7815503573](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7815503573).
- v3.4: [7815535341](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7815535341), fixing those findings.
- Sixth challenge, BLOCKED with NM-1 and nm-1–nm-4: [7815651446](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7815651446).
- v3.5: [7815718140](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7815718140), fixing those findings, with the maintainer's choice (a) for nm-4.
- Seventh challenge, **PASS** for acceptance, with minor findings p-1 to p-4: [7815927342](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7815927342).
- v3.6 fixes p-1 to p-3, and p-4 by moving the contract into the repository with the full Appendix A and every change table restored; see the change tables at the end. Accepted.
- v3.7 (this file), amendment by maintainer decision [7854147701](https://github.com/m0smith/genia-2026/issues/1393#issuecomment-7854147701): §3 `enter` step 3 defines the `audit_error` cause for an audit event that cannot be recorded.

**Maintainer decisions settled on 2026-12-16:**
- **M1** — `DataStore` is a type separate from R35 `Store`.
- **M2** — Python host first, with owned C++ gaps; shared specs are host-neutral.
- **M3** — The #1343 detector fix lands before any R32 storage slice.

Decisions **D1–D11** were made by the maintainer on 2026-12-17 and are recorded in §18. The text applies them, and each D-label is referenced where it applies. The draft's evidence summary is inline in §0 so reviewers need not read large comments.

## 0. Evidence summary (inline)

Each item is labelled SOURCE_READ, EXECUTED, INFERENCE or UNKNOWN. Citations are to the pin.

- **E1. R14 scope lifetime.** SOURCE_READ: R14 contract §"Scope lifetime state machine" and `lifecycle_runtime.py` `_run_scope`.
  - Peers enter in order and exit in strict reverse order.
  - Each `exit(handle, primary_summary)` receives `{status, phase, peer}`, recomputed before each exit call.
  - The **first** entry, work or exit failure is primary; later exit failures append to `cleanup_failures`.
  - `work` fails a scope only by raising. Its return value, including `err(...)`, is never inspected.
  - A handle used after `completed`/`failed` raises `lifecycle-scope-expired`.
  - A peer is an ordinary map `{name, enter, exit}` (contract L84), and `exit(scope_handle, primary_summary)` returns `some("nil")` or `err(reason, context)` (L87).
- **E2. R10 credential pattern.** SOURCE_READ: R14 contract §"Outbound HTTP client lifecycle"; `GENIA_STATE.md` L385–390; `configuration.py` `get_secret_configuration` (L492) and `declassify` (L633).
  - `web.http_send(operation, authority, timeout_ms)` takes `some(authority)` whenever protected values are present.
  - The authority's provider identity and purpose allowlist must match the fixed purpose `quote(http_send)`; a mismatch is misuse before any transport.
  - The purpose is fixed on each protected value when it is created: `secret_get(provider, key, purpose)` protects a found string with that purpose. In the HTTP pattern, Genia source calls `secret_get(..., quote(http_send))` itself.
  - A missing key gives `none("config-missing")`, with no key, value or host detail in diagnostics.
  - Declassification happens privately inside the host. `declassify` audits **once per protected value** it declassifies.
- **E3. Detectors.** SOURCE_READ.
  - `contains_protected` (`configuration.py` L532–576) traverses Outcome, List, tuple, Map, Pair and Sheet. It does **not** traverse Represented, and by its docstring not opaque objects, closures or lazy sources.
  - The authority detector (`values.py` L221–255) traverses List, tuple, Map, Outcome (value, reason, context) and Sheet. It does **not** traverse Pair or Represented.
  - `sheet_derive` and `collect_sheet_records` run no authority scan.
  - Callers of `contains_protected` outside the detector modules: `builtins.py` (output, print, log, format, render-grid, http-response, JSON boundaries, resource writes), `model.py`, `retrieval.py`, `sheet.py`, `process_execution.py`, `host_bridge.py`, `hosts/python/mcp_worker.py`.
- **E4. Outcome items through pipelines.** EXECUTED on the Python host at the pin:
  - `collect_sheet([some({a: 1})])` fails, because a top-level Outcome is not a map.
  - `keep_some` over a Flow containing `err(...)` **raises** (`keep_some expected items to be some(...) or none(...), received err`). It does not drop the `err`.
  - Reviewer probe: `collect_sheet([{a: 1}, {a: 2}])` gives shape `[[rows, 2], [columns, 1]]`.
  - The raise is **undocumented**: `keep_some.md` and `src/genia/std/prelude/flow.genia` L190–206 say only "`some` unwrapped, `none` dropped". `keep_some_else(stage, dead_handler)` calls `dead_handler` only when `stage` returns `none`, so `keep_some_else((x) -> x, ...)` also fails on an `err` item (reviewer, EXECUTED).
  - Two routes that do handle `err` items, EXECUTED on `[some({a: 1}), err("boom"), some({a: 2})]`:
    - `map` with a pattern-clause function (`f(some(v)) = ...`, `f(err(r, c)) = ...`) gives one value per item, including the failure. The probe also had an `f(err(r))` clause because a one-argument `err("boom")` matches only that clause (reviewer, EXECUTED); R2 rules that form out for reads;
    - `keep_some_else(g, dead)`, where `g` maps `some(v)` to `some(v)` and `err` to `none("read-failed")`, gives `[{a: 1}, {a: 2}]` and calls `dead` once with `err("boom")`.
- **E5. nil and Float64.** SOURCE_READ: `GENIA_STATE.md` L285–286 and L484: plain `none` and legacy `nil` both normalize to `none("nil")`, which `render_csv` writes as an empty field. L3367: "**Float64** is the host IEEE-754 binary64 value"; L1695 lists "Integer, Decimal, Rational, Float64" as CSV field kinds; L3375 defines `float64(value)`. The Python host's internal type name is `float`; the documented kind name is Float64.
- **E6. Deterministic fixtures in shared specs.** SOURCE_READ: `spec/eval/model-fixture-text-call.yaml`.
  - A case declares `input.fixtures: [r11_model]`.
  - The host then injects named fixture globals (`model_provider_fixture`, `model_credential_fixture`, `model_authority_fixture`).
  - Behavior is selected by deterministic ids in the request.
- **E7. R37.** SOURCE_READ: `r35-r37.md` §R37, planned and not active.
  - Event (a semantic fact) is distinct from Delivery (a receipt with progress or replay metadata).
  - A subscription is a Flow of events.
  - Replay and acknowledgement are provider capabilities.
  - Ordering is scoped to the source.
- **E8. Providers.** EXTERNAL_DOC; packet E has the links.
  - DynamoDB Number holds at most 38 digits; an item is at most 400 KB; `TransactWriteItems` allows at most 100 actions and 4 MB.
  - SQLite affinity is advisory, and it has no portable feed.
  - A MongoDB resume token can expire.
  - Datomic has no in-place update or delete.
  - ADBC autocommits by default.
- **E9. C++.** SOURCE_READ: genia-cpp at the pin.
  - No protected carrier.
  - `configuration_*_snapshot` and `resource_io` are unsupported (`known_host_gaps.json`, #1018).
  - Recorded evidence is 493 pass / 744 unsupported at contract `974e2dc6`.
  - The R31 roadmap and #1343 place C++ protected-value parity (`config_protected`) in **R32**.
- **E10. Lifecycle shared cases and slice names.** SOURCE_READ (corrected in v3.1, finding m1).
  - Exactly **one** shared case calls `lifecycle_*` functions: `spec/cli/r14-repeated-record-lifecycle-proving-case.yaml`, through `examples/r14_repeated_record_lifecycle_proving_case.genia` (`lifecycle_scope`, `lifecycle_repeat`, `lifecycle_context`). The YouVersion case only mentions `lifecycle_config` in its classification text. The case declares no capability, and `spec/manifest.json` has no `lifecycle` name.
  - The parity inventory's `lifecycle|R32` family (`docs/strategy/roadmap/host-parity-ungated-cases.json`) lists **two** cases, the repeated-record case and the YouVersion case. It classifies by case family; only the first calls lifecycle functions.
  - The inventory also assigns R32 other C++ rows besides `config_protected`: §C's 199 template/validation cases, 10 `flow_ext` cases and the 2 lifecycle cases; §A/§B's `resource_io`, configuration snapshot gaps and `json_strict` partial; §D's `read_file`/`write_file` legacy helpers (with `resource_io`, decision D-B); and the one `compat_pipe` case, family `compat_pipe|R32 (D-C)`, which §C resolves as a separate test-only change. This contract does not change those assignments; #1387 proposes moving host parity to host roadmaps.
  - **Baseline:** the inventory's counts come from its own pins, genia-2026 `794e6816` and genia-cpp `0a119f67` (`host-parity-inventory.md` "Evidence base"), not from this contract's baselines.
  - No shared eval or error lifecycle cases were found (reviewer, SOURCE_READ).
  - The slice IDs E32-1 through E32-12 are the roadmap's planned names (`r30-r32.md` L51). This draft keeps them and orders the slices by dependency, not by number.

- **E11. How R14 reports a failure.** SOURCE_READ: R14 contract §"Entry, work, and unwind algorithm", steps 1–3 (L180–215); `lifecycle_runtime.py` `_normalize_exception` (L144–148) and the enter, work and exit handlers (L225–270). Reviewer EXECUTED the same on the Python host.
  - A peer's `enter` or `exit` that **returns** `err(reason, context)` gives a failure record with that exact `reason` and `context`.
  - A **raise** in `enter`, `work` or `exit` is caught. The failure record's `reason` is the exception message (`str(error)` on Python, which can carry a host prefix such as a pipeline-stage wrapper) and its `context` is an empty map. Nothing escapes `lifecycle_scope`.
  - A raise in `work` gives `{peer: none("lifecycle-no-peer"), phase: quote(work), ...}` and `result: none("lifecycle-no-result")`.

- **E12. Evidence for decisions D1 and D9.** EXECUTED on the Python host at the pin, and with Python's `sqlite3`.
  - `get("email", {id: 1, email: none})` gives `some(none("nil"))`; `get("phone", {id: 1, email: none})` gives `none("missing-key", {key: "phone"})`. A present nil and an absent key are already distinguishable (D1).
  - `collect_sheet([])` gives shape `[[rows, 0], [columns, 0]]`: an empty result loses its columns on the R6 route (`GENIA_STATE.md` L1680, "Empty input yields `sheet([])`").
  - SQLite reports columns for a zero-row result: `select id, email from users where id = ?` with no match gives `cursor.description` names `['id', 'email']`. A self-join `select u.id, v.id ...` gives `['id', 'id']`, so duplicate names occur (D9).
  - `sheet(columns)` accepts `[name, values]` pairs (`GENIA_STATE.md` L1660), so a zero-row Sheet with named columns is already representable.

- **E13. SQLite read-only execution.** EXECUTED with Python 3.10.12's `sqlite3`, SQLite 3.37.2 (no Genia).
  - **`PRAGMA query_only = ON` is not enough** (finding NM-1). It refuses `UPDATE` ("attempt to write a readonly database"). But inside an open transaction, `COMMIT` still runs and ends the transaction, and `pragma query_only = off` also runs.
  - **The authorizer works.** `Connection.set_authorizer` with a callback that returns `SQLITE_DENY` for `SQLITE_INSERT`, `SQLITE_UPDATE`, `SQLITE_DELETE`, `SQLITE_TRANSACTION`, `SQLITE_SAVEPOINT`, `SQLITE_PRAGMA`, `SQLITE_ATTACH`, `SQLITE_DETACH` and the CREATE/DROP/ALTER actions refused `commit`, `rollback`, `savepoint`, a pragma, `attach`, `update`, `insert` and `delete`, each with "not authorized" at prepare time. The open transaction stayed open, and no row changed.
  - Under the same authorizer, `select id from t where id = 99` returned `[]` with `cursor.description` names `['id']`.
  - **An allow-list is stronger than a deny list** (finding p-1). An authorizer that returns `SQLITE_OK` only for `SQLITE_SELECT`, `SQLITE_READ`, `SQLITE_FUNCTION` and `SQLITE_RECURSIVE`, and `SQLITE_DENY` for everything else:
    - allowed a zero-row `select id, email ...` (columns `['id', 'email']`), an aggregate with a function (`count(*)`, `upper(email)`) and a recursive CTE;
    - refused `analyze`, `vacuum into '<file>'` (no file was created), `commit`, `rollback`, `savepoint`, `pragma user_version`, `update` and `attach`;
    - refused an `UPDATE` whose text had already been prepared and run before the authorizer was installed, so Python's statement cache does not bypass it.
  - **REINDEX depends on the presence of indexes.** On a table with no indexes, a bare `reindex` passed the allow-list, apparently without the authorizer being consulted (a no-op with nothing to rebuild). With `PRAGMA query_only = ON` set first and the allow-list installed, `reindex`, `reindex <index>` and `reindex <table>` were all refused on an indexed table inside an open transaction. A `select` still saw the transaction's own rows, and the transaction committed normally afterwards. These runs used different schemas. The first had nothing to rebuild, so it provides no evidence that the allow-list permitted a write.
  - **Restoring it:** on Python 3.10, `set_authorizer(None)` did **not** clear the authorizer; later statements still failed. Installing an allow-all callback restored normal access, and the transaction then committed normally.

## 1. Purpose and invariant

R32 makes heterogeneous data stores explicit sources and sinks for Genia pipelines without introducing:
- an ORM;
- ambient connection state;
- SQL-as-semantics;
- a second application programming model.

> Genia programs interact with data stores through ordinary Genia values and the existing Flow, Sheet, Outcome, configuration, protected-value and lifecycle semantics. A provider determines where data lives and which capabilities exist. It never changes the meaning of a **contract-defined** operation that two providers both claim to support.

The meaning of a request body (§7) is always provider-defined and is **outside** this invariant. Provider substitution is guaranteed only for contract-defined operations whose declared capabilities match.

## 2. Terms

- **DataStore.** An opaque, ordinary Genia value carrying the authority to interact with one configured data store while its owning peer is entered. It renders as `<datastore>`. It is never a map, never parseable, and never carries a host object, credential or endpoint in observable form.
- **Provider binding.** A host-installed opaque value that fixes provider family, endpoint and configuration on the host side. Genia source can hold and pass one but cannot mint or inspect it, and never supplies a connection string.
- **Capability set.** Plain closed data (§4).
- **Request.** An inert value naming a provider-qualified dialect, a provider-native body and bound parameters (§7).
- **Receipt.** An opaque result of a successful submission, holding a provider basis. It compares by R18 equality.
- **Change feeds** are not part of R32 (D6). Appendix A carries the feed design forward as input for R37.

## 3. Authority and acquisition

**A1, no ambient authority.** No DataStore exists unless a program receives one explicitly. There is:
- no default or current database;
- no global connection;
- no environment discovery;
- no lookup by name.

Execution modes inject no DataStore.

**A2, acquisition is a lifecycle peer, with R10 authority** (fixes review findings 3 and 10):

```text
datastore_peer(name, provider_binding, config_provider, authority) -> peer
```

- `config_provider` is an already-constructed R10/R13 provider, under the same rule as `lifecycle_config`.
- `authority` uses E2's authority check. It is `none("nil")` when the binding names no secret keys. Otherwise it is `some(authority)`, whose provider identity matches `config_provider` and whose purpose allowlist contains the fixed purpose **`quote(datastore_connect)`**. **The authority is checked when `datastore_peer(...)` is called** (findings M-A and m2): shape, provider identity against `config_provider`, and that the purpose allowlist contains `quote(datastore_connect)`. A missing or mismatched authority raises `datastore-misuse` there, before any scope exists, so it is a real raise and not a scope failure (E11). The check reads the authority's identity and allowlist host-side and **never calls `declassify`**, so it fires no audit event.
- **`enter`, in this order** (finding N3):
  1. For each secret key the binding fixes, the host runs the existing `secret_get(config_provider, key, quote(datastore_connect))`. The binding fixes the key names on the host side; Genia source never names them.
  2. If any lookup returns `none("config-missing")`, `enter` returns `err("datastore-unavailable", {stage: quote(acquire), cause: quote(config_missing)})`. A lookup `err` gives the same reason with `cause: quote(config_error)`. The context names no key and no value (E2). Nothing has been declassified and no provider has been contacted.
  3. The host declassifies each protected value **inside the host** with `authority`. Each declassify fires the existing R10 audit event, so **one audit event per named secret**. If the audit event for any declassification cannot be recorded, `enter` returns `err("datastore-unavailable", {stage: quote(acquire), cause: quote(audit_error)})` before any provider contact. The context names no key and no value and carries no detail from the audit mechanism. Audit events already recorded for earlier secrets stand (v3.7).
  4. The host makes one acquisition attempt. It returns `some(datastore)` or a normalized `err` (§13).
- **How this differs from E2, stated plainly.** In the HTTP pattern, Genia source calls `secret_get` and passes protected values in. Here the host calls the same `secret_get` for keys the binding fixes. This is deliberate: a program cannot point a DataStore's credentials at a different key. It reuses E2's purpose-scoped authority check, `secret_get`, `declassify` and audit unchanged, and adds no new lookup mechanism. **[D11, decided: host lookup]** The rejected alternative was for the program to pass protected values it obtained with `secret_get(..., quote(datastore_connect))`, as in E2. **The lookup depends only on the `secret_get` interface, never on which kind of source `config_provider` uses, so any secret source added to R10 later works with data stores unchanged** (D11; pluggable secret sources are #1386).
- `exit` releases the session and everything the DataStore owns. It returns `some("nil")` or `err(...)`.
- **The DataStore's validity ends when its peer's `exit` begins**, not when the scope reaches `completed`. Any use after that raises **`datastore-expired`**. Used from inside the scope (for example from an earlier-attached peer's `exit`), that raise becomes a scope failure as §13 describes; used after the scope ends (an escaped Flow), it reaches the caller as a raise.
- Work obtains the DataStore through `lifecycle_context(scope, name)`.

**A3, authority pattern R35 may adopt** (finding 17). Five rules:
1. Authority is an explicit opaque value.
2. Narrowing is allowed and widening is not.
3. Credentials come only from R10/R13, with purpose-scoped authority and an audit event.
4. Lifetime is owned by an R14 peer.
5. Ordinary absence is `none(...)` and operational failure is `err(...)`.

R35 *may* adopt these rules when its contract is written; R32 does not depend on R35. `DataStore` and `Store` stay distinct, with no conversion between keys and Locations or between Receipts and Revisions.

**A4, narrowing** (optional, may be deferred). `datastore_restrict(datastore, capability_subset)` returns the intersection. It never exceeds the parent and shares the parent's lifetime. **Capabilities limit which operations can be called, not what a provider-native request does** (finding p-2): under Q4, a `datastore_read` request may write, so a DataStore without `submit` is not write-proof. Only `datastore_read_sheet` guarantees read-only execution (TS1).

**Rejected:**
- connection strings from Genia source;
- a global registry;
- manual `close` outside R14;
- credentials as Genia-visible text.

## 4. Capabilities

`datastore_capabilities(datastore)` returns a closed map with every key present:

| Key | Type | Meaning |
|---|---|---|
| `provider` | symbol | Diagnostic family only; programs must not branch on it for semantics |
| `read`, `key_lookup`, `tabular_read`, `submit`, `atomic_submit`, `transaction` | Boolean | Operations in §6, §8, §9 and §12 |
| `change_feed`, `resume` | Boolean | **Reserved, always `false` in R32** (D6). Present so a later release can enable them without changing the map's shape |
| `dialects` | List of symbols | Provider-qualified request dialects (§7) |
| `values` | closed map | §5 admissions |

- Capabilities are truthful and fixed for the DataStore's lifetime.
- An operation whose capability is `false` returns `err("datastore-unsupported", {capability})` before any effect. For `datastore_read`, that `err` is the Flow's single item (R1a).
- `datastore-unsupported` means **only** that a capability or dialect is absent. A request that a supporting provider cannot serve is `datastore-request-invalid` (for example TS1).

## 5. Stored-value mapping

**V1, exact or explicit failure.** There is no silent widening, narrowing, rounding, coercion, float substitution or truncation, in either direction.

**V2, declared admission** (finding 15). `values` is a closed map:
- `nil: Boolean`
- `string`, `boolean`, `bytes: Boolean`
- `integer: none("unbounded") | some({min, max}) | none("unsupported")`
- `decimal: none("unbounded") | some({digits}) | none("unsupported")`
- `rational`, `float64: Boolean`
- `list`, `map: Boolean`
- `map_keys: quote(string) | quote(any)`

**Never storable:** functions, closures, Flows, Seqs, promises, refs, opaque runtime values, Pairs, Represented values and `none(reason)` other than `none("nil")`. Protected carriers and declassification authorities are not storable either, but they are **security** failures, not kind failures (V3).

**V3, validation order before any effect** (findings 12 and N1). For every value reaching a sink, in this order:
1. **Security check** (§11 S1). The E32-S detectors traverse Option/Outcome, List, tuple, Map, Pair, Represented and Sheet. A protected carrier or declassification authority anywhere they reach **raises** `protected-value: datastore.<operation>` or `declassification-authority: datastore.<operation>` (z-1).
2. **Kind check.** A never-storable or undeclared kind returns `err("datastore-value-unrepresentable", {path, kind})`.
3. **Provider range and precision checks**, with the same `err`.

After V3 succeeds, the fixture checks declared columns (§14). A mismatch uses the same error reason with the context `{kind: quote(columns_mismatch), missing, extra}` and no `path`.

Why this order: a protected value inside a container the detectors traverse, including a Pair or a Represented wrapper, always reaches step 1 and raises. A protected value hidden where no detector looks (inside a closure or an opaque value) is still never sent: step 2 rejects the enclosing kind, and the `err` context names only `path` and `kind`, never the value. Either way, no protected value reaches a provider.

`path` locates the value structurally. The value is never rendered. Details (v3.9):
- **m-1, path.** A List of steps from the outer value, each counted from 1: `{item: n}` for a List element, `{entry: n}` for a Map value, and `{key: n}` for a Map key, in R17 order. `[]` is the value itself. Map keys never appear, because they are program data (S3). In submitted change data, a fourth step kind, `{field: quote(key)}` or `{field: quote(value)}`, names the part of an op (w-4).
- **m-2, kind.** A symbol naming the failing value's kind:
  - admittable kinds: `nil`, `string`, `boolean`, `bytes`, `integer`, `decimal`, `rational`, `float64`, `list`, `map`;
  - never storable: `none`, `some`, `err`, `symbol`, `pair`, `represented`, `function`, `promise`, `ref`, `cell`, `process`, `flow`, `seq`, `sheet`, and `opaque` for anything else.

  A range or precision failure reports the value's own kind.
- **m-3, Decimal `digits`.** The number of digits in the canonical coefficient, so `12345e10` has 5. R32 does not bound the exponent.
- **m-4, non-finite Float64.** An infinity is unrepresentable, with kind `float64`, even when `float64` is admitted.
- **m-5, `map_keys: string`.** Every key must be a string, whatever `values.string` says. With `map_keys: any`, each key is checked like any other value.
- **m-6, order.** The first failure is reported, depth-first in List and Map order, with a key before its value. Within the security check, a declassification authority is reported before a protected value, as at the output sinks.

**V4, reads map totally.** A stored value with no exact Genia equivalent yields an `err` item (§6), never a lossy value.

**V5, nil and missing [D1, decided]** (finding 15).
- A provider null maps to `none("nil")` (plain `none`), the existing nil convention (E5). This requires `values.nil = true`.
- An absent field or attribute is an absent map key.
- Writing `none("nil")` writes a provider null when `values.nil` is true, and otherwise fails V3.
- Every other `none(reason)` fails V3.

*Rejected alternatives:* (b) null and absent both become `none`, which loses a distinction MongoDB and DynamoDB keep; (c) a new null value kind.

**V6, equality and ordering.** Read-back values compare by R18 equality. Map key order follows R17. Provider order is observable only through an explicit ordering in a request.

**Counterexamples:** DynamoDB's 38-digit Number and SQLite's lack of Rational make a Rational or a 39-digit Decimal unrepresentable on those providers. They fail V3; they do not degrade.

## 6. Reads

```text
datastore_read(datastore, request) -> Flow
datastore_get(datastore, key) -> some(value) | none("datastore-absent") | err(...)
```

- **R1, bounded demand [D2, decided].** The read Flow is lazy, pull-based and single-use, and contacts the provider on first pull. It pulls no provider page beyond the one needed to serve the current demand. Page size is a provider fact. **Only the fixture's page size is contracted** (§14).
- **R1a, check timing [D2 clarification].** Every local check runs **at the `datastore_read` call**, before the Flow exists and without contacting the provider:
  - the security check (V3 step 1) **raises immediately at the call**;
  - capability, dialect, kind and range failures (`datastore-unsupported`, `datastore-value-unrepresentable`) are recorded at the call and delivered as the Flow's **single item**, one `err(reason, context)`, with `provider_calls = 0`;
  - only failures the provider itself reports (an invalid body, authorization, unavailability) arrive on first pull, as the final `err` item (R2).
- **R2, item shape [D3, decided].** Each item is `some(value)`. A provider failure during iteration yields **one final `err(reason, context)` item**, always with both arguments: a §13 reason and a closed context map (finding m3). The Flow then ends. A pattern match therefore needs only one `err(r, c)` clause. A local check failure found at the call (R1a) uses the same shape, as the Flow's only item.
- **R3, finalization.** The Flow is a closeable source under the existing Flow finalization rules, recorded in GENIA_STATE.md "Seq/Flow resource lifecycle":
  - it finalizes once on exhaustion, `take`/early termination or error;
  - it is idempotent;
  - a finalization error is suppressed while a primary error propagates.
- **R4, lifetime [D4, decided]** (finding 10). A read Flow is owned by its DataStore, or by its transactional DataStore (§9).
  - When the owning peer's `exit` begins, any unfinished read is finalized.
  - **e-1, a close failure at exit is reported.** If finalizing a read fails at that moment, the owning peer's `exit` still does all of its own work: releasing the session, or committing or rolling back as T2 decides from the summary. The read's failure doesn't change that decision. Then:
    - if `exit` has no failure of its own, it returns `err("datastore-other", {stage: quote(finalize)})`;
    - if `exit` has its own failure (`datastore-other` at release, `datastore-commit-failed`, `datastore-rollback-failed`), it returns that `err`, which already makes the scope's status `error`.

    The record goes to `primary_failure` or `cleanup_failures` as for any exit failure (E1), so the scope's status is `error`. After a successful commit, the commit stays durable, as in T4's sibling-exit case. The context carries no provider text (S3). Unchanged: a finalization error while another error is propagating is still suppressed (R3), and closing a read because its pull found the DataStore expired still reports only the expiry.
  - **Rows already fetched from the provider but not yet pulled are discarded at that moment** (D4 clarification). The very next pull after expiry always raises, however much was buffered. Follow-up #1385 records the option of returning buffered rows first.
  - A later pull raises `datastore-expired`.
  - A Flow returned out of `work` cannot extend the session. Results needed beyond the scope are materialized inside it.
- **R5, key lookup.** Requires `key_lookup`. The key passes V3. Absence is `none("datastore-absent")`.
  - **r-1 (v3.10).** The key is provider-native. For the fixture it is `{collection, key}`, where `key` is any storable value. The whole key passes V3 before the call does anything.

**R6, the streaming tabular route** (finding 2). For every provider with `read`, the route to a Sheet is:

```text
datastore_read(store, request) |> keep_some |> collect |> collect_sheet
```

- `keep_some` unwraps `some(row)` items.
- If the Flow ends with `err(...)`, `keep_some` **raises** (E4). That fails `work`, which fails the scope, which rolls back any transaction (§9). A partial result is never silently treated as complete.
- **This raise is existing Python behavior that is not documented** (E4). Because T4 relies on it, it becomes a contract obligation for every host (D3). **Per D3's condition, it ships as its own separate change inside E32-3**: a RED-first shared spec, an update to `keep_some`'s reference documentation, and an independent review. It is an owned C++ host gap until C++ parity is shown.
- A program that wants to handle the failure itself must not use `keep_some_else((x) -> x, ...)`, which also fails on `err` items (E4). Two routes work (E4, EXECUTED):
  - `map` with a pattern-clause function over `some(v)` and `err(r, c)`, which turns each item, including the failure, into ordinary data;
  - `keep_some_else(g, dead)`, where `g` maps `err` items to `none(...)`, so `dead` receives the original `err` item.

  Either route also returns normally from `work`, so a transaction commits (T4).
- On this route an empty result has no columns (E12). Where the provider declares `tabular_read`, `datastore_read_sheet` (§12) keeps them.
- There is no implicit Sheet/Flow coercion.

## 7. Requests and parameters

```text
datastore_request(dialect, body, params) -> some(request) | err(...)
```

- **Q0, provider-qualified dialects** (finding 7).
  - Dialect symbols name the provider family: `quote(sqlite_sql)`, `quote(postgres_sql)`, `quote(mongo_aggregate)`, `quote(dynamo_expression)`, `quote(datomic_datalog)`, `quote(fixture)`.
  - There is **no** generic `quote(sql)`.
  - A provider accepts only its own dialects. Two providers never share a dialect symbol unless a later contract defines that dialect's portable semantics.
- **Q1, parameters, never interpolation.** Every application value enters through `params`, a positional list or a named map, and is bound by the provider's native mechanism. A provider without native parameters for a dialect does not offer that dialect.
- **Q2, validation timing.** Construction checks shape only. V3 and §11 run at use, before the provider receives anything. For reads, "use" is the `datastore_read` or `datastore_read_sheet` call (R1a); for submission and key lookup it is the call itself.
- **r-4, request shape (v3.10).** `datastore_request(dialect, body, params)` checks only that `dialect` is a symbol and that `params` is a List or a Map. Any other shape returns `err("datastore-request-invalid", {cause: quote(shape)})`. Success gives `some(<datastore-request>)`, an opaque value that never renders its body or params.
- **Q3, no universal query.** There is no query syntax, AST, optimizer or translation. Only the `fixture` dialect has contracted semantics in R32 (§14).
- **Q4, effects of a streaming read request** (finding nm-4; maintainer choice (a), 2026-12-17). `datastore_read` makes **no** read-only promise. A request is provider-native (Q3), so its effects are the provider's: for example, a SQLite `UPDATE … RETURNING` passed to `datastore_read` may change data, and inside a transaction it takes part in that transaction like any submission. Only `datastore_read_sheet` guarantees read-only execution (TS1). Programs that need a guaranteed read use `datastore_read_sheet`, or use a provider and request they know to be read-only.

## 8. Writes

**[D5, decided]** The only portable write is submitting a provider-dialect change set:

```text
datastore_submit(datastore, request) -> some(receipt) | err(...)
```

- With `atomic_submit`, the whole submission applies or nothing does. Without it, failure returns `err("datastore-partial", {...})` with no rollback promise.
- **W1.** There is no universal insert, update, upsert or delete. The reason: Datomic has no update or delete, and DynamoDB requires conditions.
- **W2.** Conditions are expressed in the provider dialect. A failed condition returns `err("datastore-conflict", {...})`.
- **W3.** One attempt. There are no automatic retries.

**Write details (v3.13).**
- **w-1, the fixture change set.** A fixture submit body is either one op map (`put` or `delete`) or a List of op maps, applied in order. With `atomic_submit`, which the fixture declares, either every op applies or none does. An empty List is a successful no-op.
- **w-2, the receipt.** Success is `some({applied: n})`, where `n` is the number of ops applied. A receipt holds no keys, values or provider data (S2, S3).
- **w-3, check order at the call.** All of these are local, before any effect, and make no provider call:
  1. the security raise on body and params (S1; this covers the change data);
  2. no `submit` capability: `err("datastore-unsupported", {capability: quote(submit)})`;
  3. dialect absent: `{capability: quote(dialects)}`;
  4. V3 on params;
  5. V3 on each op's `key` then `value`, op by op (w-4);
  6. on the fixture, the declared-column rule for each `put`, after all of V3 (§14).

  The first failure decides the call. Nothing is applied, even without `atomic_submit`, because nothing has reached the provider.
- **w-4, the change-data path.** A V3 failure in change data has `path` starting `{item: i}`, the op's position from 1 (a single op map is position 1), then `{field: quote(key)}` or `{field: quote(value)}`, then the m-1 steps inside, for example `[{item: 2}, {field: value}, {entry: 1}]`. `field` is an m-1 step kind whose names come from the contract, not program data (S3).
- **w-5, conflicts.** A `put` with `if_absent: true` on an existing key fails the whole submission with `err("datastore-conflict", {position: i, cause: quote(exists)})`, with `position` counted from 1, and nothing is applied. Deleting an absent key is not a conflict and counts as applied.
- **w-6, fixture body errors.** A body the fixture cannot run (an unknown `op`, a `scan` sent to submit, a missing `collection` or `key`, a `put` without `value`, or a non-Boolean `if_absent`) returns `err("datastore-request-invalid", {cause: quote(body)})` after one provider call, as r-5 does for reads. Nothing is applied.
- **w-7, visibility and order.** A successful submit is visible at once to later reads and `datastore_get` on the same DataStore. A `put` of a new key appends it to the collection's scan order (r-3); a `put` of an existing key replaces the value in place; a `delete` removes the item. A `put` into a missing collection creates it, without declared columns.
- **w-8, counting.** A submit that reaches the provider adds exactly one provider call, whatever the number of ops. Shared cases observe writes by reading back.
- **w-9, staging.** After E32-4 the fixture reports `submit: true` and `atomic_submit: true`; `datastore_core` stays unsupported until E32-7. The documentation carries the D8 note next to `datastore_submit`. `datastore-partial` has the context `{applied: n}`; the fixture, being atomic, never returns it.

*Deferred (D5):* (b) a capability-gated `put(key, value)`, for a later release once two proving providers agree. *Rejected:* (c) no portable write in R32.

## 9. Transactions (finding 1 and 14 fixes)

```text
datastore_transaction_peer(name, datastore_name) -> peer
```

- **T1, placement.** It must be attached **after** the named DataStore's peer, in the same scope or a descendant. `enter` exposes a transactional DataStore, the same type with narrowed lifetime.
- **T2, outcome from the primary summary.** At the transaction peer's `exit`:
  - status `quote(ok)` means commit;
  - status `quote(error)` means roll back.

  The summary reflects every failure so far, *including exits of peers attached after the transaction peer*, which exit before it (E1).
- **T3, a failed commit is never reported as success.**
  - A commit failure returns `err("datastore-commit-failed", ...)`.
  - It is the **primary failure if it is the first failure in the scope**, and otherwise a cleanup failure.
  - In every case the scope's status is `error`.
- **T3a, a failed rollback is reported** (finding N5).
  - A rollback failure returns `err("datastore-rollback-failed", ...)`.
  - A rollback happens only when the status is already `error`, so an earlier failure is already primary. A rollback failure is therefore **always a cleanup failure**, appended to `cleanup_failures`.
  - What persisted after a failed rollback is provider-defined, and the contract promises nothing about it. The fixture discards the transaction's changes anyway, so tests stay deterministic; that is a fixture fact, not a portable guarantee.
- **T4, what commits** (states E1 consequences explicitly):
  - Work that **returns** `err(...)` as data leaves status `ok`, so **the transaction commits**. To roll back, work must raise, for example by letting `keep_some` raise on a failed read (§6 R6).
  - **A nested scope that failed does not roll back by itself.** It returns an ordinary result, so work that returns it commits. Work calls `lifecycle_require(lifecycle_child(...))` directly to pass the failure on and roll back (#1399). In a pipeline, an earlier `none` or `err` skips that call, and the transaction commits.
  - **A commit is not atomic with sibling exits.** A peer attached **before** the transaction peer exits after the commit. If it fails, the scope's status becomes `error` while the commit stays durable. Programs that need "all or nothing" across several resources cannot get it from R32. There are no distributed transactions.
  - A failure in a peer attached after the transaction peer turns status to `error` before the transaction peer exits, so the transaction rolls back.
- **T5, nesting.** No nesting, savepoints or isolation levels. A transaction peer whose named DataStore is already transactional is **misuse detected at `enter`**, before any provider call. Its `enter` **returns** `err("datastore-misuse", {cause: quote(nested_transaction)})`, so the scope's `primary_failure` has that exact reason with `phase: quote(enter)` (E11).
- **T6, limits.** Provider limits (DynamoDB 100 actions / 4 MB, SQLite `BUSY`) surface as `err("datastore-limit")` or `err("datastore-conflict")`, never as silent splitting.
- **T7, lifetime.** Reads through the transactional DataStore expire when the transaction peer's `exit` begins (R4).

**Transaction details (v3.14).**

**x-1, construction.** `name` and `datastore_name` must be non-empty symbols, or the call raises `datastore-misuse: datastore_transaction_peer`. Nothing is looked up until `enter`. Reusing the DataStore's name, as in `datastore_transaction_peer(quote(db), quote(db))`, needs no new rule: R14 already refuses a peer name that shadows a context name in the same scope or an ancestor, so `lifecycle_scope` rejects it before anything is entered.

**x-2, finding the DataStore at `enter`.** `enter` looks up `datastore_name` as `lifecycle_context` does: this scope, then its ancestors.
- If nothing is found, or what is found isn't a live DataStore, `enter` **returns** `err("datastore-misuse", {cause: quote(no_datastore)})`. This covers T1 "attached after": a transaction peer attached before its DataStore's peer finds nothing.
- If the DataStore lacks the `transaction` capability, `enter` returns `err("datastore-unsupported", {capability: quote(transaction)})`.
- Both checks come before any provider call, as T5's nested check does. Work does not run (E1).

**x-3, nesting (T5), made exact.** A transaction is nested when the DataStore that `datastore_name` finds:
- is itself transactional, or
- already has an open transaction through another transaction peer, under any name.

Either way `enter` returns `err("datastore-misuse", {cause: quote(nested_transaction)})`. The second case closes a gap: two transaction peers naming the same plain DataStore, in one scope or in a parent and child, would otherwise both open one.

Check order at `enter`: x-2's lookup, then nesting, then the capability, then begin.

**x-4, the outer DataStore while a transaction is open.** Isolation levels are out of scope (T5), so what the outer DataStore would see is not portable. While a transaction is open, every operation on the outer DataStore raises `datastore-misuse: <operation>`, and work uses the transactional DataStore. A read Flow opened on the outer DataStore before the transaction began raises `datastore-misuse` on its next pull. Peers attached after the transaction peer exit before it, so they can't use the outer DataStore in their exits either; peers attached before it exit after it, and can.

**x-5, the transactional DataStore.**
- It is the same type. `datastore_capabilities` reports the same map as the outer DataStore.
- Its reads, `datastore_get`, `datastore_read_sheet` and `datastore_submit` all run inside the transaction and see its own uncommitted writes (read-your-writes).
- Nothing is visible outside it until commit. With x-4 there is no outside to see from while it is open.
- It expires when the transaction peer's `exit` begins (T7). The outer DataStore becomes usable again after that exit, and expires at its own peer's exit as now.

**x-6, provider calls and counters.**
- Beginning, committing and rolling back each add one provider call.
- `commits` and `rollbacks` count attempts, successful or not.
- Every transaction that began ends in exactly one commit or one rollback, even with no writes.
- So `enter` adds 1 and `exit` adds 1, and a refused `enter` (x-2, x-3) adds 0.
- If beginning itself fails, `enter` returns `err("datastore-unavailable", {stage: quote(begin)})`, and there is no commit or rollback.

**x-7, commit and rollback contexts.**
- `datastore-commit-failed` has the context `{}`.
- `datastore-rollback-failed` has the context `{}`.
- Both contexts are closed: no data and no provider text (S3). A real provider may add `provider_code` under `datastore-other` instead, but not here.

This fixes §16's exact `primary_failure` for `fail_commit` as `{peer: some(<transaction peer>), phase: quote(exit), reason: "datastore-commit-failed", context: {}}`.

**x-8, after a failed commit or rollback (fixture facts, not portable).**
- A failed commit applies nothing, and the fixture does not then roll back: `rollbacks` stays 0.
- A failed rollback also discards the changes, as T3a already says.
- In both cases the transaction peer's `exit` still returns its `err`, and the transactional DataStore is already expired.

**x-9, a read left open at exit.** An unfinished read on the transactional DataStore is finalized when `exit` begins (T7, R4), **before** the commit or rollback. A close failure there is reported (e-1). A pull after exit raises `datastore-expired`.

**x-10, staging.**
- The fixture reports `transaction: true`, and the loader accepts `fail_commit` and `fail_rollback`.
- With E32-7, `datastore_core` becomes **supported on Python**. The §16 transaction cases, and the (E32-7) `fail_after` case, become shared cases with `requires: [datastore_core, lifecycle]`. They are added to the C++ `datastore_core` gap.
- **The D10 checkpoint falls due** (§14): when E32-4 and E32-7 are complete, the maintainer reviews E32-CP's status and either keeps it in R32 or re-scopes it deliberately.

## 10. Change feeds: not in R32 (D6)

The maintainer deferred all change feeds to R37 (D6, 2026-12-17).
- R32 defines no `datastore_changes` operation.
- The `change_feed` and `resume` capabilities are reserved and always `false` (§4).
- Slice E32-8 is dropped. D7, which asked whether the fixture implements a feed, is moot.
- The design worked out in v1–v3.1 is carried forward, unchanged and not binding, as input for R37 in **Appendix A**.

## 11. Security (depends on E32-S; finding 6 places each rule in its slice)

- **S1, sinks** (finding 12). Each of the following is a protected sink:
  - request parameters;
  - request bodies;
  - keys;
  - submitted change data;
  - the `config_provider`/binding path at acquisition.

  As V3 step 1, before the kind check and before any provider effect, each sink rejects any value containing a protected carrier or declassification authority. It uses the E32-S detectors, which cover Option/Outcome, List, tuple, Map, Pair, Represented and Sheet. The errors are **raised**: `protected-value: datastore.<operation>` and `declassification-authority: datastore.<operation>` (z-1). A protected value hidden inside a closure or opaque value is stopped by the V3 kind check instead (§5).
- **S2, credentials** (findings 3 and N3). Credentials flow only by A2: binding-fixed keys looked up with `secret_get(config_provider, key, quote(datastore_connect))`, then declassified inside the host with `authority`, one audit event per secret. The endpoint is fixed by the host binding. Genia never supplies a connection string, so there is no string to scan. No credential appears in renderings, capabilities, receipts, Sheets or `err` contexts.
- **S3, errors.** `err` contexts **and raised messages** never include bound parameters, stored values, request bodies, keys or credentials (finding M-A: R14 copies a raised message into `reason`, E11). A raised message is the portable identifier plus the operation name only. Provider messages are reduced to a closed `provider_code` symbol where known, and otherwise dropped.
- **S4, storing secret material [D8, decided].** R32 offers **no** path to persist secret material. A program that must store one declassifies it itself with its own authority under its own purpose before passing an ordinary value. R32 adds no purpose and no special path. The rejected alternative, a `quote(datastore_store)` purpose with an in-host declassify, can be added by a later release without breaking programs.
  - **Documentation note (D8).** The R32 documentation states that data-store sinks reject protected values, that storing one requires an explicit `declassify`, and that storing a reference or a one-way hash is usually preferable to storing the secret itself.
- **S5, proof.** Synthetic sentinel secrets never appear in values, stdout, stderr, fixture storage or `err` contexts.

## 12. Sheet integration

Two routes produce a Sheet:
- **The streaming route** (§6 R6) works on every provider with `read`. On it, an empty result has no columns (E12).
- **`datastore_read_sheet`** (D9, decided: the pandas model) works where the provider declares `tabular_read`.

```text
datastore_read_sheet(datastore, request) -> some(sheet) | err(...)
```

- **TS1, capability and column description.** Requires `tabular_read`. Without it, the result is `err("datastore-unsupported", {capability: quote(tabular_read)})` before any effect. Document providers with no result description (MongoDB, DynamoDB) do not declare it.
  - **`datastore_read_sheet` never changes data** (finding N-M1). A provider declares `tabular_read` only if it can run the request **read-only**, so that a request that would write is refused **before any effect**. The result is `err("datastore-request-invalid", {cause: quote(not_read_only)})`. Inside a transaction, nothing has been applied, so a program that ignores the `err` and commits (T4) commits nothing from this call.
    - **Read-only means the request changes no data, no transaction state and no session state** (finding NM-1). Data writes, transaction control (`COMMIT`, `ROLLBACK`, `SAVEPOINT`, `RELEASE`), schema changes, `ATTACH`/`DETACH` and state-changing settings (for SQLite, any `PRAGMA`) are all refused with `not_read_only`, before any effect.
    - **SQLite uses two layers for the duration of the call** (findings NM-1 and p-1, E13):
      1. `PRAGMA query_only = ON`, set by the host before the authorizer is installed, so that no statement writes to the database;
      2. an **allow-list** authorizer (`Connection.set_authorizer`) that permits only `SQLITE_SELECT`, `SQLITE_READ`, `SQLITE_FUNCTION` and `SQLITE_RECURSIVE` and denies every other action at prepare time, so that transaction control, savepoints, pragmas, `ATTACH`/`DETACH`, schema changes, `ANALYZE` and `VACUUM` are refused.

      The allow-list is the primary guard and `query_only` provides a second layer. Both are mandatory. On its own, `query_only` allows transaction control (E13). During `datastore_read_sheet`, extension loading is disabled and no host-registered function with side effects is available on the connection.
    - A refusal by either guard returns `err("datastore-request-invalid", {cause: quote(not_read_only)})`. If a bare `REINDEX` completes without changing state or producing columns because there are no indexes to rebuild, it returns `err("datastore-request-invalid", {cause: quote(no_columns)})`.
    - **The host restores both layers on every exit path**, success, `err` or raise (findings nm-2 and p-1): first restore the previous authorizer, then restore the previous value of `query_only`. The read authorizer would refuse the restoration pragma. When restoring unrestricted access on Python 3.10, install an allow-all callback because `set_authorizer(None)` does not clear the authorizer (E13). If either restoration fails, the host retires that DataStore, and the call raises `datastore-expired: <operation>`, naming the function called (on SQLite, `datastore_read`, `datastore_read_sheet` or `datastore_submit`, which all run under the guard). Every later use raises the same way, as after its peer's `exit` begins, and that peer's `exit` still releases the session (e-3).
    - A provider declares `tabular_read` only if it can guarantee read-only execution **both inside and outside a transaction** (finding nm-2). A provider that cannot does not declare it, and `tabular_read` therefore holds for the transactional DataStore too (§4, T1).
    - **Fixture.** A `put` or `delete` body is refused locally at the call (R1a) with `err("datastore-request-invalid", {cause: quote(not_read_only)})` and no provider call (finding nm-1). Any other body that is not a runnable `scan` follows s-1.
  - When `tabular_read` is true and the request is read-only but produces no column description, the result is `err("datastore-request-invalid", {cause: quote(no_columns)})`. On the fixture, a `scan` of a collection without declared columns is detected locally at the call (R1a), with `provider_calls = 0`. Capabilities stay truthful (§4) (finding M1).
- **TS2, columns from the provider, not the rows.** Column names and order come from the provider's result description. A zero-row result keeps its columns: SQLite reports them for an empty result (E12). The Sheet is built as with `sheet(columns)` (`GENIA_STATE.md` L1660).
- **TS3, duplicate names fail.** If the description has a repeated name (SQLite reports `['id', 'id']` for `select u.id, v.id`, E12), the result is `err("datastore-columns-ambiguous", {position})`, where `position` is the zero-based index of the first repeat. No column is renamed; the program aliases in its request.
- **TS4, eager and finite.** The whole result is read into the Sheet before the call returns. There is no lazy form, so R4 expiry cannot apply to the result. For large results, use the streaming route.
  - **Size bound** (finding m6). A provider or host may declare a row limit for this call. Exceeding it returns `err("datastore-limit", {limit: quote(sheet_rows)})`, never a truncated Sheet. The fixture's limit is set per case by the seed directive `sheet_row_limit: n`. **The limit is not discoverable by programs**: it is not in the capability map (finding n3).
- **TS5, values.** Every cell follows V1–V6 and D1: a provider null is `none("nil")`, and an unmappable value makes the whole call return `err("datastore-value-unrepresentable", {path, kind})`, with `path` naming row and column. Columns carry names only; Sheets have no column types.
- **TS6, failure is returned.** Every failure is a returned `err`, never a raise, except the §13 raised identifiers (misuse, expiry of the DataStore itself, and the V3 step 1 security raise at the call, R1a). **Inside a transaction, a program that ignores the `err` and returns normally commits** (T4). The documentation states this next to the function, because it is the one way this route differs from the `keep_some` route, which raises.
- **TS7, timing.** Local checks run at the call (R1a). The provider is contacted during the call, because the result is eager.

**Sheet read details (v3.11).**
- **s-1, check order at the call.** The order follows R1a:
  1. the security raise on body and params (S1);
  2. no `tabular_read`: `err("datastore-unsupported", {capability: quote(tabular_read)})`;
  3. dialect absent: `err("datastore-unsupported", {capability: quote(dialects)})`;
  4. V3 on params;
  5. on the fixture, still local with `provider_calls = 0`: a `put` or `delete` body gives `not_read_only`; then a `scan` of a collection without declared columns, including one that does not exist, gives `no_columns` (TS1).

  Any other body the fixture cannot run (unknown `op`, missing `collection`) follows r-5. Its `err("datastore-request-invalid", {cause: quote(body)})` is returned after one provider call.
- **s-2, cell path.** The TS5 `path` starts with `{row: r}` then `{column: c}`, both counted from 1 like the m-1 steps, and continues with the m-1 steps inside the cell, for example `[{row: 2}, {column: 1}, {item: 3}]`. Columns are named by position, so no column name enters the context (S3). TS3's `position` stays zero-based.
- **s-3, cells.** The cell for column `c` is the document's value under key `c`. A null is `none("nil")`. Each cell passes V3 against the DataStore's `values` admissions. The first failure in row order, then column order, decides the whole call (m-6 applied per cell).
- **s-4, row order and paging.** Rows follow r-3. The fixture reads a Sheet in pages of 2, as a scan does: `provider_calls` and `pages_served` count each page, `items_served` counts rows read, and `finalizations` is exactly 1.
- **s-5, row limit.** With `sheet_row_limit: n`, a result of exactly n rows succeeds. The fixture stops at the first page that takes it past n and returns `err("datastore-limit", {limit: quote(sheet_rows)})`. No partial Sheet is ever returned.
- **s-6, provider failure.** With `fail_after: k` and more than k rows, the call returns the provider's `err` (on the fixture, `datastore-unavailable` with `{stage: quote(read)}`), never a partial Sheet (TS6).
- **s-7, staging.** After E32-6 the fixture reports `tabular_read: true`. The manifest capability `datastore_tabular` stays `unsupported` on Python until the SQLite proof passes in E32-9 (D9), and shared tabular cases declare `requires: [datastore_tabular, lifecycle]`. A seed with `columns: []` is a setup error. A repeated name stays allowed, to reach TS3.
- **s-8, expiry during a Sheet read (v3.12).** Like a `datastore_read` Flow (R4), a Sheet read checks that its DataStore is live before each provider page, and the owner's exit finalizes an unfinished Sheet read. A page requested after exit raises `datastore-expired`, and no Sheet is returned.
- **Counting provider calls.** Where this contract says a check makes `provider_calls = 0`, it means the call itself adds no provider call. The fixture's counter also includes acquisition, so shared cases compare the counter before and after the call.

Unchanged:
- A zero-row Sheet converted with `sheet_records` still gives `[]`, a documented limitation outside R32.
- Writing a Sheet means converting it explicitly to a change set. There is no bulk Sheet sink. ADBC/Arrow is a later non-semantic optimization.

## 13. Error taxonomy

`err(reason, context)`, with closed contexts and no data (S3):

| Reason | When |
|---|---|
| `datastore-unsupported` | Capability or dialect absent |
| `datastore-value-unrepresentable` | V2/V3/V4 failure, or a fixture declared-column mismatch (§14). The latter carries `{kind: quote(columns_mismatch), missing, extra}` without `path` |
| `datastore-unavailable` | Provider unreachable, acquisition failed, or a binding-fixed secret key is missing (A2) |
| `datastore-authorization` | Provider refused the credentials or action |
| `datastore-conflict` | Condition, constraint or concurrency failure |
| `datastore-limit` | Provider size or count limit, including a `datastore_read_sheet` row limit (TS4) |
| `datastore-partial` | Non-atomic submission partly applied; context `{applied: n}` (w-9) |
| `datastore-commit-failed` | Commit failed; context `{}` (x-7) |
| `datastore-rollback-failed` | Rollback failed (always a cleanup failure, T3a); context `{}` (x-7) |
| `datastore-columns-ambiguous` | `datastore_read_sheet` result has a repeated column name (TS3) |
| `datastore-request-invalid` | Provider rejected the body; or, under `datastore_read_sheet`, the request would write (`not_read_only`) or produced no column description (`no_columns`) (TS1) |
| `datastore-other` | Otherwise, with `provider_code` when known |

**Raised (misuse), as portable identifiers** (finding 11):
- `datastore-expired`;
- `protected-value: datastore.<operation>`;
- `declassification-authority: datastore.<operation>` (z-1);
- `datastore-misuse` for argument and peer-shape errors, and for a mismatched authority at `datastore_peer(...)`.

How a host represents a raised error is host-specific. The Python reference host uses its existing exception families.

**How errors surface inside a scope** (finding M-A, E11). Most DataStore operations run inside an R14 scope, and R14 never lets a raise escape `lifecycle_scope`:
- **Peer-owned failures are returned, not raised.** The DataStore and transaction peers' `enter` and `exit` return `err(reason, context)` with a §13 reason, including `datastore-misuse` for a nested transaction (T5), `datastore-unavailable` at acquisition (A2), and commit and rollback failures (T3, T3a). The scope's failure record carries that **exact** reason and context.
- **A raise from an operation called in `work`** (`datastore-expired`, `protected-value: datastore.<operation>`, `declassification-authority: datastore.<operation>`, `datastore-misuse`) becomes `primary_failure` with `phase: quote(work)` and `peer: none("lifecycle-no-peer")`. Its `reason` **contains** the portable identifier, possibly behind a host-specific prefix, and its `context` is host-defined (empty on Python).
- A raise from inside another peer's `enter` or `exit` is recorded the same way, with that peer and phase.
- **Outside any scope** (calling `datastore_peer(...)` with a bad authority, or pulling an escaped Flow after the scope ended) the identifier reaches the caller as a real raise.

Shared specs therefore assert, for raised identifiers inside a scope, the status, the phase and that `reason` contains the identifier, never the whole `reason` string. For returned `err` values they assert the exact reason and context.

## 14. Fixture, conformance and hosts (M2; findings 5 and 8)

**E32-1 staging clarification (#1393).** The full fixture below is the completion target. During acquisition-only testing, operation flags stay false and the host reports `datastore_core` unsupported. The incomplete provider has a distinct host-minted `datastore_fixture_authority_incomplete` so A2 reaches the missing-key check. Use `datastore_fixture_authority_mismatched` for the wrong-provider control. Only `unavailable` and `fail_exit` faults are active in this stage. Reject later directives until implemented.

**Fixture injection** (E6 pattern). A shared case declares `input.fixtures: [r32_datastore]`. The host injects:
- `datastore_fixture_binding`: an in-memory document/key-value provider with dialect `quote(fixture)` and every R32 capability true (`change_feed` and `resume` stay false, D6). Seeded deterministically per case from `input.datastore_seed`. It fixes **two** secret keys, `user` and `password`, so the per-secret audit rule is exercised (A2).
- `datastore_fixture_config` and `datastore_fixture_authority`: a synthetic R10 provider holding both keys, and its matching `quote(datastore_connect)` authority. Also injected: one deliberately mismatched authority, and `datastore_fixture_config_incomplete`, which lacks `password`.
- `datastore_fixture_audit(authority)`: the number of audit events fired for that authority. It is fixture-only, like the stats.
- `datastore_fixture_stats(binding)`: returns a closed map of counters `{provider_calls, pages_served, items_served, finalizations, commits, rollbacks}`. It is fixture-only and never a production surface.

**Fixture dialect** (the only contracted dialect). Bodies are closed maps:
- `{op: quote(scan), collection}`
- `{op: quote(put), collection, key, value, if_absent: Boolean}`
- `{op: quote(delete), collection, key}`

The fixture's **page size is fixed at 2**.

**Fixture seed and scans (v3.10).**
- **r-2, seed.** `input.datastore_seed.collections` maps each collection name to `{columns: [name, ...] (optional), items: [{key, value}, ...]}`. `generate: n` adds items with keys `1..n` and values `{n: i}`. `values` replaces the admissions map (§5 V2); by default the fixture admits every kind, with `map_keys: any`. A seed that breaks a rule fails when the case is set up. Within one collection, every item's `key` is distinct under R18 equality, including keys added by `generate`; a repeated key is a setup error (e-2).
- **r-3, scan order.** A `scan` yields `some(value)` for each item, in seed order and then insertion order. This is a fixture fact, in line with V6. Scanning a collection that doesn't exist gives an empty Flow.
- **r-5, body errors.** A body the fixture cannot run is a provider-reported failure: an unknown `op`, a missing `collection`, or a write sent to `datastore_read`. It arrives on the first pull as `err("datastore-request-invalid", {cause: quote(body)})`, after one provider call.

**Fixture tabular reads** (D9). A seed may declare `columns: [name, ...]` per collection. `datastore_read_sheet` with a `scan` body then returns those columns, including for an empty collection. Every document in such a collection must have exactly those keys: **a seed that violates this is rejected when the fixture is injected**, as a case-setup error checked by the host's own fixture tests, not by a §16 shared case (finding n2), so no Sheet ever holds an absent cell and D1's null/absent distinction is never blurred (finding m2). **Writes keep the rule** (finding n1): a fixture `put` into such a collection whose value is not a map with exactly the declared keys returns `err("datastore-value-unrepresentable", {kind: quote(columns_mismatch), missing, extra})` (findings nm-3 and p-3):
  - `missing` is the list of declared column names the value lacks, in declared order. Those names come from the case's seed, not from program data.
  - `extra` is the **count** of keys the value has beyond the declared columns. Extra keys are program data, so their text never appears in the context (S3).
  - For a non-map value that passes V3, `missing` lists every declared column in declared order and `extra` is zero. For example, putting `42` into a collection declaring `[id, email]` gives `{kind: quote(columns_mismatch), missing: ["id", "email"], extra: 0}`.
  - The check runs **after all of V3** (security, kind, then range and precision), as a local check before any effect, with `provider_calls = 0`. A seed may declare a repeated name to exercise TS3. Without declared columns, `datastore_read_sheet` on that collection returns `err("datastore-request-invalid", {cause: quote(no_columns)})` (TS1).

**Fault injection** is by deterministic seed directives in `input.datastore_seed`:
- `fail_after: n` (read fails after n items);
- `fail_commit: true`;
- `fail_rollback: true`;
- `fail_exit: true`, which makes **the DataStore peer's own** `exit` fail. It never targets another peer (finding N4).
- `sheet_row_limit: n` (TS4).
- `unavailable: true`.
- `fail_close: true`, which makes finalizing an unfinished read fail when its owner's `exit` begins (e-1).

**Sibling-peer failures** (finding N4). Cases about peers attached before or after the transaction peer use an ordinary test peer written in the case's Genia source: a map `{name, enter, exit}` whose `exit` returns `err(...)` (E1). No fixture directive is needed.

**Manifest capabilities (proposed):**
- `datastore_core` (§3–§9, §11–§13, fixture);
- `datastore_tabular` (§12 `datastore_read_sheet`, fixture);
- `datastore_sqlite` (a Python-host proving provider; provider-tagged, not portable);
- **`lifecycle`**, a new name for R14 cases. R32's lifecycle-dependent cases require it. Today exactly one shared case calls lifecycle functions, and it is not gated (E10); E32-1 gates it too. The parity inventory's `lifecycle|R32` family, which also lists the YouVersion case, is reconciled in the same slice.

**C++.**
- `known_host_gaps.json` entries for each new capability, owned by the genia-cpp host lane under #1018. Removal condition: "declares supported and the parity gate reports PARITY_OK". Target release is set at ticketing.
- **R32 carries an owned C++ `config_protected` slice, E32-CP** (finding 5). It covers:
  - the protected carrier and R10/R13 snapshots on C++;
  - the E32-S detector behavior, applied to C++;
  - the 38 `config_protected` cases, plus F6 protected-key evidence.

  It is in R32 scope as the roadmap and #1343 require. **R32 acceptance requires it [D10, decided], with a checkpoint:**
  - E32-CP starts as soon as E32-S lands.
  - When E32-4 and E32-7 are complete, the maintainer reviews E32-CP's status and either keeps it in R32 or re-scopes it deliberately: a named target release, its own issue, and a line in R32's acceptance record saying it moved and why.
  - It never slips by default.
- **Other C++ rows the parity inventory assigns to R32** (E10: templates and validation, `flow_ext`, lifecycle, `resource_io`, configuration snapshots, the `json_strict` partial) are governed by the inventory, not by this contract. #1387 proposes moving host parity to host roadmaps. **Any change to the D10 gate arising from #1387 needs a separate maintainer decision** (finding M2).
- No C++ DataStore work begins before E32-CP and C++ lifecycle pass.

**No Python-only semantics.** A shared case that passes only because of Python behavior is a contract defect.

## 15. Slice sequence (planning only; findings 6, 13 and N6)

The IDs are the roadmap's planned slice names (E10), kept so the roadmap and this contract agree. The list is in **dependency order**, so the numbers are not sequential. Each slice ships the S-rules for the sinks it introduces.

1. **E32-S (M3), the #1343 fix.**
   - `contains_protected` traverses Represented.
   - The authority detector traverses Pair and Represented.
   - `derive` and `collect_sheet` run the authority scan.
   - RED first; synthetic fixtures; independent review.
   - **Regression tests for every consumer in E3**, including `model.py`, `retrieval.py`, `process_execution.py`, `host_bridge.py`, `mcp_worker.py` and the builtins sinks.
2. **E32-1.** DataStore, `datastore_peer` with A2 lookup, authority and per-secret audit, capabilities, fixture injection, expiry; the `lifecycle` manifest name; **S2** for acquisition.
3. **E32-2.** V1–V6 (D1), including the V3 order.
4. **E32-3.** Reads, requests and `datastore_get` (D2 with R1a, D3, D4 with buffered-row discard), plus:
   - **the R6 streaming tabular route**, so the transaction slice can rely on it;
   - **S1/S3** for params, bodies and keys;
   - **a separate change, landed first within the slice (D3 condition):** the `keep_some` raise on `err`, with a RED-first shared spec, an update to the reference documentation, an independent review, and an owned C++ gap.

   Roadmap slice **E32-5** (query) folds in here, because any read needs a request.
5. **E32-6.** `datastore_read_sheet` and the `tabular_read` capability (D9, §12 TS1–TS7), proven on the fixture's declared columns. **E32-6 is not complete until its SQLite proof passes in E32-9** (D9 requires both; maintainer choice, 2026-12-17). The transaction case for this route belongs to E32-7 (m1).
6. **E32-4.** Submission (D5); **S1/S3** for change data; S4 and its documentation note (D8).
7. **E32-7.** Transaction peer, T1–T7 and T3a.
   - **D10 checkpoint** when E32-4 and E32-7 are both complete: the maintainer reviews E32-CP.
8. **E32-9.** SQLite proving provider (`sqlite_sql`), including `tabular_read` from `cursor.description`: the empty-result and duplicate-name cases (E12), and read-only execution (E13, TS1). It must show that `UPDATE`, `COMMIT`, `ROLLBACK`, `SAVEPOINT`, `PRAGMA` (including `PRAGMA query_only = OFF`), `ATTACH`, `ANALYZE`, `VACUUM INTO` and `REINDEX` (on an indexed table) passed to `datastore_read_sheet` return `not_read_only` **and leave data, transaction, session and file-system state unchanged**, both outside and inside a transaction. It must show that `SELECT load_extension('x')` is refused or fails. It must also show that both layers are restored on every path, including success, and that a statement text already run through `datastore_submit` is still refused by `datastore_read_sheet` (TS1, E13). **This completes E32-6.**
9. **E32-10.** Fixture hardening, as the non-relational proof.
10. **E32-11.** Adapter responsibilities, documentation only.
11. **E32-CP.** C++ `config_protected`, **starting as soon as E32-S lands** and running in parallel (D10).
12. **E32-12.** Gap ledger, truth audit and acceptance.

Roadmap slice **E32-8** (change feeds) is **dropped** (D6).

Every implementation slice synchronizes `AGENTS.md`, the four root documents, the specs and host docs, and its MCP profile impact.

## 16. Expected observations (fixture; all offline)

- **Acquisition** (A2).
  - With the matching authority, `work` sees `some(<datastore>)` and `datastore_fixture_audit` reports **2**, one per binding-fixed secret.
  - `datastore_peer(...)` with the mismatched authority raises `datastore-misuse` outside any scope, with audit count 0 and `provider_calls = 0`.
  - With `datastore_fixture_config_incomplete`, `enter` returns `err("datastore-unavailable", {stage: quote(acquire), cause: quote(config_missing)})`, with audit count 0, `provider_calls = 0`, and no key name in the context.
  - Pulling a Flow that escaped `work`, after `lifecycle_scope` returns, raises `datastore-expired`.
  - Using the DataStore from an earlier-attached test peer's `exit` gives a `cleanup_failures` or `primary_failure` record with that peer, `phase: quote(exit)`, and a `reason` containing `datastore-expired`.
- **Capabilities.** The closed map is returned. An unsupported operation returns `err("datastore-unsupported")` with stats unchanged.
- **Mapping.**
  - A round trip of each admitted kind is R18-equal.
  - A Rational on a seed with `rational: false` returns `err("datastore-value-unrepresentable", {path, kind})` with `provider_calls = 0`.
  - A closure value, and a Pair with no protected leaf, fail the V3 kind check with that `err`.
- **Reads.**
  - On a 1000-item seed, `take(2)` gives `pages_served = 1`, `items_served = 2` and `finalizations = 1`.
  - `take(3)` gives `pages_served = 2`.
  - With `fail_after: 3`, the items are three `some(...)` then one `err(reason, context)`. Inside a scope, the R6 route gives status `error`, `phase: quote(work)` and a `reason` containing the `keep_some` message; the `map` pattern route returns four values; the `keep_some_else` route returns three rows and calls `dead` once.
  - The pinned shared spec: `keep_some` over a Flow containing `err(...)` raises on every host.
  - **Check timing (R1a).** A sentinel secret in params raises at the `datastore_read` call, before any Flow exists. An unsupported dialect gives a Flow whose only item is `err("datastore-unsupported", ...)`, with `provider_calls = 0` after it is pulled.
  - **Buffered-row discard (R4).** On a 3-item seed (page size 2): pull 1 item inside the scope and return the Flow from `work`; after `lifecycle_scope` returns, the next pull raises `datastore-expired` although a second item was buffered.
- **Tabular reads** (§12).
  - With declared columns `[id, email]` and an empty collection, `datastore_read_sheet` gives `some(sheet)` with shape `[[rows, 0], [columns, 2]]` and those column names.
  - With two documents, the Sheet has 2 rows in declared column order, and a provider null is `none("nil")`.
  - A seed declaring `[id, id]` gives `err("datastore-columns-ambiguous", {position: 1})`.
  - A collection without declared columns gives `err("datastore-request-invalid", {cause: quote(no_columns)})` with `provider_calls = 0`, while `tabular_read` stays true.
  - A fixture `put` of `{id: 3}` into a collection declaring `[id, email]` returns `err("datastore-value-unrepresentable", {kind: quote(columns_mismatch), missing: ["email"], extra: 0})` with `provider_calls = 0`, and the collection is unchanged.
  - A `put` request to `datastore_read_sheet` on the fixture returns `err("datastore-request-invalid", {cause: quote(not_read_only)})` with `provider_calls = 0`.
  - **(E32-9, SQLite-tagged)** An `UPDATE` request to `datastore_read_sheet` returns `err("datastore-request-invalid", {cause: quote(not_read_only)})`, and a following read shows the row unchanged. Inside a transaction peer, ignoring that `err` and committing leaves the row unchanged.
  - **(E32-9, SQLite-tagged)** Inside a transaction peer that has already submitted a write, a `COMMIT` request to `datastore_read_sheet` returns `not_read_only`, and a later raise in `work` still rolls the write back. `ROLLBACK`, `SAVEPOINT`, `PRAGMA` (including `PRAGMA query_only = OFF`), `ATTACH`, `ANALYZE`, `VACUUM INTO '<file>'` (no file is created) and `REINDEX` on an indexed table also return `not_read_only`. After each refusal, **and after a successful `datastore_read_sheet`**, an ordinary submission in the same scope succeeds and commits, showing both layers were restored.
  - **(E32-9, SQLite-tagged)** `SELECT load_extension('x')` is refused or fails. No extension loads. With no indexes, a bare `REINDEX` that completes without effects returns `no_columns`.
  - **(E32-9, SQLite-tagged)** The same `UPDATE` text sent first through `datastore_submit` and then through `datastore_read_sheet` is refused the second time with `not_read_only`, and the data is unchanged by the second call.
  - With `sheet_row_limit: 1` and two documents, the result is `err("datastore-limit", {limit: quote(sheet_rows)})`.
  - **(E32-7)** Inside a transaction, with `fail_after: 1`, ignoring the returned `err` and returning normally gives `commits = 1`.
- **Submission.** An atomic invalid change set leaves the store unchanged. An `if_absent` collision returns `datastore-conflict`.
- **Transactions.**
  - Work raising gives `rollbacks = 1`.
  - Work returning `err` gives `commits = 1`.
  - With `fail_commit`, scope status is `error` and `primary_failure` is exactly `{peer: some(<transaction peer>), phase: quote(exit), reason: "datastore-commit-failed", context: {}}` (x-7).
  - Work raising with `fail_rollback`: the work failure is primary, and `cleanup_failures` holds a record whose reason is exactly `datastore-rollback-failed`.
  - A test peer attached **after** the transaction peer, whose `exit` returns `err`, gives a rollback (§14 sibling peers).
  - A test peer attached **before** the transaction peer, whose `exit` returns `err`, gives `commits = 1` and a durable change while the scope status is `error`.
  - `fail_exit` makes the DataStore peer's own exit fail. It is a cleanup failure if work or the commit already failed, and otherwise primary.
  - A nested transaction peer gives `primary_failure` exactly `{peer: some(<inner transaction peer>), phase: quote(enter), reason: "datastore-misuse", context: {cause: quote(nested_transaction)}}`, with `provider_calls` unchanged and work not run.
- **Security** (V3 step 1), each from `work` and each with `provider_calls = 0`:
  - A sentinel secret in params, a body, a key, change data, **inside a Pair** or **inside a Represented wrapper** gives status `error`, `phase: quote(work)` and a `reason` containing `protected-value: datastore.<operation>`.
  - A declassification authority in any of those positions gives the same, with a `reason` containing `declassification-authority: datastore.<operation>` (z-1).
  - A sentinel captured inside a closure fails the kind check with `err("datastore-value-unrepresentable", {path, kind})`; the context holds no value.
  - In every case the sentinel appears in no output, storage, `err` context, or failure-record `reason` or `context` (S3).

## 17. Non-goals

None of the following are in R32:
- an ORM;
- SQL syntax in Genia;
- a query AST, optimizer or translation;
- migrations;
- distributed or nested transactions, savepoints or isolation levels;
- provider administration;
- pooling;
- change feeds, subscriptions, positions or resume (deferred to R37, D6; Appendix A);
- production MongoDB, DynamoDB, Datomic, PostgreSQL, JDBC, ODBC or ADBC providers;
- a bulk Sheet sink;
- R35 or R37 semantics;
- any portability claim made by assertion.

## 18. Decisions

Made by the maintainer on 2026-12-17 and recorded on #1371 ([7814173541](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7814173541)).

| ID | Decision | Outcome | Where applied |
|---|---|---|---|
| D1 | nil vs missing vs other `none` | Default: null is `none("nil")`; absent is an absent key; other `none` is not storable | V5 |
| D2 | When a read first contacts the provider | Default (first pull), with the clarification that local checks run at the call | R1, R1a, Q2 |
| D3 | Read item shape | Default (`some` items plus a final `err`), with the condition that the `keep_some` raise ships as its own separate change in E32-3 and is an owned C++ gap | R2, R6, §15 |
| D4 | Flow escaping its owner | Default (`datastore-expired` from the owner's exit), with the clarification that buffered rows are discarded; revisit in #1385 | R4, §16 |
| D5 | Minimum write | Default: provider-dialect change-set submission only | §8 |
| D6 | Feeds in R32 or R37 | **Alternative: deferred to R37** | §4, §10, §15, §17, Appendix A |
| D7 | Fixture feed | Moot after D6 | — |
| D8 | Persisting secret material | Default (no R32 path), with the documentation note | S4 |
| D9 | Schema-carrying empty result | **Alternative: `datastore_read_sheet`** (pandas model); E32-6 completes only with its SQLite proof in E32-9 | §4, §12, §13, §14, §15, §16 |
| D10 | E32-CP in R32 acceptance | Default (required), with a checkpoint after E32-4 and E32-7 | §14, §15 |
| D11 | Who looks up a DataStore's secrets | Default (host lookup of binding-fixed keys), with the interface-only sentence; pluggable secret sources in #1386 | A2 |

Outside this contract and tracked separately, not D-labels:
- the readiness unknowns (workspace confinement of `read`, LAN exposure, WSL reboot);
- the "R32 active" (team skill) vs "Planned" (roadmap) status conflict.

## 19. Gate

Before acceptance:
1. Independent challenge: the third challenge passed v3 (subject to M-A and m1, fixed in v3.1). The fourth challenge reviewed the v3.2 decision edits ([7814636120](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7814636120)), and the fifth reviewed the v3.3 fixes ([7815503573](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7815503573)). The sixth reviewed the v3.4 fixes ([7815651446](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7815651446)), and the seventh passed v3.5 for acceptance ([7815927342](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7815927342)). **The v3.6 fixes for its minor findings have not been independently reviewed**; the maintainer decides whether to have them checked.
2. Decisions D1–D11: **done** (§18).
3. The maintainer approves the E32-S plan.

Acceptance is a maintainer act.

## Appendix A. Change-feed design carried forward to R37 (not part of R32; not binding)

Deferred by D6. This is the design from v1–v3.1 §10, kept as input for R37's event and subscription contract (`r35-r37.md`, E7). R37 may adopt, change or discard any of it.

```text
datastore_changes(datastore, from) -> Flow
```

- **F1.** Requires `change_feed`. `from` is `none("now")` (finding 16), or `some(position)` when `resume` is true.
- **F2, Event versus Delivery (E7).** Each item is `some(delivery)` or a final `err`:
  - A **delivery** is a closed map `{change, position}`.
  - A **change** is the semantic fact: a closed map `{kind, key, data}`, with `kind` a provider symbol and `key`/`data` as `some(value)` or `none("datastore-no-key"/"datastore-no-data")`.
  - `position` is opaque Delivery metadata, never part of the change.
- **F3, ordering.** Provider commit order within one feed only.
- **F4, resume.** An unresumable position returns `err("datastore-resume-unavailable", {})`, never a silent restart.
- **F5, lifetime.** Finalization and expiry follow R3/R4.
- **Boundary.** When R37 is written, its EventSource and subscription contract governs. The point of the split above is that a data-store feed could become an R37 event source without changing the change value.
- **Proof.** SQLite has no portable feed mechanism (its update hook and session extension are not feeds). A feed would need a real proving provider, not only the fixture, which was a reason for D6.

## Change table: v1 to v2

| # | Finding | Resolution |
|---|---|---|
| 1 | §9 commit claim overreaches | §9 T2–T4: primary only if first failure; work returning `err` commits; commit not atomic with earlier-attached peers; §16 observations added |
| 2 | §12 contradicts M11 | §6 R6: `keep_some` route, which raises on `err` (E4, EXECUTED) |
| 3 | Credential path skips authority and audit | §3 A2: `some(authority)` with purpose `quote(datastore_connect)`, in-host declassify, audit; S2 rewritten; S4 made decision D8 |
| 4 | M8 means two things | All open items relabelled D1–D10 with unique use; non-contract items moved out of the table |
| 5 | C++ `config_protected` missing | §14 E32-CP slice in R32, decision D10 |
| 6 | Security after the sinks | §15: each slice ships its S-rules |
| 7 | `quote(sql)` leaks one provider | §7 Q0: provider-qualified dialects; §1 invariant limited to contract-defined operations |
| 8 | §16 not testable offline | §14 fixture injection (E6 pattern), fixed page size 2, stats counters, seed fault directives; R1 page wording fixed |
| 9 | R37 overlap | §10 F2 Change/Delivery split, F6 boundary, decision D6 |
| 10 | Expiry at scope end | A2 and R4: validity ends when the owning peer's `exit` begins |
| 11 | Python exception names | §13 portable identifiers; host representation is host-specific |
| 12 | Detector blind spots, S1 vs V3 order | V2 never-admitted kinds; V3 order is kind, then security, then range; provider text left to S3 (order superseded in v3 by N1) |
| 13 | E32-S affects other sinks | §15 E32-S requires regression tests for every consumer in E3 |
| 14 | Nested-transaction detection | T5: misuse detected at `enter` |
| 15 | V5 null admission missing; Float64 | V2 adds `nil`; D1 uses `none("nil")` (E5); Float64 confirmed (E5) |
| 16 | `none("start")` ambiguous | `none("now")` |
| 17 | Cites R35 as precedent | A3 reworded so R35 *may adopt* the rules; W2 no longer cites R35 |
| 18 | Decision date | 2026-12-16 |

## Change table: v2 to v3

Second challenge: [7811331986](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7811331986). The v1 findings it marked partial are completed here: 2 by N2, 3 by N3, 8 by N4, 12 by N1 and 15 by N7.

| # | Finding | Resolution |
|---|---|---|
| N1 | V3 kind check swallowed protected values, so S1 never fired | V3 runs the security check **first**; protected carriers and authorities removed from the kind list; Pair and Represented listed as not storable but reached by the detectors first; closure-hidden secrets stopped by the kind check; §16 names the identifier per case |
| N2 | `keep_some_else` route fails on `err`; `keep_some` raise undocumented | R6 names `map` with pattern clauses and `keep_some_else` with an err-to-none stage (both EXECUTED, E4); E32-3 documents and spec-pins the raise; D3 says so |
| N3 | Audit count wrong; lookup unlike E2 | A2 `enter` steps: host `secret_get(config_provider, key, quote(datastore_connect))` per binding-fixed key, `config-missing` normalized to `datastore-unavailable` with no key, one audit per secret; difference from E2 explained; D11 added; §16 expects audit count 2 |
| N4 | `fail_exit` cannot target siblings | `fail_exit` is the DataStore peer only; sibling cases use an ordinary `{name, enter, exit}` test peer (E1, contract L84) |
| N5 | Rollback failure unspecified | T3a `datastore-rollback-failed`, always a cleanup failure; `fail_rollback` directive; §13 and §16 updated |
| N6 | Slice order and missing E32-5 | IDs kept as the roadmap's names (E10, `r30-r32.md` L51), listed in dependency order; R6 and its spec moved into E32-3; E32-5 and E32-6 fold into E32-3, with E32-6 reserved for D9's alternative |
| N7 | Float64 unverified | Not a defect: `GENIA_STATE.md` L3367, L1695 and L3375 document Float64 (E5); the reviewer's search was cut off by the rate limit |
| N8 | "Two ungated lifecycle cases" uncited | E10 names both files; E32-1 gates them |
| — | Reviewer UNKNOWN: peer `exit` return value | `some("nil") \| err(...)`, R14 contract L87 (E1) |
| — | Reviewer UNKNOWN: line citations | E3 rechecked at the pin: `configuration.py` L532–576, `values.py` L221–255; E5 lines rechecked |

## Change table: v3 to v3.1

Third challenge: [7811561530](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7811561530). No D default changed.

| # | Finding | Resolution |
|---|---|---|
| M-A | Raised identifiers do not raise inside an R14 scope | E11 records how R14 reports failures (contract L180–215, `lifecycle_runtime.py` L144–148). §13 adds "How errors surface inside a scope": peer-owned failures are **returned** `err` with exact reasons (T5 nested transaction now returns `datastore-misuse`); raises from `work` become `primary_failure` whose `reason` contains the identifier. A2 checks the authority when `datastore_peer(...)` is called, so a mismatch is a real raise outside any scope. S3 covers raised messages. §16 asserts phase plus "reason contains" for raises, and exact reasons for returned `err` |
| m1 | Lifecycle case count wrong | E10 and §14: exactly one shared case calls lifecycle functions; E32-1 gates it |
| m2 | Mismatch might fire an audit | A2: the construction-time check never calls `declassify`; §16 keeps audit count 0 |
| m3 | `err` arity not fixed | R2: the final item is always `err(reason, context)`; E4 notes why the probe had a one-argument clause |

## Change table: v3.1 to v3.2

Applies the maintainer's decisions D1–D11 ([7814173541](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7814173541)). Not independently reviewed.

| Decision | Change |
|---|---|
| D1 | V5 unchanged; E12 adds the `get` evidence |
| D2 | New R1a: local checks at the `datastore_read` call, security raises immediately, local `err` as the single item with no provider contact; Q2 says what "use" means; §16 check-timing cases |
| D3 | R6 and §15: the `keep_some` raise ships as its own separate, RED-first change at the start of E32-3, with documentation, independent review and an owned C++ gap |
| D4 | R4: buffered rows are discarded at expiry, so the next pull always raises; §16 buffered-row case; #1385 linked |
| D5 | §8 unchanged |
| D6 | §10 replaced by a deferral note; `change_feed` and `resume` reserved and false in §4; `datastore-resume-unavailable`, `expire_positions_before` and the `datastore_change_feed` manifest name removed; E32-8 dropped; §17 non-goal added; Appendix A keeps the design for R37 |
| D7 | Moot |
| D8 | S4 documentation note |
| D9 | New §12 `datastore_read_sheet`, TS1–TS7; `tabular_read` capability; `datastore-columns-ambiguous` error; fixture declared columns; `datastore_tabular` manifest name; slice E32-6 after E32-3, SQLite proof in E32-9; §16 tabular cases; E12 evidence |
| D10 | §14 and §15: E32-CP starts when E32-S lands; checkpoint after E32-4 and E32-7; never slips by default; other inventory-assigned R32 C++ rows named and left to the inventory, with #1387 linked |
| D11 | A2: the lookup depends only on the `secret_get` interface; #1386 linked |
| — | E10: the parity inventory counts 2 lifecycle cases by family, while only 1 calls lifecycle functions; both stated |

## Change table: v3.2 to v3.3

Fourth challenge: [7814636120](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7814636120). Not independently reviewed.

| # | Finding | Resolution |
|---|---|---|
| M1 | Fixture `datastore-unsupported` per collection contradicted truthful capabilities | `datastore-unsupported` means only an absent capability or dialect (§4). A supporting provider whose request yields no column description returns `datastore-request-invalid` with `cause: quote(no_columns)` (TS1), covering the fixture and SQLite `UPDATE`. §13, §14 and §16 updated |
| M2 | The #1387 clause pre-decided a change to D10 | Replaced: any change to the D10 gate from #1387 needs a separate maintainer decision |
| D9 partial | SQLite proof moved out of E32-6 | Maintainer chose option (a): E32-6 is not complete until its SQLite proof passes in E32-9; §15 and §18 updated |
| m1 | Transaction case depends on E32-7 | That §16 case is marked (E32-7), and §15 assigns it there |
| m2 | Absent fields in a fixture Sheet unspecified | A seed whose document lacks a declared column is rejected at fixture injection; §16 case added |
| m3 | §4 and R2 did not account for R1a | §4 notes that a read's `err` is the Flow's single item; R2 cross-references R1a; R1a moved next to R1 |
| m4 | `put` labelled rejected | §8: (b) deferred per D5, (c) rejected |
| m5 | E10 incomplete; baseline unstated | E10 adds the `read_file`/`write_file` helpers (D-B) and the `compat_pipe` case (D-C), and states the inventory's own pins |
| m6 | No size bound on the eager read | TS4: an optional declared row limit returns `datastore-limit`, never a truncated Sheet; fixture `sheet_row_limit`; §16 case |

## Change table: v3.3 to v3.4

Fifth challenge: [7815503573](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7815503573). Not independently reviewed.

| # | Finding | Resolution |
|---|---|---|
| N-M1 | A SQLite `UPDATE` under `datastore_read_sheet` could write before failing | TS1: `tabular_read` requires read-only execution; a write is refused before any effect with `cause: quote(not_read_only)`; SQLite uses `PRAGMA query_only` for the call (E13, EXECUTED, including inside a transaction); E32-9 must show the row unchanged outside and inside a transaction; §13 row and §16 SQLite-tagged case added. The fixture `no_columns` case is a local check with `provider_calls = 0` |
| n1 (m2 partial) | Runtime fixture writes could break declared columns | A fixture `put` into a declared-column collection must have exactly those keys, or returns `datastore-value-unrepresentable`; §16 case |
| n2 | Seed rejection had no shared-spec observable | It is a host fixture test, not a §16 shared case; the §16 bullet is removed |
| n3 | Row limit not discoverable | TS4 states it is not discoverable by programs |
| n4 | §19 step 1 stale | Cites the fourth and fifth challenges; the v3.4 fixes are unreviewed |
| n5 | Typo in §14 | Fixed |
| — | Earlier-tables link unverified by the reviewer | Checked by the author: comment 7814539494 contains the v1→v2, v2→v3 and v3→v3.1 tables |
## Change table: v3.4 to v3.5

Sixth challenge: [7815651446](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7815651446). Not independently reviewed.

| # | Finding | Resolution |
|---|---|---|
| NM-1 | `PRAGMA query_only` lets `COMMIT` through | Confirmed (E13, EXECUTED). TS1 defines read-only as no change to data, transaction or session state; SQLite uses a prepare-time authorizer instead of the pragma (E13, EXECUTED: refuses `COMMIT`, `ROLLBACK`, `SAVEPOINT`, `PRAGMA`, `ATTACH` and writes, while a zero-row `SELECT` keeps its columns); E32-9 and §16 add `COMMIT`, `PRAGMA` and `ATTACH` cases |
| nm-1 | No portable `not_read_only` case on the fixture | A non-`scan` body to `datastore_read_sheet` is refused locally with `not_read_only` and `provider_calls = 0`; §16 case |
| nm-2 | Restoring on error paths; read-only inside a transaction | The host restores its normal authorizer on every exit path (allow-all on Python 3.10, where `set_authorizer(None)` does not clear it, E13); `tabular_read` requires read-only execution inside and outside a transaction |
| nm-3 | Column-mismatch error context undefined | `{path: <first missing or extra key>, kind: quote(columns_mismatch)}`, after V3 step 1 and the kind check, local, `provider_calls = 0`; §16 case asserts it |
| nm-4 | Is a streaming read request read-only? | Maintainer choice (a): new Q4. `datastore_read` makes no read-only promise; request effects are the provider's; only `datastore_read_sheet` guarantees read-only |

## Change table: v3.5 to v3.6

Seventh challenge, PASS: [7815927342](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7815927342). Not independently reviewed.

| # | Finding | Resolution |
|---|---|---|
| p-1 | The SQLite deny list was not exhaustive and the proof cases were incomplete | TS1: SQLite uses `PRAGMA query_only` plus an allow-list authorizer (`SELECT`, `READ`, `FUNCTION`, `RECURSIVE` only), both restored on every path. E13 adds the EXECUTED allow-list run (`ANALYZE`, `VACUUM INTO`, transaction control, pragmas, `ATTACH` and writes refused; a cached `UPDATE` refused; queries and recursive CTEs allowed) and the bare-`REINDEX` observations on different schemas (clarified by q-5). E32-9 and §16 add `ANALYZE`, `VACUUM INTO`, `REINDEX`, `ROLLBACK`, `SAVEPOINT`, success-path restore and cached-statement cases |
| p-2 | Narrowing does not stop writes | A4: capabilities limit operations, not what a provider-native request does; a DataStore without `submit` is not write-proof |
| p-3 | `columns_mismatch` context could leak an extra key; check order; taxonomy | Context is `{kind: quote(columns_mismatch), missing, extra}`, with `missing` the declared names lacking and `extra` a count; the check runs after all of V3; §13 row updated; §16 case updated |
| p-4 | The record depended on editable comments | The contract now lives in `docs/design/r32-portable-data-store-contract-DRAFT.md`, with Appendix A and every change table restored in full; acceptance can cite a commit |

## Change table: v3.6 to v3.7

Amendment after acceptance, by maintainer decision [7854147701](https://github.com/m0smith/genia-2026/issues/1393#issuecomment-7854147701) (2026-12-18). Raised by the E32-1 final review (`r32-final-1ea2ad39`), which found no conflict with v3.6 and recommended recording the cause so hosts agree.

| # | Finding | Resolution |
|---|---|---|
| a-1 | v3.6 named causes only for lookup results (`config_missing`, `config_error`); an audit event that cannot be recorded had no specified cause, so hosts could report different values | §3 `enter` step 3: `err("datastore-unavailable", {stage: quote(acquire), cause: quote(audit_error)})` before any provider contact, with no key, value or audit-mechanism detail; earlier recorded audit events stand. Stated host-neutrally; no host's internals are part of the rule |

## Change table: v3.7 to v3.8

Amendment by maintainer approval on 2026-12-20, following the F5 decision on [#1399](https://github.com/m0smith/genia-2026/issues/1399).

| Point | Change |
|---|---|
| A failed nested scope inside a transaction | §9 T4 states that it commits unless work calls `lifecycle_require`, and that a pipeline can skip that call. No rule changed |

## Change table: v3.8 to v3.9

Amendment by maintainer approval on 2026-12-20, for E32-2 (#1393).

| Point | Change |
|---|---|
| `datastore-value-unrepresentable` context undefined | §5 defines `path` (m-1) and the `kind` names (m-2), so shared specs can assert the exact context |
| Admission details | §5 defines Decimal `digits` (m-3), non-finite Float64 (m-4), `map_keys: string` (m-5) and the order of failures (m-6) |

## Change table: v3.9 to v3.10

Amendment by maintainer approval on 2026-12-21, for E32-3 (#1393).

| Point | Change |
|---|---|
| `datastore_get` had no collection | r-1: the key is provider-native; the fixture's is `{collection, key}` (§6 R5) |
| Fixture seed format undefined | r-2: `collections`, `columns`, `items`, `generate` and `values` (§14) |
| Fixture scan order | r-3: seed then insertion order; a missing collection is empty (§14) |
| Request shape errors | r-4: `datastore-request-invalid` with `cause: quote(shape)` (§7) |
| Fixture body errors | r-5: `datastore-request-invalid` with `cause: quote(body)` on first pull (§14) |

## Change table: v3.10 to v3.11

Amendment by maintainer approval on 2026-12-21, for E32-6 (#1393).

| Point | Change |
|---|---|
| Sheet check order | s-1: R1a order, then the fixture's `not_read_only` and `no_columns`; other bad bodies follow r-5 (§12) |
| TS5 path undefined | s-2: `{row}`, `{column}` by position from 1, then m-1 steps (§12) |
| Cell values | s-3: value under the column key; V3 per cell; first failure decides (§12) |
| Sheet paging | s-4: pages of 2 with the scan counters; one finalization (§12) |
| Row limit edge | s-5: n rows succeed; stop at the page past n (§12) |
| Failure in a Sheet read | s-6: the provider `err`, never a partial Sheet (§12) |
| Staging | s-7: `tabular_read` true; `datastore_tabular` unsupported until E32-9; `columns: []` rejected (§12, §14) |

## Change table: v3.11 to v3.12

Amendment by maintainer approval on 2026-12-21, from the E32-6 review (#1393).

| Point | Change |
|---|---|
| Title and status were stale | Title says v3.12; status lists the implemented slices |
| nm-1 fixture note said any non-`scan` body is `not_read_only` | Only `put` and `delete`; other bodies follow s-1 (§12) |
| A Sheet read could finish after its scope exited | s-8: liveness checked before each page; exit finalizes the read (§12) |
| `provider_calls = 0` was ambiguous with acquisition counted | The call itself adds no provider call (§12) |

## Change table: v3.12 to v3.13

Amendment by maintainer approval on 2026-12-21, for E32-4 (#1393).

| Point | Change |
|---|---|
| Change set shape | w-1: one op map or a List, in order; atomic on the fixture (§8) |
| Receipt shape | w-2: `{applied: n}` (§8) |
| Submit check order | w-3: S1, `submit`, dialect, V3 on params, V3 on change data, declared columns (§8) |
| Change-data path | w-4: `{item}`, `{field}`, then m-1 steps; `field` is a new step kind (§8, §5) |
| Conflict context | w-5: `{position, cause: exists}`; deleting an absent key is not a conflict (§8) |
| Bad fixture bodies | w-6: `cause: body` after one provider call (§8) |
| Write visibility | w-7: immediate; scan order kept; a missing collection is created (§8, §14) |
| Counting | w-8: one provider call per submit (§8) |
| Staging and `datastore-partial` | w-9 (§8, §13) |

## Change table: v3.13 to v3.14

Amendment by maintainer approval on 2026-12-21, for E32-7 (#1393).

| Point | Change |
|---|---|
| Construction | x-1: two non-empty symbols, else misuse; nothing looked up until `enter`; R14 already refuses a shadowing name (§9) |
| Finding the DataStore | x-2: lookup as `lifecycle_context`; `no_datastore` misuse or `unsupported` capability, returned at `enter` with no provider call (§9) |
| Nesting | x-3: also nested when the DataStore already has an open transaction under any name; check order lookup, nesting, capability, begin (§9, T5) |
| Outer DataStore | x-4: raises `datastore-misuse: <operation>` while a transaction is open, including a Flow opened before it (§9) |
| Transactional DataStore | x-5: same capabilities; read-your-writes; expires at the transaction peer's exit (§9, T7) |
| Counting | x-6: begin, commit and rollback each one provider call; counters count attempts; exactly one commit or rollback; begin failure is `datastore-unavailable {stage: begin}` (§9, §14) |
| Contexts | x-7: commit and rollback failures have context `{}` (§9, §13, §16) |
| Fixture after failure | x-8: a failed commit applies nothing and does not roll back (§9) |
| Open reads at exit | x-9: finalized before commit or rollback; close failure ignored (§9, R4); reported from v3.17 (e-1) |
| Staging | x-10: fixture `transaction: true`; `fail_commit` and `fail_rollback` accepted; `datastore_core` supported on Python; D10 checkpoint due (§9, §14) |

## Change table: v3.14 to v3.15

Approved by the maintainer on 2026-12-21 for [the eighth review’s five findings](https://github.com/m0smith/genia-2026/issues/1371#issuecomment-7816747649) (#1393).

| Point | Change |
|---|---|
| q-1 | Disable extension loading and exclude side-effecting host functions during Sheet reads (§§12, 15–16). |
| q-2 | Restore the authorizer before the previous `query_only` setting. Raise and retire the DataStore if restoration fails (§12). |
| q-3 | Test refusal of `PRAGMA query_only = OFF` explicitly (§§15–16). |
| q-4 | A non-map passing V3 lacks all declared columns and has zero extra keys. Column mismatch contexts omit `path` (§§5, 13–14). |
| q-5 | Distinguish refused index rebuilds from a completed no-op that produces no columns (E13, §§12, 16). |

## Change table: v3.15 to v3.16

Amendment by maintainer approval on 2026-12-21, from E32-10 (#1393). v3.15 is q-1 to q-5 (E32-9, PR #1427).

| Point | Change |
|---|---|
| z-1 | The authority-rejection error gets a portable identifier, `declassification-authority: datastore.<operation>`, parallel to `protected-value: datastore.<operation>`. The raised message is exactly the identifier (S3); a scope's `reason` contains it, possibly behind a host-specific prefix (§13) (§5 V3, §11 S1, §13, §16) |

## Change table: v3.16 to v3.17

Amendment by maintainer approval on 2026-12-21, from E32-12 (#1393): decisions b, c and d.

| Point | Change |
|---|---|
| e-1 | A read that fails to close when its owner's `exit` begins is reported as `err("datastore-other", {stage: quote(finalize)})` from that `exit`, unless the exit has its own failure; it was ignored before. The fixture gains `fail_close: true` (R4, x-9, §14; decision b). |
| e-2 | A fixture seed that repeats a key within a collection is rejected when the case is set up (r-2; decision c). |
| e-3 | A failed guard restore retires the DataStore and raises `datastore-expired: <operation>`, naming the function called; this replaces an unnamed raise that had no §13 identifier. Corrected with maintainer approval the same day from a draft that used the dotted form and named only `datastore_read_sheet` (TS1, S3; decision d). |
