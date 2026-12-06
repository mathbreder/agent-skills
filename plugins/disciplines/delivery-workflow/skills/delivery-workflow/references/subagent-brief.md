# Brief de atividade

Preencha antes de delegar; não envie segredos, dados pessoais ou acesso de produção.

```text
Entrega / atividade: <ID>
Objetivo e aceite verificável:
Issue/PR de origem (se existir):
Target, SHA-base confirmado e dependências satisfeitas:
Reserva da chamadora (referência não secreta, se vinculada):
Worktree exclusiva, branch e ambiente:
Arquivos/contratos permitidos:
Arquivos/contratos proibidos:
Recursos exclusivos (banco, portas, dados, artefatos):
Mudanças que exigem decisão do orquestrador:
Comandos de validação, diretório e gates obrigatórios:
Evidência esperada e condições de bloqueio:
Regras de commit do projeto:
```

O agente implementa apenas o escopo recebido. Se descobrir dependência, contrato compartilhado ou arquivo fora do escopo, registra bloqueio e pede replano; não contorna a restrição. Não faz push, merge, fechamento de issues, alteração de reservas alheias ou remoção de worktrees de terceiros. Não altera gates, defaults ou políticas para obter sucesso artificial. Faça stage explícito e revise o diff; não inclua dados locais, credenciais ou artefatos descartáveis. Use trailers de commit somente quando exigidos e verdadeiros.

## Relatório de retorno

- Estado (ready ou blocked), SHA-base e SHA-head real.
- Arquivos alterados, comportamento implementado/preservado, critérios de aceite e evidência.
- Comandos executados, exit codes, versão/ambiente, resultado, evidência redigida e controles não executados.
- Riscos, mudanças de contrato, dependências novas, decisões e trabalho não verificado.
- Estado da worktree e recursos criados que precisam ser preservados/limpos.

O relatório orienta a revisão; não substitui a verificação do orquestrador.
