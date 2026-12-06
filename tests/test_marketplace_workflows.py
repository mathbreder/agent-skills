"""Structural workflow checks independent of actionlint's GitHub-specific validation."""
from pathlib import Path
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]


class WorkflowSyntaxTests(unittest.TestCase):
    def test_every_workflow_is_valid_yaml(self):
        workflows = ROOT / ".github/workflows"
        paths = sorted([*workflows.glob("*.yml"), *workflows.glob("*.yaml")])
        self.assertTrue(paths)
        for path in paths:
            with self.subTest(workflow=path.name):
                doc = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
                self.assertIsInstance(doc, dict)
                self.assertIn("on", doc)
                self.assertTrue(doc.get("jobs"))

    def test_actionlint_is_independent(self):
        path = ROOT / ".github/workflows/workflow-lint.yml"
        lint = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
        self.assertIn("pull_request", lint["on"])
        self.assertEqual(lint["permissions"], {"contents": "read"})
        self.assertIn("actionlint", lint["jobs"])
        self.assertNotIn("needs", lint["jobs"]["actionlint"])


if __name__ == "__main__":
    unittest.main()
