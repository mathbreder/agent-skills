# 3D Printing

Experimental development candidate (available in the marketplace; live compatibility and physical print acceptance remain unverified). Twenty-three complementary skills:

| Skill | Purpose |
|---|---|
| [openscad-stl](skills/openscad-stl/SKILL.md) | Trusted SCAD models to STL, typed parameters, batch variants and mesh checks |
| [openscad-hole-wall-check](skills/openscad-hole-wall-check/SKILL.md) | Cross-section bore-wall measurement, local reinforcement and fit validation |
| [mesh-thin-feature-repair](skills/mesh-thin-feature-repair/SKILL.md) | Localized thin feature section measurement, rounded tip reconstruction, collision backoff and Orca MCP preview comparison |
| [mesh-segmentation](skills/mesh-segmentation/SKILL.md) | Semantic/color mesh splitting, printable solids, calibrated assembly joints and glue fit |
| [generate-3mf](skills/generate-3mf/SKILL.md) | Core 3MF, programmatic native multi-plate 3MF, independent validation, and inspection |
| [bambu-3mf](skills/bambu-3mf/SKILL.md) | Bambu-specific profiles, presets, overrides and native project verification |
| [orca-cli](skills/orca-cli/SKILL.md) | Headless OrcaSlicer CLI contracts, `inherits` resolution, `.opc` extraction and `--arrange 0` guards |
| [orca-plate-nesting](skills/orca-plate-nesting/SKILL.md) | Multi-plate 2D/FDM nesting, compatibility partitioning, solver selection and benchmarking |
| [orca-mcp](skills/orca-mcp/SKILL.md) | Connection, tool discovery, jobs and dialogs |
| [orca-scene](skills/orca-scene/SKILL.md) | Objects, instances, assemblies, plates and mesh repair |
| [orcaslicer-print-planning](skills/orcaslicer-print-planning/SKILL.md) | End-to-end production batches, multi-plate layouts, colour changes and verification |
| [orca-fine-detail-printing](skills/orca-fine-detail-printing/SKILL.md) | Fine lettering, narrow features, calibrated process tuning and verified two-color relief slicing |
| [orca-settings](skills/orca-settings/SKILL.md) | Presets, scoped settings and process tuning |
| [orca-supports-modifiers](skills/orca-supports-modifiers/SKILL.md) | Supports, modifiers and gizmos |
| [orca-multicolor](skills/orca-multicolor/SKILL.md) | Material slots, colour mapping and purge |
| [orca-slicing](skills/orca-slicing/SKILL.md) | Slicing, preview, estimates and artifact export |
| [print-cost-estimation](skills/print-cost-estimation/SKILL.md) | Itemized production, machine, labor and material costs, batch allocation and optional pricing |
| [orca-calibration](skills/orca-calibration/SKILL.md) | Calibration jobs and measured settings |
| [orca-cad](skills/orca-cad/SKILL.md) | Editable Design-tab CAD |
| [orca-automation](skills/orca-automation/SKILL.md) | Replays, scripts, batch manifests, hybrid pipeline and development reproduction |
| [orca-plugin-development](skills/orca-plugin-development/SKILL.md) | Embedded Python plugins, permissions and test lifecycle |
| [fdm-materials](skills/fdm-materials/SKILL.md) | PLA and PETG material selection, drying, qualification and supplier evidence |
| [fdm-troubleshooting](skills/fdm-troubleshooting/SKILL.md) | Defect diagnosis, validator error remediation mapping and controlled corrective tests |

For live Orca workflows start with [orca-mcp](skills/orca-mcp/SKILL.md). The twelve Orca skills are instruction-only, use the locally configured MCP server, and do not register a server or grant permissions automatically. See [pinned source map](skills/orca-mcp/references/source-map.md). Live tests are pending. For end-to-end batch preparation use [orcaslicer-print-planning](skills/orcaslicer-print-planning/SKILL.md); for bore-wall diagnosis use [openscad-hole-wall-check](skills/openscad-hole-wall-check/SKILL.md). The latter requires suitable section/SVG analysis tooling; no dedicated SVG measurement executable is bundled.

Python 3.10+ standard library for the default backend; optional `lib3mf==2.5.0` for Core generation and strict read-back (see [usage](skills/generate-3mf/references/usage.md)); OpenSCAD, OrcaSlicer or Bambu Studio installed separately for their backends. Executable lookup supports PATH, environment variables and common Windows/macOS paths; on Linux use PATH or explicit AppImage path. No printer model or profiles are bundled. Windows/Linux/macOS native execution and live integration must be verified before marking the release verified. Do not run untrusted SCAD, slicer profiles or assemble lists without isolation.

See [Bambu Studio presets](skills/bambu-3mf/references/usage.md), [OpenSCAD examples](skills/openscad-stl/references/usage.md), [3MF examples](skills/generate-3mf/references/usage.md), [MCP configuration](skills/generate-3mf/references/orca-mcp.md), [references](skills/generate-3mf/references/sources.md), [version](version.json) and [changelog](CHANGELOG.md).

Install the candidate in Claude Code with `/plugin install 3d-printing@mathbreder-plugins` after adding the marketplace. Use only trusted models and independently validate outputs; availability is not a verified release.

Run regression tests from marketplace root:
```bash
python -B -m unittest discover -s plugins/specialized/3d-printing/tests -v
```
A dedicated Ubuntu 24.04 job runs the real OpenSCAD integration suite and the optional native lib3mf writer. See the [OpenSCAD usage and local acceptance](skills/openscad-stl/references/usage.md). Native OpenSCAD on Windows/macOS and live slicer/MCP validation remain separate acceptance tasks.

STL and 3MF inspection enforce documented input, XML and component-expansion limits. See [parser resource limits and trust boundary](skills/generate-3mf/references/sources.md#parser-resource-limits-and-trust-boundary); these checks are not a security sandbox.

No automatic MCP registration, slicing, printer upload or overwrite. Native multi-plate projects require real validation of plate membership in the slicer.

For production estimates and quotes, use [print-cost-estimation](skills/print-cost-estimation/SKILL.md). The dependency-free calculator consumes explicit JSON inputs; see the [synthetic example](skills/print-cost-estimation/examples/order.json). It does not read live prices or operate a printer.

For missing/empty layers in miniatures, use [mesh-thin-feature-repair](skills/mesh-thin-feature-repair/SKILL.md). Its optional NumPy/SciPy scripts work on binary STL in millimeters; Blender provides an independent local intersection diagnostic. Install only the optional [requirements](skills/mesh-thin-feature-repair/scripts/requirements.txt) as needed. Run its synthetic tests with `python -B -m unittest discover -s plugins/specialized/3d-printing/skills/mesh-thin-feature-repair/tests -v`. Real Orca MCP preview and physical acceptance remain pending.

For fused or textured models, use [mesh-segmentation](skills/mesh-segmentation/SKILL.md). This instruction-only skill uses an existing local Blender/MCP or Blender Python environment; no geometry engine or automatic server setup is bundled. Real mesh, slicer and physical joint acceptance remain pending.

Optional strict native export validation: see [layout plan and verification](skills/generate-3mf/references/native-layout.md). Actual native slicer interoperability remains pending.

## License

[Apache-2.0](LICENSE) for original material within the [license scope](LICENSE-SCOPE.md). Third-party terms and unresolved rights remain subject to their own review.
