# Fontes e calibração da skill

Versão 1.1 — 2026-11-26. Síntese original, não reprodução das skills externas. O fluxo de publicação e labels foi adaptado para as skills complementares do projeto Breder.

## Referências públicas consultadas

- OpenAI Codex, [review-agent](https://github.com/openai/codex/blob/main/codex-rs/skills/src/assets/samples/review-agent/SKILL.md): priorização de defeitos, escopo do diff, contexto e achados acionáveis P0–P3. A skill original é somente leitura; aqui a publicação formal é uma extensão deliberada.
- Microsoft VS Code, [code-review](https://github.com/microsoft/vscode/blob/main/.github/skills/code-review/SKILL.md): regressões e controle de escopo.
- Coder, [deep-review](https://github.com/coder/coder/blob/main/.agents/skills/deep-review/SKILL.md): profundidade proporcional, perspectivas independentes e classificação de achados prévios na re-revisão.
- Google, [What to look for in a code review](https://google.github.io/eng-practices/review/reviewer/looking-for.html): análise de design, comportamento, complexidade, testes, contexto e leitura do código.
- Rogerio Chaves, [review](https://github.com/rogeriochaves/skills/blob/main/skills/review/SKILL.md): publicação formal com comentários inline e resumo. O fluxo desta skill permite aprovação quando autorizada, diferente daquela referência.
- GitHub, [Quickstart for reviewing pull requests](https://docs.github.com/en/pull-requests/get-started/reviewing-pull-requests-quickstart) e [REST API for pull request reviews](https://docs.github.com/en/rest/pulls/reviews): eventos, comentários e vinculação à revisão.

## Revisões históricas usadas como calibração

Reviews publicados consultados diretamente no GitHub (PRs #90, #170, #174); demais casos recuperados do histórico de conversas. Exemplos históricos, não afirmações sobre o estado atual desses PRs. Use para calibrar, não copiar findings para outros PRs.

| PR | Aprendizado |
|---|---|
| [#90](https://github.com/mathbreder/mtg-values/pull/90) | Revisões sucessivas: validação de insumos da simulação e aprovação no servidor; lock liberado por commit antes de uso; job travado por falha de auditoria; histórico perdido após rollback; registro de sucesso antes da aplicação. Aprovação após corrigir bloqueios e testes, com observação residual não bloqueante. |
| [#170](https://github.com/mathbreder/mtg-values/pull/170) | Revisar coleta de artefatos e hooks Playwright em múltiplos specs; não usar testes focados como substitutos da execução completa; diferenciar investigação de causa original e melhoria de instrumentação; `Refs` em vez de `Closes` quando aceite não demonstrado. |
| [#174](https://github.com/mathbreder/mtg-values/pull/174) | Falhas efetivas do CI em seed e ESLint; cobertura de paginação com falso positivo; testes devem verificar estado visível; não inventar mutações em módulo somente leitura; distinguir cobertura incompleta de bug de produção comprovado. |
| [#77](https://github.com/mathbreder/mtg-values/pull/77) | CI verde não prova semântica correta de labels e traduções; preservar discussões de findings persistentes. |
| [#106](https://github.com/mathbreder/mtg-values/pull/106) | Fluxo de CI condicionado a aprovação válida do HEAD: distinguir parecer técnico e prontidão de merge. |
| [#16](https://github.com/mathbreder/mtg-values/pull/16) | Proteger ambiente local e sincronização de main; aprovação apenas após validar correções e evidência no SHA avaliado. |

## Decisões de desenho

- A fila automática usa menor número e exclui draft, aprovação válida e solicitações de mudanças sem nova evidência. Alvo explícito tem precedência.
- Publicação direta é padrão quando solicitado review de PR neste fluxo; modo rascunho/consulta não publica.
- `REQUEST_CHANGES` alimenta a remediação; labels obedecem à política real do repo, sem presumir nomes adicionais.
- P0/P1/P2 confirmados e acionáveis bloqueiam; P3 isolados seguem para issues e P3 acompanhados de bloqueios integram as mudanças solicitadas; confiança e evidência são dimensões independentes.
- Não há merge automático, execução privilegiada de código não confiável, aprovação própria ou modificação de código nesta skill.

- Na v1.1, por instrução do usuário, toda abertura de issue exige busca prévia de cobertura e relações, reaproveitamento de issues existentes e vínculo explícito de candidatas à correção conjunta. Esta regra é específica do fluxo do usuário, não atribuída às referências externas.

- Política específica do usuário: aprovação limpa com referências de issues para P3; CI de código requer correção, CI exclusivamente ambiental comprovada permite aprovação técnica. Não é regra atribuída às referências externas.
