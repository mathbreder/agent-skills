import json
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from scripts.build_marketplace_site import build, collect, ROOT, REPO, esc
from scripts.generate_marketplace import discover
from scripts.validate_marketplace import Invalid


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        for name in ("href", "src"):
            if name in attrs:
                self.links.append(attrs[name])


class StaticSiteTests(unittest.TestCase):
    def test_published_catalog_and_deterministic_build(self):
        with tempfile.TemporaryDirectory(prefix="site ação ") as tmp:
            root = Path(tmp)
            first, second = root / "first", root / "second"
            plugins = build(ROOT, first)
            build(ROOT, second)
            expected = {name for name, *_ in discover(ROOT)}
            self.assertEqual({p["name"] for p in plugins}, expected)
            self.assertEqual({p.name for p in (first / "plugins").iterdir()} if (first / "plugins").exists() else set(), expected)
            snapshot = lambda d: {p.relative_to(d).as_posix(): p.read_bytes() for p in d.rglob("*") if p.is_file()}
            self.assertEqual(snapshot(first), snapshot(second))
            self.assertEqual(set(snapshot(first)), {"index.html", "assets/style.css", "assets/search.js"} |
                             {f"plugins/{name}/index.html" for name in expected})
            marketplace_name = json.loads((ROOT / "marketplace/config.json").read_text(encoding="utf-8"))["claude"]["name"]
            for plugin in plugins:
                detail = (first / "plugins" / plugin["name"] / "index.html").read_text(encoding="utf-8")
                for skill in plugin["skills"]:
                    self.assertIn(esc(skill["name"]), detail)
                self.assertIn(esc(plugin["version"]), detail)
                if "claude" in plugin["clients"]:
                    self.assertIn(f"/plugin install {esc(plugin['name'])}@{esc(marketplace_name)}</code>", detail)
                    self.assertNotIn(f"/plugin install {esc(plugin['name'])}@agent-skills</code>", detail)
            with self.assertRaises(Invalid):
                build(ROOT, first)

    def test_links_and_fragments(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "site"
            build(ROOT, root)
            for path in root.rglob("*.html"):
                parser = Links()
                parser.feed(path.read_text(encoding="utf-8"))
                for raw in parser.links:
                    url = urlsplit(raw)
                    if url.scheme:
                        self.assertTrue(raw.startswith(REPO))
                        prefix = REPO + "/blob/main/"
                        if raw.startswith(prefix):
                            from urllib.parse import unquote
                            self.assertTrue((ROOT / unquote(raw[len(prefix):])).is_file(), raw)
                        continue
                    target = (path.parent / url.path if url.path else path).resolve()
                    self.assertTrue(target.is_relative_to(root.resolve()), raw)
                    self.assertTrue(target.is_file(), raw)
                    if url.fragment:
                        linked = Links()
                        linked.feed(target.read_text(encoding="utf-8"))
                        self.assertIn(url.fragment, linked.ids, raw)

    def test_escape_and_public_only(self):
        self.assertEqual(esc('<script>"&'), "&lt;script&gt;&quot;&amp;")
        published = {p["name"] for p in collect(ROOT)}
        development = set()
        import json
        for descriptor in ROOT.glob("plugins/*/*/marketplace.json"):
            if json.loads(descriptor.read_text(encoding="utf-8"))["status"] == "development":
                development.add(descriptor.parent.name)
        self.assertFalse(published & development)


if __name__ == "__main__":
    unittest.main()
