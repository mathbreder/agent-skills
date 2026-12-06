---
name: openscad-hole-wall-check
description: "Measure and repair insufficient material around through-holes or blind bores in parametric OpenSCAD parts, including pencil toppers and keychains. Use for exposed hole walls, cross-section and minimum ligament checks, local contour reinforcement, fit adjustment, and safe STL regeneration."
---

# OpenSCAD Through-Hole Wall Check

Use for a bore close to an external surface where the surrounding material is too thin or unintentionally open. A designed entry or exit is not a wall defect. The original technique measures the ligament below a cylindrical bore; adapt the coordinate system and direction explicitly for other geometries.

## Define the measurement

1. Read the trusted model, module/parameter definitions, units, font dependencies and hole-subtraction geometry. Record hole axis, center, diameter, length, intended openings, target direction or surrounding surfaces, and the wall requirement. Distinguish a directional wall thickness from the global minimum Euclidean distance.
2. Derive the requirement from the actual design, intended loads, slicer extrusion width, number of walls and print process. The original workflow used 0.9 mm as a screening target for two nominal 0.4 mm lines; this is not a universal wall requirement or a strength guarantee. Keep measurement tolerance, manufacturing allowance and requested thickness separate.
3. Generate a temporary diagnostic copy/wrapper that preserves model dependencies and suppresses the original top-level rendering. Use projection(cut=true) with a translated/rotated model so the desired section lies on the XY plane at Z=0. Export SVG with the installed OpenSCAD CLI. Do not overwrite the source or execute untrusted SCAD.
4. Measure the **contiguous material immediately adjacent to the hole boundary**, not the lowest point anywhere in the silhouette. Use the procedure in [cross-section measurement](references/measurement.md). Check relevant longitudinal positions and section planes, including constrictions, ends and changes in geometry. Report intentional exits separately. Treat missing, ambiguous or discontinuous material as a failure or unknown, never as a passing measurement. A sampled center-plane result alone cannot establish the minimum 3D wall.

## Repair without changing the design unnecessarily

- Retain the original model and validated parameter values. Reinforce only the failing region: add a local volume with hull(), arcs or a suitable rounded transition, constrained to an approved design envelope. Avoid a global flat bar or unwanted flange.
- Add reinforcement to the positive body **before subtracting the original hole and other required cutouts**; alternatively reapply the exact subtractive geometry after the union. Preserve the hole axis, diameter, length and intended openings unless the user requests a separate change. Check transitions, interference and dimensions.
- For a circular arc transition with half-chord c and sagitta d > 0, the radius is R=(c²+d²)/(2d); for a bottom arc whose lowest point is yb, cy=yb+R. Select the correct arc branch and endpoints for the actual coordinate system. This is a construction option, not a replacement for remeasurement.
- Rerender and repeat all relevant section checks after every repair. Compare original and repaired contours and ensure areas outside the approved reinforcement remain unchanged within tolerance. Reject unintended closures, disconnected material and new defects.

## Fit and regeneration

Make bore diameter an explicit parameter when the source supports it. Use typed CLI -D parameters or a reviewed template copy; do not patch the original with platform-specific text substitution. For a loose or tight fit, use measured mating dimensions and the intended clearance; the historical 0.3 mm diameter increment is only an experimental adjustment, not a universal tolerance. Recheck wall thickness after any diameter change.

For personalized models that derive clipping limits from geometry, a two-pass render can measure the untrimmed bounds before setting final clipping parameters. Do this only if the template actually defines those parameters and the first pass does not change the geometry being measured. Validate final dimensions and hole length independently; do not assume bounding-box extrema are valid hole endpoints.

Use [openscad-stl](../openscad-stl/SKILL.md) and the shared renderer for typed parameters and mesh checks. These do not replace bore-wall measurements. Generate STLs in a new output directory from the same approved source/parameters. Preserve Unicode names, original files and dependencies; validate exit status, nonempty meshes, dimensions, topology and intended hole geometry. Use a representative physical fit/strength test before claiming production suitability, then regenerate the approved batch.

## Deliverable

Report source/version, parameter set, axis/sections, measurement direction, target and tolerance, worst measured value and location, openings excluded and why, unresolved samples, repair delta, final files and validation limits. Do not claim all walls pass based only on finite sample points. Read [measurement and examples](references/measurement.md) and [acceptance scenarios](references/acceptance.md).
