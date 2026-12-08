# Approval-gated plugin release planning

The new planner automates the **read-only** preparation and approval preflight of a stable plugin release. It deliberately never creates or pushes a tag, creates a GitHub release, edits version metadata or changes catalog status. The existing policy forbids automatic CI publication. An authorized maintainer executes the final commands separately. Candidate prereleases, if explicitly desired, remain a separately reviewed manual process under the existing [version policy](plugin-versioning.md); this planner refuses them.

## Generate a plan

Use a clean checkout of current remote main, Git, authenticated GitHub CLI and the validation dependencies:

```text
python -m pip install -r scripts/requirements-validation.txt
python -B scripts/plan_plugin_release.py
python -B scripts/plan_plugin_release.py --plugin github-workflow --ci-run RUN_ID --runtime-reference "REVIEWED_EVIDENCE_REFERENCE"
```

The second command is an example: supply the actual successful Marketplace Pages run ID and independent evidence reference for the exact plugin/version/commit. A manual main-only **Plugin release plan** workflow also prints the inventory and blockers without write permissions, credentials beyond its read-only job token, or automatic publication. It intentionally does not accept runtime evidence or approval. A blocked plan is a valid report (exit 0), not permission to release.

The planner checks remote main SHA, version and catalog drift, existing local/remote tags and paginated GitHub releases visible to the operator (including accessible drafts), current changelog section, unreleased changes, published status and verified stable version. CI evidence must be a completed successful Marketplace Pages run on main with the exact SHA and push/dispatch event; the workflow includes the full validation suite. A successful workflow is not proof of actual installation or runtime behavior. The runtime reference and changelog Verification lines must be independently reviewed by the maintainer: the tool does not fetch or certify their substance, nor prove actor authorization. The digest binds the exact plan contents, not the identity of its reviewer. Do not use synthetic evaluator results as runtime evidence.

## Explicit authorization and publication

Review a single-plugin plan, evidence, migration and notes. With explicit maintainer authorization, re-run the same command with both additional arguments:

```text
--approve-digest PLAN_SHA256 --confirm PLUGIN/vVERSION@MAIN_SHA
```

The preflight re-reads remote state, checks the digest and rejects stale, blocked or multi-plugin plans. It returns the exact tag/commit, current-version notes and manual argv commands, without executing them. Save the exact reviewed notes into REVIEWED_NOTES.md outside the checkout (adjust the notes-file path explicitly). Review the intended repository and execute the commands **only** with authorization. Immediately before creating/pushing the tag, confirm remote main and remote tag availability again; do not force a tag. Before creating the release, verify the remote annotated tag peels to the approved SHA and that no existing release uses the tag. Use gh release create with --verify-tag and explicit repository. Do not use automatic notes from the monorepo or mark a candidate as verified. Main may advance between checks and manual operations: stop and replan if the intended SHA is no longer authorized. GitHub tag/release operations are not a single atomic transaction.

Record the approver, plan digest, approved SHA, CI run, runtime evidence, tag object and peeled commit, release URL, notes and result in an approved audit record. Never commit private evidence or credentials. If a push succeeds and release creation fails, reconcile the remote tag and releases before retrying; a normal plan will block on the existing tag. Do not recreate, move, force or automatically delete the tag. Complete the same reviewed release only under explicit authorization after verifying the exact remote tag and absence of a release. If a published release is defective, document the incident, communicate limitations and publish a new corrected version via a reviewed PR and fresh plan. Rollback of catalog content uses a reviewed revert/fix on main, not rewriting historical release tags. Deletion or withdrawal of a public release requires a separate maintainer decision.

## Tests and limitations

The existing marketplace CI runs offline regression tests for plan eligibility, exact SHA, tags/releases, candidate blocking, approval digest, changelog extraction and preflight errors. No test creates tags/releases or accesses live accounts. The workflow is deliberately read-only. No actual release or tag has been published by this implementation.
