"""Isolated positive and negative marketplace validation cases."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.validate_marketplace import CODEX, CLAUDE, Invalid, validate

ROOT = Path(__file__).resolve().parents[1]


class MarketplaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='validação teste ')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.plugin = self.root / "plugins/tools/example"
        self.skill = self.plugin / "skills/sample/SKILL.md"
        self.manifest = "plugins/tools/example/.codex-plugin/plugin.json"
        self.claude_manifest = "plugins/tools/example/.claude-plugin/plugin.json"
        self.write(CODEX, {"name": "test-market", "interface": {"displayName": "Test"},
                           "plugins": [{"name": "example",
                                        "source": {"source": "local", "path": "./plugins/tools/example"},
                                        "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                                        "category": "Tools"}]})
        self.write(CLAUDE, {"name": "test-market", "owner": {"name": "test"},
                            "plugins": [{"name": "example", "description": "Example",
                                         "source": "./plugins/tools/example", "category": "Tools"}]})
        common = {"name": "example", "description": "Example", "version": "1.0.0"}
        self.write(self.manifest, dict(common, skills="./skills/",
                                      interface={"displayName": "Example", "category": "Tools"}))
        self.write(self.claude_manifest, common)
        self.skill.parent.mkdir(parents=True)
        self.skill.write_text("---\nname: sample\ndescription: Example skill\n---\n# Sample\n",
                              encoding="utf-8")

    def write(self, path, data):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(data), encoding="utf-8")

    def edit(self, path, change):
        data = json.loads((self.root / path).read_text(encoding="utf-8"))
        change(data)
        self.write(path, data)

    def fails(self, message):
        with self.assertRaisesRegex(Invalid, message):
            validate(self.root)

    def test_valid(self):
        self.assertEqual(validate(self.root), 1)

    def test_repository(self):
        self.assertGreater(validate(ROOT), 0)

    def test_invalid_json(self):
        (self.root / CODEX).write_text("{", encoding="utf-8")
        self.fails("marketplace.json")

    def test_duplicate_json_key(self):
        (self.root / CODEX).write_text('{"name":"a","name":"b"}', encoding="utf-8")
        self.fails("duplicate JSON key")

    def test_missing_catalog(self):
        (self.root / CLAUDE).unlink()
        self.fails("missing or invalid path")

    def test_missing_manifest(self):
        (self.root / self.manifest).unlink()
        self.fails("missing or invalid path")

    def test_wrong_type(self):
        self.edit(CODEX, lambda d: d.update(plugins="invalid"))
        self.fails("plugins must be a list")

    def test_duplicate_plugin(self):
        self.edit(CODEX, lambda d: d["plugins"].append(copy.deepcopy(d["plugins"][0])))
        self.fails("duplicate plugin name")

    def test_missing_policy(self):
        self.edit(CODEX, lambda d: d["plugins"][0].pop("policy"))
        self.fails("policy")

    def test_unsafe_paths(self):
        for raw in ("../example", "/tmp/example", "C:/example", r"C:\example", "./plugins/../plugins/tools/example"):
            with self.subTest(raw=raw):
                self.edit(CODEX, lambda d: d["plugins"][0]["source"].update(path=raw))
                self.fails("relative path|traversal")

    def test_missing_source(self):
        self.edit(CODEX, lambda d: d["plugins"][0]["source"].update(path="./plugins/missing"))
        self.fails("missing or invalid path")

    def test_symlink_escape(self):
        outside = self.root / "outside"
        outside.mkdir()
        link = self.plugin / "external"
        try:
            link.symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        self.edit(self.manifest, lambda d: d.update(skills="./external"))
        self.fails("escapes allowed directory")

    def test_catalog_mismatch(self):
        self.edit(CLAUDE, lambda d: d.update(name="other"))
        self.fails("marketplace names differ")

    def test_reserved_claude_marketplace_name(self):
        for identifier in ("agent-skills", "claude-plugins-official",
                           "claude-plugin-directory", "inline", "constructor",
                           "claudeai-example"):
            with self.subTest(identifier=identifier):
                # Both catalogs agree, so equality alone cannot catch this.
                for path in (CODEX, CLAUDE):
                    self.edit(path, lambda d: d.update(name=identifier))
                self.fails("reserved Claude marketplace name")

    def test_custom_marketplace_name(self):
        for path in (CODEX, CLAUDE):
            self.edit(path, lambda d: d.update(name="mathbreder-skills"))
        self.assertEqual(validate(self.root), 1)

    def test_category_mismatch(self):
        self.edit(CLAUDE, lambda d: d["plugins"][0].update(category="Other"))
        self.fails("categories differ")

    def test_wrong_manifest_name(self):
        self.edit(self.manifest, lambda d: d.update(name="other"))
        self.fails("name differs")

    def test_invalid_version(self):
        self.edit(self.manifest, lambda d: d.update(version="01.0.0"))
        self.fails("invalid SemVer")

    def test_version_divergence(self):
        self.edit(self.manifest, lambda d: d.update(version="2.0.0"))
        self.fails("versions differ")

    def test_description_divergence(self):
        self.edit(self.manifest, lambda d: d.update(description="Different"))
        self.fails("descriptions differ")

    def test_missing_skill(self):
        self.skill.unlink()
        self.fails("missing or invalid path")

    def test_bad_frontmatter(self):
        self.skill.write_text("---\nname: sample\ndescription: [\n---\n# Sample\n", encoding="utf-8")
        self.fails("invalid skill frontmatter")

    def test_skill_name_mismatch(self):
        self.skill.write_text("---\nname: wrong\ndescription: Example\n---\n# Sample\n", encoding="utf-8")
        self.fails("skill name differs")

    def test_reference(self):
        ref = self.skill.parent / "references/example.md"
        ref.parent.mkdir()
        ref.write_text("# Example", encoding="utf-8")
        with self.skill.open("a", encoding="utf-8") as file:
            file.write("\nSee [example](references/example.md).\n")
        self.assertEqual(validate(self.root), 1)
        ref.unlink()
        self.fails("missing or invalid path")

    def test_missing_code_reference(self):
        with self.skill.open("a", encoding="utf-8") as file:
            file.write("\nRead \x60references/missing.md\x60.\n")
        self.fails("missing or invalid path")

    def test_cross_plugin_reference(self):
        ref = self.plugin / "references/example.md"
        ref.parent.mkdir()
        ref.write_text("# Example", encoding="utf-8")
        with self.skill.open("a", encoding="utf-8") as file:
            file.write("\nRead \x60example:references/example.md\x60.\n")
        self.assertEqual(validate(self.root), 1)
        ref.unlink()
        self.fails("missing or invalid path")

    def test_unknown_cross_plugin(self):
        with self.skill.open("a", encoding="utf-8") as file:
            file.write("\nRead \x60unknown:references/example.md\x60.\n")
        self.fails("unknown referenced plugin")

    def test_reference_escape(self):
        outside = self.root / "outside.md"
        outside.write_text("# Outside", encoding="utf-8")
        with self.skill.open("a", encoding="utf-8") as file:
            file.write("\nSee [outside](../../../../../outside.md).\n")
        self.fails("escapes allowed directory")

    def test_declared_missing_component(self):
        self.edit(self.manifest, lambda d: d.update(mcpServers="./missing.json"))
        self.fails("missing or invalid path")

    def test_inline_claude_component(self):
        self.edit(self.claude_manifest, lambda d: d.update(mcpServers={"sample": {"command": "example"}}))
        self.assertEqual(validate(self.root), 1)

    def test_cli_exit_codes_even_under_optimized_python(self):
        command = [sys.executable, "-O", str(ROOT / "scripts/validate_marketplace.py"),
                   "--root", str(self.root)]
        self.assertEqual(subprocess.run(command, capture_output=True).returncode, 0)
        (self.root / self.manifest).unlink()
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Marketplace validation failed:", result.stderr)


if __name__ == "__main__":
    unittest.main()
