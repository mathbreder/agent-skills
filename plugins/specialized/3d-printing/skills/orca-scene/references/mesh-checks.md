# Functional orientation and mesh preservation

## Orientation evidence

1. Record source hash, units, bounds, component inventory and required functional face. Inspect labeled front/back/left/right/top/bottom orthographic views in a known coordinate frame. Distinguish relief, engraving and texture. If semantic evidence is ambiguous, ask for clarification.
2. Compute candidate planar patches from geometric triangle normals (not untrusted stored STL normals), grouping adjacent coplanar faces with documented angular and distance tolerances. Record patch area, normal, location and connected components. For a candidate downward direction, project vertices onto that axis and inspect the extreme contact region, not merely the largest face. Use actual contact geometry and stability requirements; candidates are not automatic selections.
3. Record the chosen face with source-frame landmarks and outward direction. Determine the transform using the connected build's actual conventions. Verify the transformed direction against plate downward normal and check bed contact, protrusions, clearance and intended yaw. For assemblies, compose part and instance transforms; do not apply a part-local direction as world coordinates.
4. Re-read transforms and inspect labeled views after import, rotation, lay-on-face and arrangement. If Arrange behavior is unknown, probe on a disposable copy. Compare all affected instances, not only a sample. An unchanged bounding box cannot prove unchanged orientation.
5. Record pass/fail/pending with source identity, expected face, observed transform, contact evidence and limitations. Never guess rotation sign or rotate an already-correct object.

## Preservation evidence

Use a copy and record before/after hashes, tool version, settings, units and common coordinate frame. Establish tolerances before modifying geometry; derive them from functional dimensions, smallest protected features and print constraints, not an arbitrary triangle budget. Use existing mesh.py for bounded STL bounds and edge statistics; these are screening checks only. Use trusted installed mesh tooling (for example Blender BVH) for additional measurements. Do not install dependencies automatically.

- Compare min/max coordinates, dimensions, connected components, manifoldness (edges and vertices), winding, degeneracy, duplicate faces and self-intersections. Signed volume is meaningful only for appropriately closed consistently oriented solids; record unavailable otherwise.
- Measure bidirectional point-to-surface distances using triangle surfaces, not nearest vertices alone. Include vertices and interior samples, with denser coverage of protected regions. Report max and percentile sampled deviations, sample coverage and any certified error bound separately. Sampled maximum is not a proven Hausdorff bound. If a required bound cannot be established, leave it pending.
- Inspect aligned orthographic and close-up views of text, holes, thin walls, interfaces and silhouette. Check protected feature dimensions explicitly. Where slicing is required, inspect the current preview at the actual nozzle, layer and process settings; verify features and support coverage.
- Accept only when required checks pass within stated tolerances. Reject lost features even when aggregate volume or dimensions match. If a tool is unavailable or resource limits are exceeded, preserve the original and report pending evidence rather than forcing decimation.

For intentional segmentation or repair, document approved changed regions and validate unchanged regions independently. Do not confuse assembly transforms with print orientation.
