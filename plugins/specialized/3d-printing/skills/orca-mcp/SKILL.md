---
name: orca-mcp
description: "Connect, diagnose and safely operate the local OrcaSlicer MCP server, discover tools, inspect state, manage jobs and dialogs, and troubleshoot nightly transport errors."
---

# Orca Mcp

## Establish a session

- Confirm the user's target Orca instance and build. Prefer the application's Preferences > General > AI features > MCP server setup and its Add to an agent configuration. Use native Streamable HTTP or the documented native stdio adapter if the installed build supports it. Default endpoint is loopback port 13619 at /mcp, but read actual configuration. Keep tokens and discovery files private.
- For nightly 2.6.0-dev 77e54242 with the observed invalid chunk framing, see [our optional JSON-only bridge](../generate-3mf/references/orca-mcp.md). It is not full MCP transport or a replacement for authentication. Do not enable it automatically.
- Discover with the client's tool list, then app_state. If available, tool_search finds commands by task and tool_describe returns their schema; tool_call invokes a discovered unlisted command. Do not load every deferred tool up front.
- Record current project, modified presets, active tab, selection, open dialogs and jobs. Check capability flags for CAD and script restrictions. If not connected, stop MCP operations and provide local setup instructions; offline geometry work belongs to [generate-3mf](../generate-3mf/SKILL.md).

## Operation protocol

1. Separate reads from edits. Work on a new project/copy when possible. Do not discard unsaved work or overwrite, delete, install, transmit, change printer state or grant permissions without specific authorization.
2. Prefer semantic commands over UI automation. A call with default/menu arguments can open a dialog instead of completing the intended change; verify actual schema and status. Read dialog fields using app_state and answer only the particular authorized prompt. Never register a broad automatic confirmation rule or accept unexpected warnings.
3. A running or dialog-blocked response with a job ID is not failure or completion. Observe app_wait with for=job and that ID, or read the actual dialog. If timeout occurs, inspect before retrying. Do not resend a mutation whose outcome is unknown.
4. Re-read state after mutations. Distinguish object, part, instance, plate indices and durable IDs; use ID guards when schema supports them. Consume pagination until complete. Check refusal codes, not only human wording. Use app_log for diagnosis if available; redact private paths, tokens, credentials and sensitive data.
5. Use widgets, window inspection and gestures only when the semantic command cannot express the authorized operation. Prefer stable labels and semantic locators; no arbitrary click-through. Screenshots only when requested or necessary to resolve ambiguity.

## Failure recovery (mandatory)

Treat transport errors, timeouts, cancellation failures and malformed responses as unknown outcomes, not proof that an operation failed. Before a mutation record target identity, intended change, relevant before-state and job ID if available. After failure follow [recovery recipes](references/recovery.md).

- Stop dependent mutations. Reconnect only to the confirmed instance and inspect current jobs, dialogs, target state and relevant artifacts using discovered read tools.
- Classify the outcome as running, blocked, completed, confirmed not applied, partially applied or unknown. Wait for running jobs; resolve only authorized dialogs; verify completed work. Retry a mutation only when the prior attempt is confirmed terminal and not applied, or when a verified idempotent operation cannot duplicate effects.
- Bound recovery: by default at most two additional read attempts per failed read and one reconciled mutation retry per logical operation. Use a finite wait budget appropriate to the job; do not cancel merely because a wait expires. Stop earlier for authorization, schema or persistent connection errors. Do not reset budgets by switching tools.
- If evidence remains missing, report the affected scope as blocked or pending. Continue independent work only if shared scene/job state is known safe. A screenshot failure does not establish orientation; a cancel failure does not establish cancellation.

## Choose the domain

| Task | Skill |
|---|---|
| End-to-end production batches and multi-plate planning | [orcaslicer-print-planning](../orcaslicer-print-planning/SKILL.md) |
| Import, arrange, plate membership, transformations, repair | [orca-scene](../orca-scene/SKILL.md) |
| Missing or interrupted layers, thin miniature features requiring geometry changes | [mesh-thin-feature-repair](../mesh-thin-feature-repair/SKILL.md) |
| Fine lettering, tiny openings and embossed two-color detail | [orca-fine-detail-printing](../orca-fine-detail-printing/SKILL.md) |
| Settings, profiles, process tuning | [orca-settings](../orca-settings/SKILL.md) |
| Support, modifiers and mesh editing gizmos | [orca-supports-modifiers](../orca-supports-modifiers/SKILL.md) |
| Filaments, colours, purge and painting | [orca-multicolor](../orca-multicolor/SKILL.md) |
| Slice, preview, estimate and export | [orca-slicing](../orca-slicing/SKILL.md) |
| Physical calibration tests | [orca-calibration](../orca-calibration/SKILL.md) |
| Editable native CAD | [orca-cad](../orca-cad/SKILL.md) |
| Replays, scripts, bug reproduction | [orca-automation](../orca-automation/SKILL.md) |
| Orca Python plugins | [orca-plugin-development](../orca-plugin-development/SKILL.md) |

Read [version and source coverage](references/source-map.md) and [local acceptance scenarios](references/acceptance.md). The current build must be probed; source design documents and successful upstream examples are not local test evidence. No automatic printer control.

## Source references

- [Official development reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/development.md)
- [OrcaSlicer design: mcp-server](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/mcp-server.md)
- [OrcaSlicer design: mcp-tools](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/mcp-tools.md)
