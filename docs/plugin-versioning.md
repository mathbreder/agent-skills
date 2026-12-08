# Versionamento e releases por plugin

## Fonte de verdade

Cada plugin gerenciado sob `plugins/<categoria>/<nome>/` possui `version.json`:

```json
{
  "version": "1.4.0",
  "release_status": "candidate"
}
```

Os manifestos Codex e Claude Code são sincronizados a partir desse arquivo. A versão pertence ao plugin, não ao marketplace. O status de release é independente de `marketplace.json`: um plugin pode estar disponível no catálogo com versão candidata; isso não comprova instalação nem release. A estrutura legada na raiz é um snapshot, não é sincronizada.

## Política SemVer

| Alteração | Incremento |
|---|---|
| Incompatibilidade de contratos, configuração, nomes/entrypoints ou comportamento público | MAJOR |
| Novas funcionalidades compatíveis | MINOR |
| Correções compatíveis e ajustes de segurança | PATCH |

Para versões 0.x, documente a instabilidade e anuncie alterações incompatíveis; não trate 0.x como garantia de compatibilidade. Use sufixos SemVer como `-dev`, `-alpha.1` e `-rc.1` para desenvolvimento e candidatos quando adequado. Versões migradas podem manter números sem sufixo e status candidate. Não reutilize uma tag nem altere retrospectivamente uma release publicada.

## Changelog

Cada plugin mantém `CHANGELOG.md` com `## Unreleased` e seções `## [<versão>] - candidate`, `## [<versão>] - verified` ou `## [<versão>] - historical` (apenas versões herdadas, sem afirmação de release). A primeira seção de versão corresponde exatamente ao `version.json`. Registre alterações, impactos de compatibilidade, migração, testes reais e limitações. Seções verified exigem uma linha `- Verification: ...` com evidências e escopo verificável; o CI verifica a presença, não a veracidade dessa evidência. Preserve entradas anteriores.

## Atualizar um plugin

1. Selecione apenas o plugin alvo, classifique o incremento e atualize seu `version.json` e changelog. Por padrão mantenha candidate.
2. Sincronize os manifestos, preservando demais campos:

```bash
python -m pip install -r scripts/requirements-validation.txt
python -B scripts/sync_plugin_versions.py --plugin github-workflow
python -B scripts/sync_plugin_versions.py --check
python -B scripts/generate_marketplace.py --check
python -B scripts/validate_marketplace.py
python -B -m unittest discover -s tests -p 'test_marketplace*.py' -v
```

O modo --check não escreve. Sem --plugin, a sincronização percorre todos os plugins gerenciados, inclusive os em desenvolvimento. Manifestos existentes de clientes desabilitados também são sincronizados; clientes declarados exigem manifesto. A sincronização não altera catálogos, status de publicação, fila, SQL, tags ou releases. Revise o diff antes de commitar.

## Release autorizada

Use o [planejador de releases](release-planning.md) para gerar o plano por plugin, verificar o SHA remoto e os bloqueios e revalidar a autorização pelo digest. A ferramenta não cria tags ou releases; a publicação continua uma ação explícita do mantenedor.

- Convenção: tag `<nome-do-plugin>/v<versão>` (ex.: `github-workflow/v1.4.0`); título `<nome-do-plugin> v<versão>`. Tags apontam para o commit completo do monorepo, mas a release descreve apenas aquele plugin.
- Confirme CI, testes de instalação/execução nos clientes e plataformas anunciados, alterações incompatíveis, migração, versão e evidências. Se insuficientes, permaneça candidate. Para release verificada, registre a evidência no changelog e altere release_status para verified no PR.
- Após revisão e merge, valide o SHA exato da main, confirme que a tag não existe e obtenha autorização explícita para publicar. Não crie tags ou releases automaticamente no CI.
- Exemplo de comandos **somente após autorização**, substituindo SHA/nome/versão pelos valores aprovados. Para candidato publicado como pre-release, acrescente --prerelease e preserve o status candidate. Para release verificada, omita esse parâmetro.

```bash
git tag -a github-workflow/v1.4.0 SHA_APROVADO -m "github-workflow v1.4.0"
git push origin refs/tags/github-workflow/v1.4.0
gh release create github-workflow/v1.4.0 --verify-tag --title "github-workflow v1.4.0" --notes-file NOTAS_REVISADAS.md
```

Não force tags nem declare release verificada sem evidências. Para corrigir uma release existente, incremente a versão adequada. A instalação pelo catálogo pode seguir a versão da branch disponível no cliente; a tag é referência imutável para reprodução, não garantia de pinning automático pelo cliente.

## Migração legada

O histórico original continua no [changelog legado](../CHANGELOG.md). As versões atuais dos plugins canônicos vêm de seus respectivos version.json; o snapshot legado permanece em 1.4.0. Consulte o [plano de migração e retirada](legacy-migration.md). Ambos são candidatos até verificação. Desative a instalação antiga antes de habilitar a nova. Não renomeie nem apague `breder-github-workflow/queue.json` no diretório Git comum; preserve a configuração privada e o schema Supabase.
