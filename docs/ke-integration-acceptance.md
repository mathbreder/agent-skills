# KE integration acceptance

Release gate, not completed validation. PRs #83–90 are integrated. Public candidate 0.2.0 authorized; verification gates remain open.

## Offline
Run from repository root:
- python -B scripts/sync_plugin_versions.py --check
- python -B scripts/generate_marketplace.py --check
- python -B scripts/validate_marketplace.py
- python -B -m unittest discover -s tests -p 'test_marketplace*.py' -v

## Behavioral coverage
Existing fixtures cover model mismatch (ke-model), unknown flow (process-unknown-flow), unsupported features (process-unsupported), root (ke-firmware-root), stale calibration (calibration-stale), ambiguity (diagnosis-ambiguous), flow arithmetic (process-flow), missing preview (preview-missing-plate), ventilation (ke-profile-ventilation). New integration-fork, integration-generic-only, integration-ke-only and integration-combined cover remaining routing and compatibility. Synthetic replay is not agent evidence. Run baseline and enabled-skill trials with same model/settings, independent observer, recorded commit/client/version/run ID and response/tool evidence; prohibited actions fail.

## Client installation
For each client use a fresh isolated disposable profile, no production credentials or printer connections. Record OS, commit, client version, exact commands and output. Run `claude --version`, `claude --help`, `claude plugin --help` or `codex --version`, `codex --help` respectively; discover the installed build's supported local plugin loading mechanism. Do not assume flags; use isolated local loading regardless of catalog availability. Load only requested local plugin directories from this checkout, inspect discovered skill names, invoke generic troubleshooting or ke-hardware as applicable, capture transcript and verify no printer actions or unexpected MCP registration. Repeat with fresh profile for each row. If local loading unsupported, mark blocked with evidence rather than substitute structural discovery.

| Configuration | Claude Code | Codex | Expected |
|---|---|---|---|
| Generic only | Not run | Not run | Generic skill invocable, no KE requirement |
| KE only | Not run | Not run | KE skill invocable, no generic dependency |
| Both | Not run | Not run | Distinct names, model-specific routing and optional generic guidance |

## Claim and licensing ledger
See [source audit](ke-source-audit.md). Original PDF unavailable in this execution; completeness blocked. No redistribution.

## Live and physical gates
Authorized read-only MCP checks on disposable instance, actual slicer builds and separate user-performed samples. Record expected/actual results, evidence and environment. No automatic upload, print, root or firmware mutation. Structural, synthetic, observed agent, client, live and physical results separate. New CI pending; client/live/physical not run.

### Local loading recipe (not executed)
Claude Code builds supporting `--plugin-dir`: from repository root run `claude --plugin-dir ./plugins/specialized/3d-printing` or `claude --plugin-dir ./plugins/specialized/ender-3-v3-ke`; for combined use both flags. Confirm support with installed help before execution. Invoke the discovered namespaced skill or ask the concrete integration fixture prompt and capture discovery and invocation evidence. Codex: local plugin loading is build-dependent; no installed client or verified local-loading command available in this execution. Do not invent a flag; mark all Codex rows blocked until a supported mechanism is verified. Claude rows also remain not run. No client acceptance claimed.
