# Delivery Workflow

Delivery orchestration in waves, isolated worktrees, traceable validation, and safe integration.

A discipline plugin for coordinating deliveries across multiple activities or agents. It does not replace project policies, independent review, Git tooling, or CI validation.

See the [skill](skills/delivery-workflow/SKILL.md), [evaluation scenarios](skills/delivery-workflow/evals/scenarios.md), [version](version.json), and [changelog](CHANGELOG.md).

## Integrations and requirements

- Git with worktree support and an authorized executor when implementing changes locally.
- For workflows associated with a GitHub issue or PR, install github-workflow and reuse the existing reservation or acquire one through its protocol. If the central Supabase backend is active, respect its transactional reservations and outage rules.
- project-quality-devops is optional for diagnosing project quality gates. Independent review and merge rules remain mandatory when required.
- Subagents are optional; without them, execution is sequential. External planning tools can help, but do not replace security, reservation, or validation contracts.

## Limitations and status

Unpublished candidate (0.1.0-dev). The plugin does not provide its own scheduler, database, test runner, or merge automation. The skill guides agents according to their actual capabilities; it does not guarantee concurrency, execution, or passing checks without evidence.

Structural marketplace validation does not prove that the skill works in practice. Before publication, run the repository's validation commands, evaluate the scenarios, and verify actual installation and discovery in Codex and Claude Code. Release and publication require authorization.


## Journey delivery (optional)

Projects may opt into `delivery.mode: journey` in trusted instructions. See `github-workflow:references/journey-delivery.md`. Keep full required checks and existing authorization; default issue mode is unchanged. Candidate policy; behavioral validation pending.

## License

[Apache-2.0](LICENSE) for original material within the [license scope](LICENSE-SCOPE.md). Third-party terms and unresolved rights remain subject to their own review.
