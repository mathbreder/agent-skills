# Preview quality gates

Apply to every requested nonempty plate after the current successful slice. Bind evidence to the current project/plate, effective settings and slice revision or other available freshness evidence. A changed scene, support, material or process invalidates affected evidence. Never reuse a stale screenshot or statistics.

| Mode (discover actual supported name) | Inspect |
|---|---|
| Line Type / feature | First layer and contact, brim, islands, bridges, walls, thin details, seams, supports and interfaces, intended color events and missing geometry. |
| Speed | Abrupt external-wall speed transitions, small features, actual versus requested speed; cosmetic consistency is a hypothesis. |
| Flow | Compare deposited extrusion flow against the measured material/nozzle/hotend limit for each slot; distinguish travel and non-extrusion moves. Unknown calibrated ceiling means pending, not pass. |
| Layer Time | Identify short layers and heat accumulation risk; inspect effective cooling behavior if exposed. Estimated time is not measured temperature. |

Inspect first layers, geometry transitions, critical features, support interfaces and final layers; use layer ranges and orthographic views as appropriate. For islands, verify support or bridge continuity to prior layers, not just a colored feature. Verify all critical regions and all target plates, not a single representative screenshot. Record coverage and evidence location, warnings, unresolved defects and estimated statistics.

Report each applicable check as pass, fail, pending or not_applicable with reason. A missing mode, unreadable screenshot or unsupported tool leaves that check pending unless equivalent current evidence is available. Do not silently skip it. Use documented GUI or read-only equivalent evidence where available. A failed critical check blocks validated-ready status; an editable project may still be delivered with explicit limitations. Keep geometry, layout, slice, preview, artifact and physical validation distinct. Never initiate printing.

References: https://github.com/OrcaSlicer/OrcaSlicer/wiki and pinned output, layer-cooling-time and volumetric-speeds references in the parent skill.
