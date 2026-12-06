# Gate de validação e integração

## 1. Contrato do gate

Identifique comandos e checks efetivamente exigidos pelas instruções e CI do projeto. Para cada controle, registre comando, diretório, ambiente/versões, SHA e base, resultado, exit code quando houver, duração e evidência redigida. Classifique como passed, failed, pending, not-run, not-applicable ou unknown; justifique ausência ou não aplicabilidade. Um gate obrigatório deve passar; não substitua falha por skip ou ausência de evidência. Checks informativos não são bloqueantes salvo política do projeto.

| Controle | Exigência |
|---|---|
| Lint e análise estática | Conforme stack e política |
| Tipos | Quando aplicável |
| Testes unitários e integração | Suíte exigida, com regressões relevantes |
| Build e empacotamento | Artefatos aplicáveis |
| E2E, smoke e segurança | Quando exigidos pelo risco ou política |
| Revisão e CI remoto | Checks e aprovações exigidos no candidato exato |

Use dados sintéticos, dependências confiáveis e ambientes separados; preserve locks, logs e artefatos úteis sem segredos. Não use comandos que ocultam códigos de saída, hooks desabilitados ou autofix silencioso. Inspecione alterações produzidas pelos gates. Se houver falha, classifique causa e registre a menor ação de recuperação; não afirme que indisponibilidade ambiental prova aprovação.

## 2. Preparar o candidato

1. Confirme remote, branch alvo e SHA remoto real, HEAD da atividade, reserva válida, árvore limpa e escopo do diff. Não use referências locais obsoletas.
2. Atualize o candidato contra a base atual conforme política (merge/rebase permitido). Resolva conflitos na worktree própria, revise o diff e execute os gates novamente no SHA resultante.
3. Valide a combinação com o target, não apenas a branch de feature. Quando houver merge queue ou check sobre merge sintético, confirme sua associação ao head/base; não trate CI de outro commit como prova.
4. Antes de publicar ou integrar, releia base/head/reserva e confirme autorização. Se mudaram, reconcilie e revalide. Coordene um único integrador por target; se não puder garantir exclusão mútua, não integre em paralelo.

## 3. Escolher caminho

**PR protegido ou política de revisão:** publique apenas a branch/PR autorizado, respeite checks, reviewers, regras de proteção, merge queue e estratégia configurada. Não aprove o próprio PR nem substitua revisão independente. Use mecanismo com expected head quando disponível; deixe integração ao servidor se ele controla os gates. Não faça merge enquanto pendente ou desconhecido um gate obrigatório.

**Integração Git local explicitamente autorizada:** somente quando o projeto permite integração direta. Em worktree de integração própria, parta do target confirmado e construa o merge com a estratégia permitida (por exemplo, git merge --no-ff BRANCH para preservar um commit de merge). Execute os gates no commit de integração exato; publique somente esse commit mediante atualização fast-forward, sem força e sem bypass. Se o target remoto mudou, pare e reconstrua/revalide. Não modifique o checkout original.

## 4. Recuperação e limpeza

- Falha antes de merge: não integre; preserve branch e evidência.
- Conflito ou falha após merge local, antes de publicar: não faça push. Preserve o candidato isolado; corrija e revalide ou descarte apenas a worktree própria quando comprovadamente seguro. Não altere o checkout principal do usuário.
- Falha após merge remoto: confirme o estado remoto e impacto, registre incidente/follow-up; use correção ou revert por fluxo autorizado. Não reescreva histórico compartilhado.
- Resposta ambígua de push/merge: consulte o remoto antes de repetir. Não confunda ancestralidade com aceite; squash/rebase exigem evidência do PR e commit integrado.
- Limpeza: confirme que o trabalho foi publicado/integrado ou explicitamente preservado, inspecione arquivos rastreados, não rastreados e ignorados relevantes; saia da worktree e use git worktree remove sem força. Se recusar, preserve e reporte. Delete somente branch local própria comprovadamente integrada e sem trabalho exclusivo, respeitando a estratégia de merge. Nunca force exclusão nem apague branches remotas automaticamente.

Registre SHA integrado, resultado remoto, checks pós-integração quando exigidos e estado de limpeza. Se a etapa não foi executada, diga isso.
