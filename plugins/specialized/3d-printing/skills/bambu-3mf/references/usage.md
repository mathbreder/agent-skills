# Usage

Run from the plugin root or use absolute script paths. Python 3.10+; Bambu Studio is required for native export. No vendor profiles are bundled.

```bash
python scripts/bambu_3mf.py list-presets
python scripts/bambu_3mf.py prepare-process --process process.json --preset fine --setting wall_loops=4 --output process-fine.json
python scripts/bambu_3mf.py export part.stl --machine machine.json --process process.json --filament filament.json --preset fine --arrange --expected-plates 1 --expected-objects 1 --output project.3mf
```

For multiple inputs, provide all STL paths, including duplicates. For a slicer-saved project, supply its path instead. --executable or BAMBU_STUDIO overrides discovery; Linux AppImage paths are accepted. Export uses machine/process/filament profiles, native CLI capability checks and --ensure-on-bed. No inherited profiles are resolved by this helper; export complete profiles using the installed slicer or resolve inheritance separately against its version-specific profile database.

| Preset | Layer (mm) | Walls | Infill | Pattern |
|---|---:|---:|---:|---|
| default | 0.20 | 3 | 20% | gyroid |
| solid | 0.20 | 4 | 100% | rectilinear |
| fast | 0.28 | 2 | 10% | gyroid |
| fine | 0.12 | 3 | 20% | gyroid |
| strong | 0.20 | 5 | 40% | cubic |

No preset is applied unless explicitly selected. Values are illustrative and independently defined for common process scenarios; verify nozzle limits, layer heights and material before use. Overrides take precedence and must be scalar existing keys. Unsupported combinations (such as 100% gyroid) fail rather than silently changing the pattern.

Supported keys include layer/initial layer height, wall count, top/bottom shells, infill, support, brim and ironing. Temperature, machine limits, custom G-code and arbitrary profile edits are deliberately not accepted through --setting. For ironing, test flow, spacing and speed on the actual filament, and review adhesion. Do not enable it universally.

Use --orient and --arrange only when needed. --expect-plate-name (repeat in order) verifies names already assigned by the slicer; it does not rename plates. --expect-sequence verifies by layer or by object. To assign names or sequential order use the native GUI/template before export and verify output. Use --slice only on explicit request; the helper refuses --slice with --expect-sequence "by object". Sliced output is also rejected before publication if any effective sequence is unknown or by object, even when no sequence was requested. This is an output check, not a pre-slice clearance analysis. Always review sequential clearance in the GUI. A native assemble list is accepted via --assemble-list instead of input paths, using the installed build's documented schema.

Inspect output with the shared inspector and reopen in the target slicer. For already-saved projects, the generic slicer adapter can export with existing settings; this specialized helper requires explicit profiles to avoid guessing or silently replacing settings.

For strict native layout checks, supply --expected-layout with an independently approved plan; see [native layout verification](../../generate-3mf/references/native-layout.md). The supported dialect is source-derived from OrcaSlicer and not yet demonstrated in a real Bambu Studio session.

Sliced exports additionally require [per-plate G-code verification](../../generate-3mf/references/sliced-gcode.md), including native metadata, relationships and text block integrity. For --slice with new/arranged/oriented projects or without a supported native source inventory, supply an independently approved --expected-layout or repeat --expected-printable-plate ID:COUNT for each intended printable plate. Unsliced exports are unchanged.
