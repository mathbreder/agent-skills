# Ciclo de vida de issues

Use a política e taxonomia do repositório. O estado operacional da fila não é o estado da issue. Em GitHub, reutilize o fluxo e a reserva do github-workflow; GitHub é a fonte de verdade dos efeitos remotos.

## Estados e rótulos

Mapeie conceitos para labels existentes, quando autorizadas: implementação pendente, validação manual pendente, bloqueado, decisão necessária e versão. Não crie taxonomia alternativa nem altere labels de revisão para esconder pendências. Se faltar permissão, relate sem simular atualização.

## Dependências e divisão

- Identifique dependências por issue real e tipo (implementação, validação, decisão ou recurso externo). Use vínculo nativo quando disponível; não invente números ou relações.
- Detecte ciclos. Um bloqueio de validação pode impedir fechamento sem impedir implementação; um gate obrigatório pode impedir merge/release.
- Divida atividades grandes em partes com aceite próprio, contratos claros, risco manejável e integração verificável. Preserve a rastreabilidade da issue principal e subissues; não duplique execução ou feche filhas não atendidas.

## Aceite e fechamento

- Antes de propor fechamento, mantenha matriz de critérios com evidência observada, estado e pendências. Merge não prova aceite.
- Quando o aceite exigir validação manual ainda não executada, use referência não fechante no PR (por exemplo, Refs #101) em vez de Closes/Fixes/Resolves, inclusive em mensagens de commit que possam disparar fechamento automático. Verifique vínculos existentes e não remova vínculos alheios sem autorização.
- Alteração de escopo exige aprovação registrada e justificativa; todos os critérios remanescentes continuam exigindo evidência. Não transforme escopo reduzido em dispensa automática de aceite.
- Feche somente quando critérios aplicáveis, incluindo validação manual obrigatória, estiverem verificados e o fechamento autorizado. Épicos exigem filhos concluídos ou explicitamente retirados do escopo por decisão autorizada, mais aceite integrado.
- Registre PR/SHA integrado, evidência, pendências e próxima ação; confirme atualização remota antes de registrar efeitos na fila.
