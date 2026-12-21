# Nesting Strategies & FDM Constraints

## Solvers (Pure Python 3.10+ Stdlib)
| Strategy | Best For | Key Guarantee |
|---|---|---|
| `maxrects` | Rectangular parts & fast baseline | Deterministic BSSF packing with discrete rotations; always run first as baseline |
| `nfp_polygon` | Concave L/U/T shapes | True-shape XY contact candidates + exact triangle intersection/clearance checks |
| `cavity_raster_vector` | Rings / true through-holes | Conservative raster occupancy grid pruning (`error_bound = cell_size * sqrt(2)`, bounded by `MAX_RASTER_CELLS`) followed by mandatory exact vector verification; rejects covered cavities and reports `raster_stats` |

## Upstream Ecosystem Notes
- `sparrow` (MIT) is **strip-packing only** and rejects item holes (per its pinned README).
- `Nestbolt` (MIT) / `jagua-rs` (MPL-2.0) target 2D sheet cutting (no brim, skirt, support, tower, or gantry constraints).
- `platenest` (AGPL-3.0) is reference-only; zero code incorporated.

## Mandatory FDM Reservations
- Per-object brim & support margins
- Global skirt margin
- Dynamic multi-material prime tower footprint
- `bed_exclude_area` polygons
- Machine-specific sequential (`by object`) swept gantry radius, rod height, and lid height (fail closed when missing; multi-object sequential layouts report `unsupported_unverified` / `accepted=False` without verified swept toolhead volume and slicer execution order)
