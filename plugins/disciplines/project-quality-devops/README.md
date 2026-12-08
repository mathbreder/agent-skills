# Project Quality & DevOps

Consulte [version.json](version.json) e [CHANGELOG.md](CHANGELOG.md) para a versão e o histórico do plugin.

Plugin independente para auditoria e configuração de qualidade, CI, testes e DevOps. Em operações vinculadas a issues ou PRs, instale também `github-workflow` e reutilize a reserva existente. Auditorias avulsas não precisam desse plugin.

Consulte [a skill](skills/project-quality-devops/SKILL.md).

## Requisitos

- Acesso autorizado ao projeto e às ferramentas de auditoria aplicáveis.
- Para operações vinculadas a issues ou PRs, github-workflow e sua reserva existente.
- Auditorias avulsas não requerem github-workflow. Confirme dependências específicas do projeto e execução no cliente.


## Journey delivery (optional)

Projects may opt into `delivery.mode: journey` in trusted instructions. See `github-workflow:references/journey-delivery.md`. Keep full required checks and existing authorization; default issue mode is unchanged. Candidate policy; behavioral validation pending.

## License

[Apache-2.0](LICENSE) for original material within the [license scope](LICENSE-SCOPE.md). Third-party terms and unresolved rights remain subject to their own review.
