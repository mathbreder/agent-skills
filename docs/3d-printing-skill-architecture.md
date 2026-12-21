# 3D Printing Plugin — Skill Architecture & Ownership Boundaries

Date: 2026-12-20  
Tracking issue: [#98](https://github.com/mathbreder/agent-skills/issues/98) (parent epic [#96](https://github.com/mathbreder/agent-skills/issues/96))  
Dependencies: [#97](https://github.com/mathbreder/agent-skills/issues/97) (`docs/native-3mf-source-audit.md`)

This document inventories all existing skills and scripts in `plugins/specialized/3d-printing/`, defines explicit reuse and boundary decisions, and specifies the ownership of the two new skills introduced for epic #96: **`orca-plate-nesting`** and **`orca-cli`**.

---

## 1. Explicit Architecture Decisions

1. **Do NOT create `orca-3mf-project`.**  
   - `generate-3mf` already owns standard Core 3MF generation, structural inspection, native multi-plate project generation (`native_3mf_generator.py`), and independent multi-plate validation (`validate_3mf_multiplate.py` + `native_layout.py`).
   - `bambu-3mf` remains the Bambu Studio specialization for presets, validated process overrides, and Bambu-specific profile preparation.
   - Creating a third `orca-3mf-project` skill would duplicate generation/validation triggers and fragment user routing.

2. **Separate headless CLI interface (`orca-cli`) from orchestration (`orca-automation`).**  
   - New skill **`orca-cli`** owns the headless executable contract: CLI flag probing, version-specific `--arrange 0` preservation guards, multi-level `inherits` resolution, `.opc` extraction, `--slice 0/N`, exit-code mapping, and `--info` non-acceptance.
   - Existing **`orca-automation`** continues to own MCP replays, embedded Python scripts, resumable batch checkpoints (`batch_manifest.py`), and end-to-end hybrid pipeline orchestration (`multiplate_pipeline.py`).

3. **Create dedicated `orca-plate-nesting` skill.**  
   - Owns input XY silhouette extraction, FDM compatibility partitioning (machine, bed type, thermal compatibility, process, sequence, configurable color/purge & height/risk policies), solver selection (`maxrects`, `nfp_polygon`, `cavity_raster_vector`), constraint reservation (brim, support, skirt, prime tower, exclusions, sequential gantry clearance), deterministic benchmarking, and candidate layout output.
   - Does **not** serialize 3MF packages (`generate-3mf` / `bambu-3mf`), validate final archives (`validate_3mf_multiplate.py`), resolve effective profiles (`orca-settings` / `orca-cli`), or invoke slicers directly (`orca-cli` / `orca-slicing`).

4. **Zero new mandatory third-party dependencies.**  
   - All new scripts use Python 3.10+ standard library only, matching existing plugin conventions and CI matrix constraints (Windows/Linux/macOS, Python 3.10 & 3.13).

---

## 2. Inventory of Existing Scripts (14) & New Scripts (7)

### Existing scripts (preserved & reused)
| Script | Ownership | Role |
|---|---|---|
| `common.py` | Shared | Portable executable lookup, bounded subprocesses, atomic no-clobber `publish()` |
| `mesh.py` | Shared | Bounded dependency-free STL reader, indexed mesh, bounds, manifold/orientation stats |
| `build_3mf.py` | `generate-3mf` | Single-plate Core 3MF writer (stdlib or optional `lib3mf` backend) |
| `lib3mf_backend.py` | `generate-3mf` | Optional `lib3mf==2.5.0` Core writer + strict read-back |
| `inspect_3mf.py` | `generate-3mf` | Bounded Core/Production 3MF inspector (DTD-safe Expat, safe paths, DAG limits) |
| `native_layout.py` | `generate-3mf` | Strict opt-in `orca-bbs-root-instance-order-v1` layout verifier |
| `sliced_gcode.py` | `orca-slicing` | Strict per-plate G-code association, MD5, block structure, `slice_info.config` verifier |
| `slicer_export.py` | `generate-3mf` / `bambu-3mf` | CLI-backed native export wrapper with strict pre-publish layout/G-code gates |
| `bambu_3mf.py` | `bambu-3mf` | Bambu Studio process presets, allowlisted overrides, resolved profile validation |
| `scad_to_stl.py` | `openscad-stl` | Typed OpenSCAD CLI rendering and STL export |
| `orca_mcp_bridge.py` | `orca-mcp` | Limited HTTP response workaround bridge for nightly MCP server |
| `batch_manifest.py` | `orca-automation` | Single-writer atomic JSON checkpoints for resumable print batches |
| `slice_stats.py` | `orca-slicing` / `print-cost-estimation` | Exact Decimal reconciliation of independently validated plate metrics |
| `print_cost.py` | `print-cost-estimation` | Dependency-free itemized cost and quote calculator |

### New scripts added for Epic #96
| Script | Issue | Primary Skill | Role |
|---|---|---|---|
| `part_plate_grid.py` | #101 | `generate-3mf` / `orca-plate-nesting` | Version-specific `PartPlate` grid formula (`cols`, `stride`, `origin`, `world_box`) and printer bed/exclusion/gantry parser |
| `native_3mf_generator.py` | #99 | `generate-3mf` | Programmatic native multi-plate 3MF generator (OPC, Production Extension, safe XML, exact mappings, transform-before-seating) |
| `geometry_2d.py` | #100 / #103 | `orca-plate-nesting` / `generate-3mf` | Full transformed XY projection, concave polygons, true through-hole vs covered cavity, exact intersection/clearance, conservative rasterizer |
| `validate_3mf_multiplate.py` | #100 | `generate-3mf` / `fdm-troubleshooting` | **Independent** multi-plate validator (never imports generator!): OPC/rels/content-types, matrix audit, geometry/clearance/brim/skirt/tower/sequential checks |
| `orca_cli.py` | #102 | `orca-cli` | Headless CLI wrapper, recursive `inherits` resolver, safe `.opc` extraction, `--arrange 0` guard, exit code map, timing/RAM telemetry |
| `plate_nester.py` | #103 | `orca-plate-nesting` | FDM compatibility partitioning, `maxrects`/`nfp_polygon`/`cavity_raster_vector` solvers, deterministic benchmark harness |
| `multiplate_pipeline.py` | #104 | `orca-automation` | Hybrid end-to-end pipeline (`STL+metadata -> nest -> generate -> validate -> optional isolated CLI slice + batch checkpoints`) |

---

## 3. Overlap Comparison of Core Skills

| Concern | `generate-3mf` | `bambu-3mf` | `orca-scene` | `orca-cli` (new) | `orca-automation` | `orca-settings` | `orca-slicing` | `orca-multicolor` | `orca-plate-nesting` (new) | `fdm-troubleshooting` |
|---|---|---|---|---|---|---|---|---|---|---|
| Core & programmatic multi-plate 3MF generation | **Primary** | Specialization | — | — | Orchestrates | — | — | — | Feeds layout | — |
| Bambu presets & process overrides | Delegates | **Primary** | — | — | — | Generic MCP | — | — | — | — |
| Independent 3MF OPC/geometry validation | **Primary** | Consumes | — | — | Gates pipeline | — | G-code gate | — | Checks candidate | Error mapping |
| Live MCP scene transforms & plate UI | — | — | **Primary** | — | Replays | — | — | — | — | — |
| Headless CLI flags, `inherits`, `.opc`, exit codes | Delegates | Delegates | — | **Primary** | Invokes | Resolves source | Slice CLI | — | Optional native Arrange | Error codes |
| MCP replays, batch manifest & hybrid pipeline | — | — | — | Worker | **Primary** | — | — | — | Worker | — |
| Effective process/machine/filament settings | Consumes | Bambu subset | — | Flattens `inherits` | — | **Primary** | — | Slot prefs | Compatibility input | — |
| Multi-material slots, painting & prime tower | Serializes bindings | — | — | — | — | — | — | **Primary** | Reserves tower footprint | — |
| Slicing, preview & G-code verification | — | — | — | Executes CLI | Checks stage | — | **Primary** | — | Slice-estimate input | — |
| 2D/FDM nesting & strategy benchmarking | Consumes | — | GUI Arrange | Native Arrange | Routes | — | — | Purge policy | **Primary** | — |
| Defect diagnosis & remediation mapping | Emits refs | — | — | Exit codes | — | — | Preview | Purge defects | — | **Primary** |

---

## 4. Full 22-Skill Responsibility Matrix

1. `openscad-stl` — Parametric SCAD to STL conversion & typed parameters.
2. `openscad-hole-wall-check` — Cross-section bore-wall & minimum ligament checks.
3. `mesh-segmentation` — Semantic/color mesh splitting & assembly joints.
4. `generate-3mf` — Core 3MF, programmatic native multi-plate 3MF generation, and independent archive/layout/geometry validation.
5. `bambu-3mf` — Bambu Studio presets, overrides, and Bambu-specific native export.
6. **`orca-cli` (new)** — Headless OrcaSlicer CLI contracts, `inherits` resolution, `.opc` extraction, `--arrange 0` guard, `--slice 0/N`, and exit codes.
7. **`orca-plate-nesting` (new)** — Multi-plate 2D/FDM nesting, compatibility partitioning, solver selection (`maxrects`/`nfp_polygon`/`cavity_raster_vector`), constraint reservation, and deterministic benchmarking.
8. `orca-mcp` — Live OrcaSlicer MCP connection, discovery, recovery, and diagnostics.
9. `orca-scene` — Live MCP objects, instances, assemblies, transforms, and plate management.
10. `orcaslicer-print-planning` — Interactive end-to-end production batch planning via MCP.
11. `orca-fine-detail-printing` — Fine lettering, thin walls, and two-color relief optimization.
12. `orca-settings` — Process, machine, and filament presets, provenance, and scoped overrides.
13. `orca-supports-modifiers` — Supports, brim/raft, modifiers, negative parts, and gizmos.
14. `orca-multicolor` — Filament slots, color mapping, purge matrix, and prime tower semantics.
15. `orca-slicing` — Slicing, preview validation, per-plate G-code verification, and metric reconciliation.
16. `orca-calibration` — Calibration projects and measured parameter adoption.
17. `orca-cad` — Editable Design-tab parametric CAD via MCP.
18. `orca-automation` — MCP replays, embedded Python automation, `batch_manifest.py` checkpoints, and hybrid pipeline orchestration (`multiplate_pipeline.py`).
19. `orca-plugin-development` — Embedded OrcaSlicer Python plugins and permissions.
20. `fdm-materials` — PLA/PETG material selection, drying, and qualification evidence.
21. `fdm-troubleshooting` — Defect diagnosis, validator error remediation mapping, and controlled tests.
22. `print-cost-estimation` — Itemized batch/SKU cost calculation and pricing.

---

## 5. Operational Cross-Skill Contracts

1. **STL-by-path XY silhouette extraction (`orca-plate-nesting` ↔ `mesh.py` ↔ `orca-automation`)**
   - `plate_nester.extract_item_footprint(item)` is the single adapter that converts `xy_tris`, `parts`, `path` (STL loaded via `mesh.read_stl` + `mesh.indexed`), `vertices`+`faces`, or explicit synthetic `width_mm`+`depth_mm` into full transformed XY triangle projections (including optional explicit `scale` and `rotation_deg`, deriving `height_mm` from Z span when omitted).
   - Every placement returned by `plate_nester.nest_items` emits `mesh_translation_xy` (`[tx - orig_min_x, ty - orig_min_y]`), which `multiplate_pipeline.py` forwards to `native_3mf_generator.py` so rotated or offset STLs align identically between nesting and serialization.

2. **Sequential (`by object`) gantry clearance propagation (`orca-settings` ↔ `orca-automation` ↔ `orca-plate-nesting` ↔ validator)**
   - `multiplate_pipeline._resolve_printer_geometry()` extracts `extruder_clearance_radius_mm`, `extruder_clearance_height_to_rod_mm`, and `extruder_clearance_height_to_lid_mm` from (in priority order) `donor_3mf`, `machine_profile` JSON (via `part_plate_grid.parse_printer_geometry`), explicit `printer_geometry`, or explicit `sequential_*` arguments.
   - Before Stage 2 nesting begins, the pipeline enforces an upfront precondition: if any partitioned group uses `print_sequence == "by object"` and any of the three clearance values is missing, it fails fast with `ValueError` naming the missing fields.
   - When present, the three clearance values are propagated to both `plate_nester.nest_items()` and `validate_3mf_multiplate.validate_3mf()`.

3. **Explicit FDM compatibility metadata (no silent `PLA` / `default` assumptions)**
   - `plate_nester.partition_items_for_fdm()` requires `machine`, `bed_type`, `material_thermal_group` (or `material`), `process_profile`, and `print_sequence`.
   - Missing fields are **never** silently labeled `"PLA"`: they are recorded as `"UNSPECIFIED"` with `compatibility_status="provisional_unverified"` and explicit `missing_metadata_fields`.
   - `multiplate_pipeline.run_hybrid_pipeline()` defaults `require_explicit_metadata` to `not structural_only` (rejecting incomplete compatibility metadata in production runs while allowing `provisional_unverified` only in explicit `structural_only=True` tests, surfacing warnings in `compatibility_warnings`).
