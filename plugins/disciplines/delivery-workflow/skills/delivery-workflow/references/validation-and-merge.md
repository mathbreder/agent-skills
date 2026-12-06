# Gate de validação e merge

## Gate por worktree

1. `git status` limpo, exceto as alterações da atividade.
2. Sincronize com a principal: `git merge main`. Se houver conflito, resolva e valide de novo.
3. Rode, nesta ordem, os comandos do projeto (typecheck, testes, build, empacotamento). Registre código de saída e últimas linhas.
4. Se algum falhar, a atividade não é mesclada. Volte ao subagente ou corrija.

## Integração na principal

1. `git switch main` na raiz do projeto.
2. `git merge --no-ff <branch> -m "<mensagem descritiva>"`.
3. Rode o gate outra vez na principal.
4. `git push origin main`.
5. `git worktree remove <caminho>` e `git branch -d <branch>`.

Se o gate na principal falhar depois do merge, corrija em nova branch e mescle de novo. Não reescreva o histórico da principal.

## Registro

Registre, na issue ou no relatório, o hash da mesclagem, a data e os códigos de saída. Sem essa evidência, não diga que a validação passou.
