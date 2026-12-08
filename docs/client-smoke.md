# Real client installation and discovery checks

The opt-in **Client installation smoke** workflow runs actual Codex and Claude Code binaries on disposable GitHub-hosted Ubuntu and macOS runners. It is deliberately manual, main-only, and independent from the required PR and Pages checks: client installation downloads third-party packages, and a hosted client can change its CLI or require authentication. Choose exact reviewed npm versions for both packages in the workflow inputs; never use latest or a version range. The recorded version, OS, tested commit, plugin IDs, file verification and discovery status in job output are the evidence. Do not mark a release verified from the existence of the workflow or its offline unit tests.

## Coverage

Two isolated runs per client: the public catalog and a temporary catalog including development candidates. The latter is generated in a disposable directory, never committed or published. The harness stages only tracked plugin files and rejects active/unsupported components such as hooks, MCP servers, installers and package manifests until separately reviewed. It uses a fresh home/config/cache, empty working directory, allowlisted environment, no model prompt, no account login and no real queue, printer, Supabase or project mutation. This is configuration isolation, **not a security sandbox**; managed machine settings and OS credential stores may still be accessible. Use disposable accounts/VMs and trusted binaries, not a signed-in workstation. Network access is not prevented at the OS level. Never add credentials to make the test pass.

| Evidence | Codex | Claude Code |
|---|---|---|
| Register actual local marketplace | CLI | CLI |
| Install and list exact enabled IDs | CLI add/list JSON on supported builds | CLI install/list JSON |
| Verify packaged files and hashes against staged source | Installed path | Reported loaded folder or install path |
| Discover every skill in the client | App-server skills/list (names, enabled state, plugin ID, installed paths) | CLI component inventory (count and names) |
| Skill behavior/model calls | Not performed | Not performed |

The Codex CLI path uses the upstream plugin add/list command contract; older versions may lack it. See [upstream CLI implementation](https://github.com/openai/codex/blob/main/codex-rs/cli/src/plugin_cmd.rs) and [official marketplace guide](https://developers.openai.com/plugins/build/plugins). Codex discovery uses the local app-server skills/list protocol, following the [upstream integration tests](https://github.com/openai/codex/blob/main/codex-rs/app-server/tests/suite/v2/skills_list.rs); no thread or turn is started. Claude uses the [official plugin CLI reference](https://code.claude.com/docs/en/plugins/cli-reference) and [marketplace walkthrough](https://code.claude.com/docs/en/plugins/create-marketplace). Unknown JSON schemas, missing resources, unavailable commands or authentication failures are failed checks, not successful skips. The Claude text inventory parser requires the documented component section and skill count; changes in presentation may require updating the parser.

## Run locally in a disposable OS account

From a clean trusted checkout, with Python 3.10+ and the reviewed binaries already installed:

```text
python -m pip install -r scripts/requirements-validation.txt
python -B scripts/client_smoke.py --client claude --executable /absolute/path/to/claude
python -B scripts/client_smoke.py --client codex --executable /absolute/path/to/codex --include-development
```

On Windows, pass the actual native executable, not a .cmd/.bat shim. Native Windows installation and discovery remain manual acceptance; no claim of Windows client parity from Linux/macOS results. Keep private paths/configuration out of public logs. On a failed command reproduce in the disposable account to inspect diagnostics; the harness omits raw failure stdout/stderr rather than logging potential secrets.

## Complete discovery acceptance manually

In a fresh disposable client profile, register the exact reviewed local marketplace. For candidates use a separate temporary catalog produced from the same managed metadata; never change publication status to test. Install only the intended plugins using the supported UI/CLI. In Codex, open the plugin directory and a fresh session, verify each expected skill appears in its skill picker; record exact names and accessible local resources. In Claude Code, compare the actual component inventory and skill picker with the expected names. Record OS, client version, commit SHA, source, installed version, skill names, missing resources, warnings and outcome. Do not invoke operational skills or authorize external tools as part of discovery. Behavioral testing is a separate roadmap item.

At this implementation stage the harness and offline contract tests exist, but no actual client run or manual discovery is claimed. The issue remains open pending real evidence, including Windows and actual client discovery runs. The manual session picker check remains complementary to app-server inventory evidence.
