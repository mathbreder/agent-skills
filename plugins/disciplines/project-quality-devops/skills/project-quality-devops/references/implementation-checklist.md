# Checklist de configuração e verificação

Use como matriz de aceite. Registre status e evidência para cada item; não marque concluído sem execução ou inspeção pertinente. A ordem é incremental, não um comando para aplicar todas as ferramentas indiscriminadamente.

| Etapa | Entregável | Evidência positiva | Controle negativo |
|---|---|---|---|
| Inventário | SHA, perfis, versões, lacunas, riscos | árvore/manifest/CI/ruleset | detectar doc divergente, ferramenta não acionada |
| Dependências | lockfiles coerentes, ferramentas fixadas | instalação limpa reproduzível | lock divergente reprova instalação |
| Lint | read-only; fix separado; preset mathbreder compatível para JS/TS | comando exit 0, git limpo, print-config representativo | violação real reprova; sem mutação; incompatibilidade não é ignorada |
| Tipos | typecheck por stack | código correto passa | erro de tipo deliberado reprova |
| Testes | unitários e integração | suíte completa, contagem real | teste quebrado reprova |
| Build | artefato real | build limpo reproduzível | erro de build reprova |
| E2E | serviço real e isolamento | jornada completa + cleanup | mock interno, alvo produção ou falta de readiness reprova |
| Cobertura | LCOV/XML e manifesto | relatório consistente | arquivo adulterado, código/config mudado, teste falho ou relatório ausente rejeitado |
| Métricas | jscpd/Sonar informativos | relatórios nos escopos certos | falha informativa não mascara gate obrigatório |
| CI | PR de teste e jobs estáveis | checks de SHA correto | cada gate falha com mutação controlada; cancelamento não aprova |
| Ruleset | proteção ativa e nomes exatos | API/UI e PR de teste | merge impedido com check falho/ausente |
| Hook | instalação + script conectado | push válido permitido | push SHA inválido bloqueado mesmo checkout limpo; cleanup |
| Review | labels e atualização opcionais | eventos idempotentes | novo commit, dismissal, conflito, fork, token ausente tratados |
| Impacto | shadow e métricas | comparação integral registrada | diff incerto, rename, mapa incompleto -> fallback |
| Operação | docs, diagnóstico, rollback | execução por novo colaborador | runner offline/cleanup interrompido explicitados |

## Padrão de arquivos (apenas quando necessários)

- AGENTS.md, documentação existente, manifests/lockfiles e configurações por stack.
- .github/workflows/ci.yml, e2e-full.yml quando aplicável; workflows de review/controle opcionais.
- scripts/quality/, scripts/e2e/, scripts/ci/ com testes dos próprios utilitários.
- .jscpd.json e configuração Python separada; sonar-project.properties, infra/sonarqube/, .env.quality.example opcionais.
- Hook versionado e instalador; reports/, cobertura, venv, build, cache, .env reais ignorados.
- Não sobrescrever configs existentes sem merge semântico. Não versionar credenciais, dados reais ou arquivos gerados.

## Exemplo de aplicação: Printeca (proposta, não mudança executada)

Python + React/TS/Vite + SQLite + llama.cpp local: uv/lock e npm/lock, Ruff + ty (ou typechecker já escolhido), ESLint com @mathbreder/eslint-config se compatível, Pytest + Vitest, testes de scripts e build frontend. Verifique importação/empacotamento Python conforme distribuição real. Use SQLite temporário por execução e pasta sintética com STL/OBJ/3MF/G-code pequenos, testando integridade, duplicidade, descrição, classificação, fila, movimentação e undo. Stubs de llama.cpp apenas na fronteira do processo externo, mantendo backend, pipeline e persistência reais; smoke separado com modelo local real quando disponível. Não instale PostgreSQL/pgvector, não acesse pastas reais de impressão, não baixe GGUF durante testes. Playwright contra API/frontend reais, smoke Windows de PyWebView/PyInstaller quando entregues. Sonar Docker é opcional e externo à aplicação instalada; sua ausência não impede o funcionamento offline. GitHub Actions com runners compatíveis e isolados; não assuma JARVIS disponível. Defina regras administrativas depois de PR de validação.

## Relatório final obrigatório

```
Repo / branch / SHA:
Perfil e decisões:
Arquivos alterados:
Controle | comando | resultado | evidência
Gates bloqueantes:
Relatórios informativos:
Configuração administrativa verificada / pendente:
Riscos e limitações:
Rollback:
Próxima ação:
```
