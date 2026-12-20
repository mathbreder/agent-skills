---
name: orca-calibration
description: "Prepare OrcaSlicer calibration projects for temperature, flow ratio, pressure advance, maximum volumetric flow, retraction, VFA, cornering and input shaping; apply measured results only with authorization."
---

# Orca Calibration

First follow [orca-mcp](../orca-mcp/SKILL.md). Use the connected server's actual tool schemas and current state; the names below are discovery anchors, not a promise that every build exposes them.

Read [measured calibration protocol](references/measured-calibration.md) before planning a calibration sequence or interpreting physical results. Check dependencies, method-specific arithmetic, evidence and invalidation. Never substitute machine-specific example values for measured results. See [acceptance scenarios](references/acceptance.md) for offline behavioral evaluation.

## Calibration workflow

1. Identify printer, nozzle, firmware, filament and active profile. Determine the specific variable, physically appropriate range/step and test method from the user's setup and the live calibration schema. Do not use an example range from another printer as safe defaults.
2. Calibration generation may create a new project and modify presets. Preserve unsaved project/preset changes; use a disposable project or get permission for the specific replacement. Read calibration_generate_test's schema for the selected test (temperature, max_volumetric, pressure_advance, flow_ratio, retraction, vfa, cornering, input_shaping_freq or input_shaping_damp).
3. Generate the test with explicit relevant inputs, including physical filament slot if supported. Inspect geometry, expected marks/range, chosen printer and process changes. If the firmware/test combination is unsupported, do not substitute a different test silently.
4. Slice and export the test only when requested using [orca-slicing](../orca-slicing/SKILL.md); report estimated resources. The user runs and measures the physical sample. Do not upload/start prints or infer a calibration value from the slicer preview.
5. Record actual observed result, measurement method and units. When asked to apply it, discover the correct setting key, scope and nozzle variant. Pressure advance enablement and value are separate; flow ratio, retraction and firmware-specific shaping settings must be interpreted in their own units. Use settings_get before settings_set; verify effective value and save a new named preset only on request.
6. Preserve the baseline and repeat physical validation if the measurement is ambiguous. Avoid claiming an improvement without measured evidence.

## Source references

- [Official calibration reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/calibration.md)
- [OrcaSlicer design: mcp-tools](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/mcp-tools.md)
- [OrcaSlicer design: per-nozzle-settings](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/per-nozzle-settings.md)
- [OrcaSlicer design: volumetric-speeds](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/volumetric-speeds.md)
