---
name: github-issue-to-pr
description: Seleciona issues abertas do GitHub por prioridade, status de draft, tipo, evidência e antiguidade; agrupa issues tecnicamente relacionadas, implementa e testa a solução em uma Git worktree isolada, abre um pull request e remove com segurança a worktree e a branch local. Use quando o usuário pedir para trabalhar na próxima issue, corrigir bugs do backlog, implementar melhorias ou continuar o desenvolvimento orientado por issues.
---

# GitHub Issue to PR

## Objetivo

Executar um ciclo completo de desenvolvimento orientado por issues, desde a seleção da próxima tarefa até a abertura de um pull request revisável e a limpeza do ambiente local. Trabalhar de forma autônoma dentro do escopo autorizado, sem fazer merge do PR.

## 0. Fila persistente obrigatória

Carregue `../../references/queue-policy.md` a partir da pasta desta skill instalada. O protocolo é obrigatório e prevalece sobre instruções antigas de seleção, retry e encerramento que possam gerar repetição. Restaure e reconcilie a fila do repositório antes de selecionar, preserve as filas irmãs, mantenha a ordem original entre itens pendentes acionáveis, reserve o item e grave cada transição. Não repita itens processados, aguardando ou bloqueados sem mudança material comprovada ou solicitação explícita de reavaliação. Use gerenciador persistente confirmado ou registro local no Git dir comum; se não houver, inclua em **cada mensagem ao usuário** o bloco de continuidade com todos os IDs elegíveis restantes, estados, fingerprints, motivos e próximo item. Se ainda não consultou a fila, informe estado desconhecido. Nunca simule persistência ou fila vazia.

Após abrir e verificar o PR, registre a issue principal e todas as efetivamente cobertas como aguardando PR, com seu número e URL. Não selecione novamente essas issues enquanto o PR estiver aberto. Issues meramente relacionadas não saem da fila. Se um candidato for bloqueado, registre e avance ao próximo pendente acionável.

## Modo de entrega por projeto

Leia [journey-delivery.md](../../references/journey-delivery.md). Por padrão, mantenha issue mode. Com `delivery.mode: journey` em instruções confiáveis, selecione uma jornada funcional como principal, agrupe membros coesos e diferencie dependências internas e externas. As regras específicas abaixo complementam as seções 2–6: dependências internas verificadas não exigem merges intermediários. Preserve prioridade, aceite, autorizações e gates.

## 1. Preparar o ambiente

- Identifique o repositório Git atual, o remoto correto e a branch padrão do GitHub. Respeite uma branch-base explicitamente indicada pelo usuário ou pelas regras do projeto.
- Leia `AGENTS.md`, `CONTRIBUTING.md`, documentação e instruções locais aplicáveis; verifique as convenções de branches, commits, testes e PRs.
- Verifique acesso ao GitHub e permissões necessárias (`gh auth status`, quando disponível). Use `git` e `gh` ou ferramentas equivalentes com acesso real ao repositório.
- Inspecione `git status --short`, `git worktree list` e PRs abertos. Preserve alterações, branches e worktrees preexistentes; não faça stash, checkout ou reset no ambiente de trabalho do usuário.
- Atualize as referências remotas com `git fetch <remote>`. Use a referência remota atualizada da branch-base para iniciar o trabalho.
- Se não houver repositório identificável, acesso de escrita ou ambiente de execução Git necessário, informe o bloqueio; não simule a execução.

## 2. Selecionar a issue principal

### 2.1. Levantar as candidatas

- Consulte todas as issues abertas do repositório, com paginação completa. Exemplo: `gh api --paginate 'repos/OWNER/REPO/issues?state=open&per_page=100'`. Exclua objetos com `pull_request`.
- Obtenha número, título, labels, responsáveis, corpo, comentários relevantes, dependências e vínculos com PRs conforme necessário.
- Não selecione issues fechadas, explicitamente bloqueadas, com dependência impeditiva, já em implementação ativa por outra pessoa ou cobertas por PR aberto. Uma atribuição isolada não implica necessariamente trabalho ativo; confirme pelos sinais disponíveis.
- Trate draft como status identificado nas labels ou explicitamente indicado pela issue ou pela convenção do repositório. Issues comuns do GitHub não têm um campo nativo universal de draft. Não confunda draft de issue com draft de PR.

### 2.2. Ordenação determinística

Aplique os critérios em ordem lexicográfica crescente: compare o próximo critério apenas quando houver empate no anterior. Não use soma de pesos.

| Ordem | Critério | Preferência (da maior à menor) |
|---|---|---|
| 1 | Prioridade | `priority:high` → `priority:medium` → `priority:low` → ausente/desconhecida |
| 2 | Maturidade | Não draft → draft |
| 3 | Tipo | `type:bug` → `type:enhancement` → `type:feature` → `type:investigation` → ausente/desconhecido |
| 4 | Evidência | `evidence:confirmed` → `evidence:proposal` → `evidence:suspected` → ausente/desconhecida |
| 5 | Antiguidade | Menor número da issue (`#number`) primeiro |

- Normalize maiúsculas/minúsculas e espaços em torno de `:` para a comparação, sem alterar labels no GitHub. Reconheça aliases apenas quando documentados pelo projeto.
- Se uma issue possuir múltiplas labels conflitantes da mesma categoria, use a de maior precedência para ordenar e registre o conflito no relatório; não altere labels automaticamente.
- A prioridade é soberana. Uma issue high precede uma medium, mesmo quando a high é draft. O menor número desempata issues da mesma faixa nos demais critérios, evitando tornar tipo, maturidade e evidência inoperantes.
- Issues draft ou sem classificação permanecem elegíveis como fallback, desde que estejam suficientemente especificadas e não estejam bloqueadas.
- Escolha a primeira candidata pendente acionável da fila reconciliada. Se ela não for executável, registre o bloqueio e condição de retorno e avance para a próxima. Se nenhuma for executável, encerre com a fila de espera/bloqueios, sem criar branch ou PR desnecessários.

## 3. Encontrar e agrupar issues relacionadas

- Leia integralmente a issue principal, seus critérios de aceite, comentários relevantes e referências.
- Busque issues abertas relacionadas por palavras-chave, componentes, arquivos, rotas, funções, sintomas, causa raiz, dependências e links. Verifique o código quando necessário para confirmar a relação.
- Agrupe apenas issues que compartilhem a mesma causa raiz, alteração funcional, dependência direta ou que possam ser resolvidas de forma coesa pelo mesmo conjunto de mudanças e testes.
- A mesma label, prioridade ou módulo, por si só, não justifica agrupamento.
- Issues relacionadas podem ter prioridade diferente da principal. Não inclua trabalho ativo de terceiros, requisitos incompatíveis, escopo independente ou refatorações oportunistas.
- Diferencie issues que serão efetivamente resolvidas de referências úteis ou descobertas que exigem tratamento separado.
- Mantenha um registro da issue principal, issues agrupadas, justificativa do agrupamento e critérios de aceite individuais. Se não houver relação suficiente, trabalhe somente na principal.

### Entrega vertical (somente journey)

Registre principal, membros, DAG, contratos, escopos de escrita, complexidade e aceite integrado. Reconcilie e reserve todos antes de implementar; se qualquer claim falhar, não execute grupo parcial. Uma branch integradora e um PR por jornada; atividades internas podem usar commits/worktrees isoladas, sem PR por camada. Use delivery-workflow quando disponível; caso contrário, execute o DAG com isolamento ou sequencialmente. Não absorva PRs existentes sem coordenação. Testes focados durante implementação e gates completos no candidato integrado; PR contém matriz de aceite por issue e E2E pertinente. Apenas itens aceitos recebem referências de fechamento.

## 4. Criar branch e worktree isoladas

- Use a convenção de nomes do projeto; na ausência dela, adote `fix/issue-<number>-<slug>` para bugs, `enhancement/issue-<number>-<slug>` para melhorias, `feat/issue-<number>-<slug>` para features e `investigation/issue-<number>-<slug>` para investigações.
- Escolha um diretório exclusivo em `<raiz-principal>/.ai/worktrees/<nome>` (por exemplo `issue-101`), nunca em diretório irmão ou outra worktree. Garanta que `/.ai/worktrees/` esteja no `.gitignore` raiz e seja efetivo; deixe o script acrescentar a regra ausente sem fazer stage/commit no ambiente original. Se faltar no checkout de entrega, inclua somente essa regra no `.gitignore` do PR. Verifique se caminho, branch local e branch remota não colidem. Se colidirem, escolha um sufixo exclusivo; não sobrescreva trabalho existente.
- Crie uma nova branch a partir da referência remota atualizada, em uma nova worktree.

Carregue a skill irmã `git-worktree-manager` antes de criar a worktree. Use seu script `github-workflow:skills/git-worktree-manager/scripts/worktree.py`, resolvendo o caminho absoluto a partir da pasta da skill instalada (não do repositório do usuário). Exemplo em shell POSIX, com variáveis reais:

```bash
WORKTREE="$REPO_DIR/.ai/worktrees/issue-<numero>-<sufixo>" # REPO_DIR = raiz principal; substitua os marcadores
python "$WORKTREE_SCRIPT" create --repo "$REPO_DIR" --path "$WORKTREE" --ref "$REMOTE/$BASE_BRANCH" --branch "$BRANCH" --mode copy
```

- Interprete o relatório JSON. Reutilize dependências somente quando compatíveis; valide com o gerenciador e testes do projeto. Se houver incompatibilidade ou ausência, instale apenas no ambiente isolado usando os caches existentes. Não faça instalações sobre symlinks compartilhados. Não copie segredos ou ambientes virtuais.
- Antes da limpeza, considere as regras de `git-worktree-manager`: inspecione também arquivos ignorados e confirme que são descartáveis; não force a remoção. Preserve alterações desconhecidas.


- Execute as etapas de implementação, testes e commit dentro da nova worktree (por exemplo, `git -C "$WORKTREE" ...`). Confirme o caminho e a branch antes de editar.
- Não reutilize uma worktree existente nem altere a branch da worktree original.

## 5. Investigar e implementar

- Entenda o comportamento atual, o esperado e os critérios de aceite. Procure a causa raiz antes de editar.
- Para bugs, reproduza o defeito quando viável e crie um teste de regressão que falhe antes da correção. Para enhancements e features, cubra os novos comportamentos e casos-limite.
- Para evidência suspeita, valide a hipótese. Não implemente uma correção baseada apenas em suposição nem alegue confirmação sem evidência.
- Para investigações, produza o resultado solicitado pela issue (diagnóstico, evidências, testes de reprodução ou documentação), implementando uma correção apenas quando justificada e compatível com o escopo. Se não houver mudança legítima para enviar, registre a conclusão e não crie commit ou PR vazio; limpe o ambiente seguro e considere a próxima candidata.
- Faça a menor mudança coerente que satisfaça os critérios de aceite das issues agrupadas. Preserve compatibilidade, segurança, estilo e arquitetura do projeto.
- Não introduza dependências desnecessárias, alterações cosméticas sem relação, credenciais ou dados privados. Não desabilite testes, linters ou proteções para obter sucesso artificial.
- Se descobrir novos problemas fora do escopo, registre-os como pendências no relatório, sem expandir silenciosamente o trabalho.

## 6. Validar e revisar

- Execute os testes relacionados, os testes de regressão e, quando viável, a suíte completa, lint, análise de tipos e build, conforme o projeto.
- Revise o diff contra a branch-base, execute `git diff --check` e examine os arquivos alterados. Confirme que não há segredos, arquivos gerados indevidos ou mudanças sem relação.
- Verifique individualmente os critérios de aceite de cada issue. Distinga testes aprovados, falhas, testes pulados e verificações não executadas.
- Corrija falhas causadas pela implementação antes de publicar. Não apresente como aprovado um teste que não foi executado.
- Se uma falha relevante, requisito indefinido ou limitação de ambiente impedir uma entrega segura, informe o bloqueio. Não abra PR pronto para revisão como se o problema estivesse resolvido. Preserve trabalho útil que ainda não foi publicado; só abra PR draft quando solicitado ou quando a política do projeto autorizar explicitamente.

## 7. Commit, push e pull request

- Prepare apenas os arquivos pertencentes ao escopo. Use commits claros e siga a convenção do projeto. Referencie a issue principal e as agrupadas pertinentes.
- Confira o estado da branch e o diff final. Envie a branch explicitamente ao remoto correto, sem force push.

```bash
git push -u "$REMOTE" "$BRANCH"
gh pr create --repo "$REPO" --base "$BASE_BRANCH" --head "$BRANCH" \
  --title "$PR_TITLE" --body-file "$PR_BODY_FILE"
```

- Abra um único PR por grupo coeso, como pronto para revisão por padrão, salvo regras diferentes do repositório. Respeite templates e exigências locais.
- Inclua no PR: contexto e causa raiz, alterações, issues relacionadas, critérios de aceite, testes executados e resultados, riscos, limitações e passos de validação manual quando pertinentes.
- Use `Closes #123` / `Fixes #123` somente para issues integralmente resolvidas e quando o PR tiver como destino a branch padrão (condição para fechamento automático pelo GitHub). Use `Refs #123` para issues parcialmente tratadas ou apenas relacionadas; em outra branch-base, explicite que o fechamento automático não está garantido.
- Não feche manualmente as issues, não faça merge e não exclua a branch remota. A branch remota precisa permanecer disponível para revisão do PR.
- Confirme que o PR existe, aponta para a branch-base correta e contém o commit publicado. Registre número, URL, estado e hash do commit. Confira o estado dos checks disponíveis sem alegar aprovação de CI pendente.

## 8. Remover a worktree e a branch local

Execute a limpeza após confirmar a abertura do PR e o push do último commit. Para uma execução sem alterações legítimas, limpe apenas após comprovar que não há trabalho a preservar.

1. Confirme que a worktree e a branch foram criadas por esta execução e que a worktree está limpa (`git -C "$WORKTREE" status --porcelain`).
2. Para uma entrega publicada, confirme que a referência remota contém o commit local mais recente (preferencialmente confira a igualdade entre `git rev-parse HEAD` na worktree e o SHA retornado por `git ls-remote --heads "$REMOTE" "refs/heads/$BRANCH"`).
3. Saia da worktree de trabalho e execute a remoção a partir de outro diretório pertencente ao repositório.

```bash
git worktree remove "$WORKTREE"
git branch -d "$BRANCH"
```

4. Se `git branch -d` recusar a exclusão porque a branch não foi mesclada, use `git branch -D "$BRANCH"` **somente** se o PR estiver confirmado, a worktree tiver sido removida e o commit local final for idêntico ao commit da branch remota já publicado. Nunca force a remoção de uma worktree suja.
5. Confirme a ausência da worktree e da branch local com `git worktree list` e `git branch --list "$BRANCH"`. Preserve a branch remota e o ambiente original.
6. Se push, criação do PR ou verificação remota falhar, não apague trabalho ainda não publicado ou recuperável com segurança. Informe o caminho da worktree, branch, commit e ações necessárias. Não execute limpeza indiscriminada ou `git worktree prune` global.

## 9. Relatório final

Responda de maneira objetiva, com dados reais e links quando disponíveis:

```markdown
## Resultado
- Repositório: ...
- Issue principal: #... — ...
- Seleção: prioridade / draft / tipo / evidência / número
- Issues agrupadas: ... (justificativa)
- Issues relacionadas não incluídas: ... (motivo, se pertinente)
- Correção implementada: ...
- Testes: ... (aprovados, falhas, pulados, não executados)
- Pull request: #... — URL
- CI: ...
- Branch remota: ... (preservada)
- Branch local: removida / preservada (motivo)
- Worktree: removida / preservada (motivo)
- Limitações, bloqueios e decisões relevantes: ...
```

## Limites de execução

- Por padrão, processe uma issue principal e suas relacionadas por execução. Continue para outro grupo somente se o usuário pedir execução contínua ou múltiplos PRs, ou se uma candidata for descartada sem entrega legítima.
- Não confunda seleção de issue com autorização para expandir escopo, alterar permissões, modificar configurações do repositório ou realizar deploy.
- Não use `git reset --hard`, `git clean -fd`, force push, exclusão de branch remota, merge automático ou remoção forçada de worktree.
- Não invente comandos executados, resultados de testes, commits, links, permissões ou estados do GitHub.
