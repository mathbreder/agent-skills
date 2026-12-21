---
name: orca-cli
description: "Operate OrcaSlicer headless CLI safely with flag probing, recursive inherits profile flattening, bounded .opc extraction, layout-preserving --arrange 0 guards, --slice 0/N execution, exit-code mapping, and strict separation from --info-only acceptance."
---

# OrcaSlicer Headless CLI

Use this skill for non-interactive OrcaSlicer CLI operations, profile inheritance flattening, and `.opc` package inspection/extraction. For live interactive GUI control via MCP use [orca-mcp](../orca-mcp/SKILL.md); for batch orchestration and resumable manifests use [orca-automation](../orca-automation/SKILL.md); for multi-plate 3MF generation/validation use [generate-3mf](../generate-3mf/SKILL.md).

## Rules

1. Always probe advertised hyphen flags (`--help`) with [orca_cli.py](../../scripts/orca_cli.py) before assuming CLI flag support across OrcaSlicer versions.
2. Always flatten multi-level `inherits` chains via `resolve_profile_chain` into disposable JSON before calling `--load-settings` or `--load-filaments` (older builds such as 2.3.0 and 2.4.2 silently ignored `inherits` and fell back to hardcoded defaults).
3. Always operate on disposable temporary copies and an isolated `--datadir` — never mutate user profiles or active projects.
4. Preserve layout explicitly with `--arrange 0` during validation/round-trip; fail closed if `--arrange` is unsupported when preservation is required.
5. Never accept `--info` success alone as proof of plate preservation, material binding, or sliceability. Validate output archives independently and check per-plate G-code associations.
6. Never upload to or control a printer.

See [CLI contracts](references/cli-contracts.md) and [acceptance criteria](references/acceptance.md).
