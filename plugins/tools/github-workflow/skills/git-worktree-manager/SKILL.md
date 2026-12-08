---
name: git-worktree-manager
description: Cria worktrees Git isoladas para issues, correções e revisões de PRs, reaproveitando node_modules compatíveis por cópia ou symlink explícito e orientando o uso dos caches de Python, Gradle, Maven e outros gerenciadores. Use ao preparar um ambiente de desenvolvimento separado, evitar reinstalações desnecessárias ou quando outra skill do plugin precisar de uma worktree.
---

# Git Worktree Manager

## 0. Fila persistente obrigatória

Carregue `../../references/queue-policy.md` a partir da pasta desta skill instalada. O protocolo é obrigatório e prevalece sobre instruções antigas de seleção, retry e encerramento que possam gerar repetição. Restaure e reconcilie a fila do repositório antes de selecionar, preserve as filas irmãs, mantenha a ordem original entre itens pendentes acionáveis, reserve o item e grave cada transição. Não repita itens processados, aguardando ou bloqueados sem mudança material comprovada ou solicitação explícita de reavaliação. Use gerenciador persistente confirmado ou registro local no Git dir comum; se não houver, inclua em **cada mensagem ao usuário** o bloco de continuidade com todos os IDs elegíveis restantes, estados, fingerprints, motivos e próximo item. Se ainda não consultou a fila, informe estado desconhecido. Nunca simule persistência ou fila vazia.

Esta skill mantém a fila de worktrees vinculada às filas de issues e PRs da skill chamadora. Restaure o registro e a reserva antes de criar; anote criação, SHA, caminho, branch, reutilização de dependências, bloqueios e limpeza. Não selecione um novo PR/issue por conta própria, não crie outra worktree para a mesma operação em andamento e não marque o PR/issue como concluído só por criar ou remover a worktree. Se invocada isoladamente, preserve as filas conhecidas e registre somente o trabalho de infraestrutura solicitado.

## Worktrees de jornada

No [modo journey](../../references/journey-delivery.md), vincule worktree integradora e worktrees internas à mesma reserva de grupo; registre jornada, atividade, base/HEAD, escopo de escrita e responsável. Nenhuma atividade adquire reserva própria duplicada. Um coordenador integra commits e publica o PR; não compartilhe recursos graváveis nem limpe antes de comprovar preservação dos commits. Sem exclusão verificável, execute sequencialmente.

## 1. Preparar e criar

- Identifique o repositório, a worktree confiável que contém dependências já instaladas, a referência atualizada e o destino exclusivo dentro de `.ai/worktrees/` na raiz da worktree principal do clone (nunca dentro de outra worktree vinculada). Leia AGENTS.md e a política de execução. Não execute comandos do repositório não confiável sem isolamento e autorização; não use este script como sandbox de segurança.
- Antes da criação, garanta a regra `/.ai/worktrees/` no `.gitignore` da raiz principal. O script acrescenta a regra quando ausente, preserva o conteúdo existente, não faz stage/commit e confirma com `git check-ignore` que o diretório e o destino estão efetivamente ignorados. Se houver arquivos rastreados nesse caminho, symlink/junction, conflito ou regra de negação impeditiva, interrompa e reporte; não remova arquivos do índice automaticamente.
- Use um nome exclusivo de um único componente em `.ai/worktrees/<nome>`, resolvido a partir da raiz principal; caminhos absolutos equivalentes também são aceitos. O script cria os diretórios-pai quando necessário. Mesmo quando chamado de uma worktree vinculada, o destino permanece na raiz principal. Não crie worktrees em diretórios irmãos nem fora da convenção.
- Em implementação/correção, se a regra não existir no checkout do PR, inclua apenas a regra necessária no `.gitignore` da entrega para persistir a convenção no repositório; preserve as demais regras. Nunca faça commit de worktrees. Em review somente leitura, não modifique o código/branch do PR; reporte qualquer ajuste local de `.gitignore` na raiz principal, sem fazer commit.
- Como a worktree está dentro da raiz principal, não execute builds, buscas recursivas ou ferramentas que incluam outras worktrees a partir da raiz; execute dentro da worktree selecionada e respeite as regras de isolamento. Isso não constitui sandbox de segurança.
- Use Python 3.10+ e Git moderno. Localize `scripts/worktree.py` relativamente a este SKILL.md instalado; use caminho absoluto para o script. Em Windows, `py -3` ou `python`; em Linux/macOS, `python3` ou `python`. O script não precisa de pacotes Python externos.
- Faça fetch explícito e valide o SHA remoto antes da criação. Para implementar, escolha branch nova sem colisão local/remota. Para corrigir PR, parta do SHA exato do head e use branch local temporária. Para revisão estática/local de código não confiável, use detached HEAD e `--mode none` em ambiente descartável. Não use dependências de origem não confiável.

Exemplo PowerShell (substitua os caminhos e a referência):

```powershell
python "C:/caminho/da/skill/scripts/worktree.py" create --repo "C:/dev/projeto" --path ".ai/worktrees/issue-101" --ref "origin/main" --branch "fix/issue-101" --mode copy
```

Exemplo para revisão sem reutilização:

```powershell
python "C:/caminho/da/skill/scripts/worktree.py" create --repo "C:/dev/projeto" --path ".ai/worktrees/review-101" --ref "SHA_VALIDADO" --detach --mode none
```

O script cria a worktree a partir de um SHA resolvido, sem checkout na árvore original; retorna JSON com caminho, SHA, branch, caminho do `.gitignore`, indicador `gitignore_added` e resultados por pasta (`copied`, `linked`, `skipped`, `disabled`). Confirme o resultado e preserve o ambiente se ocorrer falha parcial; não repita com força.

## 2. Estratégia de dependências

| Modo | Comportamento |
|---|---|
| `copy` (padrão) | Copia node_modules independentes, inclusive subprojetos com package.json rastreado, somente quando compatíveis. Não usa hardlinks. |
| `symlink` | Link de diretório para a origem. Exige `--allow-shared-write-risk`, além de autorização explícita. Pode falhar no Windows sem permissão. |
| `none` | Apenas cria worktree; não reutiliza pastas. |

A compatibilidade compara hashes dos manifests, lockfiles e configurações relevantes presentes nas duas worktrees, de modo conservador para todo o repositório. Exige lockfile no pacote ou ancestral e que a pasta seja ignorada e não rastreada nos dois lados. Não sobrescreve pastas. Links relativos internos são preservados na cópia; links absolutos/externos, junctions internos e arquivos especiais são recusados. Não copie pastas arbitrárias, `.env`, arquivos de configuração com credenciais, bancos locais, `.git`, builds ou caches de projeto indiscriminadamente. Dependências instaladas podem conter dados privados: inspecione a origem, use apenas instalações confiáveis e não publique conteúdo ignorado.

Igualdade de lockfiles não prova que a instalação anterior esteja atualizada, nem a compatibilidade de ABI, runtime, SO ou arquitetura. Verifique versões de Node, npm/pnpm/yarn/bun, módulos nativos e faça smoke test e checagem do gerenciador antes de usar. Se faltar uma pasta, se houver incompatibilidade ou se a validação falhar, use instalação apropriada ao lockfile somente na worktree isolada; prefira caches do gerenciador. Não faça instalação automática só porque a cópia foi pulada: primeiro determine se o projeto precisa daquela pasta. Não altere lockfiles só para recuperar dependências.

**Symlink é compartilhamento, não isolamento.** Não use em implementações, correções, execução de código não confiável, builds/testes ou ferramentas que possam gravar no diretório. Use somente quando explicitamente autorizado e quando for possível garantir que todas as operações sobre a pasta serão somente leitura. Se precisar gravar, remova apenas o link comprovadamente criado por esta execução (sem seguir seu alvo) e prepare cópia isolada ou instale no destino. Não remova recursivamente um caminho ligado à origem. Se a plataforma não permitir o link, reporte e use cópia somente se autorizado.

### Outros ecossistemas (cache existente, sem cópia automática)

- Python: não copie nem compartilhe `.venv`/`venv`; scripts, shebangs e caminhos internos podem ser absolutos. Crie um ambiente virtual na nova worktree e use cache do pip/uv existente; `uv sync --locked` quando o projeto usa uv e possui lock. Não use o ambiente virtual de outra worktree para escrever ou testar código não confiável.
- Gradle/Maven: deixe os gerenciadores reutilizarem os caches normais (`GRADLE_USER_HOME`, `~/.gradle/caches`, `~/.m2/repository`). Não copie `.gradle` de projeto, `build`, `target` ou daemon. Modo offline somente quando suportado e cache completo; não force downloads se não necessário.
- Go/Rust/.NET: use caches normais do gerenciador (GOMODCACHE, Cargo registry/git, NuGet global packages) conforme configuração confiável; não copie binários de build.
- Yarn PnP, pnpm com junctions/links externos e setups personalizados: prefira instalação a partir de cache/store existente; não reescreva links ou invente compatibilidade. Não compartilhe caches graváveis com execução não confiável.

## 3. Limpeza

- A skill chamadora controla commit, publicação e remoção da branch. O script não publica, não faz fetch, não faz merge e não remove worktree/branch. Remova apenas o filho criado; preserve a pasta `.ai/worktrees/`, o `.gitignore` e outros ambientes.
- Registre o caminho e branch criados e o relatório de dependências. Antes de remover, saia da worktree; confira `git status --porcelain --untracked-files=all`, `git status --short --ignored` e inspecione arquivos ignorados relevantes (não confie somente em status limpo). Preserve qualquer trabalho, dado ou artefato que não seja comprovadamente descartável.
- Para symlink, confira que continua sendo o link criado e que aponta para a origem esperada. Remova o link em si, nunca o alvo. Se for um diretório comum, junction desconhecido ou link alterado, interrompa.
- Remova com `git worktree remove <path>` sem `--force`; caso recuse, investigue e preserve o ambiente. Não execute limpeza global. Depois siga as verificações de publicação da skill chamadora antes de excluir branch local. Nunca exclua branch remota.
- Informe dependências copiadas, vinculadas, ignoradas, motivo dos fallbacks, validação efetiva e estado final da worktree. Não diga que economizou tempo se não mediu.

Consulte `tests/test_worktree.py` para testes do utilitário. Execute `python -m unittest discover -s <pasta-da-skill>/tests -v` em ambiente descartável.
