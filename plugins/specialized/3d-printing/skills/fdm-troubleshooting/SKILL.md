---
name: fdm-troubleshooting
description: Diagnose FDM print defects, distinguish symptoms from causes, plan controlled corrective tests and preserve evidence without assuming a printer model.
---

# FDM troubleshooting

Identify printer, nozzle, firmware, material, environment, effective presets, recent changes, defect location and onset. Ask for missing observations or photos only when necessary. Read [diagnostic matrix](references/diagnostic-matrix.md) and [acceptance scenarios](references/acceptance.md). Separate observed facts, hypotheses and confirmed causes.

For smoke, electrical damage, thermal runaway warnings or uncontrolled heating, advise immediate safe cessation and shutdown according to manufacturer emergency instructions; do not approach unsafe equipment. No further heating or diagnostic print until the fault is resolved and safe operation established. For collision, stop the affected test safely; repeated collisions require inspection and correction before retrying. Never bypass protections, automatically control hardware or edit firmware.

Rank plausible causes by evidence. Start with non-destructive inspection, compare baseline and isolate one variable at a time (or explain a necessary coupled change). Define expected outcome and rollback before each test. Use [orca-calibration](../orca-calibration/SKILL.md) for measured tests and [orca-settings](../orca-settings/SKILL.md) for authorized scoped edits. Do not claim physical success from a slice. Record unresolved hypotheses and ask for physical results before declaring resolution.

Use manufacturer instructions for model-specific maintenance. Do not infer a universal temperature, Z-offset, retraction or speed from a symptom.
