---
name: orca-automation
description: "Create and validate OrcaSlicer MCP replays, restricted Python scripts, repeatable batches and bug reproductions; troubleshoot jobs and test a development instance without altering production state."
---

# Orca Automation

First follow [orca-mcp](../orca-mcp/SKILL.md). Use the connected server's actual tool schemas and current state; the names below are discovery anchors, not a promise that every build exposes them.

## Choose the smallest mechanism

- Use direct commands for one operation. Use replay_run for a deterministic sequence with explicit assertions. Use script_run only for computations or loops that require code and only on trusted, reviewed scripts. Never use unrestricted scripts to circumvent permissions.
- Discover replay and script schemas first. Record build, data directory, input hashes, project/preset baseline and expected outputs. Keep user artifacts separate from test fixtures.

## Replay design

1. Create an explicit step list (tool, args, expected result) using the discovered schema. Re-read state at boundaries; check JSON pointers and supported matchers. Use variables for user-supplied paths, not embedded personal paths or secrets.
2. Fail on unexpected steps. An optional step is appropriate only for a documented, deliberately tested refusal with a subsequent invariant check. For a dialog-blocked operation track the job, answer only the authorized prompt and wait. Do not auto-dismiss unsaved changes or permission prompts.
3. Inspect all step results, passed flag, failures and output paths. Export a replay only to a new approved path. Replay export may omit read calls, so add explicit state checks rather than assuming the recording proves invariants.
4. For Python, inspect app_state.python.scripts_unrestricted and script_search_api if available. Use documented orca API and JSON results. Do not run network/subprocess/file operations beyond the user-authorized inputs/outputs; never ask the user to loosen restrictions simply to make a task pass. Report permission failure. Treat restricted mode as an application policy rather than a complete sandbox.

## Resumable batches

Use [batch manifest protocol](references/batch-manifest.md) and [batch_manifest.py](../../scripts/batch_manifest.py) for multi-item work. Persist an independent plan before mutations and checkpoint intent before each operation, observed outcome afterward. Resume only after checking source/profile fingerprints, artifact hashes and live scene/job state. A checkpoint is not proof of current state. Reconcile unknown jobs before retrying; preserve unrelated validated items.

For headless multi-plate batch generation, validation, and optional isolated slicing, use [multiplate_pipeline.py](../../scripts/multiplate_pipeline.py), delegating CLI flags and `inherits` resolution to [orca-cli](../orca-cli/SKILL.md) and layout routing to [orca-plate-nesting](../orca-plate-nesting/SKILL.md). Production runs require explicit FDM compatibility metadata (no silent `PLA` default) and resolve/propagate sequential `by object` gantry clearance parameters upfront before nesting.

## Reproduce bugs

Use a separate trusted Orca build/data directory and minimal synthetic inputs; record OS/build and expected vs observed behavior. Read official development instructions for launch flags and headless/display requirements. Never use real printer jobs or credentials in tests. Capture logs and screenshots only as necessary; sanitize output. Distinguish reproduced failures from design-document hypotheses. Include a replay and assertions for a regression where supported; never claim a test ran when no live instance is connected.

## Source references

- [Official replays reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/replays.md)
- [Official python reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/python.md)
- [Official development reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/development.md)
- [OrcaSlicer design: mcp-server](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/mcp-server.md)
- [OrcaSlicer design: mcp-tools](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/mcp-tools.md)
- [OrcaSlicer design: python-plugin-async-bridge](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/python-plugin-async-bridge.md)
