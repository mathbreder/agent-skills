# Physical acceptance runbook (not run)
This skill is machine-neutral. For the first campaign prioritize the owner's Creality Ender-3 V3 KE with replacement nozzle (diameter unverified) and OrcaSlicer, after confirming the actual hardware, firmware, plate material and slicer version. Do not assume remembered machine configuration is current. No printer control, G-code upload or automatic execution from this skill.

## Campaign status
The initial Hyper PETG campaign is deferred by its operator until a suitable dryer is acquired; see [issue #92](https://github.com/mathbreder/agent-skills/issues/92) for the scoped intake and blockers. No immediate tests, reminders or changes authorized. Other campaigns have independent gates. Preserve working PLA and global Z-offset. Resume only on explicit request, then verify hardware and drying compatibility before testing.

## Before testing
Record spool photos/label incl. exact PN/formulation, color, lot, diameter, age, storage, actual dryer model and verified spool temperature limit. Record nozzle diameter/material, plate and its manufacturer-specific release/cleaning instructions, hardware temperature limits, firmware/slicer version, ambient conditions, baseline preset fingerprint. Hyper PETG sources conflict: ask manufacturer to confirm spool-specific settings and drying, and intersect these with machine/plate/dryer limits. If unresolved or incompatible, block affected tests; do not average sources. Use ventilation, supervised operation and manufacturer safety instructions.

## Controlled runs (all not run)
| ID | Test | Acceptance evidence |
|---|---|---|
| P1 | Compare baseline filament condition and supplier-approved drying | An undried print is optional, not required; skip if risk or operator preference warrants. If comparing, use same geometry/settings; record popping, bubbles, stringing, photos and drying conditions. No claim of moisture removal solely from RH. |
| P2 | First-layer sample | Continuous lines, no scraping/lifting or plate damage; cool and remove according to actual plate instructions. |
| P3 | Temperature tower within confirmed safe range | Record exact settings, surface, bonding, bridges and chosen segment; reject weak or inconsistent candidates. |
| P4 | Flow ratio and volumetric flow (separate tests) | Record method, dimensions/weight as applicable, first sustained defect and conservative working flow; do not use advertised linear speed. |
| P5 | Pressure advance and retraction | Only if supported; compare corners and stringing after moisture/temperature work; use smallest effective retraction. |
| P6 | Cooling and representative part | Compare bridges, dimensional accuracy, finish and bonding; choose representative geometry and predeclare tolerance/use limits. |
| P7 | Repeat representative part | Three independently printed samples with same recorded setup; document failures, variability and any changes. |

Run one variable at a time, preserving baseline. Stop on scraping, collision, uncontrolled heat, persistent extrusion failure or damage. Record each result as pass/fail/blocked/not-run with dates and evidence links. No service/load certification or design allowables from these coupons. A change of spool formulation, nozzle, plate or firmware invalidates affected calibration.

Record template: ID; operator/date; printer/firmware/slicer; nozzle/plate; spool PN/color/lot; source revision; baseline and effective settings; dryer/time/temperature; geometry and expected tolerance; actual observation and measurement; photo/artifact; result; rollback/next step. No values or results prefilled.
