# Wave planning and continuity

## Execution record

Before launching activities, record the delivery identifier, repository, target, base SHA, associated item and reservation when applicable, publication authorization, activities and dependencies, exclusive resources, and gates. Use the calling workflow's persistent mechanism for GitHub workflows; do not create a second queue. For standalone execution, use an accessible durable record when available; without proven mutual exclusion, do not coordinate multiple orchestrators.

| Activity field | Synthetic example |
|---|---|
| ID / source | A / issue #101 |
| Acceptance | New contract validated by positive and negative tests |
| Depends on | None |
| Exclusive write scope | Schema and fixtures |
| Resources | Exclusive disposable database |
| Base / head | Confirmed SHA / SHA after commit |
| State | planned, running, ready, blocked, integrated |
| Evidence | Gates, PR, commit, redacted logs |

Activity states do not replace the official GitHub queue states. Record transitions, reasons, and confirmed effects before proceeding. Do not mark an activity integrated until the target confirms it.

## Journey-mode waves

Distinguish internal edges (verified intermediate commit/contract on the journey branch), external implementation edges (verified authorized base), validation-only dependencies and decisions. Do not turn layer boundaries into separate PRs by default. Pin the base and reserve the entire group; integrate internal commits serially into the journey branch, then validate the combination. Prefer two independent activities only where justified; no rigid two-task wave. Record one integrator, member acceptance and resources. Invalidate evidence on contract changes; block unmet external hard dependencies.

## Example DAG

- Wave 1: A (shared contract), B (independent documentation).
- Wave 2: C (backend, depends on A), D (frontend, depends on A). Run in parallel only after confirming they do not compete for generated files, lockfiles, databases, or other writable resources.
- Wave 3: E (integrated E2E, depends on C and D).

If A fails, B may continue, but C, D, and E remain blocked. If C changes A's contract, replan D and E; do not retain stale evidence. Integrate serially, revalidating each candidate against the current base. When dependent PRs must await approval or merge, record the waiting state; do not poll indefinitely.

## Resumption

After interruption, reconcile the reservation, worktree, Git state, HEAD, remote target, PRs, and checks. If the effect of a publication is unknown, confirm whether it occurred before retrying. Do not take over another owner's reservation based on age alone. Preserve partial work and useful artifacts; shut down only resources confirmed to belong to your execution.
