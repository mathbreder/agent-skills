---
name: orca-cad
description: "Design editable parametric CAD parts in the OrcaSlicer Design tab using MCP sketches, constraints, dimensions, solid features, booleans, patterns and Commit to Plate."
---

# Orca Cad

First follow [orca-mcp](../orca-mcp/SKILL.md). Use the connected server's actual tool schemas and current state; the names below are discovery anchors, not a promise that every build exposes them.

## Editable CAD workflow

1. Clarify design intent, units, dimensions/tolerances, mating geometry and manufacturing constraints. Check app_state for Design tab availability and feature gating. Do not toggle application preferences or restart without authorization. If unavailable, offer [openscad-stl](../openscad-stl/SKILL.md) as a separate editable-source workflow.
2. Discover Design commands using tool_search/tool_describe and tool_call for commands not listed directly. Read describe_design to inspect feature history, bodies, selection and modeling origin. Sketch planes are relative to the design origin; body bounds can be in world coordinates. Confirm coordinate frame before placing geometry.
3. Create a sketch on the intended plane with sketch_create; add explicit entities using sketch_draw; constrain and dimension via the discovered commands. Check sketch_describe and solve/closed-loop status. Use sketch_finish only after constraints and profile are checked. Incomplete/open geometry is not a solid extrusion profile.
4. Create editable features such as extrude, revolve, holes, fillets, shell, Boolean and patterns using verified tool schemas and precise entity/body targets. Commands with only menu/default arguments may open a feature card; inspect rather than assuming completion. Re-read feature history and topology after edits; edge indices can change.
5. Inspect actual body dimensions, topology, volume/fit as available, and design history. Use commit_to_plate only for the requested bodies; confirm whether they should become one assembly or separate objects according to the supported command. Verify scene membership after commit. Keep the editable Design recipe in a new native project, not only an STL.
6. Use [orca-scene](../orca-scene/SKILL.md) and [orca-slicing](../orca-slicing/SKILL.md) for preparation. Do not promise an exact manufactured fit from CAD alone.

## Design implementation reference

The [sketcher architecture document](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/CAD/design/SKETCHER_TOOL_ARCHITECTURE.md) describes the tool manager, interactive context and modal operator refactor and explicitly distinguishes delivered, planned and unverified work. It is not an MCP command manual. When developing the CAD application, inspect current source and tests before relying on planned batches.

## Source references

- [Official cad reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/cad.md)
- [OrcaSlicer design: design-tab](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/design-tab.md)
- [OrcaSlicer design: mcp-tools](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/mcp-tools.md)
