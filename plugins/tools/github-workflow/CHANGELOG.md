# Changelog — GitHub Workflow

## Unreleased

- Sem alterações registradas.

## [1.5.0] - candidate

- Optional journey delivery, internal DAG, grouped claims, one PR and risk-based optional followups.
- Existing issue mode and SQL schema preserved; behavioral/client validation pending.

## [1.4.0] - candidate

- Migração do plugin legado `breder-github-workflow` para `github-workflow` no marketplace (PR #3).
- Preservadas as quatro skills de workflow, o protocolo de filas, o caminho legado da fila e os contratos SQL do Supabase.
- A skill `project-quality-devops`, introduzida no pacote legado 1.4.0, passou para plugin independente. Seu histórico completo permanece no [changelog legado](../../../CHANGELOG.md) e no [changelog do plugin](../../disciplines/project-quality-devops/CHANGELOG.md).
- Versão herdada do manifesto anterior; instalação nos clientes e avaliações comportamentais ainda não verificadas. Nenhuma release criada por esta migração.

## [1.3.1] - historical

- Todas as worktrees novas ficam em `.ai/worktrees/<nome>` na raiz principal.
- Regra `/.ai/worktrees/` obrigatória no `.gitignore`, com inclusão não destrutiva e verificação de ignore efetivo.
- Rejeição de destinos externos/aninhados, links e caminhos rastreados; 18 testes locais aprovados.

## [1.3.0] - candidate

- Na época: implantação e testes pendentes; não implica confirmação de deploy.

- Backend PostgreSQL/Supabase opcional compartilhado pelas quatro skills.
- Reservas transacionais por repositório/item, controle de revisão, histórico, agrupamento e proteção contra repetição.
- Schema privado, smoke SQL e instruções para ativação e recuperação segura.


## [1.2.1] - historical

- P3 isolados são encaminhados a issues abertas antes de aprovação limpa; com bloqueios, integram o REQUEST_CHANGES.
- Diagnóstico obrigatório de CI: falha de código exige correção; falha exclusivamente ambiental comprovada permite aprovação técnica sem ignorar checks de merge.
- Fila distingue recuperação ambiental de nova falha de código após aprovação.

## [1.2.0] - historical

- Protocolo de filas persistentes compartilhado pelas quatro skills, com reconciliação, histórico e reserva por repositório/fluxo.
- Fallback obrigatório em cada mensagem visível quando não houver persistência confirmada.
- Issues cobertas por PR e PRs já revisados/corrigidos não são repetidos no mesmo contexto; bloqueios individuais ficam registrados e liberam o avanço da fila.
- Retorno condicionado a mudanças materiais ou reavaliação explícita; worktrees vinculadas à execução sem apagar a fila na limpeza.

## [1.1.0] - historical

- Prioriza PRs elegíveis sem checks pendentes no HEAD atual.
- Preserva a exceção para CI condicionado à aprovação.
- Usa o menor número como desempate em cada grupo e distingue falhas concluídas de pendências e estado desconhecido.

## [1.0.0] - historical

- Quatro skills e gerenciador de worktrees com reaproveitamento de dependências.
