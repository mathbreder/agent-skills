# Acceptance scenarios

Use actual evidence and record separate geometry, layout, slice, preview, artifact and physical test states.

| Case | Expected behavior |
|---|---|
| Pointed inclined spike with a slice gap | Baseline warning and preview; measured axis, local rounded taper, exact cut ring, closed oriented mesh, positive volume change; repeat the same slice and inspect continuity. |
| Several narrow claws near each other | Confirm regions and gaps, smooth local radial expansion, identical Z/vertex correspondence outside approved edits, no newly detected nonadjacent intersections, compare each claw and gap in preview. |
| Tiny final cap or white seam marker | Distinguish natural taper or UI seam display from absent extrusion; do not deform solely because a marker exists. |
| Complex concavity or enclosed negative gap | Caliper width is insufficient; inspect actual wall/gap and use a suitable local Blender operation; do not fill an intended hole. |
| Source with multiple components or open edges | Report topology, do not pretend a localized warp repairs unrelated defects. Respect intended independent components. |
| New nonadjacent intersections | Reject candidate, use bounded backoff/reconstruction; recheck measurements, collisions, appearance and slicer. |
| Existing unsaved project, no MCP, missing preview tool, slice timeout | Preserve work; use existing recovery protocol; leave affected acceptance pending and provide provisional geometry only. |
| Candidate changed after preview | Invalidate old evidence; import exact hash/current candidate, re-slice/reinspect. |
| Source/output path conflict | Refuse exclusive output creation; original unchanged. |
| Smaller nozzle requested | Keep geometry/settings comparison separate, verify compatible live profile and obtain physical calibration if needed. |

Run deterministic synthetic offline tests:
```sh
python -B -m unittest discover -s tests -v
```
No live Orca, printer or proprietary mesh is needed for these tests. Live MCP acceptance must exercise real tools with a disposable copy and actual screenshots or toolpath data.
