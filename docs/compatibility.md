# Compatibilidade automatizada

O workflow Marketplace validation executa diretamente em pull_request e workflow_dispatch; em push/dispatch da main, Marketplace Pages chama a mesma suíte via workflow_call antes do deploy. O workflow independente Workflow lint usa actionlint v1.7.7 para verificar YAML, schemas e expressões de Actions (sem os linters opcionais ShellCheck/Pyflakes).
Cada combinação usa um runner separado, sem fail-fast: uma falha não cancela as demais.

| Sistema | Python | Escopo |
|---|---|---|
| Ubuntu (ubuntu-latest) | 3.10 / 3.13 | Todas as suítes abaixo |
| Windows (windows-latest) | 3.10 / 3.13 | Todas as suítes abaixo, incluindo junctions |
| macOS (macos-latest) | 3.10 / 3.13 | Todas as suítes abaixo |

Os labels latest são móveis; consulte a versão real do SO, Git, Python e capacidade de symlink registrada em cada job. A matriz testa o mínimo Python 3.10 e uma versão moderna, não todas as versões intermediárias. O resultado verificável é o check de cada commit, não esta tabela.

## Cobertura

| Componente/plugin | Verificação automatizada | Fora do escopo |
|---|---|---|
| Marketplace | Manifestos, geração, drift, versões, changelog, template, paths Unicode e colisões | Instalação real Codex/Claude |
| github-workflow | Git real em repositórios descartáveis; worktrees, isolamento, dependências, links, rejeições, CRLF | GitHub remoto, Supabase, avaliações comportamentais das skills |
| project-quality-devops | Contrato de manifesto e referências | Auditoria real em projetos |
| 3d-printing (candidato experimental) | STL/3MF, ida e volta real com lib3mf 2.5.0 (wheel obrigatório na matriz), perfis, bridge HTTP sintético, CLIs simuladas e referências de skills | Orca/Bambu reais, MCP live, impressão; OpenSCAD real Windows/macOS |

O job adicional **OpenSCAD real integration (Ubuntu 24.04)** instala o pacote OpenSCAD da distribuição, DejaVu Sans e lib3mf 2.5.0; exige as seis verificações da suite de integração e registra a versão efetiva. A matriz geral não exige instalação do OpenSCAD. Consulte [instruções locais](../plugins/specialized/3d-printing/skills/openscad-stl/references/usage.md). A cobertura real depende do resultado desse job; não implica testes nativos Windows/macOS ou de fatiamento.

Symlinks podem exigir privilégio ou Developer Mode no Windows. Os testes que realmente criam symlinks têm skip explícito quando a criação falha; a capacidade é registrada no job. Junctions são verificadas separadamente no Windows, sem exigir Developer Mode, e sua criação/falha não é mascarada. Os dois testes de junction são deliberadamente ignorados em Linux/macOS. Os testes de links nunca usam dados reais. Não inferir paridade de cliente ou permissão de symlink a partir de um job verde.

## Execução local

Na raiz do repositório, em qualquer SO, use um Python suportado e Git instalado:

```text
python -m pip install -r scripts/requirements-validation.txt
python -B scripts/check_test_environment.py
python -B scripts/sync_plugin_versions.py --check
python -B scripts/generate_marketplace.py --check
python -B scripts/validate_marketplace.py
python -B -m unittest discover -s tests -p "test_marketplace*.py" -v
python -B -m unittest discover -s plugins/tools/github-workflow/skills/git-worktree-manager/tests -v
python -B -m unittest discover -s plugins/specialized/3d-printing/tests -v
python -B scripts/check_test_environment.py --clean-checkout
```

Use checkout limpo para o último comando. CI desativa bytecode, força UTF-8 e usa configuração Git global/system isolada, sem credenciais persistidas ou prompts de rede. Não usa secrets, serviços Supabase ou impressoras. Não altera o protocolo de fila. A proteção obrigatória dos seis checks depende de decisão administrativa; a matriz não modifica rulesets.
## Real client installation (opt-in)

See [client smoke tests](client-smoke.md) for version-recorded installation, resource integrity, and explicit discovery evidence. The manual main-only workflow is not a required PR/Pages check. Offline harness tests do not establish real client compatibility.

## Behavioral evaluation

See [behavioral evaluations](behavioral-evals.md): deterministic synthetic trace grading in the existing offline matrix; independent agent trials are opt-in and require separately captured evidence.

## Legacy migration

See [legacy migration](legacy-migration.md). The offline matrix checks the snapshot inventory, identical SQL and synthetic queue/config continuity in disposable Git clones and worktrees. Real client and central-backend migration acceptance remains pending.
