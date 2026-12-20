# Support and adhesion decisions

Inspect each object's intended orientation, unsupported islands, bridges, overhangs, contact footprint, cosmetic and mating faces, internal cavities and removal access. Do not enable supports globally merely because one object needs them. Record per-object decisions and verify effective overrides. Prefer an authorized orientation change when it reduces supports without violating finish, dimensions or load requirements.

| Geometry | Candidate and checks |
|---|---|
| No unsupported regions | No supports; confirm layer preview rather than relying on appearance alone. |
| Isolated branching overhangs | Tree/organic where available; inspect branch stability, tip coverage and access. |
| Broad flat underside or tall heavy overhang | Compare normal or hybrid supports if supported; inspect interface continuity, stability and removal. |
| Internal or trapped regions | Check whether supports can be removed; build-plate-only can miss necessary regions. Consider approved redesign or orientation. |
| Critical face | Compare painted enforcers/blockers and local settings; do not block necessary support just to avoid marks. |

Discover angle convention, support style, interface layers, top/bottom Z distance, XY clearance, interface pattern and material compatibility from installed build. Treat Z distance relative to actual layer heights and verify resulting separation in preview; zero gap is not a universal solution and soluble interfaces require compatible materials. More interface layers may improve continuity but increase time and removal difficulty. Do not prescribe fixed gaps across materials or printers.

For adhesion inspect first-layer contact area, tall/slender geometry, corners, material warping and plate condition. Compare no brim, local ears, brim or raft as needed. Check brim separation, actual footprint, exclusions and nearby objects. Elephant-foot compensation can shrink contact and affect small details or brim attachment; inspect first-layer paths and dimensional fit rather than disabling it globally. Never compensate for a mechanical or Z-offset fault by indiscriminately adding adhesion structures.

After any change re-slice and inspect each affected region, including support base, branches, interface, first supported layer, bridges and removal access. Report support mass/time separately when available. Physical release and adhesion remain unverified until tested.

References: https://github.com/OrcaSlicer/OrcaSlicer/wiki and the pinned official supports reference in the parent skill. Verify feature availability and actual setting semantics before use.
