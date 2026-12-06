# Cross-section measurement

This procedure is a diagnostic method, not a general-purpose SVG parser or a proof of global minimum wall thickness. The original session used OpenSCAD 2021.01 and SVG cross-sections; confirm the installed executable and dependencies. Use millimetres or an explicit conversion.

## Section setup

For the original orientation, a cylindrical hole runs along X with center (hole_y, hole_z) in YZ and radius r. To inspect its lower Y wall at the center height, render the final, already-subtracted solid at z=hole_z. A typical diagnostic wrapper (substitute the actual trusted source/module and parameters):

```scad
use <model.scad>
projection(cut=true)
    translate([0, 0, -hole_z])
        model();
```

If the source uses top-level variables/includes or no callable module, use a reviewed temporary copy that retains its declarations and dependencies and replaces only the top-level render. A use directive imports modules/functions, not all top-level variable assignments; ensure the wrapper reproduces the actual model configuration. Do not run the original and projected geometry together. Keep the source directory/dependency resolution intact. For an arbitrary axis transform into a known local frame before projection. Export with the installed CLI, for example:

```text
openscad -o section.svg diagnostic.scad
```

Check exit code, diagnostics and output existence. Compare a known dimension in the section against the expected model dimensions.

## Interpret the SVG

Use a safe XML reader (no external entities/DTD), not a regex over path text. Confirm units, viewBox, transforms, path subcommands, closed subpaths and fill rules; handle these using a trusted parser or reject unsupported geometry. OpenSCAD SVG commonly has inverted Y relative to model coordinates, but verify the actual export's mapping against a known coordinate. Do not assume every path uses only M and L or every viewBox maps one unit to one millimetre. Flatten curves only with a bounded geometric error; preserve holes and disconnected components.

## Directional ligament algorithm

For a circular bore parallel to X, away from intended end openings, at slice height z:

- If |z - hole_z| < r, the lower bore boundary is y_h = hole_y - sqrt(r² - (z - hole_z)²). At the center plane it simplifies to hole_y - r. This formula assumes an untransformed circular bore with the known axis; for different shapes use the actual subtractive geometry.
- Choose X positions within the intended wall-bearing span, with explicit exclusions for designed entry/exit. At each X, intersect a vertical line with all section edges and construct **filled material intervals** using the actual SVG fill rule. Handle vertex/tangent/collinear cases consistently (e.g. half-open crossing convention plus explicit treatment of collinear or boundary cases). Refine or mark unresolved when a crossing is ambiguous.
- Locate the interval whose upper endpoint touches the lower bore boundary within measurement tolerance. Its lower endpoint y_outer is the first exterior/void reached moving downward from that boundary. The directional ligament is y_h - y_outer. If there is no adjacent material, thickness is zero or the sample is unresolved. Never choose a detached region below the bore or a second interval separated by a void.
- Compare the measured interval and error bound against the target. If the possible thickness spans the threshold, refine or report indeterminate; do not round up to pass.

Example: y_h=2.0 mm, filled intervals [-3,-2] and [1.4,2.0]. The adjacent ligament is 0.6 mm, not 5 mm. If the target is 0.9 mm this sample fails. If there is no filled interval touching 2.0 mm at an enclosed location, it is not a passing result.

## Coverage and limitations

A 0.1 mm X sampling step was used in the source workflow. Treat it as an initial screen only. Include geometry vertices, near-threshold regions, changes in outline, narrow notches and both sides of transitions; refine sampling and check several section planes or sections perpendicular to the bore. Avoid treating the exact cylindrical tangency plane as an ordinary nonzero-width void. Assess other directions and the bore ends for blind bores. Do not skip an entire sample merely because it is outside one disconnected contour; first determine whether material is required there. If needed use a trusted CAD/mesh distance or geometric offset/intersection analysis with a documented error bound for a global minimum thickness claim.

The directional measurement does not establish the shortest 3D ligament, printability, perimeter count, material strength or fit. Confirm the final slicer toolpaths at thin sections and conduct representative physical testing.

## Local reinforcement and fit

Build a constrained positive reinforcement using rounded local geometry; union it to the positive solid, then subtract the unchanged bore. For an arc, define the chord, sagitta, endpoints and orientation; the original radius formula only applies to a circular segment. Check that the added volume stays inside the approved design envelope and does not introduce interference or occlude other openings. Repeat section analysis, compare bounds and inspect the transition.

If changing diameter, record nominal mating dimension, desired clearance, previous test result and new diameter. Diameter changes influence wall thickness and fit independently. Do not equate a 0.3 mm diameter reduction with 0.3 mm extra wall; for a centered circular hole it increases the radial allowance by 0.15 mm before other geometric effects.

## Source and related workflow

- [OpenSCAD projection documentation](https://en.wikibooks.org/wiki/OpenSCAD_User_Manual/3D_to_2D_Projection)
- [OpenSCAD command-line manual](https://en.wikibooks.org/wiki/OpenSCAD_User_Manual/Using_OpenSCAD_in_a_command_line_environment)

This skill contains analysis instructions, not a bundled SVG-processing executable. Use the available verified tooling or implement a scoped parser with fixtures before automating measurements. If the separate 3d-printing plugin is installed, its openscad-stl skill can assist with typed parameters and STL validation; it does not measure bore walls.
