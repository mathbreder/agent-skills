# Acceptance scenarios (not executed by this review)

Use synthetic models with known dimensions, exact parameters and a recorded OpenSCAD version. Verify against analytic dimensions or an independent geometric method.

| Scenario | Expected result |
|---|---|
| Centered circular bore with known lower wall | Directional thickness matches analytic value within declared tolerance |
| Thin ligament with detached geometry or a second void below it | Measure adjacent interval only; reject false pass from minimum silhouette coordinate |
| Unintentional breach and designed exit | Breach fails; designed opening is documented and excluded only in its intended region |
| Narrow notch between coarse samples | Refine near geometric features; do not claim global minimum from sampled points |
| Transformed or unsupported SVG | Correct mapping with verified units or report unresolved; never guess |
| Local rounded reinforcement | Repaired wall passes relevant checks; bore remains open and unchanged; no unauthorized global contour change |
| Diameter adjustment | Re-measure wall and actual bore dimensions; fit remains unverified until physical test |
| Personalized batch | Preserve approved source, parameters and names; reject failed/empty output and collisions with existing files |

Report failures, unresolved geometry and physical-test limits. These are behavioral acceptance criteria, not automated test results.
