"""Validate the unpublished 3D-printing package without exposing it in catalogs."""
import json
import unittest
from pathlib import Path

from scripts.validate_marketplace import validate_catalogs

ROOT = Path(__file__).resolve().parents[1]
RELATIVE = "plugins/specialized/3d-printing"
PLUGIN = ROOT / RELATIVE


class OrcaSkillContractTests(unittest.TestCase):
    def test_candidate_skill_links_and_manifest_contract(self):
        metadata = json.loads((PLUGIN / "marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(metadata["status"], "development")
        common = {"name": "3d-printing", "category": metadata["category"]}
        codex = {
            "name": "test-market", "interface": {"displayName": "Test"},
            "plugins": [dict(common, source={"source": "local", "path": "./" + RELATIVE},
                             policy={"installation": "AVAILABLE", "authentication": "ON_INSTALL"})],
        }
        claude = {
            "name": "test-market", "owner": {"name": "test"},
            "plugins": [dict(common, source="./" + RELATIVE, description=metadata["description"])],
        }
        self.assertEqual(validate_catalogs(ROOT, codex, claude), 1)
        names = {path.parent.name for path in (PLUGIN / "skills").glob("*/SKILL.md")}
        self.assertTrue(set(["orca-mcp","orca-scene","orca-settings","orca-supports-modifiers","orca-multicolor","orca-slicing","orca-calibration","orca-cad","orca-automation","orca-plugin-development","openscad-stl","generate-3mf","bambu-3mf"]).issubset(names))

    def test_no_automatic_mcp_registration(self):
        self.assertFalse((PLUGIN / ".mcp.json").exists())
        for client in ("codex", "claude"):
            manifest = json.loads((PLUGIN / ("." + client + "-plugin") / "plugin.json").read_text(encoding="utf-8"))
            self.assertNotIn("mcpServers", manifest)


if __name__ == "__main__":
    unittest.main()
