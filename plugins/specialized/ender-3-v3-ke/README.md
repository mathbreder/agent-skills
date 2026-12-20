# Ender-3 V3 KE

Experimental instruction-only candidate 0.2.0, available in the generated marketplace catalogs. Start with [ke-hardware](skills/ke-hardware/SKILL.md), [ke-maintenance](skills/ke-maintenance/SKILL.md) or [ke-bed-leveling](skills/ke-bed-leveling/SKILL.md). See [firmware](skills/ke-firmware/SKILL.md) and [Orca integration](skills/ke-orca-integration/SKILL.md). See [material profiles](skills/ke-material-profiles/SKILL.md). Generic FDM guidance belongs to the optional 3d-printing plugin. No automatic printer actions or MCP registration. No runtime dependencies. Installation and physical acceptance remain unverified.

Run marketplace validation and tests from the repository root using the commands in the repository development guide. Publication requires review and authorization.

## Candidate acceptance

From the repository root run `python scripts/sync_plugin_versions.py --check`, `python scripts/generate_marketplace.py --check` and `python -m unittest discover -s tests -p test_marketplace_ke.py`. These verify structural discovery and public inclusion, not actual client installation.

Client smoke remains pending: in isolated Claude Code and Codex environments, use each installed client's supported local plugin development/loading mechanism for this directory (consult its version-specific help). Confirm that `ke-hardware` is discoverable and invocable without the generic 3d-printing plugin, no MCP registration occurs, and no printer action is performed. Record client versions, exact commands, results and limitations. Use isolated local loading for this test; public availability does not establish acceptance. Neither client smoke has been executed in this change.
