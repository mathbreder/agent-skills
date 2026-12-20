---
name: orcaslicer-print-planning
description: "Plan, reorganize and verify multi-plate print jobs in OrcaSlicer using MCP. Use for importing repeated models, assigning objects to plates, arranging with clearance, layer-based filament changes, purge-tower conflicts, slice validation, and saving editable 3MF projects."
---

# OrcaSlicer Print Planning

Use this skill for an end-to-end production layout, including batches of repeated or personalized parts. Do not assume a printer, model family, order structure or material.

Start with [orca-mcp](../orca-mcp/SKILL.md) for connection and job handling. Use [orca-scene](../orca-scene/SKILL.md), [orca-multicolor](../orca-multicolor/SKILL.md) and [orca-slicing](../orca-slicing/SKILL.md) for domain-specific operations. This skill coordinates those steps into an end-to-end production plan.

## Before changing anything

- Discover the live MCP tools and schemas (tool names and argument formats vary by build/client). Read app_state, plate_list, detailed object_list and filament_list. Record the executable/build if available, current printer/nozzle, bed shape and height, plate origins, locked plates, active project, unsaved changes, modified presets, running jobs and dialogs.
- Establish the required quantity and exact source identity of every model, grouping/order, materials and colour transitions, clearances, intended orientation and deliverable. Distinguish objects, parts and instances. Preserve names, Unicode and intentional duplicates. Do not change dimensions, material, profile or grouping to fit without authorization.
- Work in the current project only when requested; otherwise preserve unsaved work and create/open a separate project. Never discard changes or overwrite an existing file without explicit permission. Keep MCP tokens and server.json private. If disconnected, report the blocker and use the installed build's MCP setup, not invented tool results.

For multi-item batches, maintain a persistent [batch manifest](../orca-automation/references/batch-manifest.md) before import. Record stable item IDs, independent expected layout and source identities. Checkpoint each operation and validation result. On restart, reconcile live state and saved outputs before skipping or repeating work; invalidate affected evidence and statistics when inputs change.

## Mandatory batch gates

For a batch, maintain an explicit expected plan independent of the observed slicer scene. A gate passes only with evidence for its scope; missing evidence is pending, not success. Apply the following in order to affected items:

1. **Inventory:** assign stable item IDs and map source identity, component roles, requested quantities, intentional duplicates, kits and mutually exclusive alternatives. Reconcile expected deliverables; alternatives are not ordered units unless explicitly requested.
2. **Preflight:** inspect each source's dimensions, geometry and intended functional orientation (including the required contact face, text or mating features where relevant). Establish mandatory material, profile, grouping, clearance and output requirements. Ask for unresolved mandatory requirements; block only affected work. Do not infer semantic orientation from thickness alone.
3. **Production plan:** record expected per-item components, instances, plate membership, functional orientation, profiles and output kind before mutation. Do not derive expected values from the resulting scene.
4. **Pilot:** for a multi-item batch, validate representative items from each distinct geometry/orientation category and exceptional processing path before scaling that category. Use the requested output scope (do not slice an explicitly unsliced deliverable merely to pass a pilot). A failed or ambiguous pilot blocks that category until resolved; unrelated categories may proceed. A pilot never substitutes for per-item checks.
5. **Execution:** follow the approved plan; after import, transform and arrangement, verify every item's actual membership, quantity, functional orientation and placement against the independent plan. Isolate exceptions; do not silently substitute, simplify, regroup or redo already validated unrelated items.
6. **Individual acceptance:** use the [validation states](../orca-slicing/SKILL.md#validation-states) for every item and requested plate/artifact. Recheck evidence invalidated by changes. A successful slice with a wrong contact face fails layout acceptance regardless of job status.
7. **Delivery:** reconcile all expected items with accepted, failed, blocked or pending items. Only declare the batch complete when every mandatory gate for every requested deliverable passes. Clearly identify partial outputs and missing evidence; never count alternatives or unvalidated items as accepted production units.

For quality, strength or productivity optimization, establish hard requirements and compare controlled variants using [process engineering](../orca-settings/references/process-engineering.md). Do not infer physical performance from slicing alone.

## Plan, import and arrange

1. Build an ordered plate plan with expected model/instance quantities and material groups. Read actual bed dimensions and exclusions. Use bounding-box estimates as a screening heuristic only; rotation, support, brim, tower, exclusions, locks and sequential-print clearance require slicer checks. Split a group only within the user's constraints and retain a clear mapping to the original group.
2. Select or create the intended plate using discovered commands. Import trusted models using absolute paths. Re-read object_list after each group; map returned IDs/indices and instances to requested items. Do not assume duplicate paths create separate objects or that import always respects the current plate. Preserve source files.
3. Move objects using the verified object_transform schema. Prefer explicit plate assignment; if it refuses an outside object, use the recovery procedure in [operation recipes](references/operations.md). Never use a fixed bed center, inter-plate spacing or Z offset. Re-read plate origins and identities after manual changes, imports or rearrangement.
4. Arrange the requested unlocked plates with suitable spacing and rotation policy. Do not unlock, resize, move unrelated objects or silently change print sequence. Inspect all placements, including outside/off_plate when returned, bed edges, support/brim footprint, tower and exclusions. Verify exact membership and instance counts, not just object totals.

## Slice and verify changes

5. If a colour change is required, first slice the target plate using the selected printer/process/filaments. Discover the intended layer or Z and slot from actual preview/statistics; verify the machine supports that transition. Read and preserve existing layer events. Add only the requested change; never clear all events as a default. Slice again and verify the resulting event and preview. Read [operation recipes](references/operations.md) for the version-dependent sequence.
6. For slicing, wait for the actual job outcome, including blocked dialogs. Do not blindly retry a mutation after a timeout. Check each plate, all notifications and current preview/stats. Resolve collisions using targeted layout changes, not by disabling warnings, reducing purge without evidence or indiscriminately changing profiles. Sequential printing needs explicit head/gantry clearance validation. A successful slice is not proof of safe physical printing.
7. Save a new editable native .3mf when requested; an unsliced project is a valid deliverable. Export sliced G-code or .gcode.3mf only if explicitly requested and after successful current slices. Do not send, start or control a printer. Verify the saved path and actual project contents where possible. For independently approved native layouts, use [strict file layout verification](../generate-3mf/references/native-layout.md); then reopen in the installed slicer only when it will not discard changes. File checks do not replace effective material and preview verification.

## Report

For a production cost or quote, pass verified plate statistics and saleable-unit mappings to [print-cost-estimation](../print-cost-estimation/SKILL.md). Preserve material slot totals and avoid counting purge twice.

For each plate, report its name/index, expected and observed instance counts, source/colour grouping, placement status, slice state, estimated time and filament usage (when available), and unresolved warnings. Explicitly distinguish a verified layout, a sliced project and an untested physical print. If a tool or necessary measurement is missing, report the incomplete step rather than declaring success.

Read [operation recipes](references/operations.md) for observed nightly behavior, [acceptance scenarios](references/acceptance.md) for verification, and the official [MCP command contract](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/mcp-tools.md). The connected server's schema and observed state take precedence over examples.
