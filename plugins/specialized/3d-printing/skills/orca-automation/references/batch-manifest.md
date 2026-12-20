# Batch manifest protocol

Use a dedicated authorized workspace and one writer per manifest. The standard-library helper scripts/batch_manifest.py provides version 1 JSON validation, SHA-256 fingerprints, atomic replacement and resume classification. It does not execute slicer operations or verify evidence itself.

Create a document with version: 1, batch_id and items (mapping stable item IDs to new_item(plan)). Each plan contains sources (source identity/path to SHA-256), components (roles, quantities, expected plate membership), transforms (expected frames and transforms), profiles (effective settings fingerprints), and output_kind. Include other relevant requirements in the plan fingerprint. Keep observed IDs, transforms, profile fingerprints, statistics and evidence separate from expected values. Record output paths and hashes in outputs; record errors without credentials. All JSON object keys must be strings; invalid keys are rejected before replacing an existing checkpoint.

Use load/save from trusted local Python; the CLI takes a manifest path and prints resume classifications. Save before a mutation with job state unknown and intended operation recorded; update job ID/state as discovered and save after reconciliation. Never mark a job terminal without evidence. Store each check state and evidence separately; not_applicable requires a reason consistent with requested deliverables.

On restart:
1. Load and validate; on corruption stop and preserve the file. Do not silently initialize a replacement.
2. Rehash actual inputs and compare effective profiles and requirements. Use replan for changed plans only after reconciling active/unknown jobs. It conservatively resets all affected item checks, outputs and observations; retain unrelated items.
3. Reconcile current scene, job IDs and output hashes. verify_checkpoint means verify again before skipping, not automatic approval. If observed state or output differs, reset affected checks and dependent statistics/artifacts before continuing.
4. Resume only missing authorized operations. Persist after each checkpoint. Do not overwrite existing production artifacts or repeat an unknown mutation.
5. Reconcile expected and accepted quantities before reporting completion.

Atomic replacement protects against partial JSON writes, not concurrent writers, disk failure or every power-loss scenario. Keep backups as appropriate. No automatic printer operations.

## Acceptance specifications

- Interrupt after recording intent but before receiving a response: reconcile unknown job, no duplicate import.
- Restart after completed item: verify source/profile/output hashes and scene, skip only verified work.
- Change source or effective profile: invalidate affected item and dependent estimates, preserve unrelated items.
- Corrupt JSON or duplicate keys: refuse to resume.
- Change output file externally: reject checkpoint until revalidated.
- Interrupt before atomic replacement: prior checkpoint remains readable.
- Attempt replan with active job: reject until reconciled.

These are specifications, not executed live tests.

Offline regression tests: `python -B -m unittest discover -s tests -p 'test_marketplace_batch_manifest.py' -v`. These cover checkpoint persistence, simulated replacement failure, restart classification, invalidation and malformed JSON; they do not establish live slicer behavior.
