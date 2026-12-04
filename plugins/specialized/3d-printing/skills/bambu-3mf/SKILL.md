---
name: bambu-3mf
description: "Prepare Bambu Studio native 3MF projects with explicit printer, process and filament profiles, reusable process presets, validated setting overrides, optional arrangement/orientation and slicing. Use for Bambu-specific print settings, ironing, infill, native plate verification and STL-to-Bambu projects."
---

# Bambu Studio 3MF

Use this specialization when Bambu Studio is the requested target and print settings matter. For portable geometry or OrcaSlicer, use generate-3mf; for SCAD, start with openscad-stl. This is an independent implementation of the workflow, not a fork of the original source.

## Workflow

1. Identify the installed Bambu Studio build, exact printer/nozzle, bed, material, model dimensions, quantity, intended plate assignments and output type. Discover the executable through PATH, BAMBU_STUDIO or an explicit path. Verify its CLI help. Windows/macOS/Linux paths are supported by the Python discovery helper; actual CLI support is version-dependent.
2. Obtain trusted, locally exported, fully resolved machine, process and filament JSON profiles for that exact printer/nozzle/material. Check compatibility and custom G-code before use. Do not fabricate a stock printer profile, guess temperatures, change firmware limits or fetch profiles from unknown sources.
3. Choose a process preset only when appropriate for the selected nozzle and material. Presets are starting points, not calibrated settings or mechanical strength guarantees. Use the [Bambu helper](../../scripts/bambu_3mf.py) to list presets, prepare process JSON or export. Overrides apply before native export; never silently add unknown keys or change machine/filament data.
4. For multiple models, repeat input paths as needed. Use arrangement and orientation only when requested and verify final orientation. Use a native template or verified assemble list for grouped plates and multipart/extruder assignments. Specify expected plate and object counts, optionally exact plate names/order and effective print sequence. Do not synthesize vendor metadata, rename plates by patching a sliced archive or silently switch to a geometry-only file.
5. Default to unsliced output. If slicing is requested, explicitly verify compatibility, clearances and settings; by-object printing needs manual head/gantry clearance checks in Bambu Studio, and the helper refuses explicit by-object slicing. Never upload, start, cancel or control a printer through this skill.
6. Inspect the native output structurally with the [shared inspector](../../scripts/inspect_3mf.py). The helper checks requested process overrides, counts, plate names/sequence when specified, and presence of G-code for requested slicing, before publishing. Reopen in Bambu Studio and verify plate membership, orientation, material/extruder mapping, effective settings and warnings. ZIP inspection is not a substitute for slicer or physical validation.
7. Use a new destination; preserve source meshes, profiles and existing projects. Report actual build, profile origin, selected preset and overrides, expected versus observed plates/objects, what was verified, and what was not. If native CLI is unavailable, report it. Offer generic Core 3MF only as a separate explicitly selected output, never as equivalent native fallback. The sibling generate-3mf skill supports an explicit lib3mf backend with strict read-back and a dependency-free Core writer.

Read [usage and presets](references/usage.md) and [compatibility and provenance](references/compatibility.md) before choosing settings or exporting.
