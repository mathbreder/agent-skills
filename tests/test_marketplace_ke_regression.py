"""Offline structural regression checks; not agent or physical acceptance."""
import json
import re
import shutil
import tempfile
import unittest
from urllib.parse import urlsplit, unquote
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KE = ROOT / "plugins/specialized/ender-3-v3-ke"
GENERIC = ROOT / "plugins/specialized/3d-printing"
EXPECTED = {"ke-hardware", "ke-maintenance", "ke-bed-leveling", "ke-firmware",
            "ke-orca-integration", "ke-material-profiles"}


METADATA = {".claude-plugin/plugin.json", ".codex-plugin/plugin.json",
            "LICENSE", "marketplace.json", "version.json"}


class KERegressionTests(unittest.TestCase):
    def links(self, text):
        yield from re.findall(r"\]\(([^)\s]+)", text)
        yield from re.findall(r"^\s*\[[^\]]+\]:\s*(\S+)", text, re.M)

    def check_skill_links(self, plugin, anchors=True):
        for path in plugin.rglob("*.md"):
            for link in self.links(path.read_text(encoding="utf-8")):
                parts = urlsplit(link.strip("<>"))
                if parts.scheme in ("https", "http", "mailto"):
                    continue
                self.assertFalse(parts.scheme or parts.netloc, (path, link))
                target = (path.parent / unquote(parts.path)).resolve() if parts.path else path.resolve()
                self.assertTrue(target.is_relative_to(plugin.resolve()), (path, link))
                self.assertTrue(target.exists(), (path, link))
                if anchors and parts.fragment and target.suffix == ".md":
                    headings = re.findall(r"^#{1,6}\s+(.+)$", target.read_text(encoding="utf-8"), re.M)
                    slugs = {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings}
                    self.assertIn(unquote(parts.fragment), slugs, (path, link))

    def declared_names(self, plugin):
        values = []
        for path in plugin.glob("skills/*/SKILL.md"):
            front = path.read_text(encoding="utf-8").split("---", 2)
            self.assertEqual(front[0].strip(), "")
            self.assertEqual(len(front), 3)
            match = re.search(r"^name:\s*(.+)$", front[1], re.M)
            self.assertIsNotNone(match, path)
            name = match.group(1).strip()
            self.assertEqual(name, path.parent.name)
            values.append(name)
        self.assertEqual(len(values), len(set(values)))
        return set(values)

    def check_assets(self, plugin):
        for path in plugin.rglob("*"):
            self.assertFalse(path.is_symlink(), path)
            if path.is_file():
                rel = path.relative_to(plugin).as_posix()
                self.assertTrue(path.suffix == ".md" or rel in METADATA, path)

    def check_generic_references(self, plugin):
        for path in plugin.rglob("*.md"):
            for link in self.links(path.read_text(encoding="utf-8")):
                normalized = unquote(link).replace("\\", "/").lower()
                self.assertNotRegex(normalized, r"(?:^|/)ender-3-v3-ke(?:/|$|[#?])")

    def test_invalid_local_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            plugin = Path(tmp) / "plugin"
            plugin.mkdir()
            (Path(tmp) / "outside.md").write_text("# Outside", encoding="utf-8")
            doc = plugin / "README.md"
            for content in ("[bad](../outside.md)", "[bad](#missing)",
                            "[bad](%2e%2e/outside.md)", "[bad]: ../outside.md"):
                doc.write_text("# Present\n\n" + content, encoding="utf-8")
                with self.assertRaises(AssertionError):
                    self.check_skill_links(plugin)
            doc.write_text("# Present\n\n[good](#present)", encoding="utf-8")
            self.check_skill_links(plugin)

    def test_invalid_names_and_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            plugin = Path(tmp)
            for name in ("one", "two"):
                skill = plugin / "skills" / name
                skill.mkdir(parents=True)
                (skill / "SKILL.md").write_text("---\nname: one\n---\n", encoding="utf-8")
            with self.assertRaises(AssertionError):
                self.declared_names(plugin)
            (plugin / "version.json").write_text("{}", encoding="utf-8")
            self.check_assets(plugin)
            (plugin / "unexpected.py").write_text("", encoding="utf-8")
            with self.assertRaises(AssertionError):
                self.check_assets(plugin)

    def test_generic_reference_negative(self):
        with tempfile.TemporaryDirectory() as tmp:
            plugin = Path(tmp)
            doc = plugin / "README.md"
            for link in ("[bad](../ender-3-v3-ke/SKILL.md)",
                         "[bad]: ../%65nder-3-v3-ke/SKILL.md"):
                doc.write_text(link, encoding="utf-8")
                with self.assertRaises(AssertionError):
                    self.check_generic_references(plugin)

    def test_ke_standalone_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            plugin = Path(tmp) / KE.name
            shutil.copytree(KE, plugin)
            self.assertEqual(self.declared_names(plugin), EXPECTED)
            self.check_skill_links(plugin)
            self.check_assets(plugin)
            for client in ("claude", "codex"):
                manifest = json.loads((plugin / f".{client}-plugin/plugin.json").read_text(encoding="utf-8"))
                self.assertFalse(manifest.get("dependencies"))
                self.assertFalse(manifest.get("mcpServers"))
                self.assertFalse(manifest.get("hooks"))
                self.assertEqual(manifest["name"], "ender-3-v3-ke")

    def test_generic_standalone_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            plugin = Path(tmp) / GENERIC.name
            shutil.copytree(GENERIC, plugin)
            self.assertTrue(self.declared_names(plugin))
            self.check_generic_references(plugin)
            for client in ("claude", "codex"):
                manifest = json.loads((plugin / f".{client}-plugin/plugin.json").read_text(encoding="utf-8"))
                self.assertEqual(manifest["name"], "3d-printing")
                self.assertNotIn("ender-3-v3-ke", json.dumps(manifest.get("dependencies", [])))

    def test_distinct_skill_names(self):
        self.assertFalse(self.declared_names(KE) & self.declared_names(GENERIC))


if __name__ == "__main__":
    unittest.main()
