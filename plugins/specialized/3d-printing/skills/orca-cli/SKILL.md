---
name: orca-cli
description: "Operate OrcaSlicer headless CLI safely with flag probing, recursive inherits profile flattening, bounded .opc extraction, layout-preserving --arrange 0 guards, --slice 0/N execution, exit-code mapping, and strict separation from --info-only acceptance."
---

# OrcaSlicer Headless CLI

Use this skill for non-interactive OrcaSlicer CLI operations, profile inheritance flattening, and `.opc` package inspection/extraction. For live interactive GUI control via MCP use [orca-mcp](../orca-mcp/SKILL.md); for batch orchestration and resumable manifests use [orca-automation](../orca-automation/SKILL.md); for multi-plate 3MF generation/validation use [generate-3mf](../generate-3mf/SKILL.md).

## Rules

1. Always probe advertised hyphen flags (`--help`) with [orca_cli.py](../../scripts/orca_cli.py) before assuming CLI flag support across OrcaSlicer versions. If a build emits empty `--help` output with exit 0, refuse execution unless an explicit `verified_flag_contract` is supplied for that build.
2. `run_cli_operation` always flattens multi-level `inherits` chains via `resolve_profile_chain` into disposable temporary JSONs before passing `--load-settings` or `--load-filaments` (older builds such as 2.3.0 and 2.4.2 silently ignored `inherits` and fell back to hardcoded defaults).
3. Always operate on disposable temporary copies and an isolated `--datadir` — fail closed if `--datadir` support is not verified; never mutate user profiles or active projects.
4. `extract-opc` requires a NEW non-existent destination directory, validates the full archive inventory (ZipSlip, symlinks, duplicates, size budgets) before extracting into a staging directory, and publishes atomically without clobbering.
5. Preserve layout explicitly with `--arrange 0` during validation/round-trip; fail closed if required flags (`--arrange`, `--slice`, `--export-3mf`, `--load-settings`, `--load-filaments`) are unsupported or `plate_index` is invalid.
6. Never accept `--info` success alone as proof of plate preservation, material binding, or sliceability. `run_cli_operation` compares input/output layouts and materials (`compare_layout_and_materials`) and verifies per-plate G-code (`verify_sliced_output` / `sliced_gcode.verify_plate_gcode`) before publishing output archives; real interactive GUI reopen remains a separate acceptance gate.
7. Never upload to or control a printer.

See [CLI contracts](references/cli-contracts.md) and [acceptance criteria](references/acceptance.md).
