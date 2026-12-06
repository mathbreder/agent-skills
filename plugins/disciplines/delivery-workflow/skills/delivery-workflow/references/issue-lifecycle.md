# Ciclo de vida das issues

## Rótulos sugeridos

| Rótulo | Quando usar |
|---|---|
| `implementacao-pendente` | Código ainda não foi mesclado |
| `validacao-manual-pendente` | Código pronto, falta teste em ambiente real |
| `bloqueio` | Depende de outra issue, de decisão ou de recurso externo |
| `decisao-necessaria` | Depende de aprovação do responsável |
| `v1` / `v2` | Escopo de versão |

Use rótulos existentes do repositório quando já cobrirem o caso. Crie novos apenas se a taxonomia precisar.

## Dependências

- Escreva dependências com números reais de issues. Evite siglas ambíguas sem número.
- Separe dependência de implementação (bloqueia código) de dependência de validação manual (bloqueia só o fechamento).
- Atualize o corpo da issue quando a dependência mudar; não deixe texto obsoleto apontando para trabalho já substituído.

## Fechamento

Feche uma issue somente quando:

1. Todos os critérios de aceite estão atendidos e verificados; ou
2. O escopo foi reduzido por decisão registrada, com justificativa no comentário de fechamento.

Código mesclado, sozinho, não basta. Épicos fecham depois que as filhas fecharem.

## Divisão de atividades grandes

Divida uma issue grande quando ela não couber em uma worktree com validação completa. Cada parte deve ter critérios próprios, dependências explícitas e, se possível, poder ser mesclada sem as outras.

## Comentários

Ao concluir uma atividade, comente com: hash da mesclagem, o que foi entregue, o que ficou pendente e o que não foi verificado.
