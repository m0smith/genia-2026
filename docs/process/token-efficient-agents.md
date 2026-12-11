# Token-efficient agent workflow (pilot)

This policy reduces avoidable AI-token and review effort. It is **subordinate** to `AGENTS.md`, `GENIA_STATE.md`, the established pre-flight/change process, and all required semantic, host, conformance, independent-review, and release gates. It authorizes **no** skipped required phase, weak oracle, reclassified failure, undocumented behavior, or unsupported host claim.

## 1. Risk-based gate selection

Classify unsettled semantics separately from implementation of approved decisions. See AGENTS.md and docs/process/run-change.md. Risk tier now controls the *phase authorization boundary*, not just redundant investigation:

- **Low risk:** isolated nonsemantic typo, prose and mechanical tooling changes: one prompt, targeted checks, normal PR review.
- **Medium risk:** bounded implementation of an already approved contract, or bounded internal tooling/fixture work: a maintainer may authorize one slice from committed RED through GREEN, docs and one independent end-of-slice review. Preserve RED evidence, separate auditable commits and truthful docs; consolidate issue handoff.
- **High risk:** new/changed language semantics, Core IR contract, host interoperability, security/protected values, concurrency/distribution or release acceptance: retain separately accepted preflight, semantic contract/design and shared conformance gates; then delegate implementation as an explicitly bounded slice when ready.

Promote the risk tier and stop upon unapproved semantic choices, widening scope, novel host gaps, or failures that invalidate the approved design. Independent reviewer remains mandatory for code-bearing medium/high-risk slices. No CI, host-portability or release acceptance requirement is waived. This change takes effect only after issue #1321's process PR merges.

## 2. Read with purpose

At the beginning of each task, consult the latest `AGENTS.md` and the four authority documents (`GENIA_STATE.md`, `GENIA_RULES.md`, `GENIA_REPL_README.md`, `README.md`) in the required precedence order. First inspect their navigation, relevant headings, anchors and rules; read the sections material to the change in full. Read the full document when needed to resolve a conflict or to satisfy an explicitly required full-document review. Never assume previously quoted excerpts are current. Treat issue summaries, generated references and agent handoffs as navigation, **not** semantic authority.

## 3. Reuse verified evidence without laundering it

- Link exact issue, commit/tree, command, environment, host pin, result and reviewer evidence instead of pasting large logs or repeating settled investigations.
- Begin with changed paths and affected cases; run additional focused regressions as justified.
- Complete **all full-suite, cross-host, CI, portability and release gates when required for merge/release**, regardless of the incremental checks; avoid repeating broad suites after each intermediate commit.
- Evidence is valid only for its recorded SHA, tree, host version and execution envelope. If the candidate changes, identify what must be rerun; do not call earlier green runs exact-head proof.
- Retain red runs, unsupported cases, timeouts and known gaps. Do not retry-to-green, silently reduce required coverage or raise deadlines to manufacture a pass.

## 4. Minimize agent and prompt overhead

- Prefer concise prompts naming the issue, objective, exact candidate, changed scope, mandatory instructions and stop condition. Link existing acceptance criteria rather than restating them.
- Default to **one implementer and one independent final reviewer** for bounded code-bearing medium/high-risk slices. Avoid duplicate mid-slice reviews unless semantic or safety uncertainty warrants escalation; independence is never replaced by an implementer's self-report.
- Parallel agents only for non-overlapping worktrees and clearly separable tasks. Do not launch several agents to restate the same review.
- Record execution evidence and provenance in the task issue ledger and keep execution artifacts out of source Git per [run-change](run-change.md#execution-evidence-and-the-issue-ledger-1363). Return a short decision summary with the outcome, actual blockers, evidence link, and next action.
- Prefer a lower-cost model for mechanical, well-bounded work when supported; use deeper reasoning for semantic uncertainty, architecture, root-cause analysis and independent skeptical audits. Model choice never relaxes acceptance criteria.

## 5. Optional OpenClaw coordination (experimental)

OpenClaw may coordinate Codex, Claude Code or other agents for Genia tasks, but **it is not installed, connected, proven or required by this policy**. Use the established standalone agent process when orchestration is unavailable or less efficient. OpenClaw must read and respect the same repository guidance; a coordinator is not a new semantic authority or approval gate.

Before launching tests in a delegated worktree, follow [agent test-environment preflight](agent-test-environment.md): initialize `uv.lock` via `uv sync` where required, verify child `$HOME/.cache/uv` writability and loopback access, and retain original failed runs. The coordinator's environment does not prove that sanitized MCP child processes have the same permissions.

When OpenClaw is available:

- **Single issue intake:** resolve the issue, current candidate SHA, relevant sections, scope/risk tier, acceptance gates and existing evidence once. Give each worker a small task-specific context and link the exact GitHub source; do not forward entire historical transcripts or repeated large documents by default.
- **Explicit delegation:** default to one implementer. Route independent review to a separate agent/session when mandated; make independence, branch/worktree isolation and reviewer scope explicit. Prefer sequential handoffs to redundant simultaneous agents.
- **Bounded concurrency:** cap simultaneous sessions and expensive builds to the machine's measured resource envelope. Avoid contention-induced timeouts; do not alter the conformance deadline or change results to green. Each worker records failures and exact run provenance.
- **Durable handoff:** each issue-tracked phase or explicitly authorized bounded slice publishes its structured, append-only verified handoff to the task GitHub issue as specified by docs/process/llm-prompts.md; the coordinator maintains a compact pointer to the latest valid issue comment (decision, commit/tree, host pins, test evidence links, blockers, owner, next step). A failed comment publication blocks advancing that phase. Local tmp files, OpenClaw memory, and session summaries are convenience caches only. GitHub comments coordinate phase decisions; committed repository files remain semantic and executable truth.
- **Costs and limits:** account for coordinator tokens, each delegated session, cached/context tokens where provided, and repeated tool/test calls. Separate subscription-backed usage from API-billed usage where observable. Do not promise savings until a measured comparison shows them.
- **Safety and authority:** use minimum necessary tool permissions; separate read-only review from code-writing and GitHub mutation; preserve explicit approvals and PR/CI gates. Do not delegate secrets or protected inputs unnecessarily. A coordinator must not merge, close an issue or authorize R29 merely because all workers report success.

**Pilot gate:** first run a small, reversible coordination trial on a bounded nonsemantic task and compare completion quality, token usage and operator effort against the standalone workflow. Do not introduce a mandatory OpenClaw step or replace existing CI until the integration is actually working and reviewed.

## 6. Measure rather than assume savings

For the next **five substantial eligible tasks** after this policy is adopted, when token/usage figures are accessible, record issue/PR, task tier, model(s), input/output/cached tokens, agent count, repeated full-run count, and whether required checks passed. If token figures are unavailable, say **not measured**, not zero or estimated. Summarize at the fifth task: cost/usage per accepted change, regressions, review quality and any added delays. Compare with a grounded historical baseline only when available.

The proposed **40–60% token reduction is a hypothesis, not achieved savings or a target that outranks correctness**. Publish an ADOPT / REVISE / RETIRE assessment in a follow-up issue or PR; avoid turning this pilot into a permanent new gate without an explicit decision. This usage pilot is independent of the temporary #1226 Genia-dogfooding observations.

## 7. Prompt template

> Follow current AGENTS.md and authority documents. Work on [issue] at [exact ref]. Goal: [one measurable outcome]. Use the existing change gates and smallest justified evidence delta; preserve required full acceptance checks and all failed results. Publish detailed evidence on the issue/PR. Return decision, blockers and next action. Keep authority documentation up to date for verified shipped behavior.
