# Preview quality gates

Apply to every requested nonempty plate after the current successful slice. Bind evidence to the current project/plate, effective settings and slice revision or other available freshness evidence. A changed scene, support, material or process invalidates affected evidence. Never reuse a stale screenshot or statistics.

| Mode (discover actual supported name) | Inspect |
|---|---|
| Line Type / feature | First layer and contact, brim, islands, bridges, walls, thin details, seams, supports and interfaces, intended color events and missing geometry. |
| Speed | Abrupt external-wall speed transitions, small features, slicer-calculated motion speed versus commanded feedrate where exposed; neither is measured machine speed; cosmetic consistency is a hypothesis. |
| Flow | Compare slicer-calculated extrusion flow against each slot's calibrated working ceiling including margin, not the raw failure onset; distinguish travel and non-extrusion moves. Unknown ceiling or unavailable slot attribution means pending, not pass. |
| Layer Time | Identify short layers and heat accumulation risk; inspect effective cooling behavior if exposed. Estimated time is not measured temperature. |

Inspect first layers, geometry transitions, critical features, support interfaces and final layers; use layer ranges and orthographic views as appropriate. For islands, verify support or bridge continuity to prior layers, not just a colored feature. Verify all critical regions and all target plates, not a single representative screenshot. Record coverage and evidence location, warnings, unresolved defects and estimated statistics.

Report each applicable check as pass, fail, pending or not_applicable with reason. A missing mode, unreadable screenshot or unsupported tool leaves that check pending unless equivalent current evidence is available. Do not silently skip it. Use documented GUI or read-only equivalent evidence where available. A failed critical check blocks validated-ready status; an editable project may still be delivered with explicit limitations. Keep geometry, layout, slice, preview, artifact and physical validation distinct. Never initiate printing.

## Versioned preview evidence

Inspected [MCP view modes](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/docs/HLSD/mcp-tools.md#L501) and [official output reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/skills/orcaslicer-mcp-skills/references/output.md). Discover actual schema before use.

| Check | Pinned discovery anchors |
|---|---|
| Line Type | feature_type; feature statistics alone cannot prove island continuity. |
| Speed | speed, actual_speed; both are slicer-derived, not telemetry. |
| Flow | volumetric_flow_rate, actual_volumetric_flow_rate; aggregate view ranges cannot prove per-slot compliance without attribution. |
| Layer Time | layer_time_linear, layer_time_logarithmic; estimated layer duration, not temperature. |

The output reference documents plate_slice_stats view ranges and per-plate selection; it also warns that preview layers may survive project changes. Re-slice and bind evidence to the current plate before inspection. If only commanded speed or aggregate estimated flow is exposed, label it and leave unavailable checks pending unless equivalent current evidence exists. No live capability or physical verification performed.

References: https://github.com/OrcaSlicer/OrcaSlicer/wiki and pinned output, layer-cooling-time and volumetric-speeds references in the parent skill.
