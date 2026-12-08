"""Offline migration checks using disposable Git repositories and fake state."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts import check_legacy_migration as migration


class LegacyMigrationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="legacy migration ação ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.origin = self.root / "origin"
        self.origin.mkdir()
        self.git(self.origin, "init", "-q")
        self.git(self.origin, "config", "user.name", "Fixture")
        self.git(self.origin, "config", "user.email", "fixture@example.invalid")
        self.git(self.origin, "config", "commit.gpgsign", "false")
        (self.origin / "sample.txt").write_text("fixture", encoding="utf-8")
        self.git(self.origin, "add", "sample.txt")
        self.git(self.origin, "commit", "-qm", "fixture")
        self.repo = self.root / "clone with spaces"
        self.git(self.root, "clone", "-q", str(self.origin), str(self.repo))

    def git(self, repo, *args):
        return subprocess.run(["git", "-C", str(repo), *args], check=True,
                              capture_output=True, text=True, timeout=30).stdout

    def test_inventory_and_sql_unchanged(self):
        report = migration.inventory()
        self.assertGreaterEqual(report["mapped_files"], 16)
        self.assertTrue(report["sql_files_equal"])
        self.assertTrue(report["legacy_snapshot_retained"])

    def test_absent_queue_does_not_create_state(self):
        path = migration.queue_location(self.repo)
        self.assertFalse(path.parent.exists())
        report = migration.preflight(self.repo)
        self.assertFalse(report["local_queue_present"])
        self.assertFalse(report["central_backend_checked"])
        self.assertFalse(path.parent.exists())

    def test_clone_worktree_and_profile_switch_preserve_fixture_state(self):
        path = migration.queue_location(self.repo)
        path.parent.mkdir()
        payload = b'{"fixture":true,"items":[{"number":7,"state":"in_progress"},{"number":8,"state":"waiting"}]}'
        path.write_bytes(payload)
        # Synthetic private profile, not a real client format or credential.
        profile = self.root / "private-profile.json"
        state = {"enabled": ["breder-github-workflow"], "credential": "fixture-not-a-secret",
                 "project_ref": "fixture-only", "schema": "breder_queue"}
        profile.write_text(json.dumps(state), encoding="utf-8")
        before = profile.read_bytes()
        worktree = self.root / "worktree with spaces"
        self.git(self.repo, "worktree", "add", "--detach", str(worktree), "HEAD")
        self.assertEqual(migration.queue_location(worktree), path)
        self.assertTrue(migration.preflight(worktree)["local_queue_present"])
        self.assertEqual(profile.read_bytes(), before)
        # Simulate disabling the old plugin and enabling the successors.
        state["enabled"] = ["github-workflow", "project-quality-devops"]
        profile.write_text(json.dumps(state), encoding="utf-8")
        after = profile.read_bytes()
        self.assertEqual(migration.queue_location(self.repo), path)
        self.assertFalse(migration.preflight(worktree)["credentials_read"])
        self.assertEqual(profile.read_bytes(), after)
        self.assertEqual(json.loads(after)["credential"], json.loads(before)["credential"])
        self.assertEqual(json.loads(after)["project_ref"], json.loads(before)["project_ref"])
        self.assertEqual(json.loads(after)["schema"], "breder_queue")
        self.git(self.repo, "worktree", "remove", str(worktree))
        self.assertEqual(path.read_bytes(), payload)
        self.assertEqual(self.git(self.repo, "status", "--porcelain"), "")
        # Synthetic rollback restores only the plugin selection, not queue data.
        profile.write_bytes(before)
        self.assertEqual(path.read_bytes(), payload)

    def test_unsafe_queue_type_rejected(self):
        path = migration.queue_location(self.repo)
        path.mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "unexpected queue path type"):
            migration.preflight(self.repo)

    def test_linked_queue_rejected(self):
        path = migration.queue_location(self.repo)
        path.parent.mkdir()
        outside = self.root / "outside.json"
        outside.write_text("fixture", encoding="utf-8")
        try:
            path.symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        with self.assertRaisesRegex(ValueError, "linked queue path"):
            migration.preflight(self.repo)
        self.assertEqual(outside.read_text(encoding="utf-8"), "fixture")


if __name__ == "__main__":
    unittest.main()
