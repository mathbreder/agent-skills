---
name: orca-scene
description: "Manage OrcaSlicer project objects, assemblies, parts, instances and build plates through MCP: import, arrange, scale, rotate, duplicate, repair and verify multi-plate layouts."
---

# Orca Scene

First follow [orca-mcp](../orca-mcp/SKILL.md). Use the connected server's actual tool schemas and current state; the names below are discovery anchors, not a promise that every build exposes them.

## Plan the layout

Collect model paths, counts, dimensions, target plate membership, orientation, material, bed shape, spacing and whether sequential printing is intended. Preserve Unicode labels and explicit duplicates. Confirm current printer profile rather than assuming a 220 mm bed. Check model bounds and printable height, keep-outs and toolhead clearance; a material exclusion and a collision volume are different constraints.

## Execute and check

1. Read app_state, plate_list and detailed object_list, including outside items. If starting fresh, preserve the active project and modified presets. Open native project files with project_open; add geometry with project_import using absolute paths. A 3MF import is not equivalent to opening a native project.
2. Build a named plate plan and map each imported instance to its identity. Use plate_add and plate_rename if available. Move the intended object using object_transform with plate and the actual index/ID. Re-read after changes that reorder indices. An assembly is one object containing parts; it is not interchangeable with separate objects or duplicated instances.
3. Use object_transform for explicit scale/position/rotation and object_set_instances for copies as supported. Relative scale is not absolute size. Use object_scale_to_fit only when the user wants resizing. For constrained arrangements use object_arrange with a specific plate scope, spacing and rotation policy; respect locks.
4. If meshes have defects, inspect before object_fix. Repair can change geometry or remove/remap painting. Compare repaired geometry and appearance; never equate a successful repair with dimensional fidelity.
5. Re-read every plate and verify exact membership, quantities, parts, positions, dimensions, outside list, and intended materials. Check the chosen profile's clearance, brim/support and exclusion zones. Center-of-mass display is a diagnostic, not a stability guarantee.
6. Save a new native project through [orca-slicing](../orca-slicing/SKILL.md). For headless Core 3MF use [generate-3mf](../generate-3mf/SKILL.md); do not simulate native plates by offsetting objects into outside space.

## Build-specific traps

Indices may shift after arranging, splitting, assembly or CAD commit. Do not treat an object count as instance count. Respect imported geometry scale and import dialogs rather than blanket approving unit conversions. Check the current schema for all target and identity arguments.

## Source references

- [Official scene reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/scene.md)
- [Official project-file reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/project-file.md)
- [OrcaSlicer design: exclusion-volumes](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/exclusion-volumes.md)
- [OrcaSlicer design: center-of-mass](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/center-of-mass.md)
- [OrcaSlicer design: mesh-repair](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/mesh-repair.md)
