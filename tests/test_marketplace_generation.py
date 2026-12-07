"""Test deterministic publication, stale detection and validation before writes."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.create_plugin import create_plugin
from scripts.generate_marketplace import CONFIG, DESCRIPTOR, generate, render, validate_managed
from scripts.validate_marketplace import CLAUDE, CODEX, Invalid, validate

ROOT = Path(__file__).resolve().parents[1]


class GenerationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="marketplace geração ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / "plugins").mkdir()
        for relative in (CODEX, CLAUDE):
            (self.root / relative).parent.mkdir(parents=True, exist_ok=True)
        self.write(self.root / CONFIG, {
            "codex": {"name": "test", "interface": {"displayName": "Test"}},
            "claude": {"name": "test", "owner": {"name": "test"}},
        })

    def write(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding="utf-8")

    def edit(self, path, **changes):
        value = json.loads(path.read_text(encoding="utf-8"))
        value.update(changes)
        self.write(path, value)

    def plugin(self, identifier="example", category="tools", publish=True):
        plugin = create_plugin(self.root, identifier, category, "Descrição " + identifier)
        if publish:
            self.edit(plugin / DESCRIPTOR, status="published")
        return plugin

    def snapshot(self):
        return {p: (self.root / p).read_bytes() for p in (CODEX, CLAUDE)}

    def test_repository_generated(self):
        self.assertEqual(generate(ROOT, check=True), [])

    def test_determinism_and_order(self):
        self.plugin("zebra", "aaa")
        self.plugin("alpha", "zzz")
        self.assertEqual(set(generate(self.root)), {CODEX, CLAUDE})
        original = self.snapshot()
        self.assertEqual(generate(self.root), [])
        self.assertEqual(generate(self.root, check=True), [])
        self.assertEqual(self.snapshot(), original)
        for data in original.values():
            self.assertEqual([p["name"] for p in json.loads(data)["plugins"]],
                             ["alpha", "zebra"])
        self.assertEqual(validate(self.root), 2)

    def test_scaffold_excluded_until_published(self):
        draft = self.plugin("draft", publish=False)
        self.plugin("ready")
        (self.root / "templates/plugin").mkdir(parents=True)
        (self.root / "skills/legacy").mkdir(parents=True)
        self.write(self.root / "templates/plugin/marketplace.json", {"invalid": True})
        generate(self.root)
        self.assertEqual([p["name"] for p in json.loads(self.snapshot()[CODEX])["plugins"]], ["ready"])
        self.edit(draft / DESCRIPTOR, status="published")
        with self.assertRaisesRegex(Invalid, "stale catalogs"):
            generate(self.root, check=True)
        generate(self.root)
        self.assertEqual(validate(self.root), 2)

    def test_single_client_and_options(self):
        plugin = self.plugin()
        self.edit(plugin / DESCRIPTOR, clients={"claude": {"keywords": ["demo"]}})
        (plugin / ".codex-plugin/plugin.json").unlink()
        generate(self.root)
        data = self.snapshot()
        self.assertEqual(json.loads(data[CODEX])["plugins"], [])
        self.assertEqual(json.loads(data[CLAUDE])["plugins"][0]["keywords"], ["demo"])
        self.assertEqual(validate(self.root), 1)

    def test_duplicate_names(self):
        import shutil
        first = self.plugin()
        target = self.root / "plugins/other/example"
        target.parent.mkdir()
        shutil.copytree(first, target)
        with self.assertRaisesRegex(Invalid, "duplicate plugin name"):
            render(self.root)

    def test_missing_manifest_preserves_outputs(self):
        plugin = self.plugin()
        generate(self.root)
        before = self.snapshot()
        (plugin / ".claude-plugin/plugin.json").unlink()
        with self.assertRaisesRegex(Invalid, "missing or invalid path"):
            generate(self.root)
        self.assertEqual(self.snapshot(), before)

    def test_description_mismatch(self):
        plugin = self.plugin()
        self.edit(plugin / DESCRIPTOR, description="Different")
        with self.assertRaisesRegex(Invalid, "description differs"):
            render(self.root)

    def test_reserved_override(self):
        plugin = self.plugin()
        self.edit(plugin / DESCRIPTOR, clients={"claude": {"source": "../outside"}})
        with self.assertRaisesRegex(Invalid, "cannot override"):
            render(self.root)

    def test_reserved_marketplace_header_preserves_outputs(self):
        self.plugin()
        generate(self.root)
        before = self.snapshot()
        config_path = self.root / CONFIG
        config = json.loads(config_path.read_text(encoding="utf-8"))
        for client in ("codex", "claude"):
            config[client]["name"] = "agent-skills"
        self.write(config_path, config)
        with self.assertRaisesRegex(Invalid, "reserved Claude marketplace name"):
            generate(self.root)
        self.assertEqual(self.snapshot(), before)

    def test_stale_check_does_not_write(self):
        self.plugin()
        generate(self.root)
        (self.root / CODEX).write_bytes(b"stale")
        before = self.snapshot()
        cmd = [sys.executable, "-B", str(ROOT / "scripts/generate_marketplace.py"),
               "--root", str(self.root), "--check"]
        result = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("stale catalogs", result.stderr)
        self.assertEqual(self.snapshot(), before)
        generate(self.root)
        self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 0)

    def test_client_dependency(self):
        first = self.plugin("first")
        second = self.plugin("second")
        self.edit(second / DESCRIPTOR, clients={"claude": {}})
        skill = first / "skills/first/SKILL.md"
        with skill.open("a", encoding="utf-8") as stream:
            stream.write("\nRead \x60second:skills/second/SKILL.md\x60.\n")
        with self.assertRaisesRegex(Invalid, "unknown referenced plugin"):
            render(self.root)

    def test_unpublish(self):
        plugin = self.plugin()
        generate(self.root)
        self.edit(plugin / DESCRIPTOR, status="development")
        generate(self.root)
        self.assertEqual(validate(self.root), 0)

    def test_all_managed_validated_but_only_public_written(self):
        self.plugin("ready")
        draft = self.plugin("draft", publish=False)
        self.assertEqual(validate_managed(self.root), 2)
        generate(self.root)
        self.assertEqual(validate(self.root), 1)
        before = self.snapshot()
        skill = draft / "skills/draft/SKILL.md"
        skill.unlink()
        with self.assertRaises(Invalid):
            generate(self.root)
        self.assertEqual(self.snapshot(), before)

    def test_development_manifest_mismatch_and_missing_client(self):
        draft = self.plugin("draft", publish=False)
        manifest = draft / ".claude-plugin/plugin.json"
        self.edit(manifest, description="different")
        with self.assertRaisesRegex(Invalid, "description differs"):
            validate_managed(self.root)
        manifest.unlink()
        with self.assertRaisesRegex(Invalid, "missing or invalid path"):
            validate_managed(self.root)

    def test_development_references_are_checked(self):
        draft = self.plugin("draft", publish=False)
        skill = draft / "skills/draft/SKILL.md"
        with skill.open("a", encoding="utf-8") as stream:
            stream.write("\n[Missing](references/missing.md)\n")
        with self.assertRaisesRegex(Invalid, "missing or invalid path"):
            validate_managed(self.root)

    def test_published_cannot_depend_on_development(self):
        first = self.plugin("first")
        self.plugin("second", publish=False)
        skill = first / "skills/first/SKILL.md"
        with skill.open("a", encoding="utf-8") as stream:
            stream.write("\nRead \x60second:skills/second/SKILL.md\x60.\n")
        self.assertEqual(validate_managed(self.root), 2)
        with self.assertRaisesRegex(Invalid, "unknown referenced plugin"):
            render(self.root)

    def test_development_requires_declared_client(self):
        draft = self.plugin("draft", publish=False)
        self.edit(draft / DESCRIPTOR, clients={})
        with self.assertRaisesRegex(Invalid, "at least one declared client"):
            validate_managed(self.root)

    def test_managed_plugin_missing_descriptor_is_rejected(self):
        draft = self.plugin("draft", publish=False)
        (draft / DESCRIPTOR).unlink()
        with self.assertRaisesRegex(Invalid, "requires publication metadata"):
            validate_managed(self.root)

    def test_invalid_development_client_policy(self):
        draft = self.plugin("draft", publish=False)
        self.edit(draft / DESCRIPTOR, clients={"codex": {"policy": {
            "installation": "INVALID", "authentication": "ON_INSTALL"}}})
        with self.assertRaisesRegex(Invalid, "unsupported installation policy"):
            validate_managed(self.root)

    def test_bad_metadata(self):
        plugin = self.plugin()
        self.edit(plugin / DESCRIPTOR, status="typo")
        with self.assertRaisesRegex(Invalid, "unknown status"):
            render(self.root)


if __name__ == "__main__":
    unittest.main()
