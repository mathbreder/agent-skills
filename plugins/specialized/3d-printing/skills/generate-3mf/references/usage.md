# Commands

From the installed plugin root; use absolute paths where needed. Core mode needs only Python 3.10+. The optional lib3mf backend uses the pinned native package.

## Generic core geometry

```bash
python scripts/build_3mf.py first.stl second.stl second.stl --bed 220 220 250 --gap 4 --output batch.3mf
python scripts/inspect_3mf.py batch.3mf
```

Example dimensions only; use the actual printer's usable build area. The shelf algorithm places models in input order without rotation, accounts for X/Y extents and translates minimum Z to zero. It rejects oversized or overflowing models rather than putting them outside the bed. Use --strict-mesh to reject edge defects. There are no machine/process/filament settings, plate metadata or G-code in this package.

### Optional lib3mf backend

From the plugin root, explicitly install the reviewed dependency:

```bash
python -m pip install --only-binary=:all: -r requirements-lib3mf.txt
python scripts/build_3mf.py first.stl second.stl --bed 220 220 250 --backend lib3mf --strict-mesh --output geometry.3mf
```

The native library writes mesh resources and build transforms directly, reopens the result in strict mode, and rejects warnings. Both writers independently check names, triangle counts, local bounds, translations and bed limits before publishing. The geometric check tolerates 0.0001 mm of numeric conversion error; it is not a full mesh-equivalence or printability proof. This is Core 3MF, not a native slicer project, and never substitutes for requested profiles, named plates, extruder mappings or G-code. No silent fallback or automatic dependency installation. When the library is unavailable select core explicitly or report the blocker.

## Native OrcaSlicer/Bambu Studio

```bash
python scripts/slicer_export.py first.stl second.stl --slicer orca --settings machine.json process.json --filament filament.json --arrange --expected-plates 1 --expected-objects 2 --output native.3mf
```

Use --slicer bambu for Bambu Studio; --executable or ORCASLICER/BAMBU_STUDIO for custom installs. Verify installed CLI help and version, preset order and actual exported file. Use --slice-all only on explicit request. Every independently expected printable plate must have exactly one consistent G-code association, slice-info index and bounded text payload. A sole unchanged native input supplies its original printable inventory; otherwise supply --expected-layout or repeat --expected-printable-plate ID:COUNT for each intended printable plate before slicing; see [sliced package verification](sliced-gcode.md). Unsupported formats fail closed. This is not print safety verification. For a pre-existing native 3MF, profiles can be inherited if the user accepts the embedded settings; review custom G-code and machine compatibility before slicing.

For an actual multi-plate project, supply --assemble-list with a trusted, version-specific JSON list (absolute model paths recommended; confirm the schema against that executable), or provide a native multi-plate template as the sole input. Expected plate and object counts are required. The default adapter checks file metadata and counts only. Supply an independently approved --expected-layout JSON to check exact instance membership, ordered geometry fingerprints, raw part/material metadata, transforms and conservative world bounds before publication. See [native layout verification](native-layout.md); reopen in the GUI/MCP and compare each plate, effective assignments and placement. No automatic fallback from native export to core geometry.

```bash
python scripts/inspect_3mf.py reference.3mf candidate.3mf
```

Inspection uses XML and ZIP relationships rather than string regexes; resolves referenced components, validates triangle indices and basic transforms and lists plate metadata. It is not a full 3MF schema validator; component bounds are local or unavailable and not transformed into world coordinates. The comparison checks counts by name/triangle count, not equality of meshes or arrangement. File size limit 512 MiB uncompressed; do not process untrusted large archives outside an isolated environment.

The provided build_plates.py used fixed offsets to simulate plates, but Orca recognized only one plate and reported other objects outside. This implementation deliberately does not reuse that trick. For a known-good native project, preserve vendor metadata through the slicer's own importer/exporter.
