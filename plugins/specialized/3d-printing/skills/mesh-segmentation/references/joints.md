# Joint design and clearance

All dimensions below are millimeters in the final assembly coordinate system. Values are starting heuristics for FDM, not universal printer limits. Derive requirements from size, material, actual extrusion width, orientation, load, shrinkage and calibration.

## Interface plan

For each mating pair record part IDs, male/female or contour recess, insertion vector, engagement depth, side and axial clearances, nominal dimensions, minimum measured surrounding ligament, expected glue contact, print orientation, and assembly sequence. Choose interfaces on hidden or natural seams and avoid visible face damage. Provide anti-rotation keys or two well-separated registration points when needed; avoid overconstraining with tight multiple pins. Model insertion path and tooling access; a part that fits in its final pose can still be impossible to assemble.

| Situation | Candidate joint |
|---|---|
| Head to torso, large accessory | Keyed pin/socket or flat keyed registration ledge |
| Hair shell or beard | Contour-matched recess, shallow alignment features and glue lands; check undercuts and insertion |
| Thin clothing or sash | Curved insert with recessed seat, hidden edge support, small guides only when walls permit |
| Hands, feet, small accessories | Short robust pin or shape-keyed recess; avoid a pin thinner than the process can produce |
| Very small features | Shallow seat or flat glue land, or an explicitly approved merge/paint alternative |
| Long split for bed volume | Keys, multiple spaced alignment features and sufficient bonding area; check load and print orientation |

## Clearance convention

Let c be clearance per side. For a circular pin with diameter D, the nominal socket diameter is D + 2c. A 3.00 mm pin and c=0.20 mm produce a 3.40 mm socket. For a rectangular key use width + 2c and depth + 2c in the cross-section, not isotropic scaling of the entire part. For a curved interface use a local surface offset or verified swept cutter with clearance, and inspect concave corners for offset self-intersection. Keep clearance perpendicular to mating walls; do not shrink the visible external skin.

Set axial clearance independently: socket depth = insertion depth + axial allowance (e.g. initial 0.20 mm for a small blind socket, subject to adhesive and process). Provide lead-in chamfers or rounded tips compatible with the part thickness; verify actual effective engagement after chamfering. Retain adequate glue lands and a vent or relief for blind pockets when trapped air/glue could prevent seating. A gap must not become a conspicuous external seam. Glue compatibility and recommended bondline depend on adhesive/material; follow its instructions.

Start with a representative coupon at c=0.15, 0.20 and 0.25 mm per side, optionally wider values for coarse processes. Keep the same nozzle, line width, material, joint orientation, geometry and slicer compensation. Measure pins and sockets, test dry assembly, select a slip fit with no forcing, and record measured results. For already compensated slicer profiles avoid applying the same correction twice. No force-fit default for glued parts.

## Geometry and printability

Construct a positive connector and its corresponding clearance cutter from the same parameter definition and transform. Union connector to the male solid; subtract cutter from the female solid; recompute and inspect both. Do not place a pin on a floating surface or cut through a visible wall. Check directional sections and local minimum ligament around the socket and at the root of the pin, including curved walls and chamfers. The [bore-wall skill](../../openscad-hole-wall-check/SKILL.md) describes the distinction between directional and minimum thickness; use mesh-appropriate measurement for non-SCAD sources. Two actual extrusion lines may be a preliminary wall screen, not a strength guarantee. If unavailable material is too thin, use a recessed glue land or redesign with approval, not a smaller unprintable pin.

Check mating surfaces and joint volumes using interference tests with a stated numerical tolerance. Simulate a continuous insertion sweep or conservative collision check (discrete samples alone can miss collisions). Consider other already assembled parts and glue access. If a collision is unavoidable, adjust direction, joint geometry or assembly order. Check each part's independent print orientation, support removal access, layer-line direction at pins and slicer perimeter preview. Report unknowns instead of passing an unmeasured joint.
