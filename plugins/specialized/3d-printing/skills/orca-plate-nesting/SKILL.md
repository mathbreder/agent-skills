---
name: orca-plate-nesting
description: "Plan multi-plate 2D/FDM nesting layouts with compatibility partitioning, brim/support/skirt/prime-tower/exclusion/sequential gantry reservations, deterministic solver selection (maxrects, nfp_polygon, cavity_raster_vector), and independent benchmarking."
---

# Orca Plate Nesting

Use this skill to compute and benchmark candidate multi-plate layouts before 3MF generation. It owns geometry silhouette extraction, FDM compatibility partitioning, solver routing, and candidate layout scoring. It does **not** serialize 3MF files (use [generate-3mf](../generate-3mf/SKILL.md) or [bambu-3mf](../bambu-3mf/SKILL.md)), validate final archives independently, resolve inherited profiles (use [orca-cli](../orca-cli/SKILL.md)), or run slicers directly (use [orca-slicing](../orca-slicing/SKILL.md)).

## Procedure

1. Extract full transformed XY silhouettes (not first layer only) via `extract_item_footprint` in [plate_nester.py](../../scripts/plate_nester.py) (supports `xy_tris`, `parts`, STL `path` via `mesh.py`, `vertices`+`faces`, or explicit `width_mm`+`depth_mm`). Never silently repair, tilt, mirror, or scale source meshes.
2. Partition items with `partition_items_for_fdm` by explicit `machine`, `bed_type`, `material_thermal_group`, `process_profile`, and `print_sequence` (never silently assume `PLA`; incomplete inputs are rejected when `require_explicit_metadata=True` or marked `provisional_unverified` with `UNSPECIFIED`).
3. Reserve real per-object brim/support expansion, global skirt margin, prime tower polygon, `bed_exclude_area`, allowed rotations (recomputing 3D Z height for `[rx, ry, rz]` candidates and rejecting underestimated `height_mm`), and sequential swept gantry clearance (multi-object `by object` layouts remain `unsupported_unverified` / fail closed until printer swept volume and slicer execution order are verified).
4. Route deterministically across `maxrects` (baseline), `nfp_polygon` (concave true-shape with lazy probing), and `cavity_raster_vector` (genuine conservative occupancy grid pruning + exact vector confirmation for true through-holes), bounded by `MAX_PLATE_COUNT=36`, `MAX_RASTER_CELLS`, timeout, and cooperative cancellation starting before preprocessing.
5. Always report unplaced items, timeout/cancellation/acceptance status, seed, per-run repeatability telemetry, measured runtime, and peak Python allocation. Keep geometric utilization separate from slice time/material per accepted piece.
6. Validate every candidate independently with [validate_3mf_multiplate.py](../../scripts/validate_3mf_multiplate.py) before accepting or slicing.

See [strategies and constraints](references/strategies-and-constraints.md) and [acceptance criteria](references/acceptance.md).
