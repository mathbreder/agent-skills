# Native multi-plate verification

The optional strict layout verifier is limited to the root-model build-item / zero-based per-object instance-index convention seen in the [pinned OrcaSlicer exporter](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/src/libslic3r/Format/bbs_3mf.cpp). The native metadata stores the resource object ID and per-object instance index. This is distinct from a global build-item index or an identify ID. Bambu-derived packages may share this convention; actual compatibility with installed Bambu Studio and OrcaSlicer builds is not yet demonstrated. Fail rather than guess when the dialect does not map every build item exactly once.

From the plugin root:

```text
python scripts/native_layout.py describe reference.3mf
python scripts/native_layout.py verify candidate.3mf approved-layout.json
```

Describe a separately approved, independently checked reference or construct the expected plan from a verified production plan. Never generate the expectation from the candidate being validated and call that independent verification. Use describe output as a starting point, not automatic approval. For each plate retain id, name and instances; remove observed world_bounds from each instance and supply the independently verified world_box for that plate. Use schema 1, dialect "orca-bbs-root-instance-order-v1", tolerance_mm between 0 and 0.1 and plates list. Every instance has object_id (canonical decimal string), instance_id (zero-based integer), name, geometry_sha256, extruder (raw object metadata string or null), parts (ordered list of raw metadata id/name/subtype/extruder/source_file, nullable metadata values), transform (12 numeric 3MF values), printable (true). The expected IDs and ordered geometry fingerprints are deliberately strict and may change on legitimate re-export, resource renumbering, retriangulation or reordering; review the actual differences and update a trusted plan only with authorization. No name-only matching.

world_box is [[min_x,min_y,min_z],[max_x,max_y,max_z]] in the same global millimetre coordinate system as the file build transforms, not arbitrary plate-local coordinates. Obtain actual bed origins, usable extents and height from the target slicer/printer profile; do not assume fixed offsets. Only rectangular envelopes are supported. Use a conservative safe rectangle inside an irregular bed and separately check exclusions, supports, brim, tower, print sequence and collisions. The verifier transforms local AABB corners through component and build transforms, so nested rotation may overestimate bounds and reject a valid fit; it does not claim exact mesh extents. Linear coefficients are compared within 1e-6; translation and box checks use tolerance_mm.

Geometry SHA-256 identifies ordered indexed mesh values and ordered child fingerprints/transforms, not equivalence under retessellation or permutation. The native metadata part list checks raw slot assignment fields, not actual material inheritance, per-face painting, mixed filament or toolpaths. Confirm all effective materials in the installed slicer. Core geometry, unresolved mappings, non-millimetre models, unassigned/duplicated instances, mismatched names, fingerprints, metadata and out-of-box transforms fail. Empty plates can be represented explicitly if present in the actual metadata.

Pass the independently approved plan to either native export command with --expected-layout. It must pass before the temporary output is published. The existing count-only mode remains for backwards compatibility and explicitly reports that exact membership is unverified. Do not use count-only mode to claim verified multi-plate production.

## Live acceptance (pending)

On each actual Orca/Bambu build, create a disposable project with two named plates, repeated instances, a multi-part model and different material slots. Record app version, actual plate origins, model and part identities, transforms, effective assignments and warnings from the GUI or the read-only MCP tools. Save a reference, independently approve the plan, then export and reopen the candidate in that exact build. Verify exact plate membership, material/part assignment, placement and slice preview separately. Record differences and unsupported dialects; do not weaken the plan to make a bad candidate pass. Do not send a job or start a printer. Automated tests use synthetic packages and mocked CLI output; no installed slicer reopening has been executed in this change.

For sliced exports, [per-plate G-code verification](sliced-gcode.md) is mandatory even without an expected layout. It verifies the package's observed associations, not the independent intended layout.
