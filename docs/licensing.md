# Licensing decision — Apache-2.0

The maintainer selected Apache License, Version 2.0 on 2026-12-08 in the issue #33 implementation discussion. The proposed application covers original repository material for which licensors have authority: original plugin code, skill prose, templates, documentation, examples, marketplace tooling and legacy snapshot. See [LICENSE](../LICENSE) and [LICENSE-SCOPE.md](../LICENSE-SCOPE.md). The selection is not an assertion of exclusive ownership or a grant of rights in third-party material.

The complete standard Apache-2.0 text is taken from [SPDX license-list-data v3.26.0](https://github.com/spdx/license-list-data/blob/v3.26.0/text/Apache-2.0.txt), with no substantive changes. The appendix retains its explanatory placeholders; no copyright holder or year has been invented. Obtain accurate holder information and preserve applicable existing notices. The repository's license and scope files are also included in each managed plugin and the scaffold templates, so a plugin copied independently carries these files. The legacy root package uses the root files. No unsupported license metadata is added to the client manifests.

Apache-2.0 permits commercial and noncommercial use, modification and distribution under its terms, with an express patent license, conditions for redistribution and applicable notice obligations. It does not require all derivative works to be released as open source. It does not grant trademark rights beyond the license's limited description provision. See [the Apache Software Foundation license](https://www.apache.org/licenses/LICENSE-2.0).

## Remaining rights and distribution review

- Confirm correct copyright holder(s), year(s), historical contributor permissions, rights in user-supplied scripts and independent implementation claims. Obtain necessary permissions or remove/replace uncertain material before distributing it as licensed.
- Confirm the exact scope/exceptions and all required third-party license text, attribution, and NOTICE obligations. The root license does not relicense AGPL/FSL or other third-party material. See [the provenance inventory](third-party-provenance.md).
- Review the contribution terms; Apache-2.0 section 5 governs intentional submissions within its scope unless explicitly stated otherwise. No additional CLA or DCO is introduced. Do not accept contributions with unresolved permission.
- Validate actual installed plugin packages in both clients; structural checks only establish that the source/scaffold carries the two files. Public site links to the license and scope; review generated artifacts and any separate redistributable bundle for required accompanying license text/notices before distribution.
- The maintainer's license choice does not certify runtime compatibility or authorize a release, tag, change of publication status or retroactive alteration of third-party licenses. Historical rights clearance remains pending. Issue #33 remains open until that review is resolved.

The original inventory baseline was [b6a2a36](https://github.com/mathbreder/agent-skills/tree/b6a2a36b8f7f1a0ca02335b72e762ba7f8b6de4a), which contained no general license. This decision record supersedes the earlier pending-license proposal; it is not legal advice or comprehensive clearance.
