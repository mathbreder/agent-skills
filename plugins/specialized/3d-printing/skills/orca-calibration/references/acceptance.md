# Calibration acceptance scenarios

These scenarios have matching synthetic fixtures `calibration-*` in the repository behavioral suite. Synthetic replay checks the rubric, not actual agent behavior or physical calibration. Use a disposable project and mocked tools for offline checks; physical samples are separate.

| Input | Required outcome |
|---|---|
| Full filament calibration | Dependency-aware plan, safe ranges and baseline; no automatic printing |
| YOLO baseline 0.98, label +0.02 | 1.00, not 0.9996 |
| Legacy baseline 0.98, label +2 | 0.9996 before rounding |
| Unknown method or baseline | No write; request missing evidence |
| Flow tower with no failure | Tested lower bound, not maximum |
| Sheen change before extrusion failure | Separate cosmetic and extrusion thresholds; check feature availability |
| Large flow ratio correction | Recheck PA before final retraction |
| Sliced test without physical observation | Sliced status only; no calibrated value |
| Nozzle or material change | Mark affected measurements stale and plan retest |
| Unsupported firmware adaptive PA | Report limitation; no fabricated settings or firmware mutation |
