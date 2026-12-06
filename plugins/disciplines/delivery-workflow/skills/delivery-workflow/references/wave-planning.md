# Planejamento de ondas e continuidade

## Registro de execução

Antes de lançar atividades, registre: identificador da entrega, repositório, target, SHA-base, item e reserva quando vinculados, autorização de publicação, atividades e suas dependências, recursos exclusivos e gates. Use o mecanismo persistente da chamadora em fluxos GitHub; não crie uma segunda fila. Para execução avulsa, use registro durável acessível quando disponível; sem exclusão mútua comprovada, não coordene múltiplos orquestradores.

| Campo por atividade | Exemplo sintético |
|---|---|
| ID / origem | A / issue #101 |
| Aceite | Novo contrato validado por testes positivos e negativos |
| Depende de | Nenhuma |
| Escrita exclusiva | Schema e fixtures |
| Recursos | Banco descartável exclusivo |
| Base / head | SHA confirmado / SHA após commit |
| Estado | planned, running, ready, blocked, integrated |
| Evidência | Gates, PR, commit, logs redigidos |

Os estados de atividade não substituem os estados oficiais da fila GitHub. Registre transições, motivos e efeitos confirmados antes de avançar. Não marque integrated até confirmação do alvo.

## Exemplo de DAG

- Onda 1: A (contrato compartilhado), B (documentação independente).
- Onda 2: C (backend, depende de A), D (frontend, depende de A). Só paralelize após confirmar que não disputam arquivos gerados, lockfiles, banco ou outros recursos de escrita.
- Onda 3: E (E2E integrado, depende de C e D).

Se A falhar, B pode continuar, mas C, D e E ficam bloqueadas. Se C alterar o contrato de A, replano D e E; não preserve evidência obsoleta. Integre de forma serializada, revalidando cada candidato contra a base atual. Quando PRs dependentes precisam aguardar aprovação/merge, registre espera; não faça polling indefinido.

## Retomada

Após interrupção, reconcilie reserva, worktree, estado Git, HEAD, target remoto, PRs e checks. Se o efeito de uma publicação for desconhecido, confirme se ocorreu antes de tentar novamente. Não tome uma reserva alheia por idade. Preserve trabalho parcial e artefatos úteis; encerre apenas recursos próprios e confirmados.
