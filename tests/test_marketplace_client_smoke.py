"""Offline contract tests for the opt-in real-client harness; no client required."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import client_smoke as smoke


class ClientSmokeTests(unittest.TestCase):
    def test_environment_excludes_credentials(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
            "OPENAI_API_KEY": "secret", "ANTHROPIC_API_KEY": "secret", "GH_TOKEN": "secret",
            "SUPABASE_SERVICE_ROLE_KEY": "secret", "SSH_AUTH_SOCK": "secret",
        }):
            env = smoke.isolated_environment(Path(tmp))
            for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GH_TOKEN",
                        "SUPABASE_SERVICE_ROLE_KEY", "SSH_AUTH_SOCK"):
                self.assertNotIn(key, env)
            self.assertTrue(Path(env["CODEX_HOME"]).is_relative_to(Path(tmp).resolve()))
            self.assertTrue(Path(env["CLAUDE_CONFIG_DIR"]).is_relative_to(Path(tmp).resolve()))

    def test_client_installation_requires_exact_identity_and_enabled_state(self):
        row = {"pluginId": "p@m", "installed": True, "enabled": True}
        self.assertEqual(smoke.installed_row([row], "codex", "p@m"), row)
        for bad in ([row, row], [], [dict(row, enabled=False)], [dict(row, installed=False)]):
            with self.assertRaises(ValueError):
                smoke.installed_row(bad, "codex", "p@m")
        with self.assertRaises(ValueError):
            smoke.installed_row([{"id": "p@m", "scope": "user", "enabled": True,
                                  "errors": ["load failure"]}], "claude", "p@m")

    def test_json_schema_is_not_guessed(self):
        self.assertEqual(smoke.installed_rows('{"installed":[]}', "codex"), [])
        self.assertEqual(smoke.installed_rows('[]', "claude"), [])
        with self.assertRaises(ValueError):
            smoke.installed_rows('{"plugins":[]}', "codex")

    def test_inventory_requires_correct_count_and_exact_names(self):
        raw = "Component inventory\nSkills (2) foo, bar\nProjected token cost\n"
        smoke.verify_inventory(raw, ["foo", "bar"])
        for bad in (raw.replace("bar", "bar-extra"), raw.replace("(2)", "(3)"),
                    "Component inventory\nSkills (2) foo\nProjected token cost\nbar"):
            with self.assertRaises(ValueError):
                smoke.verify_inventory(bad, ["foo", "bar"])

    def test_codex_discovery_uses_identity_enabled_state_and_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            skill = root / "skills/foo/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("test", encoding="utf-8")
            expected = {"skills": ["foo"], "skill_paths": {"foo": "skills/foo/SKILL.md"}}
            entry = {"name": "p:foo", "pluginId": "p@m", "enabled": True, "path": str(skill)}
            result = {"data": [{"cwd": str(root), "errors": [], "skills": [entry]}]}
            smoke.verify_codex_inventory(result, root, "p@m", root, expected)
            for changes in ({"enabled": False}, {"pluginId": "p@other"}, {"name": "p:bar"},
                            {"path": str(root)}):
                result["data"][0]["skills"] = [dict(entry, **changes)]
                with self.assertRaises(ValueError):
                    smoke.verify_codex_inventory(result, root, "p@m", root, expected)

    def test_resource_integrity_and_containment(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            root = base / "sandbox"
            root.mkdir()
            resource = root / "SKILL.md"
            resource.write_text("test", encoding="utf-8")
            expected = {"hashes": {"SKILL.md": smoke.digest(resource)}}
            self.assertEqual(smoke.verify_resources(str(root), root, expected), 1)
            with self.assertRaises(ValueError):
                smoke.verify_resources(str(base), root, expected)
            resource.write_text("changed", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "differs"):
                smoke.verify_resources(str(root), root, expected)

    def test_stage_real_checkout_all_managed_without_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "market"
            market, expected = smoke.stage(smoke.ROOT, target, "codex", True)
            self.assertIn("3d-printing", expected)
            self.assertIn("print-cost-estimation", expected["3d-printing"]["skills"])
            self.assertEqual(market, smoke.read_json(target / smoke.CODEX)["name"])
            self.assertFalse((target / ".git").exists())


if __name__ == "__main__":
    unittest.main()
