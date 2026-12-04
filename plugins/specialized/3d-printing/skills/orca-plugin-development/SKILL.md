---
name: orca-plugin-development
description: "Develop, inspect, install and debug OrcaSlicer embedded Python plugins and capabilities using the documented Orca API, permission model, staged preset updates and local test instances."
---

# Orca Plugin Development

First follow [orca-mcp](../orca-mcp/SKILL.md). Use the connected server's actual tool schemas and current state; the names below are discovery anchors, not a promise that every build exposes them.

## Plan and implement

1. Establish whether the user wants an Agent Skills marketplace plugin or an OrcaSlicer embedded Python plugin; this skill is the latter. Identify needed capabilities (script, UI page/operation, preset integration, printer agent or other supported type) using official plugin reference and actual runtime API. Avoid a plugin when a replay suffices.
2. Inspect installed plugins with plugin_list and discover operations through tool_search/tool_call. Write original code for the supported API, metadata, version and dependencies. Keep imports and registration free of side effects. Choose minimum permissions for the requested task; never request full access or bypass a denial. Orca's audit hook is not an OS sandbox and does not cover all native/import/subprocess behavior.
3. For preset editing, use the documented staged update lifecycle against the managed edited preset. Distinguish selecting, staging, committing in memory and saving to disk; do not silently save or delete presets. For asynchronous script execution, inspect supported capability and thread rules: the design permits async execution only for Script, not arbitrary slicing hooks or UI callbacks. Avoid blocking the UI thread.
4. For local install, review trusted .py/.whl and dependencies, then use plugin_install_local only after permission. Preserve writable data and plugin identity, and do not overwrite an existing installation without consent. Review permission prompts with the user; deny unexpected filesystem, network, process or tool access. Never grant printer-control privileges as a test shortcut.
5. Test in a disposable data directory; use synthetic inputs and explicit expected results. Observe plugin_list, available operations, plugin_reload only for the intended plugin, diagnostics and app_log. For wheel installation investigate actual cache, dependencies and path behavior instead of deleting package/data directories.
6. Document capabilities, permissions, compatibility, dependency/license provenance and test limits. No real printer sends, firmware changes or unapproved network calls. Do not claim verified behavior from design docs alone.

Printer-agent integration is an adapter boundary with version-dependent protocol assumptions; use mock transports for development and do not connect to hardware by default.

## Source references

- [Official plugins reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/plugins.md)
- [Official development reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/development.md)
- [Official python reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/python.md)
- [OrcaSlicer design: plugin-permissions](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/plugin-permissions.md)
- [OrcaSlicer design: preset-plugin-api](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/preset-plugin-api.md)
- [OrcaSlicer design: python-plugin-async-bridge](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/python-plugin-async-bridge.md)
- [OrcaSlicer design: python-plugin-wheel-installation](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/python-plugin-wheel-installation.md)
- [OrcaSlicer design: printer-agent](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/printer-agent.md)
