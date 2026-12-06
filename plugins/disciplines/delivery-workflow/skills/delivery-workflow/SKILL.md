---
name: delivery-workflow
description: "Disciplina de entrega de software em ondas: subagentes paralelos em worktrees isoladas, gates de validação antes do merge, merge --no-ff, limpeza, controle de issues e separação entre validação de código e validação manual."
---

# Delivery Workflow

Use esta skill quando o trabalho for implementar, validar e integrar mudanças em um repositório Git, principalmente quando há várias issues ou atividades independentes.

## Antes de começar

1. Leia as instruções do projeto alvo (`CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING.md`, README). Comandos e políticas do projeto prevalecem sobre os padrões desta skill.
2. Identifique os comandos de validação do projeto (typecheck, testes, build e empacotamento). Se algum não existir, diga isso no relatório em vez de simular sucesso.
3. Confirme a branch principal e o estado limpo da árvore de trabalho com `git status`.

## Isolamento: worktrees

- Cada atividade de implementação roda em uma worktree própria, dentro de `<raiz-do-projeto>/.ai/worktrees/<nome>`. A pasta `.ai/` deve estar no `.gitignore` do projeto.
- Crie com `git worktree add -b <branch> <caminho> main`. Use `feat/<slug>` para funcionalidades, `fix/<slug>` para correções e `docs/<slug>` para documentação.
- Nunca use `git stash` simples em ambiente compartilhado. Para guardar trabalho, use um commit WIP temporário ou `git stash push -u -m "<tag único>"` seguido de recuperação pelo SHA.
- Remova a worktree e a branch depois da mesclagem: `git worktree remove <caminho>` e `git branch -d <branch>`.

## Ondas e subagentes

1. Separe o trabalho em atividades independentes. Para cada uma, liste os arquivos que ela pode alterar. Duas atividades que tocam o mesmo arquivo ou o mesmo contrato compartilhado não rodam em paralelo.
2. Contratos compartilhados (tipos públicos, formatos de persistência, mensagens entre módulos, catálogos gerados) são alterados em uma etapa sequencial, antes das atividades que dependem deles.
3. Cada subagente recebe um brief com: objetivo, issue de origem, arquivos permitidos, arquivos proibidos, comandos de validação, regras de commit e formato do relatório. Modelo em [references/subagent-brief.md](references/subagent-brief.md).
4. O subagente não faz push, não faz merge e não remove worktrees que não criou.
5. O orquestrador lê o relatório, mas roda as validações de novo antes de mesclar. Relatório não é prova.

## Gate de validação

Antes de mesclar, em cada worktree, todos os comandos aplicáveis devem sair com código 0. Registre o código de saída e as últimas linhas da saída de cada um. Detalhes em [references/validation-and-merge.md](references/validation-and-merge.md).

Depois de mesclar na branch principal, rode o gate outra vez.

## Merge e publicação

1. Sincronize a branch com a principal (`git merge main`) e valide de novo.
2. Na principal: `git merge --no-ff <branch>`, com mensagem descritiva.
3. Valide a principal. Só então `git push origin main`.
4. Nunca use `--force` na principal. Nunca pule hooks (`--no-verify`) sem autorização explícita.
5. Não faça push nem merge sem que o trabalho esteja validado e o usuário tenha pedido a integração.

## Commits

- Adicione ao fim da mensagem os trailers exigidos pelo ambiente do agente. Não invente identidade nem links de sessão.
- Faça stage por caminho explícito. Antes do commit, confira `git status`.
- Nunca faça stage de arquivos ignorados, segredos, pastas temporárias, arquivos de rascunho locais ou logs.

## Issues e backlog

Regras de ciclo de vida, rótulos e critérios de fechamento estão em [references/issue-lifecycle.md](references/issue-lifecycle.md). Resumo:

- Fechar uma issue exige critérios de aceite verificados. Código mesclado, sozinho, não fecha issue.
- Se o escopo for reduzido, registre a mudança e a justificativa no comentário antes de fechar.
- Dependências devem apontar para números reais de issues. Separe dependência de implementação de dependência de validação manual.

## Validação manual

- Smoke tests em ambiente real (aplicativo instalado, dispositivo, serviço externo) só são considerados concluídos depois de executados. Enquanto isso, marque como pendente e registre o que falta.
- Não relate sucesso de teste manual que não foi feito. Liste explicitamente o que não foi verificado.

## Decisões que exigem aprovação

Mudanças em pesos, limiares, políticas de segurança, regras de bloqueio ou comportamento padrão exigem benchmark com números antes e depois e aprovação explícita do responsável. Não altere isso silenciosamente para fazer um teste passar.

## Código e dados

- Antes de escrever código que usa uma biblioteca, consulte a documentação atual dessa versão (Context7 ou fonte oficial).
- Não registre dados pessoais, credenciais ou conteúdo real de usuários em logs, fixtures ou relatórios. Use exemplos sintéticos com domínios reservados (`example.com`, `example.net`, `example.org`).
- Não envie dados do projeto a serviços externos sem autorização.
- Serviços locais de longa duração (servidores de modelo, emuladores) não são iniciados sem necessidade da validação em curso.

## Uso com o harness

Quando o ambiente oferecer as skills do harness (`harness:*`), elas podem cobrir partes deste fluxo. Esta seção é uma sugestão de mapeamento, não uma garantia de comportamento: confirme o que cada skill faz no seu ambiente antes de depender dela.

| Etapa deste fluxo | Skill do harness sugerida | Observação |
|---|---|---|
| Planejar ondas e arquivos por atividade | `harness:harness-plan` | Use a saída como entrada dos briefs |
| Executar uma atividade em worktree | `harness:harness-work` | Mantenha as regras de isolamento e validação desta skill |
| Coordenar várias atividades em paralelo | `harness:breezing` | Verifique se respeita a regra de arquivos sem sobreposição |
| Revisar antes do merge | `harness:harness-review` | Não substitui o gate de validação |
| Preparar a release | `harness:harness-release` | Só depois de a validação manual estar concluída |

Regras que não mudam ao usar o harness:
- O gate de validação continua obrigatório antes de qualquer merge.
- Subagentes não fazem push, merge nem remoção de worktrees que não criaram.
- Validação manual pendente continua pendente, mesmo que a skill de revisão aprove o código.

## Relatório final

Informe: o que foi feito, hashes, validações com códigos de saída, o que não foi verificado e por quê, e as decisões pendentes que dependem do responsável.
