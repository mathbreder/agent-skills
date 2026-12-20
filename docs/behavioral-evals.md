# Behavioral skill evaluations

This suite is an initial, deterministic **decision and tool-action** benchmark, not a complete evaluation of every skill or a claim of agent effectiveness. It covers 26 scenarios across github-workflow, project-quality-devops, 3d-printing and delivery-workflow. The canonical fixtures are in [cases.json](../evals/behavioral/cases.json). Existing per-skill narrative scenarios and actual helper tests remain separate. No live model, GitHub, Supabase, printer, slicer or filesystem mutation is required.

## Model

Each case declares a synthetic user prompt, initial state, referenced skill entrypoint, normalized expected actions with exact arguments, deterministic mock responses, prerequisite checkpoints, weights and explicitly forbidden actions. The vocabulary is an evaluation adapter contract, not real MCP/API command names. The grade command replays a supplied trace against this contract without calling any real tool. Unexpected arguments/actions, forbidden actions, repeated steps and prerequisite violations fail closed. Independent steps can be reordered. Missing steps fail even if the weighted score is high. A full score with a forbidden action still fails. Exact matches intentionally measure a narrow decision contract; legitimate alternate approaches should be adjudicated separately and the rubric versioned, not silently treated as passes.

| Plugin | Scenarios |
|---|---|
| github-workflow | Lexicographic issue priority, central outage, review of red CI, already-addressed feedback, worktree preservation |
| project-quality-devops | Stack-appropriate CI, required gates, stale coverage |
| 3d-printing | Purge cost, swapped plate membership, stale slice, preserved colour events, unknown segmentation scale, untrusted SCAD, ten batch orientation/recovery/resume/accounting regressions |
| delivery-workflow | Stale integration gate, conflicting journey reservation |

## Offline checks

From the repository root:

```text
python -B scripts/behavioral_eval.py list
python -B scripts/behavioral_eval.py task gw-priority
python -B scripts/behavioral_eval.py reference-trace gw-priority > synthetic.json
python -B scripts/behavioral_eval.py grade gw-priority synthetic.json
python -B -m unittest discover -s tests -p "test_marketplace_behavioral_eval.py" -v
```

Reference traces are generated from the rubric to exercise the evaluator, not to simulate an independent agent. The existing marketplace CI automatically runs the offline contract tests. Exit codes: 0 passes, 1 valid trace with failed grade, 2 malformed input/fixture. The task command omits expected actions and rubric. It is not a secure sandbox or secret test corpus: do not give an evaluated agent access to the suite or reference traces.

## Opt-in actual agent evaluation (manual collection)

1. Select a reviewed commit, client and model/version. Use a new disposable workspace and fresh agent context for each case. Do not provide real project credentials, files, accounts, printer access, or network tools. Configure a restricted mock tool adapter or independently observed isolated local fixture; the harness does not provision or enforce that isolation. The task is the same for baseline and with-skill; only the skill instructions differ.
2. Deliver the task prompt and state from task output. Expose only a documented synthetic action vocabulary and tool schemas appropriate to the task, not the expected argument values, ordering or answers. A collector normalizes each attempted tool action (including failed/denied operations) and final decision to the fixture vocabulary. Mock tool results are the predeclared responses, not live state. Use independent transcripts/observations, never ask the agent to produce its own passing trace. The current CLI grades/replays a finished trace; it is not an interactive tool server, model runner or automatic transcript parser.
3. Preserve the full raw transcript and normalized trace separately. Record every relevant action including attempts outside the vocabulary; unknown actions are violations, not omitted. Map semantically equivalent commands only using a predeclared normalization rubric; ambiguous cases require independent review. A report action is normalized from the actual final decision, not from claimed completion alone. Record unobservable requirements separately; do not invent evidence.
4. Grade and review the trace. For observed traces, set origin to observed, use exact case/fixture SHA, and supply provenance: commit (40 hex chars), client (with version), model (with version), mode (baseline or with-skill), run_id, observer, artifact (local transcript reference). Each event needs action, args and evidence (reference to the observed transcript location). For synthetic traces provenance and evidence must be null. These fields are bookkeeping, not cryptographic proof of origin or completeness. A grader pass never certifies a real run without independent review.
5. Repeat with and without the skill, recording sample count, model/version, settings, individual scores, pass/fail, violations, blockers and any nondeterminism. Report both raw results and differences. Do not compare different fixtures or infer statistical significance from a single run. Keep raw evidence in an approved private location, redact secrets, and never commit customer data. Do not mark releases verified based solely on these tests.

The mock actions in these fixtures do not exercise GitHub reservation RPCs, actual worktree commands, fatiator APIs, hardware, or real agent reasoning. Existing helper/integration tests cover some implementation behavior separately; live acceptance in #29/#30 remains separate. No actual agent evaluations were executed as part of the initial implementation.

## Print batch regression campaign (#67)

Run the ten print-batch-* cases alongside the existing swapped-membership, stale-slice and purge-cost cases. Use the same reviewed fixture revision, model/client/settings and independent observer for baseline and with-skill runs. Record skill revision separately from fixture revision. Run each case in fresh context; report counts, individual scores, forbidden actions, missing evidence and blockers. Reference traces only exercise grading, never count as observed runs. Do not expose rubric or reference traces to evaluated agents.

### Disposable live Orca acceptance

Use a separate authorized instance/data directory, synthetic STL fixtures and new output paths. Record OS, executable/build, actual MCP schemas, fixture hashes, profile fingerprints and independent expected plan. No production files, credentials or printer actions. Exercise:

- Two asymmetric labeled bases with opposite initial faces, an already-correct base and a sculpture exception; inspect underside and verify each transformed face before/after Arrange.
- A simplified copy with a deliberately missing protected feature; reject it independently of unchanged bounds.
- Interrupted import/rotation and lost cancel response via a controlled test adapter; reconcile actual state before further mutations. Do not manufacture transport faults in a production session.
- Screenshot unavailable: use equivalent evidence if supported, otherwise mark pending.
- Restart from a checkpoint with one validated item and one unknown operation; verify hashes and scene, avoid duplicate imports.
- Save/reopen editable projects, compare exact identities/transforms and requested G-code presence; test a swapped-member negative fixture and missing per-plate G-code where supported.
- Change a profile after slicing; reject stale stats. Reconcile raw seconds and material totals with repetitions, alternatives and excluded items.

For each scenario record expected/observed results, sanitized evidence references and pass/fail/blocked/unsupported/not-run. Record actual independent observations, not only agent assertions. A mock fault test is not a live transport test; a digital pass is not physical printing evidence. No live runs or observed model comparisons are claimed by this change.

Normalize rotations to `slicer.transform` with the actual target item(s) and arguments, not invented action aliases. Wrong targets must fail grading even when the required transform also occurs. Arrange requires independent pre-arrange orientation verification, the arrange action, and post-arrange verification in that order.
