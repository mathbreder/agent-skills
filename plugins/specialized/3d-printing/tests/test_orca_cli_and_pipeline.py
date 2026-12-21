"""Unit tests for orca_cli.py and multiplate_pipeline.py."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import multiplate_pipeline as pipeline
import orca_cli


def _cube_mesh(size=15.0):
    verts = [
        (0, 0, 0), (size, 0, 0), (size, size, 0), (0, size, 0),
        (0, 0, size), (size, 0, size), (size, size, size), (0, size, size),
    ]
    faces = [
        (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7),
        (0, 1, 5), (0, 5, 4), (2, 3, 7), (2, 7, 6),
        (0, 4, 7), (0, 7, 3), (1, 2, 6), (1, 6, 5),
    ]
    return verts, faces


class OrcaCLIAndPipelineTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory(prefix="cli-pipe-")
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)

    def test_resolve_inherits_chain_and_cycle_and_missing_parent(self):
        (self.root / "base.json").write_text(json.dumps({"name": "base", "speed": 100, "temp": 200}))
        (self.root / "mid.json").write_text(json.dumps({"name": "mid", "inherits": "base", "speed": 200}))
        leaf = self.root / "leaf.json"
        leaf.write_text(json.dumps({"name": "leaf", "inherits": "mid", "layer_height": "0.2"}))

        resolved = orca_cli.resolve_profile_chain(leaf)
        self.assertEqual(resolved["chain"], ["base", "mid", "leaf"])
        self.assertEqual(resolved["effective"]["speed"], 200)
        self.assertEqual(resolved["effective"]["temp"], 200)
        self.assertNotIn("inherits", resolved["effective"])
        self.assertIn("inherits", resolved["bookkeeping_stripped"])

        # Cycle detection
        (self.root / "c1.json").write_text(json.dumps({"inherits": "c2"}))
        (self.root / "c2.json").write_text(json.dumps({"inherits": "c1"}))
        with self.assertRaisesRegex(ValueError, "cyclic profile inheritance"):
            orca_cli.resolve_profile_chain(self.root / "c1.json")

        # Missing parent
        (self.root / "orphan.json").write_text(json.dumps({"inherits": "nonexistent"}))
        with self.assertRaisesRegex(ValueError, "missing inherits parent"):
            orca_cli.resolve_profile_chain(self.root / "orphan.json")

    def test_opc_extract_safe_and_zipslip_rejected(self):
        good = self.root / "good.opc"
        with zipfile.ZipFile(good, "w") as zf:
            zf.writestr("profiles/test.json", '{"ok": true}')
        dest = self.root / "out_good"
        extracted = orca_cli.extract_opc(good, dest)
        self.assertEqual(len(extracted), 1)
        self.assertTrue((dest / "profiles" / "test.json").is_file())

        bad = self.root / "evil.opc"
        with zipfile.ZipFile(bad, "w") as zf:
            zf.writestr("../escape.txt", "boom")
        with self.assertRaises(ValueError):
            orca_cli.extract_opc(bad, self.root / "out_bad")

    def test_cli_info_never_accepted_and_preserve_layout_guard(self):
        dummy = self.root / "dummy.3mf"
        dummy.write_bytes(b"zip")
        fake_help = subprocess.CompletedProcess(["orca"], 0, "--info --arrange --slice --export-3mf --datadir", "")
        fake_run = subprocess.CompletedProcess(["orca"], 0, "mesh info", "")
        with patch.object(orca_cli, "run", side_effect=[fake_help, fake_run]):
            rep = orca_cli.run_cli_operation("orca", dummy, mode="info")
            self.assertFalse(rep["acceptance_sufficient"])
            self.assertIn("--info", rep["notice"])

        with self.assertRaisesRegex(ValueError, "cannot combine"):
            orca_cli.run_cli_operation("orca", dummy, preserve_layout=True, arrange=True)

        no_arrange_help = subprocess.CompletedProcess(["orca"], 0, "--slice --export-3mf", "")
        with patch.object(orca_cli, "run", return_value=no_arrange_help):
            with self.assertRaisesRegex(ValueError, "--arrange"):
                orca_cli.run_cli_operation("orca", dummy, mode="export", preserve_layout=True)

    def test_hybrid_pipeline_end_to_end_with_manifest_and_immutability(self):
        verts, faces = _cube_mesh(20.0)
        items = [
            {"name": "PLA_A", "vertices": verts, "faces": faces, "height_mm": 20.0, "material_thermal_group": "PLA"},
            {"name": "PLA_B", "vertices": verts, "faces": faces, "height_mm": 20.0, "material_thermal_group": "PLA"},
            {"name": "PETG_C", "vertices": verts, "faces": faces, "height_mm": 20.0, "material_thermal_group": "PETG"},
        ]
        out = self.root / "hybrid.3mf"
        manifest = self.root / "manifest.json"
        res = pipeline.run_hybrid_pipeline(
            items,
            (120.0, 120.0, 200.0),
            out,
            structural_only=True,
            clearance_mm=2.0,
            manifest_path=manifest,
        )
        self.assertTrue(res["valid"], res["validation"]["issues"])
        self.assertTrue(res["sources_intact"])
        self.assertEqual(res["metrics"]["plate_count"], 2)  # PLA and PETG separated
        self.assertTrue(out.is_file())
        self.assertTrue(manifest.is_file())
        self.assertEqual(res["unplaced_items"], [])


if __name__ == "__main__":
    unittest.main()
