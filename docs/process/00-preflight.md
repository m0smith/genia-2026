# === GENIA PRE-FLIGHT PROMPT (LEAN) ===

Follow docs/process/llm-system-prompt.md.

CHANGE NAME: <short name>
CHANGE SLUG: <short-kebab-name>

GENIA_STATE.md is final authority.

HARD STOP:
Produce pre-flight only.
Do not create branches, edit files, run tests, write contracts, or commit.

---

# HANDOFF

Handoff directory:
.genia/process/tmp/handoffs/<change-slug>/

Write output to:
.genia/process/tmp/handoffs/<change-slug>/00-preflight.md

This file must be created.

---

0. BRANCH

Branch required: YES
Branch type: feature / fix / refactor / docs / exp
Branch slug: <short-kebab-name>
Expected branch: <branch-type>/<branch-slug>
Base branch: main

Rules:
- No work on main
- Branch must exist before contract
- One branch per change

---

1. SCOPE LOCK

Includes:
-

Excludes:
-

---

2. SOURCE OF TRUTH

Authoritative:
- GENIA_STATE.md
- GENIA_RULES.md
- README.md
- AGENTS.md

Additional relevant:
-

Notes:
-

---

3. FEATURE MATURITY

Stage:
[ ] Experimental
[ ] Partial
[ ] Stable

Doc wording:
-

---

## 3a. Portability Analysis

Follow docs/process/extensions/portability-analysis.md.

Complete this before proceeding to Contract.

Supported-host parity (#1341, #1387): the language release ships on the Python reference host; name each other supported host's delivery milestone (`docs/strategy/roadmap/hosts/cpp.md`) or "Later" entry for this feature, or cite an authorized exception from `docs/strategy/roadmap/host-parity-inventory.md`.

---

4. CONTRACT vs IMPLEMENTATION

Portable contract:
-

Python implementation today:
-

Not implemented:
-

---

5. TEST STRATEGY

Core invariants:
-

Expected behavior:
-

Failure cases:
-

Test approach:
-

---

6. EXAMPLES

Minimal:
-

Real:
-

---

7. COMPLEXITY CHECK

[ ] Adding complexity
[ ] Revealing structure

Justification:
-

---

8. CROSS-FILE IMPACT

Files likely to change:
-

Risk of drift:
[ ] Low
[ ] Medium
[ ] High

MCP language-knowledge impact (does this change affect knowledge an MCP client
should know about Genia, as projected by `genia_language_profile`?):
[ ] None — reason:
[ ] Affected — update the `mcp_language_profile` registry in
    `docs/contract/semantic_facts.json` (fact ids, STATE anchors, evidence) and
    regenerate `apps/mcp/mcp.genia` with `tools/gen_mcp_language_profile.py`

---

9. DOC DISTILLATION CHECK

Creates process artifacts?
[ ] YES → run Doc Distillation
[ ] NO

Adds docs/design or docs/architecture files?
[ ] YES → classify KEEP / EXTRACT / DELETE
[ ] NO

Doc drift risk:
[ ] Low
[ ] Medium
[ ] High

---

10. PHILOSOPHY CHECK

- preserves minimalism? YES / NO
- avoids hidden behavior? YES / NO
- keeps semantics out of host? YES / NO
- aligns with pattern-matching-first? YES / NO

Notes:
-

---

KILLER WORKFLOW ALIGNMENT

Does this change directly strengthen Outcome-aware validated data pipelines?

[ ] Yes
[ ] Indirectly
[ ] No

If yes or indirectly, explain how it improves at least one:
- Flow / Seq
- Outcome
- record parsing
- validation
- diagnostics
- Sheets
- CLI data processing
- value templates for validation/contracts/shapes

If no:
- Should this be parking-lot instead?
- Why is it still worth doing now?

Reference: docs/strategy/killer-workflow.md

---

11. PROMPT PLAN

Pipeline:
- Preflight
- Contract
- Design
- Test
- Implementation
- Docs
- Audit
- Distillation

---

12. HOST PARITY / CONFORMANCE

Affected hosts:
[ ] Python
[ ] C++
[ ] Other / future

Does this change portable semantics?
YES / NO

If YES:
- Spec/conformance tests added or updated:
- Python implementation updated:
- C++ implementation updated:
- Cross-host behavior verified:
- Known host gaps documented:

Can one host merge before the other?
YES / NO

If YES, temporary compatibility note:
-

Portable semantic changes must land first as shared contract/conformance
changes. Python and C++ must then both implement the change, or the temporary
host gap must be documented before merge.

---

FINAL GO / NO-GO

Ready to proceed?
YES / NO

Missing:
-
