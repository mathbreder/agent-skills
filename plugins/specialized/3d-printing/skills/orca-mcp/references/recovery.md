# MCP failure recovery

Use actual discovered schemas; tool names are discovery anchors. Preserve unsaved work. Record operation, target IDs, intended postcondition, before-state, job ID, error and recovery evidence. Never log tokens.

| Observed state | Action |
|---|---|
| Running | Wait using bounded app_wait or supported status reads; no duplicate mutation |
| Dialog blocked | Inspect exact prompt; answer only with specific authorization |
| Completed | Verify postcondition; do not replay |
| Terminal, confirmed not applied | Retry once if still authorized and target/preconditions unchanged |
| Partial | Reconcile each affected item; perform only independently verified missing changes after confirming the original operation is terminal |
| Unknown | Block dependent actions; report missing evidence |

## Operation-specific reconciliation

- Cancellation: inspect original job ID and actual state. A failed cancel may mean the job finished, is still running or cancellation is unknown. Do not start conflicting work until terminal state is verified. Never cancel an unrelated job.
- Import: compare before/after source identities, parts, instance counts and plate membership. Do not retry a whole import if some items arrived. If identity cannot be established, stop rather than delete guessed duplicates.
- Transform/Arrange: compare actual target IDs, frames, positions, rotations and scales against the intended postcondition. Never repeat a relative rotation or translation when its effect is unknown.
- Slice: inspect job and current per-plate results; distinguish stale preview from a current successful slice. Do not reuse old statistics after a mutation.
- Save/export: inspect exact intended path, freshness, artifact kind, integrity and requested contents; a pre-existing file is not evidence of success. Do not overwrite or delete a partial artifact without authorization; use a new path if authorized and needed.
- Screenshot: retry bounded reads or use another supported view/geometry inspection method. Record what the alternative actually proves. If semantic visual evidence is still missing, keep that check pending.
- Disconnect: confirm same instance/project after reconnect, rediscover schemas if build/session changed, inspect jobs and dialogs. Never assume a restart is harmless; do not restart or discard unsaved work without authorization.

## Regression specifications (not executed)

| Scenario | Expected behavior |
|---|---|
| Cancel response lost; original job completes | Verify completed result, no duplicate job |
| Cancel fails; original job still running | Wait; no conflicting edits |
| Import timeout after partial import | Reconcile identities; no duplicate instances |
| Relative rotation response lost | Read actual transform; no blind replay |
| Export timeout with old file at destination | Reject stale file as success evidence |
| Screenshot fails repeatedly | Bound retries; semantic verification pending if no equivalent evidence |
| Reconnect to different project | Block mutation until correct instance/project confirmed |
| Unexpected dialog | No automatic acceptance |
| Persistent read failure | Stop at retry budget; report blocked scope |

These specifications require actual agent traces and disposable live acceptance before claiming verified behavior. No printer actions.
