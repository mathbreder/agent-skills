"""Offline release-plan contracts; no remote commands or release mutations."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import plan_plugin_release as release
from scripts.create_plugin import create_plugin

SHA = "a" * 40


class ReleasePlanTests(unittest.TestCase):
    def fixture(self, **overrides):
        data = dict(plugin="plugins/tools/example", identifier="example",
                    descriptor={"status": "published", "clients": {"codex": {}, "claude": {}}},
                    version="1.2.3", status="verified", pending=[], notes="- Feature.\n",
                    evidence=["reviewed tests"], refs={}, releases=set(), local_tags=set(),
                    ci={"same_main_success": True}, runtime_reference="reviewed log #1")
        data.update(overrides)
        return release.entry(**data)

    def plan(self, **changes):
        return {"schema": 1, "repository": "demo/example", "main_sha": SHA,
                "ci": {"same_main_success": True}, "plugins": [self.fixture(**changes)]}

    def test_verified_release_plan_and_explicit_approval(self):
        plan = self.plan()
        item = plan["plugins"][0]
        self.assertTrue(item["eligible_for_manual_approval"])
        self.assertEqual(item["tag"], "example/v1.2.3")
        result = release.approve(plan, release.plan_digest(plan), item["tag"] + "@" + SHA)
        self.assertIn("no tag or release created", result["status"])
        self.assertIn("--verify-tag", result["manual_commands"][2])
        self.assertNotIn("--force", str(result["manual_commands"]))

    def test_every_blocker_rejects_approval(self):
        for changes in (
            {"status": "candidate"}, {"version": "1.2.3-dev"}, {"version": "1.2.3+build"},
            {"descriptor": {"status": "development", "clients": {"codex": {}}}},
            {"pending": ["- Pending change."]}, {"refs": {"refs/tags/example/v1.2.3": SHA}},
            {"local_tags": {"example/v1.2.3"}}, {"releases": {"example/v1.2.3"}},
            {"ci": None}, {"ci": {"same_main_success": False}}, {"evidence": []},
            {"runtime_reference": None},
        ):
            with self.subTest(changes=changes):
                plan = self.plan(**changes)
                self.assertFalse(plan["plugins"][0]["eligible_for_manual_approval"])
                with self.assertRaisesRegex(ValueError, "release blocked"):
                    release.approve(plan, release.plan_digest(plan), plan["plugins"][0]["tag"] + "@" + SHA)

    def test_changed_digest_or_wrong_confirmation(self):
        plan = self.plan()
        digest = release.plan_digest(plan)
        plan["plugins"][0]["notes"] += "new text"
        with self.assertRaisesRegex(ValueError, "digest changed"):
            release.approve(plan, digest, "example/v1.2.3@" + SHA)
        with self.assertRaisesRegex(ValueError, "confirmation"):
            release.approve(plan, release.plan_digest(plan), "yes")
        plan["plugins"].append(copy.deepcopy(plan["plugins"][0]))
        with self.assertRaisesRegex(ValueError, "exactly one"):
            release.approve(plan, release.plan_digest(plan), "example/v1.2.3@" + SHA)

    def test_ci_requires_exact_sha_branch_workflow_and_success(self):
        valid = dict(head_sha=SHA, head_branch="main", path=release.WORKFLOW,
                     event="push", status="completed", conclusion="success")
        import json
        with patch.object(release, "command", return_value=json.dumps(valid)):
            self.assertTrue(release.ci_record(Path("."), "demo/example", "123", SHA)["same_main_success"])
        for changes in ({"head_sha": "b"*40}, {"head_branch": "feature"},
                        {"event": "pull_request"}, {"conclusion": "failure"},
                        {"path": ".github/workflows/other.yml"}, {"status": "in_progress"}):
            with patch.object(release, "command", return_value=json.dumps(dict(valid, **changes))):
                self.assertFalse(release.ci_record(Path("."), "demo/example", "123", SHA)["same_main_success"])

    def test_remote_inventory_reads_all_release_pages_and_refs(self):
        import json
        refs = SHA + "\trefs/heads/main\n" + SHA + "\trefs/tags/example/v1.2.3\n"
        with patch.object(release, "command", side_effect=[
                refs, json.dumps([[{"tag_name": "old/v1.0.0"}], [{"tag_name": "draft/v2.0.0"}]])]):
            seen, tags = release.remote_state(Path("."), "demo/example")
        self.assertEqual(seen["refs/heads/main"], SHA)
        self.assertEqual(tags, {"old/v1.0.0", "draft/v2.0.0"})
        with patch.object(release, "command", side_effect=[refs, "{}"]):
            with self.assertRaisesRegex(ValueError, "inventory"):
                release.remote_state(Path("."), "demo/example")

    def test_origin_rejects_credentials_and_other_hosts(self):
        for raw in ("https://secret@github.com/demo/example", "https://example.org/demo/example"):
            with patch.object(release, "command", return_value=raw):
                with self.assertRaises(ValueError):
                    release.repository(Path("."))
        with patch.object(release, "command", return_value="git@github.com:demo/example.git\n"):
            self.assertEqual(release.repository(Path(".")), "demo/example")

    def test_only_current_changelog_and_unreleased(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            (root / "plugins").mkdir()
            plugin = create_plugin(root, "example", "tools", "Example")
            (plugin / "CHANGELOG.md").write_text(
                "# Changelog\n\n## Unreleased\n\n- Pending fix.\n\n"
                "## [1.2.3] - verified\n\n- Feature.\n- Verification: reviewed run.\n\n"
                "## [1.2.2] - historical\n\n- Old change.\n", encoding="utf-8")
            pending, notes, evidence = release.release_sections(plugin, "1.2.3", "verified")
            self.assertEqual(pending, ["- Pending fix."])
            self.assertNotIn("Old change", notes)
            self.assertNotIn("Pending fix", notes)
            self.assertEqual(evidence, ["reviewed run."])
            path = plugin / "CHANGELOG.md"
            path.write_text(path.read_text(encoding="utf-8").replace("- Pending fix.", "- Sem alterações registradas."),
                            encoding="utf-8")
            self.assertEqual(release.release_sections(plugin, "1.2.3", "verified")[0], [])

    def test_clean_exact_main_preflight(self):
        with patch.object(release, "command", return_value=" M file\n"):
            with self.assertRaisesRegex(ValueError, "clean checkout"):
                release.create_plan(Path("."))
        with patch.object(release, "command", side_effect=["", SHA, "https://github.com/demo/example.git"]), \
                patch.object(release, "remote_state", return_value=({"refs/heads/main": "b"*40}, set())):
            with self.assertRaisesRegex(ValueError, "current remote main"):
                release.create_plan(Path("."))


if __name__ == "__main__":
    unittest.main()
