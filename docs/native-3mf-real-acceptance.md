# Native Multi-Plate 3MF — Real Local OrcaSlicer Acceptance Report

Date: 2026-12-21  
Tracking issue: [#106](https://github.com/mathbreder/agent-skills/issues/106) (parent epic [#96](https://github.com/mathbreder/agent-skills/issues/96))  
Branch: `feat/96-native-multiplate-3mf`  
Runner: [`plugins/specialized/3d-printing/scripts/orca_acceptance_runner.py`](../plugins/specialized/3d-printing/scripts/orca_acceptance_runner.py)

> This report records **only actually executed, observed measurements** on this machine. **Issue #106 remains OPEN**: interactive GUI open → save → reopen verification, real calibrated vendor profiles, and full GUI↔CLI comparison have **not** yet passed. Zero printer actions or user-profile mutations were executed.

---

## 1. Test Environment
- **OS:** `Windows-10-10.0.26320-SP0`
- **Python:** `3.11.9`
- **OrcaSlicer binary:** `<ORCA_BIN>` (`orca-slicer.exe`, PE FileVersion `2.0.0.0`)
- **Isolation:** Disposable `TemporaryDirectory` paths and isolated `--datadir`; zero mutations to `%APPDATA%\OrcaSlicer`, zero printer uploads/actions.
- **Verified flag contract (empty `--help` on Windows 2.0.0.0):** `["--datadir", "--arrange", "--slice", "--export-3mf", "--info", "--load-settings", "--load-filaments"]`.

---

## 2. Reproduction Commands (Zero Personal Paths)

```text
python -B plugins/specialized/3d-printing/scripts/orca_acceptance_runner.py gate \
  --executable <ORCA_BIN> \
  --synthetic-with-density \
  --verified-contract-version 2.0.0.0

python -B plugins/specialized/3d-printing/scripts/orca_acceptance_runner.py benchmark \
  --executable <ORCA_BIN> \
  --synthetic-with-density \
  --time-budget-s 5.0
```

When a GUI-saved `.3mf` and real calibrated vendor/user profiles are available, re-run the gate with:

```text
python -B plugins/specialized/3d-printing/scripts/orca_acceptance_runner.py gate \
  --executable <ORCA_BIN> \
  --machine-profile <MACHINE_JSON> \
  --process-profile <PROCESS_JSON> \
  --filament-profile <FILAMENT_1_JSON> \
  --filament-profile <FILAMENT_2_JSON> \
  --verified-contract-version 2.0.0.0 \
  --gui-reopen-3mf <GUI_SAVED_3MF>
```

---

## 3. Reproducible Headless Acceptance Gate Run (2026-12-21, `synthetic_with_physical_density`)

Profiles used: complete synthetic `"from": "User"` machine/process/filament JSONs with `use_relative_e_distances: "1"`, `layer_change_gcode: "G92 E0\n"`, `filament_density: ["1.24", "1.27"]`, `filament_diameter: ["1.75", "1.75"]`, `nozzle_temperature: ["210", "240"]`, `hot_plate_temp: ["60", "80"]`. Clearly tagged `profile_origin: "synthetic_with_physical_density"` (**NOT** calibrated vendor profiles).

### 3.1 Artifact Hashes & Sizes
| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `input.3mf` | `4,758` | `bf286ad01b51c2afe10398be8ce9b9388f29a5dff5a0d36bf42126c848c17eaf` |
| `roundtrip.3mf` | `33,653` | `e9d1aaae9b657f6b0fac1fa3161b48f1c95b374a852f92b46bd33481e3ee09a4` |
| `sliced.gcode.3mf` | `569,810` | `cf3c3497c8f2bf522768e110238f5f18ca4454d8092f82ed19fef604adc3249b` |

### 3.2 Stage Results & Child-Process Peak Working Set (RSS)
| Stage | Sanitized Command | Exit / Code | Wall Time | Child Peak RSS | Result |
|---|---|---|---:|---:|---|
| `pre_validation` | `validate_3mf_multiplate` | `errors=0`, `warnings=0` | — | — | **PASS** (`bed_bounds_status=validated`, `material_validation_status=verified`) |
| `headless_roundtrip` | `<ORCA_BIN> --datadir <TMP>\datadir --arrange 0 --export-3mf <TMP>\roundtrip.3mf <TMP>\input.3mf` | `0` (`CLI_SUCCESS`) | `0.7101s` | `102,281,216 B` (`97.5 MiB`) | **FAIL** (strict plan diff caught Plate 1 shifts & part metadata normalization) |
| `headless_slice` | `<ORCA_BIN> --datadir <TMP>\datadir --arrange 0 --slice 0 --export-3mf <TMP>\sliced.gcode.3mf <TMP>\input.3mf` | `0` (`CLI_SUCCESS`) | `0.9202s` | `159,371,264 B` (`152.0 MiB`) | **PASS** (both plates sliced & verified: `plate_1.gcode` `2,348,141 B`, `3663 s`, `12.12 g`; `plate_2.gcode` `890,741 B`, `1397 s`, `4.92 g`) |
| `gui_reopen_gate` | manual interactive GUI required | — | — | — | **PENDING** (`pending_manual_interactive_gui`) |

**Overall verdict:** `headless_acceptance_passed: false`, `full_issue_106_accepted: false`.

### 3.3 Exact Expected vs Observed Round-Trip Findings
- **Preserved verbatim in `Metadata/project_settings.config`:** `printer_model`, `printable_area`, `printable_height`, `layer_height` (`"0.2"`), `filament_type` (`["PLA", "PETG"]`), `filament_settings_id` (`["Synthetic PLA 1.24", "Synthetic PETG 1.27"]`), `filament_density` (`["1.24", "1.27"]`), `filament_diameter` (`["1.75", "1.75"]`), `nozzle_temperature` (`["210", "240"]`), `nozzle_temperature_initial_layer` (`["210", "240"]`), `hot_plate_temp` (`["60", "80"]`).
- **Observed strict diffs caught by `orca_cli.compare_layout_and_materials` & `native_layout.verify`:**
  - `plate 1 AlphaCube`: part material/subtype bindings differ; geometry fingerprint differs; translation shifted by `57.2031 mm`; world bounds shifted by `72.2031 mm > 0.1000 mm`.
  - `plate 1 AlphaRot`: part material/subtype bindings differ; geometry fingerprint differs; translation shifted by `57.2031 mm`; world bounds shifted by `72.2031 mm > 0.1000 mm`.
  - `plate 2 BetaBlock` (centered at `(110, 110)`): `world_bounds` preserved (`0.0000 mm` shift), but part material/subtype bindings and geometry fingerprint differ (`source_offset_*` normalization).
  - `native_layout.verify`: `plate 1 instance ('2', 0): geometry_sha256 differs`.
  - Independent `validate_3mf(strict_opc=False)` on `roundtrip.3mf`: `validator_error_count=1`, `validator_warning_count=3` (`OPC_UNDECLARED_NATIVE_CONFIG_CONTENT_TYPE`).
- **Why this matters:** count-only checks in the earlier run missed the object recentering and part-metadata/geometry-hash normalization performed by `OrcaSlicer 2.0.0.0`. The new acceptance runner fails closed on those exact semantic diffs.

---

## 4. Paired 4-Way End-to-End Benchmark (Exact Same Batch)

Batch: **6 identical items** (4 concave L-shapes with `[0, 90, 180, 270]` rotations + 2 boxes), `220×220×250 mm` bed, `2.0 mm` clearance, `seed=42`, `time_budget_s=5.0`, `raster_cell_mm=5.0`, identical `synthetic_with_physical_density` profiles.

| Strategy | `--arrange` | Plates | Placed | Unplaced | BBox Util | Solver Wall | Python Peak | Slicer Exit | Slicer Wall | Child Peak RSS | `gcode_verified` | Prediction | Weight |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---|---:|---:|
| `maxrects` | `0` | 1 | 6 | 0 | 0.157025 | `0.029s` | `38,632 B` | `0` (`CLI_SUCCESS`) | `1.246s` | `170,475,520 B` (`162.6 MiB`) | **`true`** | `8514 s` | `28.28 g` |
| `nfp_polygon` | `0` | 1 | 6 | 0 | 0.157025 | `0.864s` | `20,768 B` | `0` (`CLI_SUCCESS`) | `1.686s` | `170,434,560 B` (`162.5 MiB`) | **`true`** | `8477 s` | `28.28 g` |
| `cavity_raster_vector` | `0` | 1 | 6 | 0 | 0.157025 | `0.937s` | `49,472 B` | `0` (`CLI_SUCCESS`) | `1.198s` | `172,122,112 B` (`164.1 MiB`) | **`true`** | `8495 s` | `28.29 g` |
| `native_arrange` | `1` | 1 | 6 | 0 | 0.157025 | `0.033s` | `18,776 B` | `0` (`CLI_SUCCESS`) | `1.039s` | `171,634,688 B` (`163.7 MiB`) | **`true`** | `8442 s` | `28.27 g` |

> Running this paired benchmark also caught and fixed a real key-name bug in `orca_cli.verify_sliced_output`: `inspect_3mf.inspect(..., verify_sliced=True)` returns `report["sliced_plates"]`, not `report["sliced_gcode"]`. After the fix, all 4 strategies passed real `sliced_gcode.verify_plate_gcode` verification with non-empty `prediction_seconds` (`8442–8514 s`), `weight_grams` (`28.27–28.29 g`, `9.48 m` used), and real child-process Peak Working Set RSS (`~162.5–164.1 MiB`, distinct from Python `tracemalloc` allocation of `18–49 KiB`).

---

## 5. Preserved Earlier Observed Baseline Evidence (2026-12-20)
- **Sandbox probe:** `--datadir <tmp> --help` exited `0xC0000409` inside sandbox; exited `0` with empty stdout/stderr outside sandbox on Windows `2.0.0.0`.
- **Negative `structural_only=True` slice:** exited `4294967245` (`-51` signed, `0.28s`) with `Add "G92 E0" to layer_gcode`.
- **Earlier key-name finding (reproduced 2026-12-21):** on `OrcaSlicer 2.0.0.0`, `use_relative_e_distances: "1"` requires `G92 E0` specifically in **`layer_change_gcode`** (not just `layer_gcode`), while `use_relative_e_distances: "0"` rejects `G92 E0` in `layer_change_gcode` (`CLI_VALIDATE_ERROR`).
- **Native Arrange collapse:** earlier 2-plate test with `--arrange 1` collapsed `2` named plates → `1` plate (`items=3`, `0.35s`), confirming `--arrange 0` is required to preserve multi-plate layouts.
- **System `.opc` container:** `Creality.opc` (`2,142,733 bytes`) uses proprietary header `b'ZCRO\x02\x00\x00\x00...'` (not ZIP); `orca_cli.extract_opc` fails closed with `zipfile.BadZipFile`.
- **Native writer content-type quirk:** OrcaSlicer `2.0.0.0` omits `<Default Extension="config">` from `[Content_Types].xml`, triggering 3 `OPC_UNDECLARED_NATIVE_CONFIG_CONTENT_TYPE` warnings on `Metadata/*.config` when `strict_opc=False`.
- **Earlier successful synthetic `--slice 0` (pre-strict runner):** `exit=0`, `0.52s`, `124,747 bytes`, `Metadata/plate_1.gcode` (`2378 s`) and `Metadata/plate_2.gcode` (`982 s`), weight empty (no density override).

---

## 6. Remaining Open Acceptance Gates (**#106 Stays OPEN**)
1. **Interactive GUI open → save → reopen verification:** inspect thumbnails, plate names, object/part extruders, transforms, and toolpath preview in OrcaSlicer GUI, save a copy, and pass it via `--gui-reopen-3mf`.
2. **Real calibrated vendor/machine profiles & GUI↔CLI comparison:** installed system `.opc` uses proprietary `ZCRO` format; requires user-exported flattened JSON profiles from GUI to compare effective settings, `weight_grams`, `prediction_seconds`, and G-code per plate.
3. **Investigate OrcaSlicer `2.0.0.0` `--arrange 0` recentering:** resolve why `OrcaSlicer 2.0.0.0` shifts objects by `~37–40 mm` on multi-plate round-trip and normalize object-local pivot placement if needed.
4. **Physical printing & mechanical clearance verification:** intentionally out of scope; zero printer actions executed.
