# FDM process engineering

## Establish the objective and constraints

Record intended use, visible surfaces, dimensional tolerances, load direction, material condition, nozzle, calibrated flow ceiling, firmware limits and baseline presets. Ask which tradeoffs are acceptable when requirements conflict. Never assume nominal machine speed is sustainable. Preserve the original project and compare disposable variants using identical geometry, quantities, materials and orientation unless orientation itself is the variable.

## Flow, speed and acceleration

For screening, Q ≈ v × h × w (mm³/s), where v is linear speed, h layer height and w extrusion width. Thus v ≈ Q/(h × w). Example: 12 mm³/s, 0.20 mm and 0.45 mm gives about 133 mm/s. This rectangular approximation is not the slicer's exact bead model. For a rounded rectangular bead with w ≥ h, area ≈ h(w−h)+πh²/4; actual extrusion and preview remain authoritative. Do not apply the approximation to bridges or unusual bead shapes without checking the model. Use measured material/hotend flow limits and a margin; do not raise machine limits to meet a target. Short segments may never reach commanded speed due to acceleration and cornering. Compare actual preview speed, flow and layer time. Keep external surface flow/speed consistent where appearance matters; separate cosmetic sheen thresholds from extrusion failure. Verify external volumetric speed support in the installed build.

## Select process features by evidence

| Feature | Decision and verification |
|---|---|
| Arachne vs Classic | Compare thin walls, gaps, text and dimensional fidelity; variable width is not universally superior. |
| Wall order / precise wall | Compare outer dimensions, overhang support and surface finish; do not assume outer-first works on unsupported geometry. |
| Extrusion rate smoothing (ERS) | Evaluate abrupt flow transitions; discover actual version-specific settings and units, not a guessed formula or universal threshold. |
| Seams / scarf seams | Place seams away from critical faces where possible; inspect transitions, corners and fit surfaces. Verify supported modes. |
| Ironing | Restrict to appropriate top surfaces; compare time, texture and dimensions; not a cure for poor flow calibration. |
| Variable layer height | Preserve critical feature resolution and verify layer transitions, supports and any color-change heights. |
| Cooling / minimum layer time | Balance small-feature heat accumulation, overhangs and interlayer adhesion; compare preview and physical samples. |
| Infill | Inspect crossing paths, collision risk, shell support and load requirements; no universally best pattern. |
| Arc fitting | Verify firmware and export compatibility before changing; do not assume arcs always improve quality. |

## Mechanical performance

Orient parts with the expected load path in mind; FDM strength is anisotropic and depends on material, bonding, geometry and defects. Compare wall count/thickness, top/bottom shells, infill and orientation. More walls can improve some load cases but do not guarantee strength; infill also matters for compression, buckling and shell support. Preserve mating surfaces and tolerances. Avoid unsupported numerical strength claims. Safety-critical or load-bearing parts require appropriate engineering validation and representative physical tests.

## Controlled comparison and acceptance

Use a baseline plus targeted variants. Change one variable or an explicitly justified coupled group; record effective settings and scope. Re-slice after each change and compare time, material by role, warnings, flow/speed/layer time and critical toolpaths. Reject variants violating hard requirements before comparing tradeoffs. Present nondominated options when no single variant wins; do not silently sacrifice strength, finish or dimensions for speed. Physical finish, fit and strength remain unverified until measured. Save presets only on request; retain baseline and evidence.

## Versioned feature evidence

The following upstream configuration definitions and design documents were inspected at commit 77e5424215e16acd2ddee605e65001cd0a8078bf. They establish configuration semantics at that revision, not runtime availability or physical outcomes. Do not copy upstream defaults as recommendations.

| Feature | Pinned evidence and constraints |
|---|---|
| Arachne / Classic | [wall_generator](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/src/libslic3r/PrintConfig.cpp#L8889-L8897): variable vs constant width; compare actual paths. |
| Wall order / precise wall | [wall_sequence](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/src/libslic3r/PrintConfig.cpp#L2972-L2988), [precise_outer_wall](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/src/libslic3r/PrintConfig.cpp#L1902-L1907): precise wall ignored for outer-inner and inner-outer-inner sequences at this revision; inner-outer-inner needs at least three walls. |
| ERS | [max_volumetric_extrusion_rate_slope](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/src/libslic3r/PrintConfig.cpp#L5882-L5922): mm³/s², zero disables; ERS disables arc fitting at this revision. Check interaction before comparing. |
| Seam / scarf | [seam_position](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/src/libslic3r/PrintConfig.cpp#L6757-L6770), [scarf settings](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/src/libslic3r/PrintConfig.cpp#L6813-L6860): configuration evidence only; exact geometry applicability and runtime behavior remain unverified. |
| Ironing | [ironing_type](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/src/libslic3r/PrintConfig.cpp#L5410-L5424): top, topmost and solid modes; compare actual surfaces. |
| Variable layer height | [max_layer_height](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/src/libslic3r/PrintConfig.cpp#L5874-L5880), [min_layer_height](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/src/libslic3r/PrintConfig.cpp#L5970-L5980): bounds only; adaptive editing workflow and transition behavior not verified at this revision. |
| Cooling / acceleration | Pinned layer-cooling-time design below: preview estimate accounts for motion limits; actual printer timing unverified. |
| Infill / walls | [sparse_infill_density](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/src/libslic3r/PrintConfig.cpp#L3918-L3926), [wall_loops](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/src/libslic3r/PrintConfig.cpp#L6215-L6221): configuration semantics, not mechanical strength evidence. |
| Arc fitting | [enable_arc_fitting](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/src/libslic3r/PrintConfig.cpp#L4673-L4691): disabled, enabled and sparse-infill modes; upstream recommends disabled for Klipper. Check firmware and ERS interaction; no universal benefit. |
| Volumetric speed | Pinned volumetric-speeds design below: per-feature volumetric flow settings and filament cap; verify actual build and nozzle scope. |

Mechanical tradeoffs and controlled comparisons are engineering heuristics, not validated material strength claims. No physical tests or live slicer feature checks were performed.

## References

- https://github.com/OrcaSlicer/OrcaSlicer/wiki
- https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/volumetric-speeds.md
- https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/layer-cooling-time.md

Feature names and behavior must be checked against the installed build and official documentation before use.
