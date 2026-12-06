"""Validate the print-planning candidate even when excluded from public catalogs."""
import json
import unittest
from pathlib import Path

from scripts.validate_marketplace import validate_catalogs

ROOT = Path(__file__).resolve().parents[1]
RELATIVE = "plugins/tools/orcaslicer-print-planning"
PLUGIN = ROOT / RELATIVE


class PrintPlanningSkillContractTests(unittest.TestCase):
    def test_manifest_and_skill_contract(self):
        metadata = json.loads((PLUGIN / "marketplace.json").read_text(encoding="utf-8"))
        name = PLUGIN.name
        common = {"name": name, "category": metadata["category"]}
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
        self.assertEqual(names, {"orcaslicer-print-planning", "openscad-hole-wall-check"})

    def test_no_automatic_mcp_registration(self):
        self.assertFalse((PLUGIN / ".mcp.json").exists())
        for client in ("codex", "claude"):
            manifest = json.loads((PLUGIN / ("." + client + "-plugin") / "plugin.json").read_text(encoding="utf-8"))
            self.assertNotIn("mcpServers", manifest)


if __name__ == "__main__":
    unittest.main()
