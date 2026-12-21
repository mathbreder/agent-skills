---
name: generate-3mf
description: "Generate and inspect standard 3MF geometry or native OrcaSlicer/Bambu Studio print projects from STL/3MF models, with explicit build volume, plate membership, quantities, profiles, and optional slicing. Use for 3MF conversion, multi-object arrangement, multi-plate jobs, project comparison, slicer validation and local Orca MCP inspection."
---

# Generate 3MF

Separate the standard 3MF geometry package from slicer-specific projects and sliced G-code packages. No hardcoded printer, colors, bed size, filenames, orders or product rules. Preserve exact names and requested quantities. Use openscad-stl first when inputs are SCAD. For Bambu-specific presets, process overrides and ironing, use the sibling [bambu-3mf](../bambu-3mf/SKILL.md) specialization.

## Procedure

1. Identify trusted input meshes, units, quantities (duplicates count), desired grouping and order, target slicer/version, printer bed shape and printable height, nozzle, material/extruder, profile and requested output type. Do not invent missing settings or send anything to a printer. For plain geometry only, require rectangular bed dimensions and gap; no material or printer profile is inferred.
2. Inspect source STL meshes with the shared reader and check dimensions, finite coordinates and edge issues. Reject invalid data; report open or nonmanifold edges. The bounding box algorithm is conservative; it does not account for support/brim, exclusion zones, collisions between print heads, tool changes or sequential clearance.
3. For generic geometry, use [core builder](../../scripts/build_3mf.py) for a single rectangular build area. The default core writer needs no extra dependencies; use the explicit optional lib3mf backend for the native library writer and strict native read-back (see usage). Repeat paths to represent quantities. For multiple logical groups create separate new files, one per group; Core 3MF does not encode Orca/Bambu multi-plate UI semantics. Do not emulate plates by shifting models outside the bed.
4. For a native project, use [slicer export](../../scripts/slicer_export.py) with the installed executable, explicit machine/process/filament JSON profiles, expected counts, and optional arrangement. For multiple named plates or part/extruder assignments, prefer a slicer-saved template or a version-specific assemble list verified against that build's CLI; do not fabricate vendor metadata or assume an assemble-list schema across versions. Only request slicing when the user explicitly wants it. Do not use arbitrary pass-through arguments or automatically connect to a printer.
5. Use [inspection](../../scripts/inspect_3mf.py) to report root build items, component references, triangle counts, model bounds, plate metadata, project settings and G-code presence. Comparison is a summary, not proof of exact geometry equivalence. For native projects, require re-opening in the target slicer and verify actual plate names/order, membership, quantities, materials and geometry; compare per-plate contents, not just counts. If mismatch or outside objects appear, stop and correct using the native slicer; never claim success based only on the ZIP.
6. If Orca MCP is configured, follow [orca-mcp](../orca-mcp/SKILL.md), [orca-scene](../orca-scene/SKILL.md) and [orca-slicing](../orca-slicing/SKILL.md) for native operations. For end-to-end batch layouts, use [orcaslicer-print-planning](../orcaslicer-print-planning/SKILL.md). Discover supported tools first. Inspect app state and current unsaved changes before project_open. Only discard or replace unsaved work with explicit permission. Use plate_list and object_list per plate if exposed, check outside and bed size, and compare against user intent. Use screenshots if requested or diagnosis needs them. No printer actions. If MCP is unavailable, use manual GUI validation and report the missing check.
7. Output a new file only. Never overwrite an input, template or prior output. Record actual executable/version, expected and observed objects/plates, settings source, mesh warnings, what was verified and what remains unverified. Do not treat a successful export as a safe print.

## Batch artifact acceptance

Use the independent expected plan and [native layout verification](references/native-layout.md) where supported, alongside inspect_3mf.py. Check source/part identity, exact plate membership, quantities, transforms, requested artifact kind and G-code presence or absence. A matching count cannot excuse swapped parts. For sliced deliverables verify current G-code coverage of every requested nonempty plate, not just one archive entry. Unsupported dialects or missing live reopen evidence remain pending; do not infer correctness from archive existence. Record output hash and verification evidence in the batch record. Preserve original files.

## Optional bridge

Read [Orca MCP compatibility](references/orca-mcp.md). The bridge is a narrow workaround for a malformed HTTP response observed on nightly 2.6.0-dev 77e54242. It is not a general MCP server or a permission boundary. Configure locally only; no automatic registration, no token or server.json in the repository.

Read [format and CLI examples](references/usage.md) and [references and limitations](references/sources.md) before native export.

## Programmatic Multi-Plate Helpers

- [part_plate_grid.py](../../scripts/part_plate_grid.py): version-specific OrcaSlicer/Bambu `PartPlate` grid formula (`cols`, `stride`, `origin`, `world_box`) and printer bed/exclusion/gantry parser.
- [native_3mf_generator.py](../../scripts/native_3mf_generator.py): programmatic native multi-plate 3MF generator with safe XML serialization, transform-before-seating, Production Extension, and donor/resolved/structural-only profile modes.
- [validate_3mf_multiplate.py](../../scripts/validate_3mf_multiplate.py): strictly independent OPC/relationships/matrix/full-2D-geometry validator (never imports generator code).
- For headless CLI flags, `inherits` resolution, and `.opc` extraction use [orca-cli](../orca-cli/SKILL.md). For multi-plate 2D/FDM nesting use [orca-plate-nesting](../orca-plate-nesting/SKILL.md).
