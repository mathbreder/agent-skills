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

## Publicação (não habilitada)

Qualquer host estático pode servir o conteúdo de site-dist, inclusive em subdiretório, pois os links internos são relativos. Para GitHub Pages, um administrador pode selecionar GitHub Actions como fonte e autorizar posteriormente um workflow de deploy que faça checkout da main aprovada, execute as validações, gere um diretório novo e envie somente a saída como artefato Pages; use as permissões de Pages e identidade federada apenas no job de deploy. Consulte https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages.

Não crie domínio, conta, serviço pago, alteração de visibilidade ou deploy sem decisão do mantenedor. Reexecute o build a cada alteração aprovada nos metadados. A publicação de um plugin continua controlada por marketplace.json; não edite HTML gerado.