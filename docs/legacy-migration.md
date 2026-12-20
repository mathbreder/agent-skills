# Migração e descontinuação do plugin legado

## Inventário e situação atual

O snapshot raiz `breder-github-workflow` 1.4.0 está congelado, não é fonte de novos desenvolvimentos e permanece disponível para compatibilidade. O [inventário versionado](../marketplace/legacy-inventory.json) registra 17 arquivos legados com destinos nos plugins canônicos, e os três pontos de entrada antigos. Alguns destinos evoluíram; igualdade de nomes não significa paridade de comportamento. Os dois SQLs de integração Supabase são idênticos no baseline 7b90d872. O changelog, histórico Git e documentos de licença devem permanecer disponíveis.

| Instalação anterior | Destino |
|---|---|
| github-issue-to-pr, github-pr-review, github-pr-review-fix, git-worktree-manager | github-workflow |
| project-quality-devops (embutida) | project-quality-devops (independente) |
| marketplace.example.json / catálogo local breder-local | catálogo mathbreder-plugins |
| plugin.json e .codex-plugin/plugin.json raiz | manifestos dos plugins canônicos |
| references/ e integrations/supabase/ raiz | recursos em plugins/tools/github-workflow/ |

Não há inventário de instalações efetivamente ativas em computadores de usuários; os pontos acima são caminhos suportados pelo código, não uma lista de clientes observados.

## Etapas propostas, sem prazo de remoção automático

1. **Aviso e congelamento:** a partir da integração deste PR, novos desenvolvimentos apenas em plugins/. Preserve o snapshot e a identidade antiga.
2. **Janela de migração:** proposta de pelo menos 30 dias após anúncio efetivo aos usuários; manter snapshot e suporte de migração durante esse período. O prazo não autoriza remoção. Registre instalações conhecidas, responsáveis e bloqueios, sem credenciais ou dados de fila.
3. **Aceite real:** executar a migração em perfis descartáveis Codex e Claude Code nas plataformas anunciadas; confirmar descoberta e instalação (#30), continuidade de fila local e central e comportamento em jornadas (#31). Registrar versão, SHA, ambiente, testes e limitações. A janela deve ser estendida se houver bloqueios ou usuários não migrados.
4. **Retirada:** somente após autorização explícita do mantenedor, aceite e revisão de dependências. Abrir PR separado para remover os pontos de entrada e arquivos enumerados, nunca os catálogos ativos, histórico, licença, fila, SQL canônico ou configurações privadas. Não apagar tags ou reescrever histórico. Nenhuma retirada é implementada neste PR.

## Pré-verificação somente leitura

Em um checkout confiável do marketplace:

```text
python -B scripts/check_legacy_migration.py
python -B scripts/check_legacy_migration.py --repo CAMINHO_DO_REPOSITORIO_DE_TRABALHO
```

O primeiro comando verifica o inventário, manifestos, destinos e igualdade dos SQLs. O segundo resolve o Git dir comum do repositório informado, também a partir de uma worktree, e verifica a presença da fila sem abrir seu conteúdo. O relatório contém caminho local; mantenha-o privado. Não consulta clientes, arquivos de configuração, MCP ou Supabase e não determina se o backend central está ativo. Ausência de arquivo local não significa ausência de fila central. Não cria, copia, renomeia ou restaura dados.

## Procedimento de migração

- Coordene todos os agentes e suspenda novas reservas; finalize ou preserve trabalhos em andamento e reconcilie PRs, tokens, revisões e efeitos remotos. Não tome reservas pela idade. Se central estiver ativo e indisponível, interrompa novas reservas, sem fallback concorrente.
- Identifique a instalação e catálogo antigos no cliente, versão e caminho do pacote; preserve uma referência ao checkout/versão antiga e o mecanismo de reativação. Faça backup privado apropriado ao cliente e ao backend, com agentes coordenados; não exporte segredos para logs, Git ou worktrees. Não sobrescreva estado com backup antigo durante operação concorrente.
- Preserve o arquivo `breder-github-workflow/queue.json` sob o Git dir comum (não sob o diretório do plugin). Não renomeie a pasta pelo novo nome. Clones independentes têm Git dirs diferentes; não copie a fila para criar concorrência. Preserve outros fluxos, estado waiting, in_progress, histórico e condições de retorno.
- Para Supabase, mantenha o mesmo projeto ref privado, identidade canônica do repositório, schema `breder_queue`, configuração autenticada e funções de reserva/finalização. Não reaplique schema.sql, não crie outro projeto, não limpe tabelas nem rotacione credenciais por causa da mudança de nome. O SQL é o mesmo; o modo journey possui regras de elegibilidade que exigem atualização coordenada. Consulte a [política canônica](../plugins/tools/github-workflow/references/queue-policy.md) e a [integração](../plugins/tools/github-workflow/integrations/supabase/README.md).
- Desabilite o plugin legado antes de habilitar os dois novos. Para Codex, use o gerenciador de plugins do cliente compatível, catálogo `.agents/plugins/marketplace.json` e os dois IDs canônicos. Não presuma que o cliente suporta a mesma CLI em todas as versões. Para Claude Code, depois de registrar o marketplace com `/plugin marketplace add mathbreder/agent-skills`, instale `/plugin install github-workflow@mathbreder-plugins` e `/plugin install project-quality-devops@mathbreder-plugins`. Não remova automaticamente o catálogo antigo, especialmente se houver outros plugins nele. A identidade da instalação não é a chave da fila.
- Em contexto novo, confira que as cinco skills esperadas são descobertas uma única vez, que as referências apontam para os novos pacotes e que a skill de qualidade reutiliza a reserva do fluxo chamador, sem criar fila fictícia. Confirme o mesmo estado e backend pela reconciliação normal; teste primeiramente fixtures não produtivas. Retome trabalho apenas após conferir que não há agentes duplicados ou perda de reservas. Não habilite journey com agentes antigos ainda concorrendo.

## Rollback e aceite

Se a descoberta, configuração ou continuidade falhar, pare novas reservas, preserve os registros e efeitos remotos, desabilite as instalações novas e reative a antiga somente após confirmar que não há concorrência e que ela interpreta o estado atual. Se houver estado de jornadas incompatível com o cliente antigo, mantenha o bloqueio e reconcilie sob supervisão; não force downgrade. Não restaure um backup por cima de reservas novas, não reverta SQL e não mova a fila. O rollback de código é um PR/revert revisado, não uma exclusão de dados.

A suíte offline verifica inventário e igualdade dos SQLs, Git clone/worktree real com fila sintética, inspeção sem criar estado, rejeição de tipos/links inseguros e preservação de uma configuração fictícia durante troca simulada de perfil. Não instala clientes, não acessa Supabase, não testa concorrência transacional real e não comprova preservação de credenciais em clientes reais. Para aceite, execute e registre casos com ambos os clientes e backend local/central em ambiente descartável, incluindo itens reservados, PRs aguardando revisão, migração interrompida, indisponibilidade central, rollback e troca coordenada de agentes. Compare estado, histórico e configurações sem expor valores privados. O mantenedor deve aprovar a retirada separadamente.
