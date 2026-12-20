"""Offline regression tests for batch checkpoints."""
import copy
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "plugins/specialized/3d-printing/scripts/batch_manifest.py"
spec = importlib.util.spec_from_file_location("batch_manifest", SCRIPT)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class BatchManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "batch.json"
        self.plan = dict(sources={"part": "a" * 64}, components=[],
                         transforms={}, profiles={}, output_kind="3mf")
        self.doc = dict(version=1, batch_id="batch",
                        items={"a": m.new_item(self.plan), "b": m.new_item(self.plan)})

    def test_restart_unknown_job(self):
        self.doc["items"]["a"]["job"] = {"state": "unknown"}
        m.save(self.path, self.doc)
        restored = m.load(self.path)
        self.assertEqual(m.resume_action(restored["items"]["a"]), "reconcile")
        self.assertEqual(m.resume_action(restored["items"]["b"]), "resume_pending")

    def test_completed_requires_verification(self):
        item = self.doc["items"]["a"]
        for stage in m.STAGES:
            item["checks"][stage] = {"state": "pass", "evidence": "recorded"}
        m.save(self.path, self.doc)
        self.assertEqual(m.resume_action(m.load(self.path)["items"]["a"]), "verify_checkpoint")

    def test_interrupted_replace_preserves_previous_checkpoint(self):
        m.save(self.path, self.doc)
        before = self.path.read_bytes()
        self.doc["items"]["a"]["job"]["state"] = "unknown"
        with patch.object(m.os, "replace", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                m.save(self.path, self.doc)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(m.load(self.path)["items"]["a"]["job"]["state"], "idle")
        self.assertEqual(list(self.path.parent.glob(".batch-*")), [])

    def test_replan_preserves_unrelated_item(self):
        a = self.doc["items"]["a"]
        a["outputs"] = {"file": "old"}
        a["checks"]["geometry"] = {"state": "pass", "evidence": "old"}
        a["observed"] = {"statistics": {"seconds": 120}}
        b = self.doc["items"]["b"]
        artifact = self.path.parent / "b.3mf"
        artifact.write_bytes(b"synthetic artifact")
        b["observed"] = {"statistics": {"seconds": 90}, "objects": ["b"]}
        b["outputs"] = {"project": {"path": str(artifact), "sha256": m.file_hash(artifact)}}
        for stage in m.STAGES:
            b["checks"][stage] = {"state": "pass", "evidence": {"stage": stage}}
        b["checks"]["physical"] = {"state": "not_applicable", "evidence": "offline project only"}
        b["job"] = {"state": "terminal", "id": "synthetic-job"}
        m.save(self.path, self.doc)
        checkpoint = m.load(self.path)
        validated_b = copy.deepcopy(checkpoint["items"]["b"])
        self.assertEqual(m.resume_action(validated_b), "verify_checkpoint")
        checkpoint["items"]["a"] = m.replan(
            checkpoint["items"]["a"], dict(self.plan, profiles={"new": "profile"}))
        m.save(self.path, checkpoint)
        restored = m.load(self.path)
        self.assertEqual(restored["items"]["b"], validated_b)
        self.assertEqual(m.resume_action(restored["items"]["b"]), "verify_checkpoint")
        self.assertEqual(restored["items"]["b"]["outputs"]["project"]["sha256"], m.file_hash(artifact))
        self.assertEqual(restored["items"]["a"]["outputs"], {})
        self.assertEqual(restored["items"]["a"]["observed"], {})
        self.assertEqual(m.resume_action(restored["items"]["a"]), "resume_pending")
        self.assertTrue(all(c["state"] == "pending" for c in restored["items"]["a"]["checks"].values()))

    def test_active_job_blocks_replan(self):
        for state in ("unknown", "running", "blocked"):
            item = m.new_item(self.plan)
            item["job"]["state"] = state
            with self.subTest(state=state), self.assertRaises(ValueError):
                m.replan(item, dict(self.plan, output_kind="stl"))

    def test_corrupt_and_duplicate_json(self):
        for raw in ('{', '{"version":1,"version":1}'):
            self.path.write_text(raw, encoding="utf-8")
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                m.load(self.path)
            self.assertEqual(self.path.read_text(encoding="utf-8"), raw)

    def test_invalid_object_keys_preserve_checkpoint(self):
        m.save(self.path, self.doc)
        previous = self.path.read_bytes()
        baseline = m.load(self.path)
        # JSON coerces integer keys to strings; a collision used to create
        # duplicate keys that load() rejects after the valid file was replaced.
        for field, bad_value in (
            ("observed", {1: "a", "1": "b"}),
            ("outputs", {"project": [{False: "not a string"}]}),
            ("errors", [{"nested": ({3: "value"},)}]),
            ("observed", {1: "no collision, still invalid"}),
        ):
            doc = copy.deepcopy(baseline)
            doc["items"]["a"][field] = bad_value
            with self.subTest(field=field, bad_value=bad_value):
                with self.assertRaisesRegex(ValueError, "JSON object keys must be strings"):
                    m.save(self.path, doc)
                self.assertEqual(self.path.read_bytes(), previous)
                self.assertEqual(m.load(self.path), baseline)
                self.assertEqual(list(self.path.parent.glob(".batch-*")), [])

    def test_invalid_checks(self):
        for bad in (None, [], 42, "checks"):
            doc = copy.deepcopy(self.doc)
            doc["items"]["a"]["checks"] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                m.validate(doc)
        for bad in (None, [], 42, {"state": []}, {"state": "pass"}):
            doc = copy.deepcopy(self.doc)
            doc["items"]["a"]["checks"]["geometry"] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                m.validate(doc)

    def test_nonfinite_json(self):
        for literal in ("NaN", "Infinity", "-Infinity", "1e999"):
            doc = copy.deepcopy(self.doc)
            doc["items"]["a"]["observed"]["value"] = "PLACEHOLDER"
            self.path.write_text(json.dumps(doc).replace('"PLACEHOLDER"', literal), encoding="utf-8")
            with self.subTest(literal=literal), self.assertRaises(ValueError):
                m.load(self.path)


if __name__ == "__main__":
    unittest.main()
