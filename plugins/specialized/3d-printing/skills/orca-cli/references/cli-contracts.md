# OrcaSlicer Headless CLI Contracts

Source reference: OrcaSlicer commit `77e54242` (`src/OrcaSlicer.cpp`), audited in repository `docs/native-3mf-source-audit.md`.

## Exit Codes (`src/libslic3r/Utils.hpp` L38–90)
OrcaSlicer defines exact non-positive integer constants in `src/libslic3r/Utils.hpp` (commit `77e54242`), mapped in `orca_cli.ORCA_EXIT_CODES`:
- `0` — `CLI_SUCCESS`
- `-1`..`-25` — environment, parameter, file, config, export, memory, compatibility, and arrange/orient errors (e.g., `-1` `CLI_ENVIRONMENT_ERROR`, `-2` `CLI_INVALID_PARAMS`, `-3` `CLI_FILE_NOTFOUND`, `-5` `CLI_CONFIG_FILE_ERROR`, `-6` `CLI_DATA_FILE_ERROR`, `-13` `CLI_EXPORT_3MF_ERROR`, `-14` `CLI_OUT_OF_MEMORY`)
- `-50`..`-69` — plate, validation, cache, limit, filament, and collision errors (e.g., `-50` `CLI_NO_SUITABLE_OBJECTS`, `-51` `CLI_VALIDATE_ERROR`, `-52` `CLI_OBJECTS_PARTLY_INSIDE`, `-61` `CLI_FILAMENT_NOT_MATCH_BED_TYPE`, `-62` `CLI_FILAMENTS_DIFFERENT_TEMP`, `-63` `CLI_OBJECT_COLLISION_IN_SEQ_PRINT`, `-64` `CLI_OBJECT_COLLISION_IN_LAYER_PRINT`)
- `-100`..`-102` — `CLI_SLICING_ERROR`, `CLI_GCODE_PATH_CONFLICTS`, `CLI_GCODE_PATH_IN_UNPRINTABLE_AREA`

`orca_cli.decode_exit_code()` decodes direct signed negative codes as well as POSIX 8-bit unsigned wrap (`128..255`) and Windows 32-bit two's-complement wrap (`0x80000000..0xFFFFFFFF`). Always log exact `returncode`, `canonical_exit_code`, `exit_name`, `stdout_excerpt`, and `stderr_excerpt`.

## `inherits` Resolution
In OrcaSlicer 2.3.0 / 2.4.2 (`#14718`), `--load-settings` and `--load-filaments` did not walk multi-level `inherits` chains; PR `#15438` fixed this upstream via vendor manifests. Because installed binaries vary, `orca_cli.py resolve-profile` walks `inherits` root-to-leaf (directory-scoped first to prevent cross-vendor collisions), rejects cycles and missing parents, and strips CLI bookkeeping keys before writing a disposable JSON file.

## Layout Preservation Guard
When validating a generated multi-plate 3MF via CLI round-trip or slicing, pass `--arrange 0` so the CLI does not silently rearrange objects. Compare plate membership, transforms, and semantic metadata before and after CLI execution.

## `.opc` Extraction
Use `orca_cli.py inspect-opc` and `extract-opc`, which enforce bounded archive/member size limits and ZipSlip path validation via `inspect_3mf.safe_segments`.

> **Observed build note (`OrcaSlicer 2.0.0.0`, Windows):** System `.opc` files under `%APPDATA%\OrcaSlicer\system\` (e.g. `Creality.opc`) use a custom binary container header (`ZCRO\x02\x00\x00\x00`) rather than a standard ZIP archive. `orca_cli.extract_opc` intentionally fails closed on non-ZIP `.opc` files (`BadZipFile`); export flattened JSON profiles from the GUI or supply a donor `.3mf` when running headless slicing on such builds.

## `--info` Is Insufficient
`--info` (`src/OrcaSlicer.cpp` L6426–6431) calls `model.add_default_instances()` and prints mesh summaries only. It does **not** verify plate preservation, profile validity, material bindings, or sliceability.
