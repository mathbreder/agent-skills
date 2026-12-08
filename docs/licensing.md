# Licensing decision — pending maintainer approval

Status: no repository-wide license selected. Inventory baseline: [b6a2a36](https://github.com/mathbreder/agent-skills/tree/b6a2a36b8f7f1a0ca02335b72e762ba7f8b6de4a), reviewed 2026-12-08. This document is a decision aid, not a license grant, a legal opinion or an assertion of exclusive ownership.

The baseline has no root LICENSE/COPYING file and no separate license file in the managed plugins or legacy snapshot. A public repository and a catalog entry do not by themselves grant an open-source license. GitHub's terms permit viewing and forking public repositories; they do not substitute for a general license to redistribute or adapt the code outside those terms. See [GitHub's licensing guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository). Any existing third-party rights and separate permissions remain applicable. Do not infer a license from a dependency, generated file, public example, AI-assisted contribution or Git author name.

## Options for material the maintainer has authority to license

| Option | Commercial use | Redistributed modifications | Patent terms | Practical fit |
|---|---|---|---|---|
| [MIT](https://choosealicense.com/licenses/mit/) | Allowed | May be closed-source; retain copyright and license notices | No express patent grant in the text | Minimal friction for users and contributors |
| [Apache-2.0](https://choosealicense.com/licenses/apache-2.0/) | Allowed | May be closed-source; preserve required notices, mark changed files, carry applicable NOTICE attribution | Express contributor patent grant with termination provisions | Permissive ecosystem and clearer patent terms |
| [GPL-3.0](https://choosealicense.com/licenses/gpl-3.0/) | Allowed | Covered derivative works distributed under GPL with corresponding source, subject to the license | Express patent provisions | Require reciprocity for distributed covered works |
| [AGPL-3.0](https://choosealicense.com/licenses/agpl-3.0/) | Allowed | Strong copyleft plus source offer for users interacting remotely with modified covered software | Express patent provisions | Reciprocity where a modified covered service runs over a network |
| No general license / separately negotiated permission | Not generally granted by repository visibility | Requires relevant permission unless another legal basis applies | No general grant | Retain control while resolving rights; not an open-source distribution policy |

Suggested option **if** the goal is wide commercial and noncommercial adoption of independent skills: Apache-2.0, with MIT as a simpler alternative. If the priority is keeping redistributed improvements open, consider GPL-3.0 or AGPL-3.0 instead. These recommendations are conditional on confirming ownership and compatibility of all material in scope. A custom commercial restriction is not the same as open source. Do not choose a license merely because an upstream project uses it.

The existing independently implemented CLI/MCP integrations and externally installed permissive dependencies do not automatically require the marketplace to adopt the license of the remote executable. Conversely, a permissive root license cannot relicense someone else's copied or adapted AGPL/FSL material, nor grant rights in unlicensed code. Derivative-work boundaries and combined distributions depend on facts; escalate unresolved cases before redistribution. See the [provenance inventory](third-party-provenance.md).

## Required decision record (issue #33)

Before applying a license, the maintainer must explicitly record:

- License identifier and exact scope (original code, skill prose, templates, documentation, examples, legacy snapshot; any exceptions).
- Correct copyright holder name(s) and year(s), based on rights rather than repository username.
- Authority to license historical contributions, user-provided source material and any third-party adaptations; written permissions or removal/replacement where needed.
- Whether future inbound contributions follow the selected outbound license and whether an additional contributor agreement or DCO is needed. Neither is adopted by this document.
- Any licensing implications for the public site, installable plugins, downloadable packages and separate dependencies.

Then open a **separate reviewed PR** containing the unmodified official license text with appropriate holder details where required, scoped exceptions and notices, supported manifest/package metadata, and an updated contribution policy. Verify downstream packaging preserves the applicable license and notices. Do not insert unsupported manifest fields just to expose an SPDX identifier. Do not change old tags, third-party license texts, release status or public claims without a separate reviewed decision.

Until that PR is approved, retain the current pending status. Do not describe the marketplace as MIT, Apache, GPL, AGPL or generally open source; do not assume prior installation equals redistribution permission. Avoid new public release packages, repackaging or new third-party code imports until the relevant rights are established. The existing public catalog/site is not a license grant; its continued availability and any required corrective distribution action remain a maintainer decision. This change does not disable the catalog or edit the existing release workflow.

For material with uncertain authorship or rights, obtain appropriate legal review rather than treating this inventory as clearance.
