# Executor A: Claude Code in GitHub Actions

`.github/workflows/executor.yml` runs Claude Code on a task brief and opens a **draft** PR. It
never merges. The design is genia-openclaw-team `proposals/operations/DESIGN-TEAM.md` §3.2,
§3.3 and §3.6. The trusted checks are `tools/executor/` and their tests are
`tests/unit/test_executor.py`.

## How a run starts

1. The OpenClaw coordinator (`m0smith-genia-bot`) posts a brief on an issue, as one fenced
   block:

       ```json executor-brief
       {"version": 1, "repository": "m0smith/genia-2026", "base": "<40-hex commit on main>",
        "branch": "exec/<issue>-<slug>", "task": "...", "acceptance": ["..."],
        "files": ["src/genia/x.py", "tests/unit/**"]}
       ```

2. The maintainer reads it, computes its hash, and comments on the same issue:

       gh api repos/m0smith/genia-2026/issues/comments/<id> --jq .body > /tmp/brief.md
       python -m tools.executor.brief hash /tmp/brief.md
       # then comment:  /execute <id> <hash>

   The hash covers the brief's canonical JSON, so the brief can't change after approval.

3. The workflow then runs four jobs:
   - **gate:** checks that the approver is the maintainer and the brief's author is the
     coordinator, by numeric user id. It also checks:
     - the brief and `/execute` are on the same issue, and the hash matches;
     - every field is valid;
     - the base commit is on `main`, and the branch doesn't exist yet.
   - **agent:** runs Claude Code on a checkout of the base.
     - It has no GitHub write token. Its only secret is the Claude token.
     - It may use files and shell only: web fetch and search aren't allowed.
     - Its commits leave the job as patch files.
   - **publish:** applies the patches to a fresh checkout of the base and checks the
     tree-to-tree diff with `tools/executor/paths.py`, run from `main`.
     - Refused: any path outside the brief's `files`, anything under `.github` or `.git`,
       any `CODEOWNERS` or `.gitmodules`, and symlinks and submodules.
     - Only after that check does it get the GitHub App token. It pushes the branch and
       opens a draft PR.
   - **report:** comments the result on the issue (the PR link, or which job failed). A
     failed run is never silent.

`main`'s ruleset requires the maintainer's code-owner review, so the app can't merge or
push to `main`.

## One-time setup (maintainer)

None of this exists yet. Until it does, every run stops at the first job that needs it.

1. **Environment `executor-agent`:** Settings → Environments → New.
   - Deployment branches: `main` only.
   - Secret `CLAUDE_CODE_OAUTH_TOKEN`: a **new** token from `claude setup-token`, not the
     repository secret that `claude.yml` uses. Separate tokens can be revoked separately.
2. **GitHub App `genia-executor`:** Settings → Developer settings → GitHub Apps → New.
   - No webhook.
   - Repository permissions: Contents read and write, Pull requests read and write,
     Metadata read. Nothing else, and no Workflows permission.
   - Install it on `m0smith/genia-2026` only.
3. **Environment `executor-publish`:**
   - Deployment branches: `main` only.
   - Variable `EXECUTOR_APP_ID`.
   - Secret `EXECUTOR_APP_PRIVATE_KEY`: the app's private key, as a `.pem` file.
4. Don't add the app or the coordinator to the ruleset's bypass list.

## Revoking the Claude token (runbook)

The executor's Claude token is a one-year subscription token, and it sits in a job that runs
model output on a public repository. If it might be exposed, act in this order.

**When to use this runbook:**
- The token appears in a log, artifact, PR or comment.
- There is usage you didn't start.
- An agent run did something unexpected with the network.
- The runner or the repository may be compromised.
- The token is near its one-year expiry. Note the creation date when you make it.

**1. Contain it at once.** These steps stop every new use from GitHub:

    gh api -X DELETE repos/m0smith/genia-2026/environments/executor-agent/secrets/CLAUDE_CODE_OAUTH_TOKEN
    gh workflow disable executor.yml -R m0smith/genia-2026
    gh run list -R m0smith/genia-2026 --workflow executor.yml --status in_progress --json databaseId --jq '.[].databaseId' \
      | xargs -r -n1 gh run cancel -R m0smith/genia-2026

For the `@claude` workflow's token, the repository secret, use
`gh secret delete CLAUDE_CODE_OAUTH_TOKEN -R m0smith/genia-2026` and disable `claude.yml`.

**2. Revoke it at Anthropic. Not yet verified.** Claude Code's docs don't say how a
`claude setup-token` token is revoked. Until this is confirmed, try in this order:
1. Look in your claude.ai account settings for a way to revoke Claude Code tokens or log out
   sessions.
2. Failing that, log out of all sessions there.
3. Failing that, ask Anthropic support to revoke it.

Then check: run `CLAUDE_CODE_OAUTH_TOKEN=<the old token> claude -p "say ok"` on a trusted
machine. It must fail to authenticate. Until it does, treat the token as live. Deleting the
secret only stops GitHub from using it.

*Open item:* replace step 2 with the confirmed procedure.

**3. Replace it.**

    claude setup-token     # copy the new token; it is not saved anywhere
    gh secret set CLAUDE_CODE_OAUTH_TOKEN --env executor-agent -R m0smith/genia-2026
    gh workflow enable executor.yml -R m0smith/genia-2026

**4. Look back.**
- Read the logs and `agent-output` artifacts of recent executor runs for the token, and
  for network use the brief didn't call for.
- Record what happened on the executor's tracking issue.

**The app key:** if `EXECUTOR_APP_PRIVATE_KEY` may be exposed, open the app's settings,
generate a new private key and delete the old one, then update the secret. To stop all
pushes at once, suspend the app's installation.

## Known limits

- **The agent has network access.** Claude Code's sandbox isn't a security boundary, so the
  workflow doesn't rely on it. A model following hostile text could send the Claude token
  out.
  - The limits on this: the agent reads only the repository at a commit on `main` and a
    brief the maintainer approved by hash; it can't fetch web pages; the token lives only in
    that job; and the runbook above.
- **No review of the brief's content.** The gate checks who approved it and its form, not
  whether the task is wise. That is the maintainer's reading before `/execute`.
- **A failed agent run isn't published.** Its patches stay in the run's `agent-output`
  artifact for 90 days.
