# Measured calibration protocol

## Preconditions and dependencies

Identify printer, firmware/build, nozzle diameter and material, hotend, extruder, filament identity and condition, build plate, environment and baseline presets. Check mechanical condition, first-layer adhesion and existing extruder calibration before interpreting filament tests. Do not use filament flow ratio to conceal a mechanical fault. Firmware rotation distance or E-steps changes require a separate authorized procedure.

For a full filament calibration, the current Orca guide recommends temperature → maximum volumetric flow → pressure advance (PA) → flow ratio → retraction. This is a dependency-aware default, not a requirement to repeat every test for a targeted adjustment. PA and flow ratio may be interchanged if justified; recheck PA after a substantial flow correction. Retraction can be skipped if the existing result is satisfactory. Start a fresh disposable project between tests when needed to clear calibration mode; preserve unsaved work and verify effective settings.

| Test | Physical evidence and decision |
|---|---|
| Temperature | Compare labeled segments for adhesion, bridging, surface and extrusion; choose a reproducible compromise within material and hardware limits. |
| Maximum volumetric flow | Locate the first sustained extrusion defect, not merely the highest printed segment. Map its position using the actual generator's start, step and geometry; verify units in mm³/s. A 10–20% reduction from a measured onset is a recommended starting margin, not a guarantee. If no defect appears, report a tested lower bound, not a measured maximum. |
| PA | Compare labeled lines, patterns or tower corners for bulges and gaps; verify firmware support and method-specific mapping. Repeat ambiguous tests. |
| Flow ratio | Compare labeled surfaces for gaps, ridges and consistency. Use the method-specific arithmetic below. |
| Retraction | Compare stringing and restart defects; prefer the smallest effective change, considering moisture and temperature. |

A sheen transition can occur before extrusion failure. Record it separately; use an external-surface flow limit only when supported by the installed build. Never infer a physical threshold from a slicer preview.

## Flow ratio arithmetic

Use the baseline effective ratio of the test, not a remembered preset. For YOLO with signed absolute modifier d, new = old + d. For legacy percentage modifier p, new = old × (1 + p/100). Example: old 0.98, YOLO +0.02 gives 1.00; legacy +2 gives 0.9996. In a second legacy pass use the first pass result as baseline. Verify method and labels against the installed version; never guess units or apply a modifier twice. If baseline, method or physical selection is missing, leave result pending.

## Advanced tests

Cornering and input shaping are machine/firmware dependent. Prefer supported manufacturer measurement methods when available; do not assume slicer limits override firmware. VFA tests identify residual speed-dependent artifacts after shaping. Adaptive PA requires supported firmware and slicer, validated PA and flow ratio, measured PA/flow/acceleration tuples within established machine limits; do not extrapolate unsupported ranges. Dimensional and fit tests come last, with the intended material and geometry; distinguish shrinkage, hole compensation and first-layer effects.

## Evidence and invalidation

For each test record baseline and candidate values, units, method/build, material/nozzle/hardware identity, test range, artifact identity, physical observations, selected label, uncertainty and status (planned, sliced, measured, applied, verified). Sliced is not measured. Record upstream dependencies; changes to temperature, nozzle, hotend, material or firmware may invalidate downstream results. Recheck affected tests instead of silently reusing stale values. Preserve baseline, apply only with authorization, verify read-back and repeat a representative physical sample before claiming improvement.

Sources (living documentation; check installed version):
- https://github.com/OrcaSlicer/OrcaSlicer/wiki/calibration_guide
- https://github.com/OrcaSlicer/OrcaSlicer/wiki/flow_ratio_calib
- https://github.com/OrcaSlicer/OrcaSlicer/wiki/material_flow_ratio_and_pressure_advance
- https://github.com/OrcaSlicer/OrcaSlicer/wiki/material_volumetric_speed_limitation
