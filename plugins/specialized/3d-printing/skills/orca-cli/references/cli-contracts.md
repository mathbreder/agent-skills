# OrcaSlicer Headless CLI Contracts

Source reference: OrcaSlicer commit `77e54242` (`src/OrcaSlicer.cpp`), audited in repository `docs/native-3mf-source-audit.md`.

## Exit Codes (`src/OrcaSlicer.cpp` L198–247)
- `0` — `CLI_SUCCESS`
- `1` — `CLI_ENVIRONMENT_ERROR`
- `2` — `CLI_INVALID_PARAMS`
- `3` — `CLI_FILE_NOTFOUND`
- `4` — `CLI_FILELIST_INVALID_ORDER`
- `5` — `CLI_CONFIG_FILE_ERROR`
- `6` — `CLI_DATA_FILE_ERROR`
- `7` — `CLI_INVALID_PRINTER_TECH`
- `8` — `CLI_UNSUPPORTED_OPERATION`

Additional diagnostic exit reasons exist in newer builds (`CLI_NO_SUITABLE_OBJECTS`, `CLI_OBJECTS_PARTLY_INSIDE`, `CLI_FILAMENT_NOT_MATCH_BED_TYPE`, `CLI_FILAMENTS_DIFFERENT_TEMP`, `CLI_GCODE_PATH_CONFLICTS`, `CLI_GCODE_PATH_IN_UNPRINTABLE_AREA`). Always log exact `returncode`, `stdout_excerpt`, and `stderr_excerpt`.

## `inherits` Resolution
In OrcaSlicer 2.3.0 / 2.4.2 (`#14718`), `--load-settings` and `--load-filaments` did not walk multi-level `inherits` chains; PR `#15438` fixed this upstream via vendor manifests. Because installed binaries vary, `orca_cli.py resolve-profile` walks `inherits` root-to-leaf (directory-scoped first to prevent cross-vendor collisions), rejects cycles and missing parents, and strips CLI bookkeeping keys before writing a disposable JSON file.

## Layout Preservation Guard
When validating a generated multi-plate 3MF via CLI round-trip or slicing, pass `--arrange 0` so the CLI does not silently rearrange objects. Compare plate membership, transforms, and semantic metadata before and after CLI execution.

## `.opc` Extraction
Use `orca_cli.py inspect-opc` and `extract-opc`, which enforce bounded archive/member size limits and ZipSlip path validation via `inspect_3mf.safe_segments`.

> **Observed build note (`OrcaSlicer 2.0.0.0`, Windows):** System `.opc` files under `%APPDATA%\OrcaSlicer\system\` (e.g. `Creality.opc`) use a custom binary container header (`ZCRO\x02\x00\x00\x00`) rather than a standard ZIP archive. `orca_cli.extract_opc` intentionally fails closed on non-ZIP `.opc` files (`BadZipFile`); export flattened JSON profiles from the GUI or supply a donor `.3mf` when running headless slicing on such builds.

## `--info` Is Insufficient
`--info` (`src/OrcaSlicer.cpp` L6426–6431) calls `model.add_default_instances()` and prints mesh summaries only. It does **not** verify plate preservation, profile validity, material bindings, or sliceability.
