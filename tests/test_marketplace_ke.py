"""Structural acceptance for the KE development plugin."""
import json
import unittest
from pathlib import Path

from scripts.generate_marketplace import catalog_data, validate_managed
from scripts.validate_marketplace import CODEX, CLAUDE

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/specialized/ender-3-v3-ke"


class EnderKECandidateTests(unittest.TestCase):
    def test_managed_discovery(self):
        validate_managed(ROOT)
        for catalog in catalog_data(ROOT, include_development=True):
            entries = [p for p in catalog["plugins"] if p["name"] == PLUGIN.name]
            self.assertEqual(len(entries), 1)

    def test_publication_matches_descriptor(self):
        descriptor = json.loads((PLUGIN / "marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(descriptor["status"], "development")
        for catalog in catalog_data(ROOT):
            self.assertNotIn(PLUGIN.name, {p["name"] for p in catalog["plugins"]})
        for relative in (CODEX, CLAUDE):
            with self.subTest(catalog=relative):
                catalog = json.loads((ROOT / relative).read_text(encoding="utf-8"))
                self.assertNotIn(PLUGIN.name, {p["name"] for p in catalog["plugins"]})

    def test_independent_manifests(self):
        for client in ("codex", "claude"):
            manifest = json.loads((PLUGIN / f".{client}-plugin/plugin.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["name"], PLUGIN.name)
            self.assertFalse(manifest.get("dependencies"))
            self.assertFalse(manifest.get("mcpServers"))
        self.assertTrue((PLUGIN / "skills/ke-hardware/SKILL.md").is_file())
        self.assertFalse((PLUGIN / ".mcp.json").exists())


if __name__ == "__main__":
    unittest.main()
