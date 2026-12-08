---
name: project-quality-devops
description: "Use when configuring, auditing, standardizing or migrating project quality and DevOps: lint, typecheck, unit/integration/E2E tests, coverage, SonarQube, duplication, pre-push hooks, GitHub Actions, self-hosted runners, branch protection, PR review automation or CI performance. Applies to new and existing repositories; adapt to their actual stack."
---

# Project Quality & DevOps

## Objetivo

Aplicar um padrão de qualidade reproduzível, auditável e incremental, derivado de `mathbreder/mtg-values`, sem transplantar regras de negócio, infraestrutura ou credenciais. O padrão é definido pelos controles e evidências, não pelo número de ferramentas instaladas.

Leia `references/mtg-values-baseline.md` para evidências e diferenças entre documentação e configuração real. Leia `references/implementation-checklist.md` para implementação e testes de falha. Use `evals/scenarios.md` para revisar a configuração proposta.

## Integração com GitHub Workflow

Ao executar esta configuração como implementação de issue ou correção/revisão de PR, localize o plugin `github-workflow` instalado e carregue sua referência `github-workflow:references/queue-policy.md` (caminho relativo à raiz do plugin github-workflow) e a skill correspondente (se indisponíveis, interrompa o fluxo vinculado até que sejam acessíveis; não crie uma fila alternativa); use a reserva existente da chamadora, sem duplicar item ou criar nova fila. Se o Supabase central estiver ativo, as reservas transacionais e regras de indisponibilidade continuam obrigatórias. Use `git-worktree-manager` para checkout isolado, respeitando `.ai/worktrees/` na raiz principal. Auditoria ou configuração avulsa sem seleção de issue/PR não cria item fictício de fila. Não publique, faça merge ou altere regras administrativas apenas por invocar esta skill; siga a autorização e os gates do fluxo chamador.

## Validação de jornadas funcionais

Quando a política confiável declarar `delivery.mode: journey`, aplique `github-workflow:references/journey-delivery.md` em fluxos GitHub. Use testes focados e checks rápidos durante implementação; execute suíte obrigatória, E2E aplicável e build no candidato integrado antes de revisão/merge, respeitando hooks existentes. Não converta validação parcial em gate integral nem altere gates sem autorização específica. Prefira testes determinísticos e dados temporários. Registre tempos e resultados para comparar throughput com baseline. No modo issue, preserve a política atual.

## 1. Diagnóstico obrigatório

Antes de editar qualquer arquivo:

1. Identifique o repositório alvo, branch padrão, SHA, estado do checkout, instruções `AGENTS.md` e skills existentes. Preserve alterações do usuário. Use branch/worktree isolada quando disponível; não altere diretamente a branch protegida.
2. Inspecione manifests, lockfiles, scripts, versões suportadas, estrutura, testes, CI, hooks, regras de proteção, configuração de IDE, serviços e documentação. Distinga arquivo existente de ferramenta realmente executada.
3. Execute verificações existentes, quando possível, e registre comandos, saída, códigos de retorno, SHA, versões, duração e limitações. Ausência de acesso ou de runtime é `não verificado`, não aprovação.
4. Classifique o projeto: Python, JS/TS, full-stack, desktop/local, serviço implantado ou outro. Identifique banco e serviços reais, confiança dos colaboradores, SO e infraestrutura dos runners. Não introduza PostgreSQL, Docker, Node ou browser se não houver necessidade real.
5. Produza matriz `controle | existente | lacuna | ação | bloqueante/informativo | evidência`. Resolva conflitos entre código e documentação priorizando a configuração efetivamente executada e regras ativas.

## 2. Perfil de ferramentas

| Controle | Python | JS/TS e React |
|---|---|---|
| Dependências | uv, pyproject.toml, uv.lock | npm ci e package-lock.json (ou gerenciador existente equivalente) |
| Lint | Ruff | ESLint, flat config quando aplicável |
| Tipos | ty; respeitar Pyright/mypy existente se equivalente | tsc --noEmit ou tsc -b conforme tsconfig |
| Testes | pytest, pytest-asyncio se necessário | Vitest ou framework existente |
| Cobertura | pytest-cov, XML, branches | Vitest V8, LCOV e resumo |
| Build | wheel/sdist se pacote distribuível; build real do produto se não | build de produção, ex. Vite |
| E2E | stack real, runner adequado à interface | Playwright para interface web |
| Métricas | jscpd Python e SonarQube se aplicáveis | jscpd e SonarQube se aplicáveis |

Para outras linguagens, mantenha os mesmos controles com ferramentas idiomáticas. Para JavaScript e TypeScript, recomende primeiro o projeto [mathbreder/eslint-config](https://github.com/mathbreder/eslint-config) (`@mathbreder/eslint-config`), inclusive fora de React. Aplique somente presets compatíveis com o alvo; se não for possível, documente o motivo e mantenha uma configuração local equivalente. Não instale dois typecheckers como gates sem motivo. Prettier não é exigência do baseline. Fixe versões de ferramentas (inclusive Ruff/ty e scanners) e actions, preferencialmente SHA para actions; preserve lockfiles. O baseline possui alguns comandos dinâmicos: não replique essa fragilidade.

### Configuração ESLint recomendada

A fonte preferencial é [mathbreder/eslint-config](https://github.com/mathbreder/eslint-config). Consulte o README e o package.json da versão candidata antes de instalar; veja [references/eslint-config.md](references/eslint-config.md) para a composição de presets, compatibilidade e testes. Preserve o gerenciador/lockfile existente, fixe versão publicada verificada ou SHA imutável, resolva peers e valide `eslint --print-config` para arquivos representativos e lint read-only. Não force dependências incompatíveis, não suprima erros de engine, não instale presets de frameworks ausentes nem habilite Prettier em paralelo a regras estilísticas conflitantes.

## 3. Contrato dos comandos

Exponha uma interface local estável, usando scripts do gerenciador já existente. Para full-stack com npm na raiz, padrão sugerido:

| Comando | Contrato |
|---|---|
| `npm run lint` / `backend:lint` | somente leitura; falha em violações |
| `npm run lint:fix` | correção explicitamente solicitada, separada do gate |
| `npm run typecheck` / `backend:typecheck` | tipos; código de saída confiável |
| `npm run build` | build de produção |
| `npm run backend:test` / teste frontend | testes com ambiente isolado |
| `npm run quality:test` | testes dos scripts, hooks, guards e orquestradores |
| `npm run quality:coverage` / `quality:coverage:python` | relatórios de cobertura por stack |
| `npm run quality:duplicates` / `quality:duplicates:backend` | relatório de clones por linguagem |
| `npm run quality:report` | duplicação, similaridade, complexidade, código morto, dashboard quando suportados |
| `npm run quality:sonar` / `quality:sonar:scan` | geração+validação+análise / reuso validado |
| `npm run test:e2e` | suíte integrada, prepara e limpa o ambiente |

Em Python-only use `uv run`, Makefile, task runner existente ou scripts equivalentes; não exija npm apenas para padronizar nomes. Registre o mapeamento em docs. Não use `|| true`, `continue-on-error` ou autofix silencioso em controles obrigatórios.

## 4. Gates de qualidade

Obrigatórios por padrão para os escopos presentes: lint, tipos quando aplicáveis, testes completos, build relevante e E2E integrado de jornadas críticas quando há interface e ambiente reproduzível. Teste também os utilitários de qualidade. Separe diagnóstico informativo (duplicação, complexidade, similaridade, código morto e Sonar inicialmente) dos gates. Não declare limiar de cobertura ou quality gate Sonar como ativo sem evidência.

Se houver dívida legada, registre baseline granular, exceções justificadas e plano/ratchet sem aumentar dívida. Não desative regras para fazer o pipeline passar. Ruff do MTG Values usa apenas `E4,E7,E9,F821,F822,F823` no gate; adote esse conjunto como ponto de partida somente quando adequado, amplie deliberadamente. Preserve regras mais fortes já existentes. Lint e typecheck devem evitar mutações no checkout; build e relatórios vão para destinos ignorados. Confirme o estado Git após os checks.

## 5. E2E integrado, sem mocks internos

Teste navegador/interface real, frontend, backend, domínio e persistência reais. Stubs são permitidos apenas na fronteira de dependências externas (ex.: provedor de IA/embeddings); mantenha integração real com a aplicação. Unitários podem usar mocks adequados, mas não anuncie testes de componente com API simulada como E2E.

- Gere identificador por execução, diretórios temporários próprios, dados sintéticos, credenciais efêmeras, portas de loopback dinâmicas, readiness com timeout e migrações/seed explícitos. Verifique isolamento antes de escrever.
- Use banco equivalente ao produto: SQLite temporário para app SQLite; PostgreSQL/pgvector descartável apenas onde necessário. Aplicações que movem arquivos usam árvore temporária exclusiva, nunca a biblioteca real do usuário. Para apps desktop, teste a camada web integrada e acrescente smoke do executável no SO alvo.
- Separe dados de runtime e unitários. Rejeite banco/diretório de produção. Não copie `.env` real para execução de teste; use configuração sintética ou allowlist explicitamente revisada.
- Defina allowlist de hosts externos, guarda estática e guarda de runtime para interceptações internas (quando Playwright é usado); destino indeterminado é proibido. Teste as guardas com controles positivos e negativos. Registre limites: não são sandbox nem cobrem todo canal de rede.
- Preserve trace, screenshot, logs redigidos e resultado por cenário; vídeo opcional. Encerre somente recursos da execução, em sucesso, falha e interrupção; confirme cleanup. Não remova arquivos ou locks de processos cuja terminação não foi confirmada.

## 6. CI e GitHub Actions

Construa jobs com nomes estáveis e únicos. Em full-stack, `frontend / CI`, `backend / CI`, `e2e / regressão integrada`. Para projetos com outra estrutura, adapte nomes e sincronize ruleset. Frontend/backend em paralelo quando possível; E2E depende das validações necessárias. Por padrão, exija sucesso de todos os jobs predecessores; se optar por diagnosticar E2E após falha de lint, mantenha lint bloqueante em seu job e documente o predicado de readiness.

- `pull_request` e `workflow_dispatch`; defina política de `push` na branch padrão conforme necessidade. O baseline não repete CI após merges, mas um push excepcional precisa de verificação. Configure cancelamento de execuções superadas por PR, timeouts e permissões mínimas (leitura de conteúdo no CI). Desabilite persistência de credenciais do checkout quando desnecessária.
- Instale uma vez por job/diretório (`npm ci`, `uv sync --locked`). Cache de downloads por lockfile, não resultados que ignoram mudanças transitivas no grafo. Não reintroduza filtros de caminho ou testes parciais em gates sem comprovação e decisão explícita. Evite cache persistente de ESLint/Vitest quando não há chave de invalidação completa.
- Suíte E2E completa em workflow manual e agendado, se houver capacidade. Publique artefatos com retenção, sem segredos. Relatórios opcionais podem falhar sem impedir merge; não mascaram gates obrigatórios. Comentário de PR informativo deve ser idempotente e usar apenas dados de relatório tratados como não confiáveis, nunca executar código do PR em contexto privilegiado.
- Use actions hospedadas ou runners locais conforme infraestrutura, sem escolher JARVIS por padrão. Runners persistentes só para código confiável; isole jobs privilegiados em outra máquina/VM, não apenas por label. Não exponha tokens de escrita a PRs. Para projetos públicos/contribuições não confiáveis, prefira runners efêmeros isolados. Docker socket concede acesso poderoso ao host.
- Para WSL2, verifique Docker, integração da distro, dependências do browser, caminho Linux nativo e `DOCKER_CONFIG` por execução; não habilite sudo irrestrito. Use names/paths exclusivos por job; cleanup sempre e diagnóstico de órfãos sem apagar outros recursos.

## 7. Pre-push e testes afetados

Se houver hook, preserve e integre sem sobrescrever. Use Husky para stack npm ou mecanismo nativo equivalente. A instalação deve funcionar no ambiente de dev e ser dispensável no CI/produção. Verifique que o hook realmente existe, está versionado/instalado e dispara o script; ter Husky no package.json não comprova isso.

Para o perfil avançado, leia atualizações do stdin do pre-push, valide os SHAs enviados (inclusive múltiplas refs), crie worktrees descartáveis por SHA, instale dependências bloqueadas e rode os controles. Nunca teste somente o checkout sujo. Se autofix opcional em worktree gerar mudanças, bloqueie push e apresente patch revisável sem alterar o commit enviado/checkout original. Não faça amend, commit ou push automaticamente.

Use Vitest affected e pytest-testmon apenas localmente, com fallback integral em caso de diff incerto, alteração de config/deps/fixtures/contrato compartilhado, mapa incompleto ou seleção vazia não justificada. Serialize recursos compartilhados de teste e invalide cache por entradas relevantes. Remova worktrees somente após confirmar terminação dos processos; registre falhas. CI integral permanece a autoridade.

## 8. SonarQube e métricas

Adote jscpd quando apropriado, começando com `minTokens=50`, `minLines=5`, `maxSize=1mb`, similaridade 0,85 como baseline ajustável; separe linguagens, exclua dependências, artefatos e gerados. Interprete clones/código morto como evidência de revisão, não autorização para remover código. Nenhum limiar bloqueante por padrão.

Para SonarQube local, use projeto/DB/volumes exclusivos, loopback, configuração `.env.quality.example` sem segredos e `.env.quality` ignorado. Token por variável de ambiente; não envie dados de um projeto privado a serviço remoto sem autorização. Não apague volumes sem autorização. Configure fontes/testes/exclusões e caminhos LCOV/XML de acordo com a árvore real.

Valide cobertura por manifesto versionado: SHA-256 do relatório, tamanho, SHA do commit, resultado de testes, fingerprints determinísticos (caminhos relativos ordenados + conteúdo) de fontes e entradas de teste/config/lockfiles. Compare antes/depois da geração; recuse relatórios ausentes, parciais, adulterados, legados ou desatualizados. Valide estrutura, paths e escopo do relatório, antes e depois do scan. Exceção diagnóstica de stale deve ser explícita, marcada, sem substituir baseline confiável.

Proteja projeto Sonar principal: só atualizar da branch padrão limpa e `HEAD` igual à referência remota recém-verificada. Outras branches usam projeto de desenvolvimento separado. Falha de fetch/verificação bloqueia publicação no principal. Não confunda identidade do SHA com validade da cobertura.

## 9. Governança de PR e proteção de branch

Após checks aparecerem em PR de teste, proponha ruleset da branch padrão: PR obrigatório, checks reais por nome, branch atualizada, threads resolvidas, bloquear force push e exclusão. Configure aprovações nativas conforme equipe; baseline real exige zero aprovações, portanto labels não são proteção equivalente. Só altere ruleset/admin quando autorizado e com acesso; se indisponível, entregue instruções e classifique como pendência. Valide o ruleset ativo por API/UI, não por docs.

Perfil avançado opcional: `review:pending`, `review:approved`, `review:changes-requested` baseadas no SHA atual e última revisão formal de cada revisor autorizado. Changes requested prevalece; dismissal e novos commits reavaliam. Preserve demais labels. Reconciliar idempotentemente em eventos e agenda; issues ligadas podem transitar `waiting-implementation` → `implemented` (significa PR disponível, não merge). Nunca interpretar label como autorização de merge.

Automação privilegiada deve executar somente código confiável da branch padrão, conferir associações e head pela API e não consumir artifacts executáveis do PR. Atualização automática de branch é opt-in administrativo, mesma origem, PR aberto/não draft, aprovado, atrás do target, mergeável, com `expected_head_sha`, token restrito e rechecagem; nunca resolve conflito, faz force-push ou merge por conta própria. Preserve aprovação após merge da base apenas se árvore de merge limpo e ancestralidade forem verificadas; falha volta a pending. Não modifique revisão nativa.

Gates de prioridade opcionais são informativos e não bloqueiam validações: snapshot sem espera se pool de controle e workers compartilham runners; espera limitada apenas em pools realmente disjuntos. Não declare reordenação de jobs já enfileirados.

## 10. Otimização experimental

Meça baseline (idealmente 3 execuções frias e 3 quentes comparáveis, mesmo runner/configuração), tempo de parede, duração por job e tempo até falha. Use modo sombra para seleção por impacto: SHA e merge-base verificados, diff NUL com ambos os lados de renames, mapa conservador, fallback integral diante de incerteza. Compare todos os checks, incluindo omitidos, indisponíveis e fallbacks; status agregado igual não comprova equivalência de testes. Não converta shadow em gate até evidência reproduzível de detecção de regressões e aprovação explícita.

## 11. Implementação incremental e aceite

Ordem padrão: inventário/baseline → manifests e scripts → lint/tipos/testes/build → ambiente integrado e cobertura → CI integral → ruleset → métricas/Sonar → pre-push avançado → revisão/otimização opcionais. Agrupe em PRs coesos, com testes de regressão e rollback; no modo journey prefira uma entrega operacional completa, decomposta internamente, sem impor PR por etapa; não adicione funcionalidade de produto incidental. Atualize `AGENTS.md` de forma aditiva com convenções pertinentes; preserve idioma de UI, contratos e convenções do alvo. Não renomeie APIs ou banco em massa para copiar o padrão inglês do MTG Values.

Antes de concluir, execute controles e cenários negativos da checklist. Emita relatório com SHA, arquivos alterados, comandos e resultados reais, gates obrigatórios versus informativos, regras administrativas verificadas ou pendentes, riscos/rollback e próximos passos. Use status `passou`, `falhou`, `não executado` e `não aplicável` com justificativa. Não invente resultados, credenciais, runners, deploys ou instalação global da skill.
