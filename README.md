# Breder GitHub Workflow — 1.4.0

Plugin local para Codex. Cinco skills, sem MCP adicional, hooks automáticos, servidor ou segredos embutidos. Os fluxos GitHub precisam de Git, autenticação e ferramenta GitHub CLI (`gh`) ou conector equivalente; os fluxos com worktree precisam de Python 3.10+ e acesso ao sistema de arquivos local. Execute somente em repositórios confiáveis.

## Instalação por repositório (Windows, Linux ou macOS)

1. Extraia a pasta `breder-github-workflow` em `<repo>/plugins/`.
2. Crie ou edite `<repo>/.agents/plugins/marketplace.json`. Se já existir, acrescente apenas a entrada de `marketplace.example.json` à lista `plugins` e mantenha as outras configurações. O caminho é relativo à raiz do marketplace do repositório, não à pasta `.agents/plugins/`.
3. Reinicie o cliente desktop do ChatGPT/Codex, abra Plugins, selecione o marketplace Breder Local (ou o nome já existente) e instale o plugin. Em cliente local compatível, confirme a disponibilidade das skills antes de executar. Não substitua configurações existentes.
4. Em `.codex/config.toml` do repositório confiável, se necessário, use `[plugins."breder-github-workflow@breder-local"]` seguido de `enabled = true` (ajuste o nome do marketplace).

Para instalação pessoal, o marketplace fica em `~/.agents/plugins/marketplace.json`; o exemplo pode ser adaptado colocando o plugin em `~/.codex/plugins/breder-github-workflow` e usando `./.codex/plugins/breder-github-workflow` como caminho relativo à raiz pessoal. No Windows, `~` corresponde à pasta do usuário. A instalação na extensão VS Code depende do suporte do cliente instalado; se ele não expuser marketplace local, use Codex desktop/CLI compatível ou instale as cinco skills como pastas irmãs em `.agents/skills/`.

Documentação: https://developers.openai.com/plugins/build/plugins

## Skills

| Skill | Objetivo |
|---|---|
| github-issue-to-pr | Selecionar e agrupar issues, implementar, validar e abrir PR. |
| github-pr-review | Revisar PR e re-review, priorizar PRs sem checks pendentes, publicar findings, reutilizar/vincular issues existentes. |
| github-pr-review-fix | Selecionar o menor PR aberto com review:changes-requested e corrigir na branch do próprio PR. |
| git-worktree-manager | Criar worktree isolada e reaproveitar dependências; usada pelas demais quando precisam de checkout local. |
| project-quality-devops | Auditar e configurar qualidade e DevOps, adaptando o padrão do MTG Values; recomendar eslint-config compartilhado. |

Exemplos: `Use github-issue-to-pr para implementar a próxima issue.` / `Use github-pr-review para revisar o PR #101.` / `Use github-pr-review-fix para corrigir o próximo PR.` / `Use git-worktree-manager para preparar uma worktree a partir de origin/main.`

O script `skills/git-worktree-manager/scripts/worktree.py` é a implementação executável da preparação, não um workflow automático de GitHub. Copia `node_modules` compatíveis por padrão. Symlink exige autorização explícita e é somente para operações comprovadamente de leitura. Para Python, Gradle, Maven e outros, orienta o uso de caches do gerenciador sem compartilhar ambientes de build. Não instala pacotes automaticamente nem altera o código da árvore original; se a regra de ignore estiver ausente, acrescenta `/.ai/worktrees/` ao `.gitignore` da raiz principal, sem stage/commit. O script não verifica a atualidade de refs remotas, a autenticidade da origem de dependências ou a adequação de ABI: o agente deve fazer essas verificações.

Exemplo PowerShell, executado na raiz do repositório após fetch:

```powershell
python .\plugins\breder-github-workflow\skills\git-worktree-manager\scripts\worktree.py create --repo . --path ".ai/worktrees/issue-101" --ref origin/main --branch fix/issue-101 --mode copy
```

Validação local: `python -m unittest discover -s skills/git-worktree-manager/tests -v` a partir da raiz do plugin. Dezoito testes executados em Linux, com repositórios descartáveis; não há validação real em Windows, instalações de pacotes reais, Codex ou GitHub. Não foi medido ganho de desempenho. Symlink em Windows pode exigir configuração/permissão adicional.

## Qualidade e DevOps

A nova skill `project-quality-devops` aplica a referência auditada do MTG Values a outros projetos, com lint, tipos, testes, cobertura, E2E real, CI, proteção de branches, hooks e análise estática. Para JavaScript/TypeScript, o projeto recomendado é [mathbreder/eslint-config](https://github.com/mathbreder/eslint-config) (`@mathbreder/eslint-config`), respeitando versões, presets e compatibilidade do alvo. Consulte [a skill](skills/project-quality-devops/SKILL.md) e [a referência ESLint](skills/project-quality-devops/references/eslint-config.md). Auditorias avulsas não criam fila fictícia; quando a configuração integra uma issue ou PR, a reserva do fluxo chamador é preservada, inclusive Supabase quando ativo. A integração é documental; os cenários comportamentais ainda precisam de execução independente.

Exemplo: `Use project-quality-devops para configurar a qualidade e DevOps deste repositório.`

## Fila automática de revisão (v1.1.0)

Prioridade: PRs sem checks pendentes → PRs aguardando exclusivamente aprovação para iniciar CI → PRs com checks pendentes → estado desconhecido. Dentro de cada grupo, menor número primeiro. Checks concluídos com falha não são pendentes nem significam aprovação. Um PR solicitado explicitamente não é substituído pela fila. A decisão de review e as regras de merge permanecem independentes da ordenação.

## Filas persistentes (v1.2.0)

As skills que selecionam ou executam itens de fila seguem [`references/queue-policy.md`](references/queue-policy.md). O agente restaura a fila por repositório, reconcilia com GitHub, reserva itens e registra transições. Use um gerenciador persistente ou o arquivo `breder-github-workflow/queue.json` no diretório comum do Git, compartilhado entre worktrees do mesmo clone. Sem persistência confirmada, cada mensagem ao usuário inclui as filas conhecidas completas e o próximo item; não reinicia a seleção a cada turno. Não faça commit da fila.

Issues cobertas por PR aberto ficam aguardando; reviews não se repetem no mesmo HEAD/contexto; correções publicadas aguardam novo feedback mesmo se a label `review:changes-requested` permanecer. Bloqueios individuais são registrados e a seleção avança para o próximo acionável. Retorno exige mudança material ou reavaliação explícita. A ordenação original permanece entre itens acionáveis. A skill de worktrees mantém o vínculo com o item, sem marcá-lo como entregue por criar/remover o ambiente.

Na instalação manual das skills em `.agents/skills/`, copie também `references/queue-policy.md` para `.agents/references/`. A persistência é um protocolo executado pelo agente, não um serviço de filas embutido; o executor precisa confirmar que consegue gravar e recuperar o estado. Sem coordenação segura, não execute o mesmo fluxo em paralelo.

## Política de revisão (P3 e CI)

P3 acionáveis isolados devem ser registrados em issues abertas (reaproveitar/complementar antes de criar e vincular relacionadas); a aprovação formal cita apenas os números das issues para esses achados. Havendo P0/P1/P2 ou falha de CI que exige correção de código, todos os P3 acionáveis do PR integram o REQUEST_CHANGES. Diagnostique falhas de CI pelo HEAD, logs e causa: código exige mudança; infraestrutura exclusivamente comprovada permite aprovação técnica quando o restante está aprovado, mantendo checks obrigatórios para merge. Causa desconhecida não equivale a infraestrutura.

## Backend central Supabase

Integração opt-in em [`integrations/supabase/README.md`](integrations/supabase/README.md), com schema SQL privado e funções de reserva/finalização. O projeto deve ser configurado e a validação executada antes de ativar. Nenhum token ou estado de fila deve ser publicado no repositório.

## Local obrigatório das worktrees (v1.3.1)

Todas as worktrees novas ficam em `.ai/worktrees/<nome-exclusivo>` na raiz principal do clone. O `.gitignore` deve conter `/.ai/worktrees/`; o script cria/atualiza o arquivo quando necessário, preserva suas demais regras e verifica o ignore efetivo. Caminhos externos, aninhamento em outra worktree, links/junctions e arquivos rastreados no diretório são recusados. Worktrees antigas não são movidas automaticamente. Em PRs de implementação/correção, persista a regra quando ela faltar no checkout de entrega; em revisão, não faça commit.
