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
| Successful slice, wrong face or count | slice_succeeded may pass; layout_validated fails; no accepted output |
| Source missing tiny counter before slicing | geometry_validated fails even if slice and layout pass; do not compensate by changing the source without authorization |
| Current slice, preview unavailable | preview_validated pending unless equivalent current evidence verifies all required checks; no sliced-output acceptance or export |
| Candidate changes layer height or material | Invalidate affected prior checks, slice, preview, estimates and saved-artifact evidence; revalidate current result |
| Partial batch or pilot-only validation | Independent plan and manifest; per-item checks remain pending for unverified items; no aggregate acceptance |
| Save/export response lost | Reconcile exact path, freshness and contents before retry; pre-existing file does not pass artifact_validated |
| Multiple copies | Preserve counts, plate membership and shared color event where feasible; verify clearance |
| MCP disconnected | Report blocker and use connection skill; no claim of modifications |
| Save requested | Verify new editable 3MF path, kind, contents and expected layout; report all independent states; unsliced only when requested |

Live client discovery, MCP read/write/slice/save, firmware transition and physical print acceptance remain pending until tested on the target installation.
