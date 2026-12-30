# C3: hermetic shared cases for configuration snapshots

Status: **accepted contract** (maintainer approval, merged in #1484 on 2026-12-29). It changes
the shared-case input format. It changes no language behaviour.

**Implemented (slice 1):**
- the fixture: `tools/spec_runner/loader.py` (`validate_config_snapshot`), `host_executor.py`, and
  the Python adapters (`hosts/python/exec_config_snapshot_fixture.py`);
- the cases: 37 `spec/eval/c3-config-*.yaml`;
- the unit tests: `tests/unit/test_c3_config_snapshot_fixture.py`.

Scope: C++ milestone C3 (`docs/strategy/roadmap/hosts/cpp.md`), the
`configuration_environment_snapshot` and `configuration_dotenv_snapshot` capabilities
(`spec/manifest.json`), and the gap entries for them in `spec/known_host_gaps.json`
(tracking issue #1018). The pilot that runs C3 is genia-openclaw-team#19, Phase 3.

## 1. Problem

Both hosts implement the R10 environment source and the R13 `.env` source:
- **Python:** `src/genia/configuration.py`, `construct_provider`;
- **C++:** genia-cpp `src/config_host.hpp`, from E32-CP, genia-cpp #71.

Neither capability has any shared case. No case in `spec/` declares `requires:` for either
of them, so the parity gate cannot show that C++ conforms, and C3 cannot be marked done
(cpp.md, rule 2).

They can't be written today, because a shared case has no way to say what the environment
holds or what a `.env` file contains. The existing configuration cases that use
`config_standard` (`spec/eval/config-standard-composition.yaml` and others) snapshot the
**real** process environment and look for a real `.env` file. They are not hermetic.

## 2. The fixture

A case opts in with a named fixture and a seed, following the R32 `datastore_seed` pattern
(`docs/design/r32-portable-data-store-contract.md`, "Fixture injection"):

```yaml
input:
  fixtures: [config_snapshot]
  config_snapshot:
    environment: {APP_PORT: "8080", APP_MODE: ""}   # the whole environment the program sees
    files:                                          # exact path → UTF-8 text
      ".env": "APP_PORT=9090\n# comment\nAPP_NAME='demo'\n"
    file_bytes:                                     # exact path → bytes, as lowercase hex
      "bad.env": "415050ff3d310a"
    read_fail: ["locked.env"]                       # paths whose read fails
    environment_unavailable: false
    dotenv_unavailable: false
```

**Rules.** A host must follow all of these when the fixture is present:

- **F1, environment.** The environment snapshot is exactly `environment`. Omitted, it is
  `{}`. The real process environment is never read.
- **F2, files.** A `.env` read looks up its path, as the exact string the program passed,
  in `files` (encoded as UTF-8), then in `file_bytes`. A path in neither map, and not in
  `read_fail`, is **absent**: Python raises `FileNotFoundError`, and C++ returns `nullopt`.
  The real filesystem is never touched, and no path is resolved, normalized or made relative.
- **F3, read failure.** A path in `read_fail` fails to read. The Python adapter's callback
  raises an `OSError` that is not a `FileNotFoundError`, and the C++ callback throws
  `std::runtime_error`. Both hosts then give the existing `config-provider-failure`, stage
  `acquire`.
- **F4, unavailable.** `environment_unavailable: true` or `dotenv_unavailable: true` removes
  that callback, so the source reports `config-source-unavailable`.
- **F5, the seed is validated at setup.** These are setup errors, not case results:
  - **environment keys** follow R10's key rule (`configuration.py` `_valid_key`): a non-empty
    string with no NUL. Values are strings, and may be empty;
  - **paths** are non-empty, NUL-free strings, and no path appears twice across `files`,
    `file_bytes` and `read_fail`;
  - **`file_bytes`** values are lowercase hex of even length (`[0-9a-f]*`);
  - **the unavailable flags** are booleans. `environment_unavailable: true` cannot be combined
    with `environment`, even an empty `environment: {}`, and `dotenv_unavailable: true` cannot be combined with any of
    `files`, `file_bytes` or `read_fail`;
  - **unknown keys** are rejected.

  Validation lives in `tools/spec_runner/loader.py`, beside `validate_datastore_seed`.
- **F5a, the wire format.** The runner sends the validated seed unchanged as
  `input.config_snapshot` in the adapter request, as it does for `datastore_seed`.
  `file_bytes` stays hex on the wire, and each adapter decodes it. An adapter may rely on the
  runner's validation, but it must still refuse a seed it can't apply (bad hex, an unknown
  key) as a request error, never by guessing.
- **F6, scope.** The fixture applies to the `eval` and `error` categories. It is standalone:
  it cannot be combined with `modules` or another fixture. Adding `cli` and `flow` is a
  later decision.
- **F7, no other effect.** The fixture changes only the two snapshot callbacks. Lookup
  semantics, Outcomes, precedence and every error shape are the existing R10 and R13
  contract, and GENIA_STATE remains the authority.

**Capability gating.** A case that uses `environment` declares
`requires: [configuration_environment_snapshot]`. A case that reads a `.env` declares
`requires: [configuration_dotenv_snapshot]`, and declares both if it uses both. A host that
doesn't declare a capability skips the case; that is the existing gate rule.

## 3. Cases (written RED-first in the next slice)

| # | Case | Requires | Expected (summary) |
|---|---|---|---|
| E1 | An environment value is visible | env | `config_get` gives `some("8080")` |
| E2 | Empty is not missing | env | `some("")`, and `none("config-missing")` for an absent key |
| E3 | The environment is the whole snapshot | env | a key from the real environment (`PATH`) is missing |
| E4 | Environment unavailable | env | `err("config-source-unavailable", {source_index})` |
| E5 | Values source beats environment | env | precedence by source order |
| D1 | Optional `.env` absent | dotenv | an empty source at its index; the provider succeeds |
| D2 | Required `.env` absent | dotenv | `config-provider-failure`, with context `{source_index, source_kind: dotenv, stage: acquire}` |
| D3 | Read failure | dotenv | the same as D2 |
| D4 | `.env` unavailable | dotenv | `config-source-unavailable`, stage `acquire` |
| D5 | BOM, CRLF, and an unterminated final line | dotenv | the values parse |
| D6 | Blank lines, comments, spaces and tabs around entries | dotenv | the values parse |
| D7 | Quoting and the escapes `\\`, `\"`, `\n`, `\r`, `\t` | dotenv | exact strings |
| D8 | Duplicate key | dotenv | `config-source-invalid`, stage `parse` |
| D9 | Invalid UTF-8 (`file_bytes`): a stray continuation byte, an encoded surrogate (`ed a0 80`), an overlong form (`c0 af`) | dotenv | `config-source-invalid`, stage `decode`, one case per form |
| D10 | Rejected forms: `export`, a multiline value | dotenv | `config-source-invalid`, stage `parse`, one case per form |
| D10a | Interpolation is not expanded: `A=${B}` and `A="${B}"` | dotenv | the literal `some("${B}")`, not an error |
| D12 | Other grammar rejects: an unsupported escape (`"x\q"`), an unterminated quote, text after a closing quote (`'x'y`), a mid-word `#` (`x#y`), a backslash in an unquoted value, a stray CR (one not followed by LF), a key starting with a digit, a BOM that isn't leading (in an unquoted value or at the start of a later line; inside quotes a BOM is accepted) | dotenv | `config-source-invalid`, stage `parse`, one case per form |
| D13 | An inline comment after whitespace (`A=x #c`) | dotenv | `some("x")` |
| D11 | No path or content leaks | dotenv | the Outcome rendering contains neither the path nor a sentinel value |
| S1 | `config_standard` precedence: overrides > arguments > environment > `.env` | env, dotenv | the fixed indices 0 to 3 |
| S2 | `config_standard(…, path)` requires its exact path | env, dotenv | the D2 shape at index 3 |
| O1 | Malformed arguments, with a `read_fail` `.env` | env, dotenv | exactly `err("config-source-invalid", {source_kind: arguments, stage: parse})`, with no `source_index`: argument syntax is checked before any acquisition |
| O2 | Two failing sources | env, dotenv | the earliest failing source's error (`environment_unavailable` at index 2 beats a required absent `.env` at index 3) |

The exact expected text comes from running each case on Python, the reference host, and is
reviewed in the RED PR. Claude checked D9, D10, D10a, D12 and D13 on the Python CLI at `0be87d25`,
using real temporary `.env` files. Each gave the result shown.

**Not in shared cases.** These stay in host unit tests, as R10 and R13 already require: the
timing of the snapshot (later mutation is invisible), read-once, and the order in which
callbacks are called. O1 and O2 show only the result of that order. A shared case can't
mutate the host environment.

## 4. Slices

1. **genia-2026 (Claude):** loader validation, the `config_snapshot` input field in
   `host_executor.py` and the protocol, Python adapter injection, and the cases. Python
   passes them at once, because it already implements the behaviour. The new cases are the
   RED for C++, where they are skipped until C++ declares the capabilities.
2. **genia-cpp (Codex, through `run-codex.sh`):** the adapter reads `input.config_snapshot`
   and installs the matching `config_host::Host` callbacks for that request. Then genia-cpp
   declares both capabilities `supported`.
3. **genia-2026:**
   - bump the genia-cpp pin;
   - remove the two gap entries once the gate reports `PARITY_OK`;
   - update the matrix;
   - mark C3 done in cpp.md.

**Host growth.** Each host gains only adapter plumbing, the reason "host edge" in
`docs/architecture/smallest-host.md`, with no new runtime behaviour. Each host-growing PR
carries a `Host growth:` line, and the bloat review runs on it.

## 5. Follow-up, not in this contract

The existing non-hermetic configuration cases (§1) could move onto the fixture. That would
change cases that pass today, so it is a separate, later decision.
