---
name: orca-supports-modifiers
description: "Configure OrcaSlicer supports, blockers, enforcers, brim, raft, negative parts, modifier volumes, height ranges, cutting, painting and mesh-editing gizmos using MCP."
---

# Orca Supports Modifiers

First follow [orca-mcp](../orca-mcp/SKILL.md). Use the connected server's actual tool schemas and current state; the names below are discovery anchors, not a promise that every build exposes them.

Read [support and adhesion decisions](references/support-adhesion.md) before choosing supports or adhesion structures. Record per-object decisions and verify actual coverage.

## Support and local changes

1. Identify the actual object, part, overhang region, intended finish and support removal constraints. Inspect detailed object_list and current process settings. Use settings_get to find the build's support type, angle convention, interface and adhesion keys. Do not assume the user's angle reference matches the slicer's.
2. Choose a global or local override based on the requested scope. Use settings_set with the verified target and allowed values; use part_add for a support blocker/enforcer, negative part or modifier geometry when the schema supports its type. Check placement and size in the appropriate coordinate frame. A negative volume removes geometry; a modifier changes slicing behaviour.
3. For height-dependent edits use object_set_height_ranges if available, then set only keys accepted for that scope. Compare effective settings and the range boundaries. Painted modifiers act behind the painted surface to a depth; priority when overlapping follows list order in the referenced design. Inspect priority instead of assuming modifiers combine.
4. For cut, lay-on-face, boolean, measure, simplify, text/SVG, painting, variable layer height and brim ears, discover the semantic command first. Examples of discovery anchors: object_cut, object_lay_on_face, part_boolean, object_measure, object_simplify, object_paint, object_set_variable_layer_height. If a gizmo opens, inspect its state and confirm the precise action; do not commit a destructive change on a guessed selection.
5. After topology changes, re-read indices, geometry, part type and painting, verify dimensions, parts, preview support coverage and overhangs. Slice again and inspect for missing geometry and unexpected support. Save as a new native project; no automatic printing.

Do not claim support will release cleanly, that a Boolean preserves all geometry or that mesh repair is exact without evidence. If a command is unavailable, use the documented GUI path or report the limitation.

## Source references

- [Official supports reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/supports.md)
- [Official modifiers reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/modifiers.md)
- [Official gizmos reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/gizmos.md)
- [OrcaSlicer design: mesh-repair](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/mesh-repair.md)
- [OrcaSlicer design: painted-modifiers](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/painted-modifiers.md)
- [OrcaSlicer design: exclusion-volumes](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/exclusion-volumes.md)
