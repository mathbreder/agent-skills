# Desenvolvimento de plugins

## Convenções

- Cada plugin reside em `plugins/<categoria>/<nome>/`, com nome único no marketplace, inclusive entre categorias.
- Nome e categoria de diretório: kebab-case ASCII minúsculo (1–64 caracteres), sem nomes reservados do Windows, separadores ou caminhos absolutos.
- Categorias iniciais: `tools`, `disciplines`, `specialized`. Outras categorias podem ser criadas quando fizerem sentido.
- A categoria do catálogo é um rótulo independente da categoria de diretório; o padrão atual é `Developer Tools`. Defina em `marketplace.json` do plugin e mantenha o manifesto Codex coerente.
- A versão vem de `version.json`; sincronize os manifestos Codex e Claude Code e siga a [política de versionamento](plugin-versioning.md). Os manifestos devem concordar em nome, descrição e versão. Cada skill tem seu próprio diretório com `SKILL.md`, nome igual ao diretório e descrição no frontmatter.
- Todo plugin gerenciado deve declarar ao menos um cliente, mesmo em development. A geração valida em memória os manifestos e skills de todos os clientes declarados; apenas plugins published entram nos catálogos e no site. Dependências de plugins publicados continuam exigindo que o destino esteja publicado para o mesmo cliente.
- Novos plugins começam em `0.1.0-dev`, com changelog Unreleased e documentação de requisitos, limitações e testes.

## Criar

Python 3.10+, sem dependências adicionais para o gerador:

```bash
python scripts/create_plugin.py --name example-plugin --category tools --description "Example plugin"
```

Para uma categoria diferente, use `--category specialized`; para outro rótulo dos catálogos, use `--catalog-category "Developer Tools"` (verifique o suporte dos clientes). Para testes use `--root` apontando a uma raiz confiável que já contenha `plugins/`.

O gerador cria arquivos exclusivos, rejeita colisões inclusive entre categorias, não instala pacotes, não escreve segredos e não altera os catálogos.

```text
plugins/tools/example-plugin/
├── .codex-plugin/plugin.json
├── .claude-plugin/plugin.json
├── marketplace.json
├── version.json
├── README.md
├── CHANGELOG.md
├── LICENSE
├── LICENSE-SCOPE.md
└── skills/example-plugin/SKILL.md
```

## Componentes opcionais

Adicione somente os recursos necessários e verifique os formatos do cliente. Não crie componentes executáveis vazios nem declare caminhos inexistentes.

| Recurso | Local sugerido | Observação |
|---|---|---|
| Scripts | skills/<skill>/scripts/ | Invocação explícita, sem execução automática |
| Referências | skills/<skill>/references/ ou references/ | Links relativos válidos |
| Testes | skills/<skill>/tests/ ou tests/ | Fixtures isoladas |
| Agentes e comandos | agents/ e commands/ | Claude Code; não presumir paridade com Codex |
| Hooks | hooks/ | Apenas com contrato e configuração suportados pelo cliente |
| MCP | .mcp.json ou configuração declarada suportada | Sem tokens ou segredos; não iniciar serviços automaticamente |

Não adicione ao manifesto campos de componentes sem confirmar o formato suportado pelo cliente. Consulte a documentação oficial de [Codex](https://developers.openai.com/plugins/build/plugins) e [Claude Code](https://code.claude.com/docs/en/plugins).

## Revisar e publicar

1. Substitua o exemplo por instruções reais e testadas; complete README e CHANGELOG. Preserve a licença Apache-2.0 e o escopo do scaffold, confirme direitos e avisos de terceiros e verifique a licença das dependências e a compatibilidade anunciada.
2. Atualize nome e descrição coerentes nos manifestos, versão e status em `version.json` e changelog. Execute `python -B scripts/sync_plugin_versions.py --plugin <nome>`. Mantenha a versão candidata enquanto a compatibilidade não estiver verificada.
3. Em `marketplace.json` do plugin, mantenha descrição/categoria coerentes com os manifestos, configure `clients` e altere `status` de `development` para `published` somente após revisão. Remova a chave de um cliente não suportado. Para retirar um plugin de publicação, volte a `development`. Rode `python -B scripts/generate_marketplace.py` e revise os dois catálogos gerados; não edite suas entradas manualmente.
4. Execute `python -m pip install -r scripts/requirements-validation.txt`, `python -B scripts/sync_plugin_versions.py --check`, `python -B scripts/generate_marketplace.py --check`, `python -B scripts/validate_marketplace.py` e `python -B -m unittest discover -s tests -p 'test_marketplace*.py' -v`.
5. Abra PR, verifique o CI e faça smoke de instalação nos clientes declarados. Não confunda aprovação estrutural com execução verificada. A publicação/release requer revisão e autorização.

A estrutura legada na raiz está congelada. Desenvolva apenas nos plugins canônicos; consulte o [plano de migração](legacy-migration.md) antes de qualquer retirada.
