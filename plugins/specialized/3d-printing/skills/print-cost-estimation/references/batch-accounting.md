# Batch accounting contract

Keep one record per independently planned plate/run configuration, with stable ID and explicit repetitions. A kit spanning plates is reconciled separately by component quantities; alternatives are not additive orders.

Use inspect_3mf.py and native_layout.py for supported artifact checks; reopen native projects in the target slicer and verify effective settings and actual layout. Missing live evidence remains pending. Use the native layout and per-plate G-code verification introduced by #60, following the [native layout reference](../../generate-3mf/references/native-layout.md). Keep expected and observed records independent; do not claim those checks are implemented by the statistics helper. Follow the [batch manifest contract](../../orca-automation/references/batch-manifest.md): project each current geometry/layout/slice/preview/artifact check's state into the flat checks mapping only after verifying its evidence against the current plan and requested plate. Preserve physical state separately. A plan hash alone is not proof of a current slice fingerprint. Missing or invalidated evidence remains pending.

## Normalized input

Pass a JSON array to scripts/slice_stats.py. Each row has:
- id: unique plate/run identifier; kind: ordered or alternative; repetitions: positive integer.
- current_fingerprint and slice_fingerprint: independently established lowercase 64-character SHA-256 hashes of the effective scene, transforms, materials, profiles and events at present and at slicing. Never copy the current fingerprint onto stale statistics.
- checks: geometry, layout, slice, preview, artifact, each with pass only when evidence exists. Keep evidence and job IDs in the associated batch record.
- seconds: raw estimated occupancy seconds; material_grams: mapping physical material identities to total consumed grams; total_grams: reconciled total. Use decimal strings or JSON numbers, no units embedded. Include support, brim, purge and tower exactly once in consumed totals. Preserve breakdown separately when available.

The helper accepts at most 10000 rows, 1000 material identities per row, 1000000 repetitions, 64 coefficient digits, exponent between -64 and 64 and adjusted exponent at most 64; CLI input is limited to 16 MiB. Arithmetic uses a local 256-digit context. Duplicate JSON keys and nonstandard constants are rejected.

The helper aggregates only ordered rows with matching fingerprints and all five checks passed. It rejects duplicate IDs, invalid accepted quantities and inconsistent material totals. It does not inspect actual files or prove the supplied checks. Exact decimal reconciliation is intentional: if the slicer rounds slot totals independently, record the discrepancy and obtain consistent source values or disclose a separate approximate estimate; never silently adjust a slot.

Use the output to prepare print_cost.py inputs, retaining individual plate/SKU allocation and repetition information. For each accepted row, convert per-attempt seconds to hours using Decimal with precision 256 and quantize to 0.00000001 hours with ROUND_HALF_UP. The maximum representation error is 0.000018 seconds per attempt; retain raw seconds and report the error multiplied by repetitions. Reject a converted duration of zero or above 1000000000 hours. Validate each material amount against print_cost.number (at most eight decimal places and at most 1000000000 grams), and require positive total mass; otherwise label the row cost-incompatible and do not submit it to the calculator. Pass repetitions as runs, never multiply per-attempt hours or grams beforehand. Keep raw statistics separate from calculator representation. Do not use the aggregate alone to allocate kit or mixed-SKU costs. Keep alternatives and pending estimates separate. A cost-only hypothetical estimate may be useful without artifacts but must not be labeled accepted production.

The reconciler reports cost_order_limits when compatible plates exceed the calculator's MAX_ENTRIES or their runs exceed MAX_UNITS (a lower bound on output quantity). Partition only into explicitly separate estimates; reconcile all ordered plates and account for shared costs once. Actual SKU quantities still require calculator validation. The reconciler returns cost_inputs as partial plate fields, not complete calculator JSON. Supply machine, energy, prices, outputs, labor and risk assumptions separately; map material_grams to filaments without multiplying by runs. Never present a complete quote unless cost_ready is true and calculator plate IDs exactly match accepted IDs. Otherwise explicitly report a partial estimate and all omitted ordered plates, including cost_incompatible reasons. The signed duration_error_seconds is the converted duration minus raw duration, multiplied by runs.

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
