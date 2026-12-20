# Version-aware operation recipes

The original workflow recorded practical behavior from an OrcaSlicer MCP session. These are troubleshooting leads, not universal API contracts. Use the connected server's tool discovery/description and returned state. The documented nightly contract below is pinned to OrcaSlicer 77e5424215e16acd2ddee605e65001cd0a8078bf. Different builds may expose different argument names, indexing conventions and return fields.

## Connection and jobs

Start MCP using the build's supported configuration (for example the documented nightly's --mcp and an explicitly chosen data directory). A CONNECTION_CLOSED error does not uniquely identify the cause: check the process, endpoint, transport, credentials and session. Never print authentication files or tokens. If a command returns a running or dialog-blocked job, inspect app_state and wait with app_wait using the discovered job ID/schema; answer only the specific authorized prompt. Do not retry until the outcome is known.

For failed calls, apply the [mandatory recovery recipes](../../orca-mcp/references/recovery.md). Reconcile the specific job and actual scene before continuing a batch. Do not import, rotate, arrange or export against a shared scene while a conflicting job has an unknown outcome. If cancellation loses its response, inspect the original job; if it finished, validate its result against the original requirements rather than treating it as cancelled.

## Import and plate movement

- Select the intended plate with plate_select, then project_import with absolute paths. Use silent only if the schema exposes it and suppressing the prompt is appropriate; never bypass unknown import questions. Verify placement and source identity after importing.
- The pinned command contract describes object_transform with object, instance, part, plate and position/translate/rotate/scale/size; use the actual target selector. Some observed builds expose object_id instead of or in addition to object. Do not interchange a durable ID and an index. Never move an entire assembly if only one instance was requested.
- For an object already on a plate, explicit reassignment with plate may preserve its local position. Check the returned plate, offset and current object state. If it refuses an object outside all plates (the original session reported "off every plate"), recover it by placing it at a known valid location on a verified plate, then reassign to the destination if needed. Establish the absolute coordinate frame, reference point and Z convention from the live schema and returned transforms; use a compatible drop-to-bed option if available. Check the actual bounds against the usable region before and after the move. A bed-center coordinate is not necessarily an object's center or a safe placement.
- The original session used a rectangular 220 × 220 mm bed, 264 mm plate spacing and a 6.7 mm Z placement for a particular object. These values are historical examples only; do not reuse them as defaults. Read plate_list origin/size and actual model geometry every time.
- object_arrange can leave outside objects unplaced. Verify outside/off_plate lists and individual placement even if the arrange command succeeded.

## Capacity and clearances

Estimate the sum of projected bounding-box areas against the usable bed area. A sum near 80% of a rectangular bed was an early warning in the original job, not a packing bound or proof of fit. Bounds can overlap while meshes do not; rotation, geometry, margins and excluded regions change the result. Start with the user's spacing. The original session tried 8–12 mm between parts and 12–15 mm when investigating tower conflicts; these are empirical examples, not safe universal distances. Inspect the actual preview and clearance requirements before choosing spacing.

If a group cannot fit, report the constraint and propose an additional plate or a permitted rearrangement. Do not shrink parts or silently change quantities. Preserve the group name and use explicit part numbers if splitting is allowed.

## Layer events and filament changes

The pinned official reference describes plate_set_custom_gcode with plate, add, remove and clear, and a change_filament event with layer and filament. It documents a 1-based preview layer number; confirm the current schema and slot numbering. Do not infer the correct layer from nominal layer height alone (first-layer and variable layer heights can differ). Confirm that the profile's material transition or manual change mechanism is supported by the printer.

1. Obtain a current slice of the intended plate and discover its layer boundaries.
2. Inspect existing events with the supported read interface, saved project or UI. If they cannot be inspected, do not destructively replace them. Confirm the slot and preset using filament_list.
3. Add the specific event only. Example shape from the documented API, after substituting verified values: plate_set_custom_gcode with plate, add=[{type: change_filament, layer: verified_layer, filament: verified_slot}]. Do not set clear by default. Remove/replace existing events only when requested and after identifying them.
4. Wait for completion and slice again. Re-check the actual layer, filament assignment, preview, warnings and other events. If the server reports a stale slice, refresh it and repeat only after confirming whether the earlier edit was applied.

## Collision and warning diagnosis

Read the exact notification severity and affected plate/objects. For near-object or WipeTower conflicts, inspect the tower location/footprint, object footprint including brim/support, bed keep-outs, print sequence and current paths. Change one authorized layout factor at a time and re-slice. Increasing part spacing alone may not resolve a tower or toolpath conflict. Do not suppress warnings or reduce flush volume just to get a green result. Report remaining conflicts; do not claim a plate is print-ready when a blocking warning exists.

## Unicode and persistence

Try original paths and labels first. The source session reported mojibake in some MCP arguments. If reproduced, record the build, encoding symptom and affected operation. With permission use temporary uniquely named ASCII copies, retain a reversible mapping to original names/paths and preserve the originals. Never silently transliterate customer names, change printed text, or merge distinct items with the same transliteration. Check the actual imported names and geometry.

Save editable native 3MF to a new absolute path without overwrite. For replacing a file, obtain explicit approval for that exact path and preserve a backup when possible. Unsliced plates can be saved; report their state. Slice current target plates before producing sliced exports. A saved file, object count or success code alone does not establish valid placement.

## Pinned sources

- [MCP tools](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/mcp-tools.md)
- [Official scene reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/scene.md)
- [Official multicolor reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/multicolor.md)
- [Official output reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/output.md)

These are references to public interfaces, not imported upstream skill text.
