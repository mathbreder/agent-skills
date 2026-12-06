# Delivery Workflow

Orquestração de entregas em ondas, worktrees isoladas, validação rastreável e integração segura.

Plugin de disciplina para coordenar entregas por múltiplas atividades ou agentes. Não substitui políticas do projeto, revisão independente, ferramentas de Git ou validação de CI.

Consulte [a skill](skills/delivery-workflow/SKILL.md), [cenários de avaliação](skills/delivery-workflow/evals/scenarios.md), [versão](version.json) e [changelog](CHANGELOG.md).

## Integrações e requisitos

- Git com worktrees e executor autorizado quando houver implementação local.
- Para fluxo vinculado a issue/PR GitHub, instale github-workflow e use a reserva existente ou obtenha uma pelo seu protocolo. Se Supabase central estiver ativo, respeite suas reservas transacionais e indisponibilidade.
- project-quality-devops é opcional para diagnóstico dos gates do projeto. Revisão independente e regras de merge continuam obrigatórias quando exigidas.
- Subagentes são opcionais; sem eles, a execução é sequencial. Ferramentas de planejamento externas podem ajudar, mas não substituem os contratos de segurança, reserva e validação.

## Limitações e status

Candidato não publicado (0.1.0-dev). Não fornece um scheduler, banco, executor de testes ou automação de merge próprios. A skill orienta agentes conforme capacidades reais; não garante concorrência, execução ou aprovação de checks sem evidência.

A validação estrutural do marketplace não prova execução da skill. Antes de publicar, execute os comandos de validação do repositório, avalie os cenários e verifique instalação/descoberta real em Codex e Claude Code. Release e publicação exigem autorização.
