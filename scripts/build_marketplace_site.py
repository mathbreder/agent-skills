"""Build a deterministic, static public marketplace from the canonical metadata."""
import argparse
import html
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote
import yaml

if __package__:
    from .generate_marketplace import discover, generate
    from .sync_plugin_versions import release_metadata, sync
    from .validate_marketplace import ROOT, Invalid, require, safe_path, read_under, skill_paths, read_skill
else:
    from generate_marketplace import discover, generate
    from sync_plugin_versions import release_metadata, sync
    from validate_marketplace import ROOT, Invalid, require, safe_path, read_under, skill_paths, read_skill

REPO = "https://github.com/mathbreder/agent-skills"
CLIENTS = {"codex": "Codex", "claude": "Claude Code"}
ASSETS = ROOT / "site"


def esc(value):
    return html.escape(str(value), quote=True)


def repository_link(root, file):
    target = file.resolve(strict=True)
    require(target.is_relative_to(root) and target.is_file(), file, "invalid documentation link")
    return REPO + "/blob/main/" + quote(target.relative_to(root).as_posix(), safe="/")


def link(url, label):
    return f'<a href="{esc(url)}">{esc(label)}</a>'


def requirements(readme):
    """Only a small explicitly public README section is displayed, as escaped text."""
    lines = readme.read_text(encoding="utf-8").splitlines()
    if "## Requisitos" not in lines:
        return []
    result = []
    for line in lines[lines.index("## Requisitos") + 1:]:
        if line.startswith("#"):
            break
        if line.startswith("- "):
            result.append(line[2:].strip())
    return result


def collect(root):
    root = Path(root).resolve()
    # Refuse drift; the public website is not a separate catalog.
    generate(root, check=True)
    sync(root, check=True)
    result = []
    for identifier, path, description, category, clients in sorted(discover(root)):
        version, status = release_metadata(path)
        skills = {}
        display = identifier
        for client in sorted(clients):
            loc = f".{client}-plugin/plugin.json"
            manifest = read_under(path, loc, path, loc)
            if client == "codex":
                display = manifest["interface"]["displayName"]
            for skill in sorted(skill_paths(manifest, path, client == "codex", loc)):
                key, _ = read_skill(skill)
                lines = skill.read_text(encoding="utf-8").splitlines()
                meta = yaml.safe_load("\n".join(lines[1:lines.index("---", 1)]))
                item = {"name": key, "description": meta["description"], "url": repository_link(root, skill)}
                require(key not in skills or skills[key] == item, skill, "conflicting public skill")
                skills[key] = item
        readme = safe_path(path, "README.md", path, path)
        history = safe_path(path, "CHANGELOG.md", path, path)
        result.append({"name": identifier, "display": display, "description": description,
                       "category": category, "group": path.parent.name, "clients": sorted(clients),
                       "version": version, "release_status": status, "skills": [skills[k] for k in sorted(skills)],
                       "requirements": requirements(readme), "readme": repository_link(root, readme),
                       "changelog": repository_link(root, history)})
    return result


def page(title, body, prefix=""):
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="Catálogo mathbreder-plugins: plugins e skills para agentes de IA.">
<title>{esc(title)} | mathbreder-plugins</title>
<link rel="stylesheet" href="{prefix}assets/style.css">
<script src="{prefix}assets/search.js" defer></script>
</head>
<body>
<a class="skip" href="#main">Ir para o conteúdo</a>
<header class="header"><nav class="wrap nav" aria-label="Navegação principal">
<a class="brand" href="{prefix}index.html"><span class="brand-icon" aria-hidden="true">BD</span> mathbreder-plugins</a>
<div class="nav-links"><a href="{prefix}index.html#catalogo">Plugins</a><a href="{prefix}index.html#instalacao">Instalação</a><a href="{REPO}">GitHub ↗</a></div>
</nav></header>
<main id="main" class="wrap" tabindex="-1">{body}</main>
<footer class="wrap footer">mathbreder-plugins · Catálogo gerado a partir dos manifestos. {link(REPO + "/blob/main/docs/compatibility.md", "Escopo dos testes")} · {link(REPO + "/blob/main/LICENSE", "Apache-2.0")} · {link(REPO + "/blob/main/LICENSE-SCOPE.md", "Escopo da licença")} · {link(REPO + "/issues", "Issues")}</footer>
</body></html>
"""


def release_label(plugin):
    return "Candidata — validação real pendente" if plugin["release_status"] == "candidate" else "Marcada como verificada — consulte evidências"


def client_tags(plugin):
    return "".join(f'<span class="tag">{esc(CLIENTS[c])}</span>' for c in plugin["clients"])


def card(plugin):
    searchable = " ".join([plugin["name"], plugin["display"], plugin["description"],
                           *[s["name"] + " " + s["description"] for s in plugin["skills"]]])
    return f"""<article class="card" data-plugin data-search="{esc(searchable)}" data-category="{esc(plugin['group'])}" data-clients="{esc(' '.join(plugin['clients']))}">
<div class="card-top"><span class="eyebrow">{esc(plugin['group'])}</span><span class="version">v{esc(plugin['version'])}</span></div>
<h3><a href="plugins/{esc(plugin['name'])}/index.html">{esc(plugin['display'])}</a></h3>
<p>{esc(plugin['description'])}</p><div class="tags">{client_tags(plugin)}</div>
<p class="muted">{len(plugin['skills'])} skill(s) · {esc(release_label(plugin))}</p>
<a class="detail" href="plugins/{esc(plugin['name'])}/index.html" aria-label="Detalhes de {esc(plugin['display'])}">Ver detalhes →</a>
</article>"""


def index(plugins):
    groups = sorted({p["group"] for p in plugins})
    categories = "".join(f'<option value="{esc(g)}">{esc(g)}</option>' for g in groups)
    cards = "\n".join(map(card, plugins))
    body = f"""<section class="hero">
<p class="eyebrow">MARKETPLACE DE PLUGINS</p><h1>Amplie as capacidades<br>dos seus agentes.</h1>
<p>Descubra skills organizadas em plugins independentes, com documentação, versões e instruções de instalação.</p>
<div class="metrics"><span><strong>{len(plugins)}</strong> plugins publicados</span><span><strong>{sum(len(p['skills']) for p in plugins)}</strong> skills</span></div>
</section>
<section id="catalogo" aria-labelledby="catalog-heading"><div class="section-head"><h2 id="catalog-heading">Explore os plugins</h2><p class="muted">Disponibilidade no catálogo não garante compatibilidade em execução.</p></div>
<div class="filters" id="filters" hidden>
<label>Buscar<input id="search" type="search" placeholder="Nome, descrição ou skill"></label>
<label>Categoria<select id="category"><option value="">Todas</option>{categories}</select></label>
<label>Cliente<select id="client"><option value="">Todos</option><option value="codex">Codex</option><option value="claude">Claude Code</option></select></label>
<button id="reset" type="button">Limpar filtros</button></div>
<p id="results" role="status" aria-live="polite">{len(plugins)} plugin(s)</p>
<div class="cards" id="cards">{cards}</div>
<p id="empty" {'hidden' if plugins else ''}>Nenhum plugin corresponde à busca.</p>
</section>
<section id="instalacao" class="panel"><h2>Como instalar</h2>
<h3>Claude Code</h3><pre><code>/plugin marketplace add mathbreder/agent-skills</code></pre>
<p>Selecione um plugin para obter o comando individual.</p>
<h3>Codex</h3><p>Clone o repositório e abra-o em um cliente que suporte marketplaces locais. Use o catálogo <code>.agents/plugins/marketplace.json</code>. Consulte {link(REPO + "/blob/main/README.md", "as instruções do repositório")} e confirme a descoberta das skills.</p>
<p class="muted">Plugins em desenvolvimento não aparecem nesta página. Consulte os requisitos e limitações de cada plugin antes de instalar.</p></section>"""
    return page("Marketplace", body)


def details(plugin, marketplace_name):
    skill_list = "".join(f"<li><h3>{link(s['url'], s['name'])}</h3><p>{esc(s['description'])}</p></li>" for s in plugin["skills"])
    req = "".join(f"<li>{esc(x)}</li>" for x in plugin["requirements"])
    install = ""
    if "claude" in plugin["clients"]:
        install += f"<h3>Claude Code</h3><pre><code>/plugin marketplace add mathbreder/agent-skills\n/plugin install {esc(plugin['name'])}@{esc(marketplace_name)}</code></pre>"
    if "codex" in plugin["clients"]:
        install += f"<h3>Codex</h3><p>Abra o repositório em um cliente compatível com marketplaces locais e selecione <code>{esc(plugin['name'])}</code>. Siga {link(REPO + '/blob/main/README.md', 'as instruções oficiais do projeto')}.</p>"
    return page(plugin["display"], f"""<p class="breadcrumb"><a href="../../index.html#catalogo">← Todos os plugins</a></p>
<section class="hero detail-hero"><p class="eyebrow">{esc(plugin['group'])} / {esc(plugin['category'])}</p><h1>{esc(plugin['display'])}</h1>
<p>{esc(plugin['description'])}</p><div class="tags">{client_tags(plugin)}<span class="tag">v{esc(plugin['version'])}</span></div>
<p>Publicado no catálogo · {esc(release_label(plugin))}</p></section>
<div class="detail-grid"><div><section class="panel"><h2>Skills ({len(plugin['skills'])})</h2><ul class="skill-list">{skill_list}</ul></section>
<section class="panel"><h2>Instalação</h2>{install}</section></div>
<aside><section class="panel"><h2>Requisitos</h2>{'<ul>'+req+'</ul>' if req else '<p>Consulte a documentação para requisitos específicos.</p>'}
<h2>Compatibilidade</h2><p>Clientes declarados no catálogo: {esc(', '.join(CLIENTS[c] for c in plugin['clients']))}. Não há garantia de execução em todos os ambientes.</p>
<p>{link(REPO + "/blob/main/docs/compatibility.md", "Matriz e limites dos testes")}</p><h2>Documentação</h2><p>{link(plugin['readme'], 'README do plugin')}</p><p>{link(plugin['changelog'], 'Changelog e evidências')}</p></section></aside></div>""", "../../")


def build(root, output):
    root = Path(root).resolve()
    output = Path(output).absolute()
    # Never merge into, overwrite, or delete an existing destination.
    require(not output.exists() and not output.is_symlink(), output, "output must not exist")
    require(output.parent.is_dir(), output, "output parent must exist")
    plugins = collect(root)
    marketplace_name = read_under(root, "marketplace/config.json", root, "marketplace config")["claude"]["name"]
    pages = {"index.html": index(plugins)}
    pages.update({f"plugins/{p['name']}/index.html": details(p, marketplace_name) for p in plugins})
    assets = {f"assets/{name}": (ASSETS / name).read_bytes() for name in ("style.css", "search.js")}
    output.mkdir()
    for relative, content in pages.items():
        path = output / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode("utf-8"))
    for relative, content in assets.items():
        path = output / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return plugins


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        plugins = build(args.root, args.output)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Site build failed: {exc}", file=sys.stderr)
        return 1
    print(f"Built static site: {len(plugins)} published plugins")
    return 0


if __name__ == "__main__":
    sys.exit(main())
