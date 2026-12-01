# Referência auditada: mathbreder/mtg-values

Snapshot da main: `f7b50657250ddadb1345a88f74b6ce373f2ae407` (consulta 2026-12-01). Links abaixo usam SHA fixo. Repositório privado; acesso depende da conta. Auditoria estática por API; não executou CI ou scripts nem alterou o repositório.

Base: https://github.com/mathbreder/mtg-values/blob/f7b50657250ddadb1345a88f74b6ce373f2ae407/

| Evidência (caminho relativo ao snapshot) | Padrão observado |
|---|---|
| package.json | scripts centralizados, Husky, jscpd, Sonar, runners de testes; ty via uv --with, Ruff via uvx |
| backend/pyproject.toml | Python >=3.11, uv.lock, Hatchling, pytest, pytest-asyncio, pytest-cov, pytest-testmon; cobertura branch e relativa; exceções Ruff específicas |
| backend/pyrightconfig.json | configuração Pyright existe, mas gate executado é ty |
| frontend/package.json | tsc -b, Vite build, Vitest, coverage, ESLint read-only e fix separado; Playwright e Testing Library |
| frontend/eslint.config.js | @mathbreder/eslint-config com base, React/Next, refresh Vite e imports TS; ver references/eslint-config.md para recomendação atual |
| frontend/vite.config.ts | alias, loopback, strictPort, proxy, Vitest jsdom, V8, LCOV/HTML/json-summary |
| .jscpd.json, .jscpd.backend.json | escopos JS/TS e Python separados; 50 tokens, 5 linhas, 1 MB; similaridade 0,85 via script; informativo |
| sonar-project.properties | fontes/testes separados, exclusões de artefatos, cobertura LCOV/XML |
| docs/code-quality.md; scripts/quality/coverage-validation.mjs; scripts/quality/sonar-target.mjs | Sonar local, manifesto v2, SHA-256, fingerprints de fontes/inputs, rejeição de cobertura parcial, projeto principal só main limpa igual a origin/main após fetch; dev separado |
| .husky/install.mjs; scripts/prePush.mjs | install pula CI/prod; script valida SHAs por worktree, dependências, autofix com patch, testes afetados, cleanup seguro; árvore consultada não apresentou .husky/pre-push versionado, portanto ativação do hook não confirmada |
| .github/workflows/ci.yml | PR/manual; cancelamento por PR; frontend/backend paralelos, E2E por readiness; Node 22, Python 3.11, uv 0.9.7; npm ci; PostgreSQL pgvector descartável; Ruff E4,E7,E9,F821,F822,F823; relatórios não bloqueantes |
| .github/workflows/e2e-full.yml | agendado/manual, separado do integrado obrigatório |
| docs/e2e-integrado.md; docs/e2e-politica-integracao.md | stack real; mocks só externos; AST + guarda runtime + probe; seeds sintéticos, portas efêmeras, traces, screenshots, vídeo opt-in, cleanup; logs redigidos |
| docs/ci-self-hosted-wsl.md | JARVIS Linux/WSL2, sem fallback hospedado, Docker Desktop, configuração isolada, browser deps manuais; risco do host persistente |
| docs/ci-performance.md; scripts/ci/impact-shadow.mjs | medição fria/quente, caches conservadores, CI integral, seleção em sombra/manual e fallback seguro |
| .github/review-policy.md | labels por revisão formal do head, reconciliador confiável, issues linked, token opcional de update-branch, preservação de revisão só em merges limpos comprovados, prioridade limitada |
| AGENTS.md | identificadores em inglês, UI PT, convenções por linguagem, componentes com responsabilidade principal; adaptar sem renomeação indiscriminada |

## Ruleset confirmado diretamente

[Protect main — ID 27395866](https://github.com/mathbreder/mtg-values/rules/27395866), enforcement ativo, ref `refs/heads/main`:

- PR obrigatório, threads resolvidas, métodos merge/squash/rebase permitidos.
- Checks obrigatórios: `frontend / CI`, `backend / CI`, `e2e / regressão integrada`, strict/up-to-date.
- Bloqueia non-fast-forward e exclusão; required approvals = 0; não exige code owners, última aprovação ou dismissal automático de aprovação antiga. Labels de revisão não são required reviews.
- Endpoint legado branch protection retornou 403; ruleset foi lido com sucesso. Não foi possível auditar segredos, presença/isolamento físico de runners ou instalações locais.

## Diferenças e lacunas que não devem ser copiadas cegamente

1. docs/code-quality.md ainda menciona cinco checks e workflow separado code-quality.yml; árvore atual tem seis workflows e os três checks consolidados confirmados no ruleset. Duplicação Python está em .jscpd.backend.json, contrariando trecho antigo dos docs.
2. Documentação de CI descreve E2E após sucesso de frontend/backend. YAML usa outputs test_ready, emitidos antes de lint/Ruff. E2E pode rodar se lint falhar depois; os jobs respectivos continuam bloqueantes. Escolher conscientemente esse comportamento ou exigir sucesso integral.
3. ty e Ruff são chamados sem versão explícita no comando (--with ty, uvx ruff); lock da aplicação não prova pin dessas ferramentas. A skill recomenda fixá-las. Actions com tags móveis também devem ser revisadas.
4. Não há confirmação de hook pre-push instalado/ativo: script e instalação existem, mas .husky/pre-push não apareceu na árvore. Não alegar bloqueio local efetivo sem teste.
5. Sonar/jscpd não são required status checks; nenhum limiar universal de cobertura foi identificado. Não alegar que qualidade estática informativa bloqueia merges.
6. Não foram auditados internamente todos os presets de mathbreder/eslint-config nem executados scripts/CI. README e manifest do pacote foram consultados na integração desta skill; não garantir comportamento sem teste do consumidor. Não há evidência suficiente para afirmar scanner de dependências, SAST externo, deploy/CD, signing ou política de release ativa. Esses recursos são extensões opcionais orientadas ao alvo, não fatos do baseline.
