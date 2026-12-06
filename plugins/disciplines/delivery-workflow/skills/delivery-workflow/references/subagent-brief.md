# Brief de subagente

Modelo para delegar uma atividade de implementação. Preencha todos os campos antes de lançar o subagente.

```text
Objetivo: <uma frase>
Issue de origem: #<número> (<título>)
Worktree: <raiz>/.ai/worktrees/<nome>, branch <tipo>/<slug>, criada a partir de main

Arquivos permitidos:
- <caminho>

Arquivos proibidos (pertencem a outra atividade ou a contrato compartilhado):
- <caminho>

Não altere: pesos, limiares, políticas de segurança, regras de bloqueio, configurações padrão
(a menos que a issue aprove explicitamente; nesse caso, exija benchmark antes e depois).

Validação obrigatória, dentro da worktree, todos com código 0:
- <comando de typecheck>
- <comando de testes>
- <comando de build>
- <comando de empacotamento, se existir>

Regras:
- Não faça push, merge nem remoção de worktree.
- Não faça stage de arquivos ignorados, temporários ou locais.
- Não adicione comentários de código novos sem justificativa; explique decisões no relatório.
- Commit com os trailers exigidos pelo ambiente.

Relatório (curto):
- Hash do commit e lista de arquivos alterados.
- Comportamento novo e comportamento preservado.
- Código de saída e últimas linhas de cada validação.
- O que não foi verificado e por quê.
```
