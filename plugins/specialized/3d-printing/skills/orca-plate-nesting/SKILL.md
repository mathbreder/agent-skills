---
name: orca-plate-nesting
description: "Plan multi-plate 2D/FDM nesting layouts with compatibility partitioning, brim/support/skirt/prime-tower/exclusion/sequential gantry reservations, deterministic solver selection (maxrects, nfp_polygon, cavity_raster_vector), and independent benchmarking."
---

# Orca Plate Nesting

Use this skill to compute and benchmark candidate multi-plate layouts before 3MF generation. It owns geometry silhouette extraction, FDM compatibility partitioning, solver routing, and candidate layout scoring. It does **not** serialize 3MF files (use [generate-3mf](../generate-3mf/SKILL.md) or [bambu-3mf](../bambu-3mf/SKILL.md)), validate final archives independently, resolve inherited profiles (use [orca-cli](../orca-cli/SKILL.md)), or run slicers directly (use [orca-slicing](../orca-slicing/SKILL.md)).

## Procedure

1. Extract full transformed XY silhouettes (not first layer only) so overhangs and covered cavities are treated as solid occupancy. Never silently repair, tilt, mirror, or scale source meshes.
2. Partition items with `partition_items_for_fdm` in [plate_nester.py](../../scripts/plate_nester.py) by machine, bed type, material thermal group, process profile, and print sequence (with optional color/purge and height-risk policies).
3. Reserve real per-object brim/support expansion, global skirt margin, prime tower polygon, `bed_exclude_area`, allowed rotations, and sequential swept gantry clearance (fail closed if gantry parameters are missing for `by object`).
4. Route deterministically across `maxrects` (baseline), `nfp_polygon` (concave true-shape), and `cavity_raster_vector` (conservative raster + exact vector check for true through-holes).
5. Always report unplaced items, timeout/budget status, seed, measured runtime, and peak Python allocation. Keep geometric utilization separate from slice time/material per accepted piece.
6. Validate every candidate independently with [validate_3mf_multiplate.py](../../scripts/validate_3mf_multiplate.py) before accepting or slicing.

See [strategies and constraints](references/strategies-and-constraints.md) and [acceptance criteria](references/acceptance.md).
