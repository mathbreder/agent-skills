# Changelog

## 1.4.0 (candidato; avaliações comportamentais pendentes)

- Nova skill `project-quality-devops`, baseada em auditoria estática do MTG Values, com checklist e cenários de avaliação.
- `mathbreder/eslint-config` recomendado para JS/TS, com referência de presets, compatibilidade, versões fixadas e validação no consumidor.
- Integração com worktrees e reservas existentes para operações de issue/PR, sem alterar schema de fila ou infraestrutura Supabase.

## 1.3.1

- Todas as worktrees novas ficam em `.ai/worktrees/<nome>` na raiz principal.
- Regra `/.ai/worktrees/` obrigatória no `.gitignore`, com inclusão não destrutiva e verificação de ignore efetivo.
- Rejeição de destinos externos/aninhados, links e caminhos rastreados; 18 testes locais aprovados.

## 1.3.0 (candidato; implantação e testes pendentes)

- Backend PostgreSQL/Supabase opcional compartilhado pelas quatro skills.
- Reservas transacionais por repositório/item, controle de revisão, histórico, agrupamento e proteção contra repetição.
- Schema privado, smoke SQL e instruções para ativação e recuperação segura.


## 1.2.1

- P3 isolados são encaminhados a issues abertas antes de aprovação limpa; com bloqueios, integram o REQUEST_CHANGES.
- Diagnóstico obrigatório de CI: falha de código exige correção; falha exclusivamente ambiental comprovada permite aprovação técnica sem ignorar checks de merge.
- Fila distingue recuperação ambiental de nova falha de código após aprovação.

## 1.2.0

- Protocolo de filas persistentes compartilhado pelas quatro skills, com reconciliação, histórico e reserva por repositório/fluxo.
- Fallback obrigatório em cada mensagem visível quando não houver persistência confirmada.
- Issues cobertas por PR e PRs já revisados/corrigidos não são repetidos no mesmo contexto; bloqueios individuais ficam registrados e liberam o avanço da fila.
- Retorno condicionado a mudanças materiais ou reavaliação explícita; worktrees vinculadas à execução sem apagar a fila na limpeza.

## 1.1.0

- Prioriza PRs elegíveis sem checks pendentes no HEAD atual.
- Preserva a exceção para CI condicionado à aprovação.
- Usa o menor número como desempate em cada grupo e distingue falhas concluídas de pendências e estado desconhecido.

## 1.0.0

- Quatro skills e gerenciador de worktrees com reaproveitamento de dependências.
