# Release Examples

Status: Published. One page per completed release, plus explicitly labeled
active-release pages for delivered slices, with runnable examples.

Each release page shows one or more small, copy-pasteable examples for what that
release actually delivered — enough to run in under a minute and see the behavior
described in `GENIA_STATE.md` / `docs/strategy/release-roadmap.md` for real.

These pages are illustrations, not the authority on implemented behavior.
`GENIA_STATE.md` remains authoritative; if a page and `GENIA_STATE.md` disagree,
`GENIA_STATE.md` wins and this page has drifted.

## Releases

- [R1 — Killer Workflow Foundation](R1.md)
- [R2 — Native Test Kernel](R2.md)
- [R3 — Native Test Expansion Wave 1](R3.md)
- [R4 — Lifecycle Generalization](R4.md)
- [R5 — Native Test Migration / Genia-Facing Coverage Wave 1](R5.md)
- [R6 — Data Workflow Hardening](R6.md) ✓ COMPLETE
- [R7 — Web Serving Ergonomics](R7.md) ✓ COMPLETE
- [R8 — Server Execution Mode](R8.md) ✓ COMPLETE
- [R9 — Value Templates & Representations](R9.md) ✓ COMPLETE
- [R10 — Configuration & Secrets](R10.md) ✓ COMPLETE
- [R11 — AI Composition](R11.md) — COMPLETE; E11-1 through E11-8 delivered
- [R12 — Retrieval & Grounding](R12.md) — COMPLETE; E12-1 through E12-9 delivered
- [R13 — Configuration Resolution Ergonomics](R13.md) — COMPLETE; E13-1 through E13-8 delivered
- [R14 — Composable Lifecycles](R14.md) — COMPLETE; E14-1 through E14-15 delivered
- [R15 — Validated Value Modeling](R15.md) — COMPLETE; E15-1 through E15-9 delivered
- [R16 — Multi-Host Conformance Infrastructure](R16.md) — COMPLETE; E16-0 through E16-8 delivered
- [R17 — Numeric and Ordered-Map Portability Contract](R17.md) — COMPLETE; E17-0 through E17-3 delivered
- [R18 — Portable Value Equality](R18.md) — COMPLETE; E18-0 through E18-7 delivered
- [R21 — Numeric Source and Portable Representation](R21.md) — COMPLETE; E21-1 through E21-5 delivered
- [R22 — Exact Numeric Runtime](R22.md) — COMPLETE; E22-1 through E22-11 delivered
- [R23 — Numeric Representation and Interchange](R23.md) — COMPLETE; E23-11 skeptical audit PASS
- [R24 — C++ Minimal Conforming Host](R24.md) — COMPLETE; E24-8 skeptical audit PASS
- [R25 — C++ Stateful Runtime and Concurrency](R25.md) — COMPLETE; E25-5 skeptical audit PASS
- [R26 — C++ REPL and Data Bridges](R26.md) — COMPLETE; `repl`, `bytes_utf8`, `json_strict` all `PARITY_OK`
- [R28 — Genia MCP Server](R28.md) — COMPLETE; authentic VS Code + GitHub Copilot run 3 PASS (runs 1 and 2 failed and were repaired: amendment A5, ledger R28-H47)
- [R29 — Sheet Record Pipelines](R29.md) — implementation merged; Experimental on the Python reference host
- [R30 — Sheet Shaped Computation](R30.md) — ACCEPTED 2026-11-25
- [R31 — Relational Sheet Operations](R31.md) — Python operations available, parity and acceptance pending
- [R32 — Portable Data Stores](R32.md) — ACCEPTED 2026-12-21; every slice except E32-8 (dropped, D6) implemented on the Python reference
- [R33 — Structured Diagnostics](R33.md) — Python structured diagnostics implemented; Phase 8 audit PASS 2026-12-25; C++ deferred to C5; #1415 deferred (D4 deviation); acceptance pending

## Process

A release example page is part of what "done" means for a release, not an
afterthought. See `docs/process/05-doc.md` section 6a and
`docs/strategy/release-roadmap.md` for when a page is created/updated.
