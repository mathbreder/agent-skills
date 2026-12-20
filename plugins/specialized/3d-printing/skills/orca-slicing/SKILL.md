---
name: orca-slicing
description: "Slice OrcaSlicer projects, inspect preview, estimate time and material by plate, compare slicing results, and export native 3MF, sliced G-code 3MF, G-code or STL through MCP."
---

# Orca Slicing

First follow [orca-mcp](../orca-mcp/SKILL.md). Use the connected server's actual tool schemas and current state; the names below are discovery anchors, not a promise that every build exposes them.

## Execution

1. Confirm desired artifact and target plates. A native .3mf project preserves editable scene/settings; a sliced .gcode.3mf or G-code file is a different deliverable. Use [orca-scene](../orca-scene/SKILL.md) and [orca-settings](../orca-settings/SKILL.md) to verify membership, placement, printer/nozzle, materials and warnings. Validate sequential printing clearance manually; do not infer it from fit.
2. When slicing is requested, call plate_slice with the explicitly selected plate(s) or all. Track running jobs rather than issuing duplicate slices. Wait for the current operation and inspect each plate's outcome, not only the top-level status. If a change invalidates the preview, slice again before statistics/export.
3. Use plate_slice_stats with the supported include options for features, layers, objects and view. Report time as slicer estimate, model/support/flush/tower grams separately when returned, total filament and changes; total includes flush in the referenced implementation. Do not double count. Sum comparable plates only after confirming all succeeded. Costs require actual filament prices and consistent units; label incomplete metrics. Use [print-cost-estimation](../print-cost-estimation/SKILL.md) for energy, machine, material and labor costs, failed-attempt reserves and per-unit pricing.
4. Save an editable project with project_save to a new absolute .3mf path, or export a copy using project_export format=3mf. Export G-code, sliced_3mf, STL or toolpaths only if requested and supported. For example, after verified slicing discover project_export's schema and supply format=sliced_3mf, explicit path and plate selection. Do not use project_save for .gcode.3mf. Never set overwrite by default.
5. Verify the artifact exists, matches expected kind and requested plates; for 3MF optionally use [our local inspector](../../scripts/inspect_3mf.py). Reopen the editable project in the target slicer only when it will not discard unsaved work. Report estimated time, material, warnings and validation limitations.

## Validation states

Record independent states per item and relevant plate/artifact, using pass, fail, pending or not_applicable, with evidence and reason. Not_applicable is allowed only when the requested deliverable does not require that check; unavailable evidence is pending.

| State | Evidence required for pass |
|---|---|
| geometry_validated | Source identity, required dimensions and functional geometry checked against requirements |
| layout_validated | Expected membership, instance counts, functional orientation, placement and clearance checked against actual scene |
| slice_succeeded | Current requested plate job completed successfully |
| preview_validated | Current preview inspected for required features, support, transitions and relevant warnings |
| artifact_validated | Requested saved output exists and its kind, contents and required layout match the independent plan |
| physical_tested | Actual physical test evidence supplied or observed; never inferred from digital checks |

A later state cannot establish an earlier one. In particular, a successful slice does not establish geometry or layout correctness. Invalidate affected evidence after source, transform, arrangement, profile, material or other relevant changes; obtain fresh evidence before accepting the affected result. Do not mark a failed or pending mandatory check as passed based on a pilot, aggregate job status or artifact existence.

For editable unsliced projects, slice and preview may be not_applicable if not requested; physical testing is not required for digital delivery unless explicitly requested. For requested sliced outputs, current slice and preview checks are mandatory. Report partial completion with item IDs, failed/pending checks and reasons. Keep unvalidated estimates separate from accepted production totals.

## Batch statistics provenance

Use [batch accounting contract](../print-cost-estimation/references/batch-accounting.md). Record plate identity, current scene/profile fingerprint, slice job evidence, raw seconds and consumed grams by material slot, total grams, available support/purge breakdown and warnings. Preserve raw precision; round only presentation. Invalidate statistics after any relevant geometry, layout, material, profile or event change. Unknown fields remain unknown, not zero. Do not aggregate stale or unvalidated plates into accepted production totals. Verify output identity and requested kind separately from slice success.

## Preview quality

Apply [preview quality gates](references/preview-quality.md) to each requested nonempty plate before claiming preview validation. Use [acceptance specifications](references/preview-acceptance.md) for negative cases. Missing evidence remains pending. Preserve the independent validation states above.

## Printer boundary

If explicitly asked for read-only live status, printer_status can report the connected device's available telemetry; check identity and stale/missing data. Do not issue printer_send, print_start, pause, resume, stop or any hardware-changing command from this skill. Do not click a print dialog's confirmation. A slice/export success is not physical readiness.

## Source references

- [Official output reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/output.md)
- [Official project-file reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/project-file.md)
- [OrcaSlicer design: mcp-tools](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/mcp-tools.md)
- [OrcaSlicer design: printer-agent](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/printer-agent.md)
- [OrcaSlicer design: layer-cooling-time](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/layer-cooling-time.md)
- [OrcaSlicer design: volumetric-speeds](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/volumetric-speeds.md)
