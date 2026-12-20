# Profile qualification

Record printer revision, nozzle diameter/material, plate, firmware, slicer build, filament product/lot/condition, environment, preset IDs and inheritance. Keep printer, filament and process settings separate. Capture source and status for each value: factory, supplier, estimated, measured, verified or unknown.

1. Verify first layer and mechanical condition; select compatible baseline and supplier temperature range.
2. Plan temperature, maximum volumetric flow, pressure advance (if supported), flow ratio and retraction tests in that order; targeted exceptions require justification. User performs physical tests; do not initiate printing.
3. Record measured flow ceiling and conservative margin; estimate linear speed from Q/(layer height × extrusion width), then inspect actual slicer flow. No fixed KE throughput.
4. Compare quality and productivity variants with identical geometry/material and explicit hard requirements. Quality prioritizes visible surfaces and dimensional fidelity; productivity reduces time only within calibrated limits. Inspect cooling, support, first layer, speed, flow and layer time. Compare estimated time and mass.
5. Verify physical adhesion, surface, dimensions and intended function on representative samples. Mark missing results pending. Changes in nozzle, material, firmware or hardware invalidate affected evidence.
6. Save only on explicit request after schema and compatibility verification; no executable preset assets in this candidate. Preserve baseline and record rollback.

Standalone use requires no other plugin. Optional generic orca-calibration, orca-settings and fdm-troubleshooting skills may supply additional procedures when installed. Do not assume their presence.
