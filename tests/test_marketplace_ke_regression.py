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


class KERegressionTests(unittest.TestCase):
    def check_skill_links(self, plugin):
        for path in plugin.rglob("*.md"):
            for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                parts = urlsplit(link)
                if parts.scheme in ("https", "http", "mailto"):
                    continue
                self.assertFalse(parts.scheme or parts.netloc, (path, link))
                target = (path.parent / unquote(parts.path)).resolve() if parts.path else path.resolve()
                self.assertTrue(target.is_relative_to(plugin.resolve()), (path, link))
                self.assertTrue(target.exists(), (path, link))
                if parts.fragment and target.suffix == ".md":
                    headings = re.findall(r"^#{1,6}\s+(.+)$", target.read_text(encoding="utf-8"), re.M)
                    anchors = {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings}
                    self.assertIn(unquote(parts.fragment), anchors, (path, link))

    def test_invalid_local_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            plugin = Path(tmp) / "plugin"
            plugin.mkdir()
            (Path(tmp) / "outside.md").write_text("# Outside", encoding="utf-8")
            doc = plugin / "README.md"
            for link in ("../outside.md", "#missing"):
                doc.write_text("# Present\n\n[bad](" + link + ")", encoding="utf-8")
                with self.assertRaises(AssertionError):
                    self.check_skill_links(plugin)
            doc.write_text("# Present\n\n[good](#present)", encoding="utf-8")
            self.check_skill_links(plugin)

    def test_ke_standalone_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            plugin = Path(tmp) / KE.name
            shutil.copytree(KE, plugin)
            self.assertEqual({p.parent.name for p in plugin.glob("skills/*/SKILL.md")}, EXPECTED)
            self.check_skill_links(plugin)
            for client in ("claude", "codex"):
                manifest = json.loads((plugin / f".{client}-plugin/plugin.json").read_text(encoding="utf-8"))
                self.assertFalse(manifest.get("dependencies"))
                self.assertFalse(manifest.get("mcpServers"))
                self.assertFalse(manifest.get("hooks"))
                self.assertEqual(manifest["name"], "ender-3-v3-ke")

    def test_no_executable_ke_presets(self):
        for path in KE.rglob("*"):
            if path.is_file():
                self.assertTrue(path.suffix == ".md" or path.relative_to(KE).as_posix() in {".claude-plugin/plugin.json", ".codex-plugin/plugin.json", "LICENSE", "marketplace.json"}, path)

    def test_generic_does_not_require_ke(self):
        for path in GENERIC.rglob("*.md"):
            content = path.read_text(encoding="utf-8")
            self.assertNotRegex(content, r"\]\([^)]*ender-3-v3-ke/")

    def test_distinct_skill_names(self):
        def names(plugin):
            values = [re.search(r"^name:\s*(.+)$", p.read_text(encoding="utf-8"), re.M).group(1).strip() for p in plugin.glob("skills/*/SKILL.md")]
            self.assertEqual(len(values), len(set(values)))
            return set(values)
        self.assertFalse(names(KE) & names(GENERIC))


if __name__ == "__main__":
    unittest.main()
