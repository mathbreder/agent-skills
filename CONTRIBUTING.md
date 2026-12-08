# Contributing to breder.dev/skills

Thanks for helping improve the marketplace. Use issues to report bugs, discuss improvements and clarify scope. This contribution policy is provisional: the repository-wide license and inbound contribution terms are not yet selected. See [licensing decision](docs/licensing.md) and [third-party provenance](docs/third-party-provenance.md). This document does not grant a software license, transfer ownership, impose a CLA/DCO or automatically license a contribution.

## Before submitting code

Until the maintainer establishes licensing terms, external code/documentation contributions requiring redistribution permission must be held for explicit agreement on rights and permitted use before acceptance or merge. Bug reports and proposals can still be discussed without submitting third-party material. Confirm you have authority to submit the material, including employer/client rights and applicable third-party terms. Do not submit code copied from repositories with unknown permission, confidential material, credentials, customer orders or proprietary assets. Disclose relevant sources, versions, modifications, notices and AI-assisted provenance; do not claim authorship or reuse permission you cannot establish. Keep the provenance inventory current when importing or adding a dependency.

## Development and review

1. Search for existing issues and PRs; describe the problem, reproduction, intended result and scope. Coordinate before duplicating reserved work. Follow the repository's trusted instructions and the applicable queue protocol if using workflow skills; do not change production queue state just for a test.
2. Work on an isolated branch/worktree from current main. Preserve other worktrees, private settings, state and legacy queue compatibility. Use synthetic data and isolated test services. No unrelated changes or direct pushes to main.
3. Modify the canonical plugin under plugins/ rather than the legacy snapshot. Keep names stable, follow the [plugin development guide](docs/plugin-development.md), maintain independent versions/changelogs and regenerate catalogs when appropriate. Do not change publication or verification status without evidence and authorization.
4. Run the [compatibility checks](docs/compatibility.md), including relevant plugin tests, manifest/catalog/version checks and workflow lint. Distinguish actual results from mocks and unavailable clients. For new skills, document behavioral cases and constraints. Never bypass a required gate to pass CI.
5. Open a focused PR with issue references, summary, test results, limitations, compatibility/migration effects and provenance/license implications. Use Refs rather than automatic closure when acceptance is incomplete. Review and approval do not authorize an agent to merge or publish unless separately requested.

Security-sensitive reports should use an available private vulnerability-reporting channel or coordinate a private contact with the maintainer before sharing exploit details, credentials or personal data. Do not post secrets in issues or PRs. If no private channel is configured, do not assume one exists.

The maintainer decides whether a contribution may be accepted and whether a release may be published. The [release process](docs/release-planning.md) remains approval-gated. A CI pass is not proof of license clearance, real client compatibility or safe physical printing.
