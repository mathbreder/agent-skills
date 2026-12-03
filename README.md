# Agent Skills

Marketplace modular de plugins para agentes de IA, inspirado no [Han](https://github.com/TheBushidoCollective/han).

## Plugins

| Plugin | Categoria | Skills |
|---|---|---|
| [github-workflow](plugins/tools/github-workflow) | Tools | github-issue-to-pr, github-pr-review, github-pr-review-fix, git-worktree-manager |
| [project-quality-devops](plugins/disciplines/project-quality-devops) | Disciplines | project-quality-devops |

## Instalação

### Codex

Clone este repositório e abra-o em um cliente Codex compatível com marketplaces locais. O catálogo está em `.agents/plugins/marketplace.json`. Selecione Agent Skills e instale os plugins desejados. Para instalar em outro workspace, copie os plugins e adapte os caminhos relativos do catálogo, preservando entradas existentes. Consulte [a documentação](https://developers.openai.com/plugins/build/plugins). A instalação e descoberta precisam ser verificadas no cliente.

### Claude Code

```text
/plugin marketplace add mathbreder/agent-skills
/plugin install github-workflow@agent-skills
/plugin install project-quality-devops@agent-skills
```

A compatibilidade de execução depende das ferramentas e permissões do cliente; a instalação ainda precisa de smoke test real.

## Organização

Cada plugin é autocontido, com manifestos por cliente, skills, referências e recursos opcionais. Categorias podem crescer sob `plugins/`. Não publique plugins incompletos no catálogo. Mantenha nomes estáveis e versões independentes. Os fluxos GitHub compartilham fila e worktrees; qualidade é independente em auditorias avulsas e reutiliza a reserva do workflow quando vinculada a issues/PRs.

## Migração

A estrutura original permanece na raiz temporariamente para instalações legadas; não instale simultaneamente as cópias antigas e novas. O caminho da fila local e o schema Supabase não mudam. As cópias legadas são um snapshot de compatibilidade, não uma segunda fonte de desenvolvimento; futuras alterações devem ocorrer em `plugins/`. Não há migração automática de configurações ou credenciais. O plugin legado `breder-github-workflow` passa a se chamar `github-workflow` no marketplace; desabilite a instalação antiga e habilite a nova. O caminho de estado `breder-github-workflow/queue.json` no Git dir comum é preservado deliberadamente para não perder filas existentes.

## Validação

`python -m unittest discover -s plugins/tools/github-workflow/skills/git-worktree-manager/tests -v`

`python scripts/validate_marketplace.py`
