# OrcaSlicer CLI Acceptance Criteria

Distinguish synthetic/unit verification from real headless binary execution:

1. **Unit checks**:
   - Multi-level `inherits` chain flattens root-to-leaf with leaf overrides winning.
   - Cycles and missing parents raise explicit errors.
   - `.opc` extraction rejects path traversal (`../`), absolute paths, and oversized entries.
   - `preserve_layout=True` with `arrange=True` is rejected; missing `--arrange` fails closed.
   - `--info` mode always reports `acceptance_sufficient: false`.
2. **Real headless CLI acceptance**:
   - Record exact binary path, version, OS, and `--help` flags.
   - Verify disposable round-trip (`--arrange 0 --export-3mf`) preserves plates, names, materials, and transforms.
   - `run_cli_operation` verifies layout/material preservation (`compare_layout_and_materials`) and per-plate G-code (`verify_sliced_output` / `sliced_gcode.verify_plate_gcode`) before publishing output archives; interactive GUI reopen remains a separate gate.
   - Verify `--slice 0 --export-3mf` produces valid per-plate G-code passing `sliced_gcode.verify_plate_gcode` and `Metadata/slice_info.config`.
   - Record measured wall time and peak memory locally (no fixed RAM claims).
