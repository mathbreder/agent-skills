---
name: orca-multicolor
description: "Prepare OrcaSlicer multi-colour and multi-material prints using filament slots, part assignments, painting, mixed filaments, feature materials, purge matrices, prime towers and layer changes."
---

# Orca Multicolor

First follow [orca-mcp](../orca-mcp/SKILL.md). Use the connected server's actual tool schemas and current state; the names below are discovery anchors, not a promise that every build exposes them.

## Material plan

- Collect printer tool count and feed topology, materials, colour and slot assignments, object/part mapping, physical vs virtual mixed slots, and whether layer changes or painting are intended. A project slot is a material selection, not necessarily a nozzle or AMS bay. Do not assume colours alone establish the correct material.
- Read filament_list, detailed object_list, plate_list and printer settings. Feature selectors may be 1-based filament indices with 0 meaning inherited/default, whereas object/plate indices follow their own schema. Discover actual mapping before any change.

## Build and measure

1. Add or edit physical slots with filament_add, preset_select and filament_set_colour when supported; use current slot schemas. Do not sync live AMS or install/delete presets as a side effect. For mixed filaments check physical components, ratios, gradient and broken status using the available tools. Do not remove a slot referenced by a mix or object.
2. Assign material to each object/part with the supported scoped settings or dedicated command. For a multipart assembly preserve common geometry and relative placement; avoid replacing it with independently arranged models. Use painting only when the requested regions and selected part are unambiguous. For walls, infill, supports or brim find the feature selector and verify effective material. Layer pauses and filament changes require the correct layer and compatible machine; discover plate_set_custom_gcode schema, do not generate arbitrary machine commands.
3. Baseline slice before purge optimization. Inspect flush_volumes_matrix, flush_multiplier, purge mode and tower settings. In the documented model the effective purge volume is the matrix entry times its multiplier; read units, direction, dimensions and current multiplier. Never divide by zero or reduce purge solely to hit a cost target. The prime tower is distinct from flushed material; sparse tower layers may reduce cost with tradeoffs.
4. For requested optimization compare baseline and candidate slices with the same geometry, profiles and assignments. Change one relevant factor at a time. Report filament changes, model/support/flush/tower weights, time and warnings. Flushing into an object may change its visible colour; flushing into infill is not a universal substitute for a tower.
5. Verify assignment per plate/part, filament list, preview colour transitions and purge estimates; retain a new project. Do not upload or start a print. A physical colour transition needs empirical calibration before claiming quality.

Use [orca-slicing](../orca-slicing/SKILL.md) for comparable slice statistics and [print-cost-estimation](../print-cost-estimation/SKILL.md) for per-material cost comparisons. Never add purge or tower mass to a total that already includes it.

## Source references

- [Official multicolor reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/multicolor.md)
- [Official output reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/output.md)
- [OrcaSlicer design: filament-slots](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/filament-slots.md)
- [OrcaSlicer design: filament-for-features](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/filament-for-features.md)
- [OrcaSlicer design: prime-tower-sparse-layers](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/prime-tower-sparse-layers.md)
- [OrcaSlicer design: per-nozzle-settings](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/per-nozzle-settings.md)
