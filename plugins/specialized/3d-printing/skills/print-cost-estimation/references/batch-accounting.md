# Batch accounting contract

Keep one record per independently planned plate/run configuration, with stable ID and explicit repetitions. A kit spanning plates is reconciled separately by component quantities; alternatives are not additive orders.

Use inspect_3mf.py and native_layout.py for supported artifact checks; reopen native projects in the target slicer and verify effective settings and actual layout. Missing live evidence remains pending. Coordinate exact native membership/material and per-plate G-code coverage with their dedicated verification work; do not claim those checks are implemented by the statistics helper.

## Normalized input

Pass a JSON array to scripts/slice_stats.py. Each row has:
- id: unique plate/run identifier; kind: ordered or alternative; repetitions: positive integer.
- current_fingerprint and slice_fingerprint: independently established hashes of the effective scene, transforms, materials, profiles and events at present and at slicing. Never copy the current fingerprint onto stale statistics.
- checks: geometry, layout, slice, preview, artifact, each with pass only when evidence exists. Keep evidence and job IDs in the associated batch record.
- seconds: raw estimated occupancy seconds; material_grams: mapping physical material identities to total consumed grams; total_grams: reconciled total. Use decimal strings or JSON numbers, no units embedded. Include support, brim, purge and tower exactly once in consumed totals. Preserve breakdown separately when available.

The helper aggregates only ordered rows with matching fingerprints and all five checks passed. It rejects duplicate IDs, invalid accepted quantities and inconsistent material totals. It does not inspect actual files or prove the supplied checks. Exact decimal reconciliation is intentional: if the slicer rounds slot totals independently, record the discrepancy and obtain consistent source values or disclose a separate approximate estimate; never silently adjust a slot.

Use the output to prepare print_cost.py inputs, retaining individual plate/SKU allocation and repetition information. Convert seconds to hours without intermediate display rounding. Do not use the aggregate alone to allocate kit or mixed-SKU costs. Keep alternatives and pending estimates separate. A cost-only hypothetical estimate may be useful without artifacts but must not be labeled accepted production.

Generate CSV and report from the same normalized records. Reconcile IDs, repetitions, accepted/excluded status, raw seconds, grams and calculator results; round currency and display durations only at presentation. Distinguish estimated machine time from elapsed calendar time.

## Regression specifications

- Swapped plate members with equal counts: reject artifact acceptance.
- Sliced archive missing G-code for a requested nonempty plate: reject.
- Profile changed after slicing: exclude stale statistics.
- Duplicate plate ID: reject.
- Alternative configuration: exclude from ordered totals.
- Purge already included in consumed grams: do not add again.
- Failed orientation despite successful slice: exclude.
- Independently rounded material totals: report mismatch rather than silently correct.
- Repeated plate: multiply raw seconds and grams before display rounding.

These scenarios require automated and live validation before claiming verified behavior.
