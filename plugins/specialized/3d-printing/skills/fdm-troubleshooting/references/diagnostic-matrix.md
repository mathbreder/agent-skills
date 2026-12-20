# Diagnostic matrix

These are candidate causes, not diagnoses. Compare symptom location, repetition, timing and baseline.

| Symptom | Candidate causes | Discriminating check |
|---|---|---|
| First layer detaches | contamination, incorrect gap, uneven bed, thermal contraction | inspect contact pattern and plate condition; follow model-specific leveling procedure |
| First layer ridges or gaps | incorrect gap, extrusion or mesh | compare first-layer lines across bed and later layers |
| Underextrusion | restriction, feed slip, flow ceiling, temperature, spool drag | compare low/high flow regions and inspect feed path safely |
| Stringing | moisture, temperature, retraction, travel | compare known dry material and controlled temperature/retraction tests |
| Ringing | vibration, acceleration, loose mechanics | compare repeated echoes after corners; inspect mechanics before shaping |
| Layer shift or collision | obstruction, loose drive, curled geometry, crossing paths | inspect failure height, path and mechanics; stop repeated collisions |
| Small features deform | insufficient cooling time, excessive heat | compare layer time and cooling behavior |
| Warping or layer separation | thermal gradients, adhesion, material condition | inspect corners, enclosure suitability and fracture location |
| Dimensional error | extrusion, shrinkage, XY compensation, first-layer distortion | measure multiple heights and axes with a suitable coupon |
| Difficult support removal | interface gap, material bonding, inaccessible geometry | inspect actual layer separation and removal path |
| Surface blobs or seams | seam placement, pressure, moisture, restart behavior | compare defect alignment with seam and travel preview |

Do not use a single symptom as proof of cause. Check manufacturer limits and material instructions before proposing tests. Keep a log: observation, evidence, hypothesis, single change, expected result, actual result, rollback and status. For ambiguous results retain competing hypotheses. Reference: https://github.com/OrcaSlicer/OrcaSlicer/wiki (calibration and settings); model-specific procedures require manufacturer documentation.
