---
name: openscad-stl
description: "Generate, customize, batch-render and inspect STL models from trusted OpenSCAD (.scad) sources using typed parameters, explicit dimensions, fonts and portable CLI tools. Use for parametric models, text personalization, variants, replacement meshes, and SCAD-to-STL conversion."
---

# OpenSCAD STL

Work independently of any product, folder, printer or font. Use the user's actual source and inputs; never infer customer names, dimensions or model-specific constraints.

## Procedure

1. Identify the trusted SCAD source and its public parameters, dependencies (include/use/import), units, fonts and intended dimensions. Read the source; do not change it just to set values. Treat SCAD and its dependencies as executable code; use only trusted files, or a disposable isolated environment without secrets. Do not fetch external dependencies without approval.
2. Confirm required parameters and bounds from the model/user. Text must preserve spelling, spaces and Unicode; do not silently transliterate, substitute a font or assume a particular hole limit. Model-specific sizing formulas belong in the source or job parameters, not the generic renderer.
3. Discover the installed OpenSCAD executable or accept an explicit path. Check its version and help; prefer Windows console executable if available. Preserve relative imports by rendering the original source with its directory as working directory.
4. Use the supplied [renderer](../../scripts/scad_to_stl.py) with a JSON parameter object for one model, or an array of jobs for a batch. Use typed values (numbers, booleans, strings, vectors, null as undef), not raw executable expressions. Do not derive dimensions from an old STL unless the user explicitly approves that reference.
5. Write to a new destination. Existing STL files are never overwritten by the helper; report collisions. Use a unique temporary directory for each export. Check exit code, file existence and parsed triangles; report bounding box, edge warnings and dimensions. Optional strict edge checks reject open/nonmanifold/inconsistent edge orientation, but do not establish absence of self-intersections, correct volume or manufacturability.
6. Inspect a representative sample visually if requested or geometry is uncertain; confirm dimensions, font shape, connected parts and fit before batch production. Record failed jobs and return nonzero for partial failure. Do not claim physical print validation.
7. For 3MF packing or a native slicer project, invoke the sibling skill generate-3mf with the actual generated STL paths and requested bed/profile settings.

## Resources

For thin or exposed bore walls, use [openscad-hole-wall-check](../openscad-hole-wall-check/SKILL.md) before final rendering. Ordinary mesh edge checks do not measure wall thickness.

Read [commands and parameter examples](references/usage.md). Shared [mesh checks](../../scripts/mesh.py) support binary and ASCII STL. Do not assume OpenSCAD font discovery behaves identically across OS or versions.
