# Preset provenance

Record printer model/revision, modifications, nozzle, firmware, slicer build, plate, filament identity/condition and physical slot. Record printer/process/filament preset IDs, inheritance chain where exposed, effective values, units, source and override scope. Distinguish factory defaults, estimates, community suggestions, measured values and physically verified results. Unknown provenance stays unknown.

Before edits preserve baseline and unsaved state. Back up or export only with authorization; avoid secrets in exported records. Record timestamp, change reason, old/new effective values, affected scopes and evidence. Use a new named preset only on request; never overwrite a baseline silently. Verify read-back and re-slice when needed.

Changes to hardware, nozzle, filament, firmware or slicer semantics can invalidate dependent calibration and preview evidence. Identify affected settings and mark stale; do not silently transfer values across machines or nozzle variants. Retain unrelated verified measurements. Report missing inheritance or compatibility information rather than guessing.

## Effective values and dependencies

Inspected [official settings reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/settings.md): settings_get exposes type, value and metadata; compare :saved and :parent where supported. Printer selection can silently change process and filament presets; re-read app_state.presets, active nozzle variant and slot mapping. Inspect object, part, height and plate overrides where supported; do not invent a universal precedence. If effective scope cannot be resolved, mark pending. Record before/after readback including app-adjusted values and preserve unsaved edits. Do not copy example overwrite/discard operations.

| Change | Potentially stale evidence (verify applicability) |
|---|---|
| Nozzle diameter/type or hotend | Flow ceiling, flow ratio, temperature, PA, first-layer gap and fit as applicable. |
| Filament identity/condition | Temperature, flow ceiling/ratio, PA, retraction, adhesion. |
| Firmware or slicer build | Changed semantics, supported PA/shaping, motion limits, effective presets and preview. |
| Plate or mechanical change | First-layer contact/mesh, dimensional or motion evidence as applicable. |

Use [measured calibration](../../orca-calibration/SKILL.md) and [independent validation states](../../orca-slicing/SKILL.md#validation-states). Record each dependency, reason, stale status and required recheck; unknown dependencies remain pending. Preserve unrelated verified evidence. No live verification of precedence or physical outcomes performed.
