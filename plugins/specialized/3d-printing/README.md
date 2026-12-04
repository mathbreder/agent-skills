# 3D Printing

Development candidate (not yet in the public marketplace). Three complementary skills:

| Skill | Purpose |
|---|---|
| [openscad-stl](skills/openscad-stl/SKILL.md) | Trusted SCAD models to STL, typed parameters, batch variants and mesh checks |
| [generate-3mf](skills/generate-3mf/SKILL.md) | Core 3MF, native slicer export, inspection/comparison and optional Orca MCP |
| [bambu-3mf](skills/bambu-3mf/SKILL.md) | Bambu-specific profiles, presets, overrides and native project verification |

Python 3.10+ standard library; OpenSCAD, OrcaSlicer or Bambu Studio installed separately for their backends. Executable lookup supports PATH, environment variables and common Windows/macOS paths; on Linux use PATH or explicit AppImage path. No printer model or profiles are bundled. Windows/Linux/macOS execution and live integration must be verified before publishing. Do not run untrusted SCAD, slicer profiles or assemble lists without isolation.

See [Bambu Studio presets](skills/bambu-3mf/references/usage.md), [OpenSCAD examples](skills/openscad-stl/references/usage.md), [3MF examples](skills/generate-3mf/references/usage.md), [MCP configuration](skills/generate-3mf/references/orca-mcp.md), [references](skills/generate-3mf/references/sources.md), [version](version.json) and [changelog](CHANGELOG.md).

Run regression tests from marketplace root:
```bash
python -B -m unittest discover -s plugins/specialized/3d-printing/tests -v
```
No automatic MCP registration, slicing, printer upload or overwrite. Native multi-plate projects require real validation of plate membership in the slicer.
