# Journey acceptance scenarios (not executed)

Use disposable repositories/queues, no production credentials. Record skill versions, inputs, actual actions and evidence.

| Case | Expected |
|---|---|
| No trusted opt-in | Existing issue mode and P3 rules unchanged |
| A→B internal, C independent | Claim all, commit A before B, safely parallelize C, one PR |
| External dependency missing | Block or replan usable independent slice |
| Member claimed by another agent | Atomic group failure, no partial work, reconcile primary |
| Member already has PR | Preserve existing work, no duplication |
| Interrupted publication | Reconcile remote and claims before retry |
| P2 + P3 with opt-in | P2 blocks, P3 separate followup |
| Previous mandatory P3 | No unilateral downgrade by fix agent |
| Focused tests pass, full CI fails | No approval/merge |
| Merge to feature branch | Not default-branch integration |
| Mixed agent versions | Block unsafe eligibility migration |
| Partial acceptance | No false closure |
| No subagents | Sequential internal execution |
