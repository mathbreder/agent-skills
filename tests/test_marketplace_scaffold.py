"""Exercise scaffold generation with isolated fixtures and the marketplace validator."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.create_plugin import ScaffoldError, create_plugin
from scripts.validate_marketplace import CLAUDE, CODEX, validate

ROOT = Path(__file__).resolve().parents[1]


class ScaffoldTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="plugin ação teste ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        (self.root / "plugins").mkdir()

    def create(self, name="sample-plugin", category="tools", description="Example"):
        return create_plugin(self.root, name, category, description)

    def write_json(self, relative, data):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")

    def register(self, plugin):
        manifest = json.loads((plugin / ".codex-plugin/plugin.json").read_text(encoding="utf-8"))
        source = "./" + plugin.relative_to(self.root).as_posix()
        common = {"name": manifest["name"], "category": manifest["interface"]["category"]}
        self.write_json(CODEX, {"name": "example", "interface": {"displayName": "Example"},
                                "plugins": [dict(common, source={"source": "local", "path": source},
                                                 policy={"installation": "AVAILABLE",
                                                         "authentication": "ON_INSTALL"})]})
        self.write_json(CLAUDE, {"name": "example", "owner": {"name": "test"},
                                 "plugins": [dict(common, source=source,
                                                  description=manifest["description"])]})

    def test_create_and_validate(self):
        plugin = self.create(description='Descrição com "aspas", café: $ e #')
        paths = {p.relative_to(plugin).as_posix() for p in plugin.rglob("*") if p.is_file()}
        self.assertEqual(paths, {".codex-plugin/plugin.json", ".claude-plugin/plugin.json",
                                 "README.md", "CHANGELOG.md", "marketplace.json", "version.json", "skills/sample-plugin/SKILL.md",
                                 "LICENSE", "LICENSE-SCOPE.md"})
        for filename in ("LICENSE", "LICENSE-SCOPE.md"):
            self.assertEqual((plugin / filename).read_text(encoding="utf-8"),
                             (ROOT / filename).read_text(encoding="utf-8"))
        self.assertFalse((self.root / CODEX).exists())
        self.assertFalse((self.root / CLAUDE).exists())
        self.register(plugin)
        self.assertEqual(validate(self.root), 1)

    def test_preserves_existing_catalogs(self):
        for relative in (CODEX, CLAUDE):
            self.write_json(relative, {"existing": "unchanged"})
        before = [(self.root / p).read_bytes() for p in (CODEX, CLAUDE)]
        self.create()
        self.assertEqual(before, [(self.root / p).read_bytes() for p in (CODEX, CLAUDE)])

    def test_repeat_does_not_overwrite(self):
        plugin = self.create()
        readme = plugin / "README.md"
        readme.write_text("user content", encoding="utf-8")
        with self.assertRaisesRegex(ScaffoldError, "already exists"):
            self.create()
        self.assertEqual(readme.read_text(encoding="utf-8"), "user content")

    def test_global_name_collision(self):
        self.create()
        with self.assertRaisesRegex(ScaffoldError, "already exists"):
            self.create(category="specialized")
        self.assertFalse((self.root / "plugins/specialized").exists())

    def test_case_insensitive_collision(self):
        (self.root / "plugins/tools/Sample-Plugin").mkdir(parents=True)
        with self.assertRaisesRegex(ScaffoldError, "already exists"):
            self.create()

    def test_invalid_names(self):
        for invalid in ("", ".", "..", "../outside", "/absolute", "C:/outside", "a\\b",
                        "Upper", "bad_name", "a--b", "con", "com1", "a"*65):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ScaffoldError):
                    self.create(name=invalid)
        self.assertEqual(list((self.root / "plugins").iterdir()), [])

    def test_invalid_categories(self):
        for invalid in ("../outside", "/tmp", "C:\\temp", "nul", "Bad"):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ScaffoldError):
                    self.create(category=invalid)

    def test_invalid_description(self):
        for invalid in ("", "  ", "line\nbreak", "bad\x00text", "x"*1025):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ScaffoldError):
                    self.create(description=invalid)

    def test_symlink_category_escape(self):
        outside = self.root / "outside"
        outside.mkdir()
        try:
            (self.root / "plugins/tools").symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        with self.assertRaisesRegex(ScaffoldError, "unsafe category"):
            self.create()
        self.assertEqual(list(outside.iterdir()), [])

    def test_case_collision_category(self):
        (self.root / "plugins/Tools").mkdir()
        with self.assertRaisesRegex(ScaffoldError, "category case collision"):
            self.create()

    def test_cli(self):
        cmd = [sys.executable, "-B", str(ROOT / "scripts/create_plugin.py"),
               "--root", str(self.root), "--name", "cli-plugin",
               "--category", "tools", "--description", "CLI example"]
        first = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn("unpublished plugin", first.stdout)
        second = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(second.returncode, 1)
        self.assertIn("already exists", second.stderr)


if __name__ == "__main__":
    unittest.main()
