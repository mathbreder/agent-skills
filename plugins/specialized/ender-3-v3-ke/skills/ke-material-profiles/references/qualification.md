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
| Productivity | Minimize time while meeting all hard requirements | Optimize throughput and noncritical paths within fixed layout without exceeding calibrated flow, motion or thermal limits |

Balanced is the default candidate when no priority is specified, not an automatic saved preset. Compare all three when requested. Select a nondominated candidate using estimated time/mass and measured quality; prefer meaningful time savings over Quality without unacceptable loss of finish or dimensional fidelity. Do not average parameter values mechanically or force a middle print time. If evidence is missing, label the recommendation provisional. All three share safety, fit, strength and user-defined acceptance requirements; no universal numerical recipes.

## Standalone measurement protocol

Use a copy of the compatible baseline; record test geometry, settings, expected outcome, sample ID and actual observations. Change one variable at a time unless coupling is justified. User performs tests manually; stop for scraping, collision, uncontrolled heating or feed damage. Do not bypass safety or exceed supplier/hardware limits.

| Stage | Measurement and acceptance |
|---|---|
| Temperature | Compare identical sections within compatible supplier range at conservative flow; record surface, bridges and bonding; reject defects or weak layers. |
| Flow ceiling | Use a version-compatible stepped volumetric test; record actual flow per segment and first sustained extrusion defect. Highest defect-free tested flow is a lower bound if no failure appears. Use a provisional 10–20% reduction from highest confirmed defect-free flow, then validate representative geometry; not a guarantee. |
| Pressure advance | Verify firmware and test method; compare corner/line transitions at known values, select least bulging/gapping; unsupported is not applicable, unknown pending. Recheck after material flow-ratio changes. |
| Flow ratio | Compare top-surface calibration patches for gaps/ridges with fixed temperature and speed. Use the exact test method's formula (additive vs percentage multiplier); never mix them. Record old/new ratio and repeat confirmation. |
| Retraction | Compare identical travel/stringing samples after moisture and temperature checks; choose smallest effective setting without feed damage or restart gaps. |
| Cooling | Compare bridges, small features and bonding at controlled fan/layer-time settings; reject deformation or weak bonding. |

Q/(h×w) is a rectangular cross-section approximation in mm/s for Q in mm³/s and h,w in mm; actual slicer extrusion geometry and motion differ. Verify preview and physical samples. If no measured flow, no validated production speed. Restore baseline after failed or ambiguous tests; retain evidence and repeat only after cause is understood. No automatic preset writes.

## Reproducible comparison rubric

Freeze model revision, scale, orientation, layout, quantity, printer/nozzle/plate, filament lot/condition, firmware, slicer build and baseline effective settings. Record intentional changes and compare the same output requirements. If geometry/layout changes, treat as a separate experiment; never attribute mixed-layout differences to process tuning alone. Before slicing define hard tolerances in mm, required feature readability, adhesion, finish defect limits and intended functional/load test. Use identical measurement tools and conditions; record sample count and repeatability. For each variant record effective settings, slice/preview status, estimated time and grams, measured dimensions/error, finish defects, functional results and physical status. Reject any hard failure regardless of time. Missing evidence is pending, not a pass. A dominates B only if no worse on all comparable objectives and strictly better on at least one; do not infer dominance from missing quality data. Compare nondominated options against user priorities; Balanced remains provisional until physical acceptance. Record selection rationale and rollback baseline.

## Separate layout optimization

First compare process variants with identical layout, orientation and quantity. In a separate layout experiment, freeze the selected process and effective settings, vary arrangement/orientation/quantity explicitly, and record all resulting changes in supports, cooling and physical performance. Compare across experiments only for equivalent accepted outputs and identical functional/quality requirements. Record total estimated time and material (including supports, purge and waste), quantity of accepted pieces, and time and grams per accepted piece; distinguish estimated per-planned-piece figures from measured per-accepted-piece figures. Include failed pieces and their consumed time/material in measured totals. Zero or unknown accepted quantity makes measured unit metrics unavailable. Do not mix estimated and measured metrics or compare unequal output types without a justified common unit. Requalify physical quality after orientation/layout changes; pending or failed acceptance cannot establish a validated productivity gain. Report process-only and layout-only effects separately; combined changes are a combined experiment, not causal evidence for either factor.
