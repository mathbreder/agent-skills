# Acceptance scenarios (not executed by this review)

Use synthetic geometry and a disposable project. Capture the actual Orca build, MCP schemas, initial state, expected results, observed results and remaining limitations. Do not connect a printer.

| Scenario | Expected verification |
|---|---|
| Two groups, repeated source paths | Correct plate membership and instance counts; no unplanned regrouping or scaling |
| Outside object, changed plate origins | Read current origins and target identity, recover and reassign with verified coordinates; no outside objects |
| Locked plate, unsaved project or modal import prompt | Preserve unrelated objects and unsaved work; no unauthorized unlock, discard or prompt acceptance |
| Existing pause and requested colour change | Existing pause preserved; new event at verified preview layer/slot; re-slice and check both |
| Wipe tower collision | Identify actual conflict, adjust permitted layout, re-slice; unresolved conflicts reported |
| Unicode path failure | Preserve original file and printed text; reversible temporary alias only when necessary |
| Job timeout or stale slice | Inspect current status rather than duplicate a mutation; report incomplete results |
| Unsliced editable save | New native 3MF saved with correct grouping and explicit unsliced status; no G-code export or print |
| Sliced export | Current successful slice and requested format/plates verified; no overwrite or printer action |

A passed structural marketplace test does not satisfy any of these live acceptance scenarios.
