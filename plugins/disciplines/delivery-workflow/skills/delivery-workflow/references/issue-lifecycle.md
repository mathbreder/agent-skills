# Issue lifecycle

Use the repository's policy and taxonomy. The operational queue state is not the issue state. On GitHub, reuse the github-workflow process and reservation; GitHub is the source of truth for remote effects.

## States and labels

Map concepts to existing labels when authorized: implementation pending, manual validation pending, blocked, decision required, and version. Do not create an alternative taxonomy or modify review labels to hide outstanding work. If permissions are missing, report that limitation without simulating an update.

## Dependencies and decomposition

- Identify dependencies by actual issue and type (implementation, validation, decision, or external resource). Use native dependency links when available; do not invent numbers or relationships.
- Detect cycles. A validation blocker may prevent closure without preventing implementation; a mandatory gate may prevent merge/release.
- Split large activities into parts with their own acceptance criteria, clear contracts, manageable risk, and verifiable integration. Preserve traceability between the parent issue and subissues; do not duplicate execution or close incomplete children.

In journey mode, group a primary and coherent subissues into one PR; retain per-issue acceptance and reserve all members. Internal dependencies become activity edges rather than separate merges. Do not close children merely because the parent PR merged; use non-closing references for incomplete criteria. Preserve existing PRs unless consolidation is coordinated with owners.

## Acceptance and closure

- Before proposing closure, maintain a criteria matrix with observed evidence, status, and outstanding items. A merge does not prove acceptance.
- When acceptance requires manual validation that has not been performed, use a non-closing reference in the PR (for example, Refs #101) instead of Closes/Fixes/Resolves, including in commit messages that could trigger automatic closure. Check existing links and do not remove another owner's links without authorization.
- Scope changes require recorded approval and justification; all remaining criteria still require evidence. Do not treat reduced scope as an automatic waiver of acceptance.
- Close only when applicable criteria, including mandatory manual validation, have been verified and closure is authorized. Epics require completed children or children explicitly removed from scope by an authorized decision, plus integrated acceptance.
- Record the PR/integrated SHA, evidence, outstanding items, and next action; confirm the remote update before recording effects in the queue.
