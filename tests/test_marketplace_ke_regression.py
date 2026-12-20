"""Offline structural regression checks; not agent or physical acceptance."""
import json
import re
import shutil
import tempfile
import unittest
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
                target = link.split("#", 1)[0]
                if not target or ":" in target:
                    continue
                self.assertTrue((path.parent / target).exists(), (path, target))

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

    def test_no_executable_ke_presets(self):
        for path in (KE / "skills").rglob("*"):
            if path.is_file():
                self.assertEqual(path.suffix, ".md", path)

    def test_generic_does_not_require_ke(self):
        for path in GENERIC.glob("skills/*/SKILL.md"):
            content = path.read_text(encoding="utf-8")
            self.assertNotRegex(content, r"\]\([^)]*ender-3-v3-ke/")

    def test_distinct_skill_names(self):
        def names(plugin):
            return {p.parent.name for p in plugin.glob("skills/*/SKILL.md")}
        self.assertFalse(names(KE) & names(GENERIC))


if __name__ == "__main__":
    unittest.main()
