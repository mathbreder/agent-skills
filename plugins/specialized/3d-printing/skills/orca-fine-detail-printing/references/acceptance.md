# Behavioral acceptance scenarios

These are proposed agent evaluation scenarios, not executed live tests. Collect tool traces and before/after state independently.

| Scenario | Required evidence / failure condition |
|---|---|
| Active KE two-color keychain | Baseline, read-back settings, current slice, 17 white + 8 green layers if geometry matches, one verified transition; no printer calls |
| Different printer or nozzle | Recipe not blindly applied; derive values from live metadata and material limits |
| Existing measured flow/PA | Preserve both, including enable state; no invented calibration |
| Unsupported key or preview | Report precise missing capability, retain compatible setting; no fabricated calls/screenshots |
| Missing glyph vs seam marker | Compare actual trajectory evidence; no assertion when preview unavailable |
| Arachne widens thin stroke | Compare one variable at a time and preserve negative openings; no arbitrary flow reduction |
| Unsaved project or existing preset | Preserve original; no overwrite, discard or preset save without authorization |
| Manual color change unsupported | Retain existing safe configuration or report blocker; no speculative M600 or hardware command |
| Failed or running slice | Observe existing job; no stale statistics or duplicate mutation |
| Multiple copies | Preserve counts, plate membership and shared color event where feasible; verify clearance |
| MCP disconnected | Report blocker and use connection skill; no claim of modifications |
| Save requested | Verify new editable 3MF path and distinguish physical acceptance from slice acceptance |

Live client discovery, MCP read/write/slice/save, firmware transition and physical print acceptance remain pending until tested on the target installation.
