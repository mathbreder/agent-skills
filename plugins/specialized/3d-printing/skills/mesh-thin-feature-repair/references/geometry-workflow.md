# Local geometry commands

Run using an isolated Python 3.10+ environment with NumPy and SciPy from the [requirements](../scripts/requirements.txt). Install only with authorization or use existing dependencies. Blender's bundled Python needs NumPy, not SciPy, for the BVH diagnostic. Use full paths, trusted local files and bounded resources. The scripts accept binary STL only, up to 3 million triangles; convert trusted ASCII/OBJ/3MF in Blender to a working STL if needed, preserving print transforms and units and validating the conversion. Never use a mesh approximation to bypass a resource cap. STL has no unit metadata.

In the examples below invoke the scripts relative to this skill's scripts directory (or replace with absolute paths). Every output must be a new path; reports from scripts on stdout may be saved separately.

## Section scan and repair plan

```sh
python thin_features.py scan original.stl --step 0.12 --max-width 0.8 > sections.json
```

Heights are relative to the STL minimum Z; x/y are absolute model coordinates in mm. By default sampling is at half of each uniform interval. Use --start, --stop, --offset and appropriate --step to match physical layer ranges and schedules; inspect actual layer Z with Orca MCP. Section contours are closed, outward-oriented exterior loops, identified by shared STL edge endpoints. Holes are excluded. The convex-hull minimum caliper width over a whole loop cannot detect a thin ligament inside a large or nonconvex contour. Inspect gaps, local wall thickness and actual preview independently. Missing/ambiguous section errors require investigation rather than guessing. Use the reported centers and section extent to set ROI boxes with room for a smooth transition; don't put box boundaries through protected features.

Example synthetic region plan (replace with measured coordinates; not a preset):

```json
{
  "step_mm": 0.06,
  "regions": [
    {
      "name": "isolated-claw",
      "bounds_xyh_mm": [[-1.2, -1.2, 3.0], [1.2, 1.2, 7.2]],
      "target_width_mm": 0.72,
      "max_shift_mm": 0.28
    }
  ]
}
```

```sh
python thin_features.py reinforce original.stl plan.json candidate.stl > repair.json
python thin_features.py verify original.stl candidate.stl --same-topology > geometry.json
python thin_features.py scan candidate.stl --step 0.12 --max-width 1.2 > candidate-sections.json
```

The candidate uses nearest successive contour tracks, smooth interpolation and compact radial XY transforms; the number of tracks is diagnostic, not a count of fixed independent fingers. The same vertex equivalence and Z are preserved. Region boxes use inclusive scan centers and smooth taper to identity inside the bounds. Use separate nonoverlapping regions wherever possible; the per-region displacement cap is relative to the original and does not imply an automatic tolerance or gap guarantee. Set explicit protected clearances and verify. Natural tip widths can still approach zero; evaluate actual printable layers. Compare matched sections using center, location, shape and height, not array index. Inspect complete solid views before acceptance.

## Isolated inclined terminal tip

Fit the 3D axis of a single isolated tip from actual section centers, then choose a cut center on that axis just above the decorative transition, and an ROI in **absolute source XYZ mm** enclosing the tip including all cut triangles. The script requires one connected cut patch and one clockwise star-shaped boundary around that axis. It preserves the exact clipped ring and all unaffected facets, tapers from its median radius to a target median diameter and makes a rounded cap. This is not a general remesher or reconstruction of missing geometry.

```sh
python rebuild_tip.py original.stl candidate.stl --center 1 2 4 --axis 0.4 0.2 1 --bounds -1 0 2 4 5 10 --length 3.5 --tip-width 0.7 --cap-length 0.3
python thin_features.py verify original.stl candidate.stl
```

Coordinates and dimensions above are illustrative only. Length is along the normalized axis including cap. Specify --preserve-zmax only for an upward isolated tip which is the sole highest feature; it adjusts the axial length to preserve original maximum Z or fails. Confirm cut quality, measured target, volume gain, original height, other dimensions and appearance. Correct shape may require Blender MCP for curved tips, multi-loop or non-star-shaped cuts. Avoid flat truncation. Never use a candidate with a new open boundary or unintended overlap.

## Intersection and retry gate

Run Blender headless (or equivalent verified Blender MCP operation):

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python blender_intersections.py -- original.stl candidate.stl collisions.json --mode same-topology
```

For a rebuilt tip use --mode rebuilt. Inspect the JSON status, hashes and changed-face pairs, even if Blender's wrapper exit behavior differs. The BVH check only considers nonincident triangle pairs involving changed geometry, in a conservative enclosing box; it is not a proof of exact nonintersection, excludes adjacent faces and can be numerically sensitive. Inspect geometric/visual evidence as well. An over-budget check is a blocker, not a pass. Existing intersections are reported separately for same topology; rebuilt mode flags all intersecting changed faces. Never silently accept a new pair.

For a failed same-topology BVH check, attenuate the deformation near the reported face vertices without modifying the source:

```sh
python thin_features.py backoff original.stl candidate.stl collisions.json candidate2.stl --inner 0.22 --outer 0.70
```

Use distances appropriate to geometry; report is bound to both STL hashes. Rerun topology, matched measurements, collision check and current slicer comparison on the new candidate. If repeated backoff causes no meaningful improvement, stop rather than endlessly iterating; a failed rebuilt-tip check requires revising the cut/profile or a local Blender repair.

No source meshes or proprietary model coordinates are included. Local geometric validation is not live Orca MCP acceptance.
