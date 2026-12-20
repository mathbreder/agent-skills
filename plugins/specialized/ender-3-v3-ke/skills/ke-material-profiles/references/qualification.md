# Profile qualification

Record printer revision, nozzle diameter/material, plate, firmware, slicer build, filament product/lot/condition, environment, preset IDs and inheritance. Keep printer, filament and process settings separate. Capture source and status for each value: factory, supplier, estimated, measured, verified or unknown.

1. Verify first layer and mechanical condition; select compatible baseline and supplier temperature range.
2. Plan temperature, maximum volumetric flow, pressure advance (if supported), flow ratio and retraction tests in that order; targeted exceptions require justification. User performs physical tests; do not initiate printing.
3. Record measured flow ceiling and conservative margin; estimate linear speed from Q/(layer height × extrusion width), then inspect actual slicer flow. No fixed KE throughput.
4. Compare Quality, Balanced and Productivity variants with identical geometry/material and explicit hard requirements. Inspect cooling, support, first layer, speed, flow and layer time. Compare estimated time and mass; verify physical quality separately.
5. Verify physical adhesion, surface, dimensions and intended function on representative samples. Mark missing results pending. Changes in nozzle, material, firmware or hardware invalidate affected evidence.
6. Save only on explicit request after schema and compatibility verification; no executable preset assets in this candidate. Preserve baseline and record rollback.

Standalone use requires no other plugin. Optional generic orca-calibration, orca-settings and fdm-troubleshooting skills may supply additional procedures when installed. Do not assume their presence.

## Process strategies

| Profile | Objective | Tuning approach |
|---|---|---|
| Quality | Maximize verified finish and dimensional fidelity | Conservative visible-wall speed/acceleration, detail-appropriate layers, cooling and seam control |
| Balanced | Best practical compromise for routine production | Preserve critical outer walls, small features, first layer and interfaces; optimize inner walls, infill, travel and noncritical layers within measured limits |
| Productivity | Minimize time while meeting all hard requirements | Optimize throughput, layout and noncritical paths without exceeding calibrated flow, motion or thermal limits |

Balanced is the default candidate when no priority is specified, not an automatic saved preset. Compare all three when requested. Select a nondominated candidate using estimated time/mass and measured quality; prefer meaningful time savings over Quality without unacceptable loss of finish or dimensional fidelity. Do not average parameter values mechanically or force a middle print time. If evidence is missing, label the recommendation provisional. All three share safety, fit, strength and user-defined acceptance requirements; no universal numerical recipes.
