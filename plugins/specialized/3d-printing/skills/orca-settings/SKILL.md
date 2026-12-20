---
name: orca-settings
description: "Inspect and tune OrcaSlicer process, printer and filament presets through MCP, compare settings, apply scoped overrides, and validate profile changes without inventing parameters."
---

# Orca Settings

First follow [orca-mcp](../orca-mcp/SKILL.md). Use the connected server's actual tool schemas and current state; the names below are discovery anchors, not a promise that every build exposes them.

Read [preset provenance](references/preset-provenance.md) before comparing, transferring or changing presets. For physical defects use [FDM troubleshooting](../fdm-troubleshooting/SKILL.md).

## Settings workflow

1. Record active printer/nozzle, process, physical filament slots and unsaved preset state. Determine intended tuning goal and constraints. Use preset_list and settings_get (keys or supported search), and settings_list for groups. Obtain actual key types, values, tooltips, units, allowed enums and nozzle variants; UI labels are not always the stored values.
2. Make a baseline slice if comparing performance and the user requests it. Select compatible presets explicitly using preset_select; do not install a system preset permanently or delete/import/save a preset unless authorized. Preset edits can survive project_new, so verify both project and preset dirty state.
3. Use settings_set for the correct printer/process/filament type and scope (global, object, part, height_range). Group compatible changes into one operation; read applied/changed then settings_get. Remove overrides only on request; inspect effective/source before assuming inherited values. For plate settings prefer plate_set_settings. The project-wide setting interface differs between documented builds; never guess a write command.
4. Check per-nozzle and per-slot settings before edits on multi-nozzle machines. Preserve other variants. Use the observed enum values and percentage representation. Do not change custom machine G-code, temperatures, acceleration/flow limits, firmware or printer connectivity merely to improve speed.
5. Slice again after changes and compare like-for-like outcomes, including time, model/support/flush/tower mass, warnings and maximum flow if available. Record a new preset name only when the user requests saving. Avoid promising strength or physical print success.

Read [process engineering](references/process-engineering.md) for flow-limited speed, feature selection, mechanical tradeoffs and controlled comparisons. See [acceptance scenarios](references/process-acceptance.md) for offline evaluation.

## Feature guidance

- Adaptive infill grades density between the surface and interior for supported TPMS patterns; verify available modes and their constraints rather than assuming every infill supports them.
- Separated infills changes pattern centering for disconnected bodies; it is not a general mesh split.
- Volumetric speeds express flow targets rather than linear feed rate. Respect the calibrated material/hotend flow limit and compare preview values.
- Layer cooling thresholds depend on layer-time estimates and affect speed/fan decisions; do not infer measured cooling from estimated duration.
- For ironing, seams, top shells and other settings use the live setting metadata rather than preset recipes for a different machine.

Read [multicolor](../orca-multicolor/SKILL.md) for material slots and purge, and [calibration](../orca-calibration/SKILL.md) for measured tuning.

## Source references

- [Official settings reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/settings.md)
- [OrcaSlicer design: adaptive-infill](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/adaptive-infill.md)
- [OrcaSlicer design: separated-infills](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/separated-infills.md)
- [OrcaSlicer design: volumetric-speeds](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/volumetric-speeds.md)
- [OrcaSlicer design: layer-cooling-time](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/layer-cooling-time.md)
- [OrcaSlicer design: per-nozzle-settings](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/per-nozzle-settings.md)
- [OrcaSlicer design: preset-plugin-api](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/preset-plugin-api.md)
