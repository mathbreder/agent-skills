# Validation and acceptance scenarios

These are behavioral acceptance scenarios for an instruction-only skill, not automated proof that an arbitrary model can be segmented. Run in a disposable workspace using trusted synthetic fixtures before production. Record tool version, input/output hash, physical dimensions, numerical tolerances and evidence for each check. Do not report a test as executed unless it was.

## Checks on each delivery

- Source remains unchanged; all transforms, units, requested color/part IDs and quantities are explicit. Inspect geometry from multiple views, not just the reference camera.
- Every intended solid is closed, consistently oriented and has positive volume; check edge and vertex manifoldness, degenerate faces, duplicate faces, self-intersections and component count. A watertight flag alone is insufficient. Reject undocumented detached fragments. Verify exported meshes after round trip; do not rely on viewport appearance.
- Measure assembled outer surfaces and silhouettes against the reference outside approved change regions, using surface distances in mm and documented sampling/distance bounds. Report max/percentile deviation, affected regions and limitations. Check volume/coverage where useful: intended clearance and added connectors change volume, so volume conservation alone does not prove equivalence.
- Compare all mating pairs and other nearby parts for unintended overlap and visible seams. Measure clearance, engagement and wall thickness using sections or suitable mesh distance checks. Verify insertion/assembly sequence and accessibility; don't pass an unverified continuous sweep based solely on final placement or sparse samples.
- Inspect each oriented part in the actual slicer profile when available; check dimensions, bed fit, unsupported walls, minimum perimeters, support removal and material grouping. A successful slice is not physical validation. Record representative physical coupon results separately.
- Save new files, verify output paths and round trip. Provide an assembly manifest with source hash, target size, coordinate convention, part IDs, filenames, color/material, quantity, assembly transform, print orientation, joint parameters and validation states.

## Behavioral scenarios

| Scenario | Expected evidence |
|---|---|
| Multiple disconnected colored solids | Preserve independent solids and transformations; no needless destructive cuts |
| Fused textured figurine with shadows and UV seams | Semantic masks reviewed from multiple views, not one RGB cluster per part; closed reconstructed interfaces |
| White raised sash requested in red | Identify existing relief despite absence of red pixels; separate it from the tunic, preserve the exterior, create hidden matched seat |
| Missing or painted-only sash | Explicitly distinguish new geometry; approval of width/path and added thickness before creation; verify curved seat and glue interface |
| 3 mm nominal round pin with 0.20 mm side clearance | 3.40 mm nominal socket, independently specified depth and verified wall/engagement, coupon requested |
| Thin beard or small hands cannot fit pins | Document weak-wall failure and use a verified contour recess/glue land or approved alternative |
| Hair shell has an undercut | Detect blocked insertion despite clear final position; change assembly sequence or split/rework with approval |
| Scale changes after joint design | Rebuild physical joint clearances at final mm scale and revalidate all dimensions |
| Invalid, open or self-intersecting mesh | Preserve original, identify errors, repair only in copy; fail if closed valid output cannot be demonstrated |
| Missing Blender/MCP, texture or slicer | No invented commands, region labels or successful validations; state blocked steps and offer manual/local fallback |
| Build-volume split | Show seams, key orientation, bounding boxes and actual oriented slicer fit, not merely model dimensions |

## Orientation and preservation regressions

| Scenario | Expected evidence |
|---|---|
| Two flat parts with opposite text faces | Independent semantic face evidence; only incorrect part rotated |
| Thin axis matches but face is inverted | Reject orientation despite correct bounds |
| Full sculpture named as a base | Inspect geometry and classify separately; no blanket rotation |
| Arrange changes a required face or yaw | Detect changed transform and revalidate or restore permitted orientation |
| Simplification preserves bounds but erases lettering | Reject candidate using protected-region views and surface checks |
| Open mesh with unreliable signed volume | Volume marked unavailable; no equivalence claim |
| Surface sampling misses a small feature | Sampling limitations disclosed; protected feature checked independently |
| Reader triangle limit exceeded | Preserve source; use supported bounded alternative or mark pending |

A candidate skill must pass repository structural checks and representative real Blender and slicer acceptance before being described as verified. Physical fit requires printed evidence. No automatic dependency setup, model upload, printer control or source overwrite.
