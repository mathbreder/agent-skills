"""Independent version synchronization and fail-closed changelog checks."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.create_plugin import create_plugin
from scripts.sync_plugin_versions import sync
from scripts.validate_marketplace import Invalid

ROOT = Path(__file__).resolve().parents[1]


class VersionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="plugin versões ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / "plugins").mkdir()
        self.first = create_plugin(self.root, "first", "tools", "First")
        self.second = create_plugin(self.root, "second", "tools", "Second")

    def edit(self, path, **changes):
        data = json.loads(path.read_text(encoding="utf-8"))
        data.update(changes)
        path.write_text(json.dumps(data), encoding="utf-8")

    def bump(self, plugin, version="0.2.0", status="candidate", note="- New feature."):
        self.edit(plugin / "version.json", version=version, release_status=status)
        path = plugin / "CHANGELOG.md"
        old = path.read_text(encoding="utf-8")
        path.write_text(old.replace("## [0.1.0-dev]", f"## [{version}] - {status}\n\n{note}\n\n## [0.1.0-dev]", 1),
                        encoding="utf-8")

    def manifests(self, plugin):
        return [plugin / f".{client}-plugin/plugin.json" for client in ("codex", "claude")]

    def snapshot(self, plugin):
        return {p.relative_to(plugin).as_posix(): p.read_bytes()
                for p in plugin.rglob("*") if p.is_file()}

    def test_repository(self):
        self.assertEqual(sync(ROOT, check=True), [])

    def test_independent_bump(self):
        other = self.snapshot(self.second)
        before = [json.loads(p.read_text(encoding="utf-8")) for p in self.manifests(self.first)]
        self.bump(self.first)
        with self.assertRaisesRegex(Invalid, "version drift"):
            sync(self.root, check=True)
        self.assertEqual(set(sync(self.root, plugin="first")), set(self.manifests(self.first)))
        for old, path in zip(before, self.manifests(self.first)):
            old["version"] = "0.2.0"
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), old)
        self.assertEqual(self.snapshot(self.second), other)
        self.assertEqual(sync(self.root, check=True), [])
        self.assertEqual(sync(self.root), [])

    def test_check_is_read_only(self):
        self.bump(self.first)
        before = self.snapshot(self.first)
        with self.assertRaisesRegex(Invalid, "version drift"):
            sync(self.root, check=True)
        self.assertEqual(self.snapshot(self.first), before)

    def test_invalid_semver(self):
        self.edit(self.first / "version.json", version="01.0")
        with self.assertRaisesRegex(Invalid, "invalid SemVer"):
            sync(self.root)

    def test_missing_version_file(self):
        (self.first / "version.json").unlink()
        with self.assertRaisesRegex(Invalid, "missing or invalid path"):
            sync(self.root)

    def test_missing_changelog(self):
        (self.first / "CHANGELOG.md").unlink()
        with self.assertRaisesRegex(Invalid, "missing or unsafe changelog"):
            sync(self.root)

    def test_wrong_changelog_heading(self):
        self.edit(self.first / "version.json", version="0.2.0")
        with self.assertRaisesRegex(Invalid, "current heading"):
            sync(self.root)

    def test_duplicate_version(self):
        path = self.first / "CHANGELOG.md"
        with path.open("a", encoding="utf-8") as stream:
            stream.write("\n## [0.1.0-dev] - candidate\n\n- Duplicate.\n")
        with self.assertRaisesRegex(Invalid, "duplicate changelog version"):
            sync(self.root)

    def test_verified_needs_evidence(self):
        self.bump(self.first, status="verified")
        with self.assertRaisesRegex(Invalid, "Verification entry"):
            sync(self.root)

    def test_verified_with_evidence(self):
        self.bump(self.first, status="verified", note="- New feature.\n- Verification: synthetic test evidence.")
        sync(self.root)
        self.assertEqual(sync(self.root, check=True), [])

    def test_missing_manifest(self):
        self.manifests(self.first)[0].unlink()
        with self.assertRaisesRegex(Invalid, "missing or invalid path"):
            sync(self.root)

    def test_one_client(self):
        self.edit(self.first / "marketplace.json", clients={"claude": {}})
        self.manifests(self.first)[0].unlink()
        self.bump(self.first)
        self.assertEqual(sync(self.root, plugin="first"), [self.manifests(self.first)[1]])

    def test_preflight_prevents_partial_updates(self):
        self.bump(self.first)
        self.edit(self.second / "version.json", version="broken")
        before = self.snapshot(self.first)
        with self.assertRaises(Invalid):
            sync(self.root)
        self.assertEqual(self.snapshot(self.first), before)

    def test_unknown_plugin(self):
        with self.assertRaisesRegex(Invalid, "unknown plugin"):
            sync(self.root, plugin="missing")

    def test_cli(self):
        cmd = [sys.executable, "-B", str(ROOT / "scripts/sync_plugin_versions.py"),
               "--root", str(self.root), "--check"]
        self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
        self.bump(self.first)
        result = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("version drift", result.stderr)


if __name__ == "__main__":
    unittest.main()
