# Activity brief

Complete before delegation; do not send secrets, personal data, or production access.

```text
Delivery / activity: <ID>
Objective and verifiable acceptance criteria:
Source issue/PR (if any):
Target, confirmed base SHA, and satisfied dependencies:
Calling workflow reservation (non-secret reference, if associated):
Exclusive worktree, branch, and environment:
Allowed files/contracts:
Prohibited files/contracts:
Exclusive resources (database, ports, data, artifacts):
Changes requiring an orchestrator decision:
Validation commands, working directory, and mandatory gates:
Expected evidence and blocking conditions:
Project commit rules:
```

The agent implements only the assigned scope. If it discovers an out-of-scope dependency, shared contract, or file, it records a blocker and requests replanning; it does not bypass the restriction. It must not push, merge, close issues, modify another owner's reservations, or remove another owner's worktrees. It must not change gates, defaults, or policies to manufacture success. Stage paths explicitly and review the diff; do not include local data, credentials, or disposable artifacts. Use commit trailers only when required and truthful.

## Return report

- State (ready or blocked), base SHA, and actual head SHA.
- Changed files, implemented/preserved behavior, acceptance criteria, and evidence.
- Executed commands, exit codes, versions/environment, results, redacted evidence, and unexecuted controls.
- Risks, contract changes, new dependencies, decisions, and unverified work.
- Worktree state and created resources that need preservation or cleanup.

The report guides review; it does not replace the orchestrator's verification.
