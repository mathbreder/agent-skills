# Checklist de revisão por risco

Aplique somente áreas relevantes. Não transforme todo item em finding. Confirme a relação com o diff e a consequência.

| Área | Perguntas de verificação |
|---|---|
| Escopo e aceite | Cada critério foi implementado? A descrição promete mais que o código? Existe mudança sem relação? Issues suspeitas foram comprovadas antes de declarar encerramento? |
| Correção | Caminhos vazios, nulos, limites, arredondamento, erros, estados inválidos, transições e retries preservam invariantes? |
| Segurança | Autenticação/autorização no servidor, isolamento por usuário/tenant, validação, injeção, XSS, CSRF, SSRF, caminhos de arquivos, uploads, segredos, PII e logs. A UI não substitui autorização no backend. |
| Dados e concorrência | Transação completa? Lock permanece até gravação? TOCTOU? Fingerprint cobre todos insumos relevantes? Idempotência, rollback, recuperação, consistência de cache, concorrência entre workers, auditoria durável e ator correto? |
| Backend/API | Contratos de request/response, códigos HTTP, paginação, serialização, filtros, compatibilidade de clientes, migrations, constraints, dados existentes, alterações irreversíveis. |
| Frontend/UI | Estado de loading/empty/error/success, feedback, concorrência de requisições, respostas obsoletas, hooks e dependências, refs durante render, deep links, navegação, foco, teclado, contraste e viewport. |
| UX e i18n | A tela demonstra o resultado real? Ação destrutiva confirmada? Estados e termos semanticamente corretos em todos idiomas afetados, não apenas chaves presentes? |
| Performance | Queries N+1, operações sem limite, índices, renderizações/requisições repetidas, memória e recursos não liberados; identificar cardinalidade realista. |
| Testes | Asserts exercitam comportamento e não implementação superficial? Testes falhariam antes da correção? Dados independentes, negativos, race/rollback, persistência, permissões e edge cases. Evitar testes redundantes e falsos positivos. |
| E2E | Estado visível além de request/response; dados reais quando prometidos; seed sintético consistente; multi-spec/worker; fixture test-scoped, teardown em finally, request-only sem página desnecessária, gravação e anexação de artefatos, redação de segredos. |
| CI/CD | HEAD correto, jobs obrigatórios, skips, gating, permissões de token, eventos, checkout confiável, código de PR não confiável, dependências e caches; não mascarar erro nem executar código privilegiado de fork. |
| Operação | Falhas parciais, crash, retries, cleanup, lock/stuck job, auditoria de sucesso somente após sucesso real, observabilidade e recuperação. |
| Documentação | Requisitos, defaults, configuração, labels, workflow e comportamento real concordam? Instruções são executáveis e não contraditórias? |
| Backlog e follow-ups | A situação já está coberta por issue aberta? A pesquisa considerou sinônimos, componentes, comentários e aceite? Se uma nova issue é necessária, as relacionadas foram vinculadas com justificativa de correção conjunta ou dependência? |
| Manutenção | Complexidade necessária, funções e contratos claros, duplicação que causa divergência concreta, compatibilidade e mudanças desnecessárias. |

## Verificação de teste particularmente importante

- Teste de paginação: verificar conteúdo/intervalo visível da segunda página, não apenas o offset enviado; retorno à primeira se relevante.
- Teste de busca: verificar presença dos resultados esperados e ausência dos não correspondentes.
- Teste de duplicação: conteúdo, quantidades e independência, não só ID novo.
- Teste de auditoria: evento, ator, campos, valores anterior/final, persistência e resultado real de sucesso/falha.
- Teste de corrida: controle de ordem dos eventos e transações, não apenas execução sequencial que nunca exercita a janela.
- Teste de fixtures e hooks: comportamento em múltiplos arquivos no mesmo worker, falha antes de fechamento, contextos automáticos/manuais e request-only.
- Teste de erro após rollback: consultar dados novamente numa sessão apropriada para comprovar persistência; estado em memória não basta.

## Decisão e encaminhamento

- P3 isolado: issue aberta com cobertura confirmada antes de APPROVE; apenas referências no parecer.
- REQUEST_CHANGES: incluir todos os P3 acionáveis do PR junto dos bloqueios, sem criar issues para transferi-los.
- CI falha: identificar HEAD/run/job/step e causa; código/configuração exige correção; ambiente exclusivamente comprovado permite aprovação técnica sem liberar merge; causa desconhecida exige evidência, não aprovação por presunção.
