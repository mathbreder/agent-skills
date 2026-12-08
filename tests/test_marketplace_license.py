"""Keep the selected license and scope with independently installed plugins."""
import unittest
from pathlib import Path

from scripts.sync_plugin_versions import managed_plugins

ROOT = Path(__file__).resolve().parents[1]


class LicenseTests(unittest.TestCase):
    def test_managed_plugins_and_templates_include_license_and_scope(self):
        folders = [path for _, path in managed_plugins(ROOT)] + [ROOT / "templates/plugin"]
        self.assertTrue(folders)
        for filename in ("LICENSE", "LICENSE-SCOPE.md"):
            expected = (ROOT / filename).read_text(encoding="utf-8")
            self.assertTrue(expected.strip())
            for folder in folders:
                with self.subTest(folder=folder.name, filename=filename):
                    path = folder / filename
                    self.assertTrue(path.is_file() and not path.is_symlink())
                    self.assertEqual(path.read_text(encoding="utf-8"), expected)

    def test_full_license_and_scope_markers(self):
        text = (ROOT / "LICENSE").read_text(encoding="utf-8")
        for phrase in ("Apache License", "Version 2.0, January 2004",
                       "END OF TERMS AND CONDITIONS", "APPENDIX:"):
            self.assertIn(phrase, text)
        self.assertIn("Apache-2.0", (ROOT / "LICENSE-SCOPE.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
