# Site do marketplace

O site é estático: Python gera HTML a partir de discover(), dos manifestos e de version.json, com verificação prévia de drift e changelogs. CSS e JavaScript locais implementam layout responsivo e busca/filtros; sem backend, analytics, fontes externas ou banco. A lista funciona mesmo sem JavaScript. Os únicos arquivos publicados pelo build são HTML e os dois assets; arquivos de configuração, scripts de plugins, tokens, filas e plugins em desenvolvimento não são copiados. Revise os metadados e a seção pública Requisitos antes de publicar, pois esses textos são exibidos no site.

## Build e preview

Na raiz, com Python 3.10+:

```bash
python -m pip install -r scripts/requirements-validation.txt
python -B scripts/build_marketplace_site.py --output site-dist
python -m http.server 8000 --bind 127.0.0.1 --directory site-dist
```

Abra http://127.0.0.1:8000. O destino precisa ser novo, com diretório pai existente; use outro destino a cada geração ou remova manualmente somente a saída gerada após conferir seu conteúdo. Não há exclusão automática. O build é determinístico para os mesmos inputs e não usa a rede. Links para README, changelog e skills apontam à main do repositório; não são links a uma release imutável. A disponibilidade no catálogo e o status candidate/verified são exibidos separadamente. Testes de plataforma não equivalem a instalação real.

## CI e verificação

```bash
python -B -m unittest discover -s tests -p "test_marketplace_site.py" -v
python -m pip install -r scripts/requirements-site-test.txt
python -m playwright install chromium
python -B scripts/test_site_browser.py
```

O CI testa build, cobertura do catálogo e links locais/GitHub contra o checkout em todos os runners da matriz; o smoke Chromium é executado em job separado, Ubuntu 24.04/Python 3.13, fixando uma imagem compatível com a versão do Playwright e verifica busca, filtros, navegação por teclado, dimensões mobile/desktop e fallback sem JS. Não é auditoria completa WCAG nem teste de todos os navegadores. Referência: https://playwright.dev/python/docs/intro.

## GitHub Pages — configuração inicial

O workflow **Marketplace Pages** em `.github/workflows/marketplace-pages.yml` valida e gera o artefato em PRs, push na main e execução manual. Somente push/dispatch da main podem carregar e publicar o artefato. O job de build tem leitura; o deploy recebe apenas pages: write e id-token: write, no ambiente github-pages. As ações são fixadas por SHA. O smoke de navegador usa Ubuntu 24.04. O deploy depende das validações do próprio workflow (não aguarda automaticamente a matriz paralela de Marketplace validation; mantenha seus checks obrigatórios na proteção da main).

A primeira ativação requer um administrador:

1. Após revisão e merge do workflow, abra [Settings → Pages](https://github.com/mathbreder/agent-skills/settings/pages).
2. Em Build and deployment → Source, selecione **GitHub Actions**. Não escolha uma branch ou a pasta docs como fonte.
3. Em Settings → Environments, proteja o ambiente github-pages para permitir somente main (e revisores se desejado). Mantenha as proteções da main; não amplie permissões globais do token.
4. Em [Actions](https://github.com/mathbreder/agent-skills/actions), abra Marketplace Pages, Run workflow, escolha main e execute. Pushes posteriores na main disparam o workflow automaticamente. Se o primeiro push falhar por Pages ainda desabilitado, execute novamente depois da configuração.

URL esperada, **ainda não confirmada**: https://mathbreder.github.io/agent-skills/. O link no README só deve ser tornado um link de site publicado após a primeira execução verificada. Não foi configurado domínio personalizado; o verificador rejeita outra origem ou redirecionamentos.

## Validação e publicação

O build exige catálogo e versões coerentes, testes do marketplace e smoke Chromium. O destino é novo, fora do checkout. Antes do upload o script check_pages_artifact.py compara todos os arquivos com a lista exata de páginas dos plugins publicados e os dois assets. Recusa links simbólicos/físicos, diretórios inesperados e arquivos ausentes ou adicionais. Não copia o repositório. O manifest de SHA-256 via saída do job permite conferir todos os arquivos públicos depois do deploy sem segredos. O job final consulta a URL do deploy, incluindo o prefixo /agent-skills/, e compara os bytes do build. Espera limitada para propagação; falha não é mascarada. Se a verificação falhar depois do deploy, o site pode já estar publicado; investigue antes de anunciar sucesso. Não há rollback automático.

O job de PR não envia artefato de Pages nem possui permissões de publicação. O workflow não altera catálogo, versões, visibilidade ou permissões de plugins. Revise descrições e requisitos públicos antes de merge; a lista de arquivos não é um scanner genérico de segredos no conteúdo.

## Atualização, diagnóstico e rollback

- Atualize metadados, manifestos, changelog e skills por PR; execute os checks e faça merge após revisão. O site será regenerado no mesmo commit aprovado.
- Se o build falhar, corrija o erro e repita o workflow na main; o deploy dependente não roda. Se o deploy falhar, confira Source, ambiente, restrições da main e permissões Pages/OIDC. Se apenas a verificação falhar, confira a URL, CDN, conteúdo e SHA do run. Não desabilite os checks para contornar falhas.
- Para rollback, reverta via PR a alteração problemática na main, rode a validação e faça merge. O workflow reconstruirá a versão restaurada. Não publique branch antiga, force-push ou reaproveite artefato expirado.
- Consulte [documentação oficial de workflows do Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages).

A ativação de Pages e a primeira publicação não podem ser confirmadas somente pelo código. Não configure domínio próprio ou serviço pago sem aprovação.
