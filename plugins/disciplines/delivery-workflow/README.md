# Delivery Workflow

Disciplina de entrega para repositórios Git: execução de atividades em ondas, com subagentes em worktrees isoladas, gates de validação antes do merge, integração com `--no-ff` e controle de issues.

## O que a skill cobre

- Worktrees em `.ai/worktrees/` e branches `feat/`, `fix/`, `docs/`.
- Brief padronizado para subagentes e critérios do relatório.
- Gate de validação com códigos de saída, antes e depois do merge.
- Ciclo de vida das issues: rótulos, dependências reais, fechamento com critérios verificados.
- Separação entre validação de código e validação manual em ambiente real.

## Uso com o harness

Se o ambiente tiver as skills `harness:*`, a skill indica quais delas podem cobrir o planejamento, a execução, a revisão e a release deste fluxo. O gate de validação e as regras de isolamento continuam valendo.

## Requisitos

- Git com suporte a `git worktree` (verifique com `git worktree list`).
- Projeto com comandos de validação definidos (typecheck, testes, build). A skill não assume ferramentas específicas.

## Limitações

- Não substitui as regras do projeto alvo, que prevalecem.
- Não executa validação manual; apenas registra que ela está pendente.
- Os comandos de publicação de issues e PRs dependem das ferramentas disponíveis no cliente.

## Status

Em desenvolvimento (`0.1.0-dev`). Ainda precisa de smoke test de instalação nos clientes Codex e Claude Code antes de ser publicado.
