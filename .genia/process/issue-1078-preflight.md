# #1078 bounded test-infrastructure preflight — iteration 1

Authorization: https://github.com/m0smith/genia-2026/issues/1078#issuecomment-7491162799
Base: `7871cf783a47466a6433218b289841a47e2bec5a` (live main verified 2026-12-07).
Owner: native Codex; medium-risk implementation of unchanged R16 contract.
Branch: issue-1078-adapter-test-deadline. No new release scope.

## 1. Scope lock
Includes host-mode CLI test, closely coupled test helpers; runner README only if
implemented infrastructure documentation changes. Excludes production runner,
protocol/deadlines, shared specs, capabilities, pins, language, Core IR, MCP,
workflows, R31 and release-owned files. This preflight is process evidence.

## 2. Sources and contract
STATE section 0 and README Multi-Host Direction define current infrastructure;
RULES and REPL describe unchanged language/host behavior. R16 E16-1/E16-2
contract defines six-state classification and caller-configured bounds, explicitly
leaving numeric deadlines to design. Runner default is 10 seconds. The 0.5-second
CLI option exists only to make the fixture hang finish promptly; unfortunately
it also bounds capabilities and every non-hanging interpreter startup. #1073
reported stdout-leak misclassified as timeout on loaded pristine main. Historical
contract status snapshots do not override current STATE or capability evidence.
No conflicting semantic decision found.

## 3. Maturity and contract vs implementation
N/A: test infrastructure; no maturity or capability claim changes. Python tests
exercise Python subprocess/CLI/OS mechanics under AGENTS testing placement rule.
C++ consumes unchanged protocol; no C++ implementation or gap is introduced.
No new portable observable behavior or shared semantic test is appropriate.

## 4. Test/design plan
Preserve deterministic RED: parameterize existing six-outcome integration with
an adapter launcher delayed 0.75 seconds before executing the same real fixture.
This crosses the old 0.5-second request bound without CPU oversubscription.
GREEN: taxonomy test uses normal default deadline for real capabilities and five
non-hanging outcomes; inject only timeout classification for hang at the runner
executor seam. This separates reporting from elapsed-time enforcement, rather
than inflating a deadline for a real one-hour hang. Keep all original summary,
per-case and exit-code assertions. Existing protocol hang and timeout/cancel/
success descendant-ownership tests retain real deadline and cleanup coverage.
Focused protocol/executor/CLI/cleanup partition, three CLI repeats, bounded xdist
with one CPU pressure worker, normal shared conformance and full regression.
No retry-to-green; preserve every failure and stop on unexplained failures.

## 5. Examples and complexity
Minimal: delayed fixture ok response remains a real JSON subprocess exchange.
Realistic: delayed six-case run preserves exact taxonomy and nonzero exit.
Classification: Python host-internal infrastructure, not Genia semantic authority.
Reveals existing structure; one timeout seam rather than readiness protocol,
per-case production timeout redesign, retries or arbitrary deadline inflation.

## 6. Cross-file/docs impact
Only test implementation changes expected. Four authority documents, book,
cheatsheets, shared specs and generated MCP profile need no edits because no
implemented/documented user behavior, language knowledge or host claim changes.
Keep this conclusion under review and STOP if it changes. Drift risk medium:
ensure timeout reporting stub cannot replace genuine hung-adapter coverage.
Documentation/distillation: retain useful rationale in module/helper docstrings;
no new infrastructure contract in runner README is expected.

## 7. Portability analysis (seven fields)
1. Portable authority: unchanged STATE section 0 / R16 E16-1/E16-2.
2. Representation/boundary: unchanged per-request JSON subprocess protocol v1.
3. Shared executable evidence: unchanged spec suite; no new portable behavior.
4. Capability applicability: existing manifest vocabulary unchanged; no new gate.
5. Host claims/evidence: none changed; Python mechanics only, no C++ expansion.
6. Host delivery/gaps: no runtime delivery needed; no new temporary host gap.
7. Truth documentation: four authorities remain accurate without semantic edits;
   no MCP language-profile knowledge impact.
One host may merge first: yes, because this changes tests only, no compatibility gap.

## 8. Philosophy and phases
Preserves minimalism and explicit behavior; keeps semantics out of adapters;
pattern-first design unchanged. Required infrastructure supports trustworthy
conformance rather than adding a competing product feature.
Sequence: preflight -> separately committed observed RED -> GREEN referencing
RED -> applicable checks -> docs/distillation assessment -> fresh independent
Claude ACP combined maintainability/truth review -> clean exact-SHA revalidation
-> draft PR and consolidated issue handoff -> #1361 measurements. Contract/design
are clarified here under the authorized bounded-slice exception, not new semantics.

## 9. Environment, overlap and authority boundary
Live main matches selected base. Open PR inventory inspected: #1358 R31 owns
no allowed test paths; other open PRs do not overlap. No related implementation
PR exists. CPU quota unlimited, 16 visible cores, ~11 GiB available RAM; load
~0.12; no active test/build workload observed. Limit xdist to 2 workers using
PYTEST_XDIST_AUTO_NUM_WORKERS=2 and at most one pressure worker, sequential runs.
Do not compile C++ or run release workflows. Stop on competing release work.
Live config: Discord disabled with disabled DM/group policies; channel status
empty; coordinator child allowlist empty and spawn denied; agent-to-agent off.
Gateway process started after config modification, loopback IPv4/IPv6 listeners,
local/token auth. MCP server names only genia and github-genia, no controller;
current tool inventory has no controller mutation endpoint. No permission change.
This proves current local-only ingress, not adversarial OS execution isolation.
#1226 is CLOSED; its observation reminder is no longer applicable.

## 10. Decision
GO for the explicitly authorized test-only slice. 2026-12-07, Codex.
External CI remains subsequent required acceptance evidence, not a local claim.
No merge, closure, branch deletion, automatic correction loop or R31 authority.
