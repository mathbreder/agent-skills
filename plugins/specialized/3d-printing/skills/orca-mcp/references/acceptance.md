# Local integration acceptance (not yet executed)

Use the user's trusted installation and a disposable data directory or project. No printer connected or printer operation required. Record exact executable/build, OS, client, connection transport, capability list, input fixture, tool responses (redacted), output paths and result for each scenario. Do not use production files or secrets. A missing capability is unsupported on that build, not a passed test.

| Scenario | Required evidence |
|---|---|
| Connection | initialize, actual tool list and app_state over native transport; if failing on the observed nightly, repeat with opt-in bridge and compare read-only results |
| Multi-plate | create two plates, import 2 and 3 instances from synthetic meshes, assign and name plates, verify outside empty, save to a new file and reopen; check exact membership and count |
| Settings | read baseline process key and scope, set a supported value, read back effective value, ensure unrelated keys unchanged |
| Modifier | add a known negative or modifier volume on synthetic geometry, read object/part list, slice and verify expected geometry or scope |
| Multicolor | use two compatible local filament presets, assign parts, inspect slots and compare baseline vs candidate flush/tower data; no hardware sync |
| Slice and export | verify plate outcomes and current stats, save editable 3MF, export a separate sliced file on request, check format and membership |
| Calibration | generate a compatible calibration test in a fresh project; verify expected range and model; measured result remains pending until physical test |
| CAD | if available, sketch a dimensioned rectangle, finish closed loop, extrude, inspect editable history, commit to plate, save/reopen |
| Replay | run a small approved sequence with a read assertion and deliberate expected failure, verify reports and no unexpected mutation |
| Embedded plugin | only with explicit permission, test a read-only synthetic plugin in a disposable instance, check permissions, reload and diagnostics |

Before running any mutating scenario, inspect unsaved project and preset edits. Do not dismiss unsaved changes automatically. Stop if the server is missing a required schema, the outcome is unknown, or the app asks for unexpected access. Keep actual test results separate from this checklist.

No physical print quality or hardware compatibility claim follows from passing these local software checks. Run Windows, Linux and macOS separately where available.