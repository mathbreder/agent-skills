"""Validate the 3D-printing package independently of its publication status."""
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
        self.assertTrue(set(["orca-mcp","orca-scene","orca-settings","orca-supports-modifiers","orca-multicolor","orca-slicing","orca-calibration","orca-cad","orca-automation","orca-plugin-development","orca-plate-nesting","orca-cli","openscad-stl","generate-3mf","bambu-3mf","orcaslicer-print-planning","openscad-hole-wall-check","print-cost-estimation","mesh-segmentation"]).issubset(names))

    def test_consolidated_print_planning_references(self):
        self.assertFalse((ROOT / "plugins/tools/orcaslicer-print-planning").exists())
        for skill, references in {
            "orcaslicer-print-planning": ("operations.md", "acceptance.md"),
            "openscad-hole-wall-check": ("measurement.md", "acceptance.md"),
            "mesh-segmentation": ("joints.md", "acceptance.md"),
        }.items():
            directory = PLUGIN / "skills" / skill
            body = (directory / "SKILL.md").read_text(encoding="utf-8")
            for reference in references:
                self.assertTrue((directory / "references" / reference).is_file())
                self.assertIn("references/" + reference, body)

    def test_fine_detail_validation_contract(self):
        directory = PLUGIN / "skills" / "orca-fine-detail-printing"
        body = (directory / "SKILL.md").read_text(encoding="utf-8")
        scenarios = (directory / "references" / "acceptance.md").read_text(encoding="utf-8")
        canonical = (PLUGIN / "skills/orca-slicing/SKILL.md").read_text(encoding="utf-8")
        for state in ("geometry_validated", "layout_validated", "slice_succeeded",
                      "preview_validated", "artifact_validated", "physical_tested"):
            self.assertIn(f"| {state} |", canonical)
            self.assertIn(f"| {state} |", body)
        for reference in ("../orca-slicing/SKILL.md#validation-states",
                          "../orca-mcp/references/recovery.md",
                          "../orca-scene/references/mesh-checks.md",
                          "references/ender-3-v3-ke-pla.md",
                          "references/acceptance.md"):
            self.assertIn(reference, body)
            self.assertTrue((directory / reference.split("#")[0]).is_file())
        for scenario in ("wrong face or count", "preview unavailable",
                         "changes layer height or material", "pilot-only validation",
                         "Save/export response lost"):
            self.assertIn(scenario, scenarios)

    def test_no_automatic_mcp_registration(self):
        self.assertFalse((PLUGIN / ".mcp.json").exists())
        for client in ("codex", "claude"):
            manifest = json.loads((PLUGIN / ("." + client + "-plugin") / "plugin.json").read_text(encoding="utf-8"))
            self.assertNotIn("mcpServers", manifest)


if __name__ == "__main__":
    unittest.main()
