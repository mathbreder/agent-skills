# Validation and integration gate

## 1. Gate contract

Identify the commands and checks actually required by the project's instructions and CI. For each control, record the command, working directory, environment/versions, SHA and base, result, exit code when applicable, duration, and redacted evidence. Classify as passed, failed, pending, not-run, not-applicable, or unknown; justify absence or non-applicability. A mandatory gate must pass; do not substitute a skip or missing evidence for a failure. Informational checks are non-blocking unless project policy says otherwise.

| Control | Requirement |
|---|---|
| Lint and static analysis | According to the stack and policy |
| Type checking | When applicable |
| Unit and integration tests | Required suite, including relevant regressions |
| Build and packaging | Applicable artifacts |
| E2E, smoke, and security | When required by risk or policy |
| Review and remote CI | Required checks and approvals for the exact candidate |

Use synthetic data, trusted dependencies, and separate environments; preserve locks, logs, and useful artifacts without secrets. Do not use commands that hide exit codes, disabled hooks, or silent autofix. Inspect changes produced by gates. If a gate fails, classify the cause and record the smallest recovery action; do not claim that an environmental outage proves approval.

In journey mode, run focused checks on intermediate activity commits and full required checks on the integrated candidate, including applicable E2E and negative paths. Do not require separate full PR cycles for internal activities. Existing mandatory hooks, remote gates and exact-SHA validation remain binding; changing their placement requires independent authorization and evidence. Reviewers distinguish blocking findings and optional followups using trusted policy.

## 2. Prepare the candidate

1. Confirm the remote, target branch and actual remote SHA, activity HEAD, valid reservation, clean worktree, and diff scope. Do not rely on stale local references.
2. Update the candidate against the current base according to policy (permitted merge or rebase). Resolve conflicts in your own worktree, review the diff, and rerun gates on the resulting SHA.
3. Validate the combination with the target, not just the feature branch. When a merge queue or synthetic merge check exists, verify its association with the head/base; do not treat CI from another commit as evidence.
4. Before publishing or integrating, recheck base/head/reservation and confirm authorization. If they changed, reconcile and revalidate. Coordinate a single integrator per target; if mutual exclusion cannot be guaranteed, do not integrate in parallel.

## 3. Choose the integration path

**Protected PR or review policy:** publish only the authorized branch/PR, respecting checks, reviewers, protection rules, merge queue, and configured strategy. Do not approve your own PR or replace independent review. Use an expected-head mechanism when available; leave integration to the server when it controls the gates. Do not merge while a mandatory gate is pending or unknown.

**Explicitly authorized local Git integration:** only when the project permits direct integration. In your own integration worktree, start from the confirmed target and construct the merge using the permitted strategy (for example, git merge --no-ff BRANCH to preserve a merge commit). Run gates on the exact integration commit; publish only that commit through a fast-forward update, without force or bypass. If the remote target changed, stop, rebuild, and revalidate. Do not modify the original checkout.

## 4. Recovery and cleanup

- Failure before merge: do not integrate; preserve the branch and evidence.
- Conflict or failure after a local merge but before publication: do not push. Preserve the isolated candidate; fix and revalidate it, or discard only your own worktree when demonstrably safe. Do not alter the user's primary checkout.
- Failure after remote merge: confirm remote state and impact, record an incident or follow-up, and use a fix or revert through an authorized workflow. Do not rewrite shared history.
- Ambiguous push/merge response: inspect the remote before retrying. Do not confuse ancestry with acceptance; squash/rebase require evidence of the PR and integrated commit.
- Cleanup: confirm that work was published/integrated or explicitly preserved; inspect relevant tracked, untracked, and ignored files; leave the worktree and use git worktree remove without force. If it refuses, preserve the environment and report it. Delete only your own local branch that is demonstrably integrated and contains no exclusive work, accounting for the merge strategy. Never force deletion or automatically delete remote branches.

Record the integrated SHA, remote result, post-integration checks when required, and cleanup state. If a step was not performed, say so.
