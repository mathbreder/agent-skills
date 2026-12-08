# GitHub Workflow

Consulte [version.json](version.json) e [CHANGELOG.md](CHANGELOG.md) para a versão e o histórico do plugin.

Plugin local para Codex. Quatro skills, sem MCP adicional, hooks automáticos, servidor ou segredos embutidos. Os fluxos GitHub precisam de Git, autenticação e ferramenta GitHub CLI (`gh`) ou conector equivalente; os fluxos com worktree precisam de Python 3.10+ e acesso ao sistema de arquivos local. Execute somente em repositórios confiáveis.

## Requisitos

- Git e autenticação GitHub, via gh ou conector equivalente.
- Python 3.10+ e acesso ao sistema de arquivos local para worktrees.
- Supabase é opcional; exige configuração privada e validação antes de ativar.
- Repositórios confiáveis; instalação e execução nos clientes ainda requerem verificação real.

## Instalação (Windows, Linux ou macOS)

Consulte o [marketplace Agent Skills](../../../README.md) para instalar o plugin `github-workflow` em Codex ou Claude Code. No Codex, quando necessário, habilite `[plugins."github-workflow@agent-skills"]` com `enabled = true` no arquivo de configuração do repositório confiável. Não substitua outras configurações.

Na instalação manual em outro workspace, copie esta pasta para `<repo>/plugins/github-workflow` e adapte a entrada do catálogo local ao novo caminho. Para instalação pessoal, adapte o catálogo em `~/.agents/plugins/marketplace.json` ao caminho real. Confirme a descoberta das skills no cliente.

Ao migrar do plugin legado, desabilite a instalação antiga antes de habilitar a nova. Preserve o arquivo de fila existente no Git dir comum e a configuração privada do Supabase. O identificador de instalação muda; o caminho de estado `breder-github-workflow/queue.json` não muda.

## Skills

| Skill | Objetivo |
|---|---|
| github-issue-to-pr | Selecionar e agrupar issues, implementar, validar e abrir PR. |
| github-pr-review | Revisar PR e re-review, priorizar PRs sem checks pendentes, publicar findings, reutilizar/vincular issues existentes. |
| github-pr-review-fix | Selecionar o menor PR aberto com review:changes-requested e corrigir na branch do próprio PR. |
| git-worktree-manager | Criar worktree isolada e reaproveitar dependências; usada pelas demais quando precisam de checkout local. |

Exemplos: `Use github-issue-to-pr para implementar a próxima issue.` / `Use github-pr-review para revisar o PR #101.` / `Use github-pr-review-fix para corrigir o próximo PR.` / `Use git-worktree-manager para preparar uma worktree a partir de origin/main.`

O script `skills/git-worktree-manager/scripts/worktree.py` é a implementação executável da preparação, não um workflow automático de GitHub. Copia `node_modules` compatíveis por padrão. Symlink exige autorização explícita e é somente para operações comprovadamente de leitura. Para Python, Gradle, Maven e outros, orienta o uso de caches do gerenciador sem compartilhar ambientes de build. Não instala pacotes automaticamente nem altera o código da árvore original; se a regra de ignore estiver ausente, acrescenta `/.ai/worktrees/` ao `.gitignore` da raiz principal, sem stage/commit. O script não verifica a atualidade de refs remotas, a autenticidade da origem de dependências ou a adequação de ABI: o agente deve fazer essas verificações.

Exemplo PowerShell, executado na raiz do repositório após fetch:

```powershell
python .\plugins\github-workflow\skills\git-worktree-manager\scripts\worktree.py create --repo . --path ".ai/worktrees/issue-101" --ref origin/main --branch fix/issue-101 --mode copy
```

Validação local: `python -m unittest discover -s skills/git-worktree-manager/tests -v` a partir da raiz do plugin. Dezoito testes executados em Linux, com repositórios descartáveis; não há validação real em Windows, instalações de pacotes reais, Codex ou GitHub. Não foi medido ganho de desempenho. Symlink em Windows pode exigir configuração/permissão adicional.

## Qualidade e DevOps

Disponível como plugin separado `project-quality-devops` no marketplace. Para operações vinculadas a issues/PRs, mantenha a reserva deste plugin.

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


## Journey delivery (optional)

See [journey policy](references/journey-delivery.md) for opt-in, grouping, reservations and review. Default issue mode is unchanged. Candidate policy; behavioral validation pending.

## License

[Apache-2.0](LICENSE) for original material within the [license scope](LICENSE-SCOPE.md). Third-party terms and unresolved rights remain subject to their own review.
