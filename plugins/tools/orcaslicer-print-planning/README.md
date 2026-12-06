# OrcaSlicer Print Planning

Plan multi-plate prints using OrcaSlicer MCP and diagnose or repair thin through-hole walls in parametric OpenSCAD models.

**Status:** development candidate (0.1.0-dev). Not published in the marketplace. This plugin provides instructions and reference procedures, not a bundled MCP server or geometry-processing executable.

## Skills

| Skill | Purpose |
|---|---|
| [orcaslicer-print-planning](skills/orcaslicer-print-planning/SKILL.md) | End-to-end batch planning, plate assignment, clearances, colour changes, slice diagnosis and native 3MF saving |
| [openscad-hole-wall-check](skills/openscad-hole-wall-check/SKILL.md) | Section-based wall measurement, local reinforcement, bore fit adjustment and safe STL regeneration |

The separate 3d-printing plugin covers generic SCAD-to-STL/3MF conversion and lower-level OrcaSlicer domains. This plugin specializes in production planning and bore-wall diagnosis; it does not require that plugin to be installed or duplicate its scripts.

## Requirements

- OrcaSlicer with a compatible local MCP server and a client that exposes its tools. Discover the installed build's schemas and use supported setup.
- OpenSCAD with projection and SVG export; the source workflow reported using 2021.01. Use a trusted SVG/geometry tool that supports the exported representation.
- Trusted source models, known parameters and units, explicit printer/material/profile or design requirements, and authorized output paths.

## Validation

Marketplace contract tests validate the candidate manifests, skill entrypoints and local references independently of publication. Live acceptance scenarios are described in each skill's references; they have not been executed as part of this review. Actual slicer integration, wall measurement, physical fit and Codex/Claude Code discovery require separate verification.

## Publication

Follow the repository's plugin-development guide. Keep the candidate in development until the required runtime evidence is recorded. Synchronize version metadata and manifests, update the changelog and regenerate the catalogs only when publication is authorized. No automatic MCP registration, printer control or file overwrite.
