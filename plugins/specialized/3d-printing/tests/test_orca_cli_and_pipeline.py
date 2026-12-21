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
        self.assertTrue(len(res["compatibility_warnings"]) > 0)

    def test_pipeline_stl_path_input_and_offset_immutability(self):
        import geometry_2d as g2d
        # Write concave L-shape STL with non-zero local XY offset
        l_poly = [(15, 25), (55, 25), (55, 37), (27, 37), (27, 65), (15, 65)]
        tris = g2d.polygon_to_triangles(l_poly)
        lines = ["solid lshape"]
        def emit(a, b, c):
            lines.append("  facet normal 0 0 0")
            lines.append("    outer loop")
            for x, y, z in (a, b, c):
                lines.append(f"      vertex {x} {y} {z}")
            lines.append("    endloop")
            lines.append("  endfacet")
        for a, b, c in tris:
            emit((a[0], a[1], 12.0), (b[0], b[1], 12.0), (c[0], c[1], 12.0))
            emit((a[0], a[1], 0.0), (c[0], c[1], 0.0), (b[0], b[1], 0.0))
        for i in range(len(l_poly)):
            a, b = l_poly[i], l_poly[(i + 1) % len(l_poly)]
            emit((a[0], a[1], 0.0), (b[0], b[1], 0.0), (b[0], b[1], 12.0))
            emit((a[0], a[1], 0.0), (b[0], b[1], 12.0), (a[0], a[1], 12.0))
        lines.append("endsolid lshape")
        stl_path = self.root / "offset_l.stl"
        stl_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        pre_hash = hashlib.sha256(stl_path.read_bytes()).hexdigest()

        items = [
            {
                "name": f"L_{i}",
                "path": str(stl_path),
                "is_concave": True,
                "machine": "M1",
                "bed_type": "textured",
                "material_thermal_group": "PLA",
                "process_profile": "0.20mm",
                "print_sequence": "by layer",
                "allowed_rotations_deg": [0, 90, 180, 270],
            }
            for i in range(2)
        ]
        out = self.root / "stl_path.3mf"
        res = pipeline.run_hybrid_pipeline(
            items, (140.0, 140.0, 200.0), out, structural_only=True, clearance_mm=2.0
        )
        self.assertTrue(res["valid"], res["validation"]["issues"])
        self.assertTrue(res["sources_intact"])
        self.assertEqual(hashlib.sha256(stl_path.read_bytes()).hexdigest(), pre_hash)
        self.assertEqual(res["routing"][0]["compatibility_status"], "explicit_metadata")

    def test_pipeline_sequential_precondition_and_propagation(self):
        verts, faces = _cube_mesh(15.0)
        seq_items = [
            {
                "name": f"Seq_{i}",
                "vertices": verts,
                "faces": faces,
                "height_mm": 15.0,
                "machine": "M1",
                "bed_type": "smooth",
                "material_thermal_group": "PLA",
                "process_profile": "0.20mm",
                "print_sequence": "by object",
            }
            for i in range(2)
        ]
        # Missing gantry params must fail fast upfront
        with self.assertRaisesRegex(ValueError, "sequential 'by object' pipeline requires"):
            pipeline.run_hybrid_pipeline(
                seq_items, (220.0, 220.0, 240.0), self.root / "seq_fail.3mf", structural_only=True
            )

        # Valid gantry params via machine_profile JSON succeed end-to-end
        m_path = self.root / "machine.json"
        p_path = self.root / "process.json"
        f_path = self.root / "filament.json"
        m_path.write_text(json.dumps({
            "type": "machine",
            "printable_area": ["0x0", "220x0", "220x220", "0x220"],
            "printable_height": "240",
            "extruder_clearance_radius": "45",
            "extruder_clearance_height_to_rod": "25",
            "extruder_clearance_height_to_lid": "120",
        }), encoding="utf-8")
        p_path.write_text(json.dumps({"type": "process", "layer_height": "0.2"}), encoding="utf-8")
        f_path.write_text(json.dumps({"type": "filament", "filament_type": ["PLA"]}), encoding="utf-8")
        out_ok = self.root / "seq_ok.3mf"
        res = pipeline.run_hybrid_pipeline(
            seq_items, (220.0, 220.0, 240.0), out_ok,
            machine_profile=m_path, process_profile=p_path, filament_profiles=[f_path],
            clearance_mm=2.0,
        )
        codes = {i["code"] for i in res["validation"]["issues"]}
        self.assertNotIn("SEQUENTIAL_CONSTRAINTS_MISSING", codes)
        self.assertNotIn("SEQUENTIAL_GANTRY_COLLISION", codes)
        self.assertFalse(res["valid"])
        self.assertIn("SEQUENTIAL_ORDER_AND_SWEPT_VOLUME_UNVERIFIED", codes)
        self.assertEqual(res["metrics"]["plate_count"], 1)

    def test_pipeline_production_mode_rejects_missing_metadata(self):
        verts, faces = _cube_mesh(15.0)
        items = [{"name": "NoMeta", "vertices": verts, "faces": faces, "height_mm": 15.0}]
        with self.assertRaisesRegex(ValueError, "missing required explicit FDM metadata"):
            pipeline.run_hybrid_pipeline(
                items, (220.0, 220.0, 240.0), self.root / "prod_nometa.3mf", structural_only=False
            )


if __name__ == "__main__":
    unittest.main()
