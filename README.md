# mathbreder-plugins

Marketplace modular de plugins para agentes de IA, inspirado no [Han](https://github.com/TheBushidoCollective/han).

## Plugins

| Plugin | Categoria | Skills |
|---|---|---|
| [github-workflow](plugins/tools/github-workflow) | Tools | github-issue-to-pr, github-pr-review, github-pr-review-fix, git-worktree-manager |
| [project-quality-devops](plugins/disciplines/project-quality-devops) | Disciplines | project-quality-devops |
| [3d-printing](plugins/specialized/3d-printing) | Specialized | 23 skills de modelagem, segmentação, reparo de malhas, 3MF, fatiamento e custos (candidato experimental) |
| [delivery-workflow](plugins/disciplines/delivery-workflow) | Disciplines | Orquestração de entregas |
| [ender-3-v3-ke](plugins/specialized/ender-3-v3-ke) | Specialized | Hardware, firmware, manutenção, nivelamento, materiais e Orca |
| [instagram-studio](plugins/specialized/instagram-studio) | Specialized | Estratégia editorial e produção |

## Site de descoberta

Gere o catálogo web estático com `python -B scripts/build_marketplace_site.py --output site-dist` após instalar as dependências de validação. Consulte [build, preview e publicação](docs/marketplace-site.md). O workflow Marketplace Pages prepara a publicação automática pela main; a [configuração inicial](docs/marketplace-site.md) requer acesso administrativo. Site publicado: [mathbreder-plugins](https://mathbreder.github.io/agent-skills/).

## Instalação

### Codex

Clone este repositório e abra-o em um cliente Codex compatível com marketplaces locais. O catálogo está em `.agents/plugins/marketplace.json`. Selecione mathbreder-plugins e instale os plugins desejados. Para instalar em outro workspace, copie os plugins e adapte os caminhos relativos do catálogo, preservando entradas existentes. Consulte [a documentação](https://developers.openai.com/plugins/build/plugins). A instalação e descoberta precisam ser verificadas no cliente.

### Claude Code

O identificador de instalação é `mathbreder-plugins` (também usado pelo catálogo Codex); a marca é `mathbreder-plugins`. O campo de identificação exige letras minúsculas, números e hífens, sem pontos ou barras. O repositório e a URL do GitHub Pages permanecem inalterados. `agent-skills` é reservado pela Anthropic, inclusive para catálogos locais. Se uma instalação anterior de `breder-dev-skills` existir, preserve configurações e dados antes de migrar para o novo identificador; não remova automaticamente o catálogo antigo.

```text
/plugin marketplace add mathbreder/agent-skills
/plugin install github-workflow@mathbreder-plugins
/plugin install project-quality-devops@mathbreder-plugins
/plugin install 3d-printing@mathbreder-plugins
/plugin install delivery-workflow@mathbreder-plugins
/plugin install ender-3-v3-ke@mathbreder-plugins
/plugin install instagram-studio@mathbreder-plugins
```

A compatibilidade de execução depende das ferramentas e permissões do cliente; a instalação ainda precisa de smoke test real. O plugin `3d-printing` está disponível como candidato experimental (`0.3.0`), sem garantia de compatibilidade real com Blender/Orca/Bambu ou montagem física. Para testá-lo também em uma sessão do Claude Code a partir de um checkout atualizado, execute `claude --plugin-dir ./plugins/specialized/3d-printing`.

## Organização

Cada plugin é autocontido, com manifestos por cliente, skills, referências e recursos opcionais. Categorias podem crescer sob `plugins/`. Não publique plugins incompletos no catálogo. Mantenha nomes estáveis e versões independentes. Os fluxos GitHub compartilham fila e worktrees; qualidade é independente em auditorias avulsas e reutiliza a reserva do workflow quando vinculada a issues/PRs.

## Criar novos plugins

Use o gerador multiplataforma (Python 3.10+):

```bash
python scripts/create_plugin.py --name example-plugin --category tools --description "Example plugin"
```

Ele cria um plugin candidato com manifestos, metadados de publicação, README, changelog e skill de exemplo, sem registrá-lo automaticamente. Consulte o [guia de desenvolvimento](docs/plugin-development.md) para componentes opcionais, validação e publicação.

## Geração dos catálogos

Os catálogos são arquivos gerados. A fonte de publicação é `marketplace/config.json` (cabeçalhos) e `plugins/<categoria>/<nome>/marketplace.json` (status, descrição, categoria e opções por cliente). Nome e caminho são derivados do diretório. Somente status `published` é publicado. Plugins em `development` são validados em memória, mas não entram no catálogo. Diretórios não gerenciados ficam de fora; plugins com manifestos ou version.json precisam de metadados e ao menos um cliente declarado. Os manifestos dos clientes precisam concordar com os metadados. Plugins de cliente único são permitidos; referências entre plugins são verificadas por cliente.

```bash
python -m pip install -r scripts/requirements-validation.txt
python -B scripts/generate_marketplace.py
python -B scripts/generate_marketplace.py --check
```

O modo `--check` não escreve arquivos e falha se qualquer catálogo divergir byte a byte. A geração valida os dois resultados antes de escrever e substitui apenas arquivos alterados, em UTF-8/LF. Templates e a estrutura legada não são descobertos. Opções específicas do cliente ficam em `clients.codex` e `clients.claude`; não podem substituir nome, caminho, categoria ou descrição compartilhados. Consulte o guia de desenvolvimento antes de publicar.

## Versionamento por plugin

Cada plugin possui `version.json` como fonte de versão SemVer e status de release, e `CHANGELOG.md` próprio. As versões dos manifestos são sincronizadas com:

```bash
python -B scripts/sync_plugin_versions.py --plugin github-workflow
python -B scripts/sync_plugin_versions.py --check
```

Consulte a [política de versionamento e releases](docs/plugin-versioning.md). A validação não publica releases; tags e releases exigem autorização explícita.

## Migração — snapshot legado congelado

Consulte o [plano de migração e retirada](docs/legacy-migration.md) antes de trocar de instalação. Não há remoção automática; o snapshot permanece até aceite real e autorização do mantenedor.

A estrutura original permanece na raiz temporariamente para instalações legadas; não instale simultaneamente as cópias antigas e novas. O caminho da fila local e o schema Supabase não mudam. As cópias legadas são um snapshot de compatibilidade, não uma segunda fonte de desenvolvimento; futuras alterações devem ocorrer em `plugins/`. Não há migração automática de configurações ou credenciais. O plugin legado `breder-github-workflow` passa a se chamar `github-workflow` no marketplace; desabilite a instalação antiga e habilite a nova. O caminho de estado `breder-github-workflow/queue.json` no Git dir comum é preservado deliberadamente para não perder filas existentes.

## Validação

`python -m unittest discover -s plugins/tools/github-workflow/skills/git-worktree-manager/tests -v`

### Manifestos e catálogos

Requer Python 3.10+ e a dependência de validação. Execute da raiz do repositório:

```bash
python -m pip install -r scripts/requirements-validation.txt
python -B scripts/sync_plugin_versions.py --check
python -B scripts/generate_marketplace.py --check
python -B scripts/validate_marketplace.py
python -B -m unittest discover -s tests -p 'test_marketplace*.py' -v
```

Os seis checks **Validate manifests and catalogs (SO, Python)** (workflow Marketplace validation), em Windows, Linux e macOS com Python 3.10 e 3.13, rodam em PRs e execução manual; push/dispatch da main executa a mesma suíte reutilizável como requisito para o deploy. O workflow independente Workflow lint verifica a sintaxe de todos os workflows com actionlint. Falhas retornam código não zero, com arquivo ou campo identificado; não executa scripts de plugins nem usa credenciais de serviços. A proteção obrigatória da branch deve ser configurada por administrador, se autorizada.

O validador aplica o contrato local atual: fontes locais sob `plugins/`, nomes únicos, versões SemVer, coerência entre os dois catálogos e manifestos, entrypoints `SKILL.md` com frontmatter YAML e caminhos declarados de componentes suportados. Referências em links Markdown relativos e caminhos em código inline com prefixos `references/`, `scripts/`, `evals/`, `integrations/`, `skills/` ou `../` devem existir dentro do plugin. Para dependências explícitas entre plugins publicados, use `nome-do-plugin:caminho/relativo` com esses prefixos (ex.: `github-workflow:references/queue-policy.md`). Não verifica URLs externas, comandos executáveis em configurações, semântica completa dos schemas dos clientes ou instalação real. Consulte a [matriz de compatibilidade](docs/compatibility.md) para escopo, exceções e execução local. A estrutura legada não faz parte do catálogo validado.

Para testar instalações reais em clientes isolados, consulte [client smoke tests](docs/client-smoke.md). A execução manual exige versões explícitas; a validação estrutural não comprova descoberta de skills.

Consulte [avaliações comportamentais das skills](docs/behavioral-evals.md) para cenários reproduzíveis, avaliação de ações e coleta independente de evidências. Testes sintéticos do avaliador não comprovam desempenho real dos agentes.

O [planejamento de releases por plugin](docs/release-planning.md) verifica versão, changelog, SHA, CI e conflitos de tags, mantendo a publicação manual e explicitamente autorizada.

## Licenciamento e contribuições

A licença selecionada pelo mantenedor é **[Apache 2.0](LICENSE)** (SPDX: Apache-2.0) para o material original sobre o qual os licenciantes têm autoridade. Consulte o [escopo](LICENSE-SCOPE.md), a [decisão de licenciamento](docs/licensing.md), o [inventário de procedência](docs/third-party-provenance.md) e a [política de contribuições](CONTRIBUTING.md). Direitos históricos e permissões de terceiros ainda exigem confirmação; esta escolha não altera as licenças externas.
