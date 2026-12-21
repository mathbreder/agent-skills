"""Independent tests for OrcaSlicer/Bambu PartPlate grid formulas and printer geometry."""
import json
import math
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import geometry_2d as g2d
import multiplate_pipeline as pipeline
import native_3mf_generator as gen
import part_plate_grid as grid
import validate_3mf_multiplate as validator


def _cube_mesh(size: float = 20.0, z0: float = 0.0):
    verts = [
        (0.0, 0.0, z0), (size, 0.0, z0), (size, size, z0), (0.0, size, z0),
        (0.0, 0.0, z0 + size), (size, 0.0, z0 + size), (size, size, z0 + size), (0.0, size, z0 + size),
    ]
    faces = [
        (0, 2, 1), (0, 3, 2),
        (4, 5, 6), (4, 6, 7),
        (0, 1, 5), (0, 5, 4),
        (2, 3, 7), (2, 7, 6),
        (0, 4, 7), (0, 7, 3),
        (1, 2, 6), (1, 6, 5),
    ]
    return verts, faces


class PartPlateGridTests(unittest.TestCase):
    def test_column_count_matches_pinned_orcaslicer_formula(self):
        # Independent hardcoded table from PartPlate.hpp compute_colum_count(int)
        expected = {
            1: 1,
            2: 2,
            3: 2,
            4: 2,
            5: 3,
            6: 3,
            7: 3,
            8: 3,
            9: 3,
            10: 4,
        }
        for n, cols in expected.items():
            with self.subTest(plate_count=n):
                self.assertEqual(grid.compute_column_count(n), cols)

    def test_origins_for_1_2_3_4_5_plates_square_bed(self):
        # Bed 220x220, gap 0.2 -> stride 264.0
        sx, sy = grid.compute_plate_stride(220.0, 220.0)
        self.assertAlmostEqual(sx, 264.0)
        self.assertAlmostEqual(sy, 264.0)

        cases = {
            1: [(0.0, 0.0, 0.0)],
            2: [(0.0, 0.0, 0.0), (264.0, 0.0, 0.0)],
            3: [(0.0, 0.0, 0.0), (264.0, 0.0, 0.0), (0.0, -264.0, 0.0)],
            4: [(0.0, 0.0, 0.0), (264.0, 0.0, 0.0), (0.0, -264.0, 0.0), (264.0, -264.0, 0.0)],
            5: [
                (0.0, 0.0, 0.0), (264.0, 0.0, 0.0), (528.0, 0.0, 0.0),
                (0.0, -264.0, 0.0), (264.0, -264.0, 0.0),
            ],
        }
        for n, expected_origins in cases.items():
            actual = [grid.plate_origin(i, n, 220.0, 220.0) for i in range(n)]
            self.assertEqual(len(actual), len(expected_origins))
            for got, exp in zip(actual, expected_origins):
                self.assertTrue(all(math.isclose(a, b, abs_tol=1e-9) for a, b in zip(got, exp)))

    def test_nonsquare_bed_and_nonzero_base_origin(self):
        # 300x200 bed, base origin (-150, -100) -> stride (360, 240)
        w, d, h = 300.0, 200.0, 250.0
        base = (-150.0, -100.0)
        self.assertEqual(grid.plate_origin(0, 3, w, d, base_origin=base), (-150.0, -100.0, 0.0))
        self.assertEqual(grid.plate_origin(1, 3, w, d, base_origin=base), (210.0, -100.0, 0.0))
        self.assertEqual(grid.plate_origin(2, 3, w, d, base_origin=base), (-150.0, -340.0, 0.0))
        lo, hi = grid.plate_world_box(2, 3, w, d, h, base_origin=base)
        self.assertEqual(lo, [-150.0, -340.0, 0.0])
        self.assertEqual(hi, [150.0, -140.0, 250.0])

    def test_local_global_roundtrip_and_point_resolution(self):
        local = (42.5, 88.25, 12.0)
        glob = grid.local_to_global(local, 3, 5, 250.0, 210.0)
        self.assertEqual(glob, (42.5, -252.0 + 88.25, 12.0))
        back = grid.global_to_local(glob, 3, 5, 250.0, 210.0)
        self.assertTrue(all(math.isclose(a, b, abs_tol=1e-9) for a, b in zip(back, local)))
        self.assertEqual(grid.resolve_plate_for_point(glob[0], glob[1], 5, 250.0, 210.0), 3)
        # Gap between plate 0 (0..250) and plate 1 (300..550)
        self.assertIsNone(grid.resolve_plate_for_point(275.0, 100.0, 5, 250.0, 210.0))

    def test_parse_printer_geometry_rectangular_and_exclusions(self):
        profile = {
            "printable_area": ["0x0", "256x0", "256x256", "0x256"],
            "bed_exclude_area": ["0x0", "18x0", "18x28", "0x28"],
            "printable_height": "256",
            "extruder_clearance_radius": "65",
            "extruder_clearance_height_to_rod": "25",
            "extruder_clearance_height_to_lid": "120",
        }
        geom = grid.parse_printer_geometry(profile)
        self.assertEqual(geom["base_origin"], (0.0, 0.0))
        self.assertEqual(geom["width_mm"], 256.0)
        self.assertEqual(geom["depth_mm"], 256.0)
        self.assertEqual(geom["height_mm"], 256.0)
        self.assertTrue(geom["is_rectangular"])
        self.assertEqual(len(geom["exclude_polygons"]), 1)
        self.assertEqual(geom["extruder_clearance_radius_mm"], 65.0)
        self.assertEqual(geom["extruder_clearance_height_to_rod_mm"], 25.0)
        self.assertEqual(geom["extruder_clearance_height_to_lid_mm"], 120.0)

    def test_parse_printer_geometry_rejects_invalid(self):
        with self.assertRaises(ValueError):
            grid.parse_printer_geometry({"printable_area": ["0x0", "10x0"], "printable_height": "200"})
        with self.assertRaises(ValueError):
            grid.parse_printer_geometry({"printable_area": ["0x0", "100x0", "100x100", "0x100"], "printable_height": "-5"})
        with self.assertRaises(ValueError):
            grid.parse_printer_geometry({"printable_area": ["0x0", "nanx0", "10x10"], "printable_height": "100"})

    def test_invalid_inputs_rejected(self):
        for bad in (0, -1, True, 2.5):
            with self.assertRaises(ValueError):
                grid.compute_column_count(bad)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            grid.compute_plate_stride(-10.0, 200.0)
        with self.assertRaises(ValueError):
            grid.compute_plate_stride(200.0, math.inf)
        with self.assertRaises(ValueError):
            grid.compute_plate_stride(200.0, 200.0, gap_ratio=-0.1)
        with self.assertRaises(ValueError):
            grid.plate_origin(2, 2, 200.0, 200.0)
        with self.assertRaises(ValueError):
            grid.plate_origin(-1, 2, 200.0, 200.0)
        # MAX_PLATE_COUNT=36 boundary and fail-closed helpers
        self.assertEqual(grid.compute_column_count(36), 6)
        with self.assertRaisesRegex(ValueError, "MAX_PLATE_COUNT"):
            grid.compute_column_count(37)
        with self.assertRaisesRegex(ValueError, "MAX_PLATE_COUNT"):
            grid.plate_origin(0, 37, 220.0, 220.0)
        with self.assertRaisesRegex(ValueError, "overflow"):
            grid.plate_world_box(0, 1, 1e308, 100.0, 100.0, base_origin=(1e308, 0.0))
        for bad_n in (0, -1, 37, True):
            with self.assertRaises(ValueError):
                grid.resolve_plate_for_point(10.0, 10.0, bad_n, 220.0, 220.0)  # type: ignore[arg-type]

    def test_shifted_nonrect_bed_and_profile_exclusion_propagation(self):
        # Chamfered octagonal bed centered at origin: [-100..100] x [-80..80] with 30mm corner chamfers
        raw_bed = [
            (-70.0, -80.0), (70.0, -80.0),
            (100.0, -50.0), (100.0, 50.0),
            (70.0, 80.0), (-70.0, 80.0),
            (-100.0, 50.0), (-100.0, -50.0),
        ]
        # Profile-only exclusion near bottom-left corner in raw world coords
        raw_excl = [(-100.0, -80.0), (-60.0, -80.0), (-60.0, -40.0), (-100.0, -40.0)]
        profile = {
            "type": "machine",
            "name": "Chamfered Printer",
            "printable_area": [f"{x}x{y}" for x, y in raw_bed],
            "bed_exclude_area": [f"{x}x{y}" for x, y in raw_excl],
            "printable_height": "180",
        }
        geom = grid.parse_printer_geometry(profile)
        self.assertEqual(geom["coordinate_frame"], "local_normalized")
        self.assertEqual(geom["base_origin"], (-100.0, -80.0))
        self.assertEqual(geom["width_mm"], 200.0)
        self.assertEqual(geom["depth_mm"], 160.0)
        self.assertFalse(geom["is_rectangular"])
        self.assertEqual(
            geom["bed_polygon"],
            [(x + 100.0, y + 80.0) for x, y in raw_bed],
        )
        self.assertEqual(
            geom["exclude_polygons"],
            [[(0.0, 0.0), (40.0, 0.0), (40.0, 40.0), (0.0, 40.0)]],
        )
        # Round-trip local -> global recovers raw profile coordinates
        recovered = [
            grid.local_to_global((x, y, 0.0), 0, 1, 200.0, 160.0, base_origin=geom["base_origin"])[:2]
            for x, y in geom["bed_polygon"]
        ]
        self.assertEqual(recovered, raw_bed)

        with tempfile.TemporaryDirectory(prefix="grid-pipe-") as td:
            root = Path(td)
            m_path = root / "machine.json"
            p_path = root / "process.json"
            f_path = root / "filament.json"
            m_path.write_text(json.dumps(profile), encoding="utf-8")
            p_path.write_text(json.dumps({"type": "process", "layer_height": "0.2"}), encoding="utf-8")
            f_path.write_text(json.dumps({"type": "filament", "filament_type": ["PLA"]}), encoding="utf-8")

            verts, faces = _cube_mesh(20.0)
            items = [{
                "name": "Block",
                "vertices": verts,
                "faces": faces,
                "height_mm": 20.0,
                "machine": "Chamfered",
                "bed_type": "textured",
                "material_thermal_group": "PLA",
                "process_profile": "0.20mm",
                "print_sequence": "by layer",
            }]
            out = root / "chamfered.3mf"
            # Caller supplies NO exclude_polygons -> must inherit from machine_profile!
            res = pipeline.run_hybrid_pipeline(
                items, (200.0, 160.0, 180.0), out,
                machine_profile=m_path, process_profile=p_path, filament_profiles=[f_path],
                clearance_mm=2.0,
            )
            self.assertTrue(res["valid"], res["validation"]["issues"])
            self.assertEqual(res["validation"]["summary"]["bed_bounds_status"], "validated")

            # Verify validator rejects chamfered-corner overflow and profile-only exclusion hit
            bad_corner = root / "bad_corner.3mf"
            gen.generate_multiplate_3mf(
                {
                    "bed_size": [200.0, 160.0, 180.0],
                    "plates": [{
                        "name": "P1",
                        "objects": [{"name": "Corner", "x": 175.0, "y": 135.0, "parts": [{"name": "c", "vertices": verts, "faces": faces}]}],
                    }],
                },
                bad_corner,
                machine_profile=m_path, process_profile=p_path, filament_profiles=[f_path],
                base_origin=geom["base_origin"],
            )
            rep_corner = validator.validate_3mf(bad_corner, printer_geometry=geom)
            self.assertFalse(rep_corner["valid"])
            self.assertIn("GEOM_OUTSIDE_BED", {i["code"] for i in rep_corner["issues"]})

            bad_excl = root / "bad_excl.3mf"
            gen.generate_multiplate_3mf(
                {
                    "bed_size": [200.0, 160.0, 180.0],
                    "plates": [{
                        "name": "P1",
                        "objects": [{"name": "Excl", "x": 5.0, "y": 5.0, "parts": [{"name": "e", "vertices": verts, "faces": faces}]}],
                    }],
                },
                bad_excl,
                machine_profile=m_path, process_profile=p_path, filament_profiles=[f_path],
                base_origin=geom["base_origin"],
            )
            rep_excl = validator.validate_3mf(bad_excl, printer_geometry=geom)
            self.assertFalse(rep_excl["valid"])
            self.assertIn("GEOM_IN_EXCLUSION_ZONE", {i["code"] for i in rep_excl["issues"]})

    def test_independent_multiplate_membership_build_and_assemble(self):
        core_ns = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
        scenarios = [
            ("sq_1", (220.0, 220.0, 250.0), (0.0, 0.0), [(0.0, 0.0)]),
            ("sq_2", (220.0, 220.0, 250.0), (0.0, 0.0), [(0.0, 0.0), (264.0, 0.0)]),
            ("sq_3", (220.0, 220.0, 250.0), (0.0, 0.0), [(0.0, 0.0), (264.0, 0.0), (0.0, -264.0)]),
            ("sq_4", (220.0, 220.0, 250.0), (0.0, 0.0), [(0.0, 0.0), (264.0, 0.0), (0.0, -264.0), (264.0, -264.0)]),
            ("sq_5", (220.0, 220.0, 250.0), (0.0, 0.0), [
                (0.0, 0.0), (264.0, 0.0), (528.0, 0.0), (0.0, -264.0), (264.0, -264.0),
            ]),
            ("rect_shifted_3", (300.0, 200.0, 250.0), (-150.0, -100.0), [
                (-150.0, -100.0), (210.0, -100.0), (-150.0, -340.0),
            ]),
        ]
        verts, faces = _cube_mesh(10.0)
        with tempfile.TemporaryDirectory(prefix="grid-memb-") as td:
            root = Path(td)
            for label, bed, base, exp_origins in scenarios:
                with self.subTest(scenario=label):
                    out = root / f"{label}.3mf"
                    plates_spec = [
                        {
                            "name": f"Plate {i+1}",
                            "objects": [{
                                "name": f"Obj{i+1}",
                                "x": 15.0 + i * 3.0,
                                "y": 20.0 + i * 2.0,
                                "parts": [{"name": f"p{i+1}", "vertices": verts, "faces": faces}],
                            }],
                        }
                        for i in range(len(exp_origins))
                    ]
                    gen.generate_multiplate_3mf(
                        {"bed_size": list(bed), "plates": plates_spec},
                        out, structural_only=True, base_origin=base,
                    )
                    with zipfile.ZipFile(out) as archive:
                        model = ET.fromstring(archive.read("3D/3dmodel.model"))
                        cfg = ET.fromstring(archive.read("Metadata/model_settings.config"))

                    items = model.findall(f".//{core_ns}build/{core_ns}item")
                    asm_items = cfg.findall(".//assemble/assemble_item")
                    plate_els = cfg.findall(".//plate")
                    self.assertEqual(len(items), len(exp_origins))
                    self.assertEqual(len(asm_items), len(exp_origins))
                    self.assertEqual(len(plate_els), len(exp_origins))

                    expected_layout = {}
                    for i, (ex, ey) in enumerate(exp_origins):
                        tx_exp = ex + 15.0 + i * 3.0
                        ty_exp = ey + 20.0 + i * 2.0
                        item_m = [float(v) for v in items[i].attrib["transform"].split()]
                        asm_m = [float(v) for v in asm_items[i].attrib["transform"].split()]
                        self.assertAlmostEqual(item_m[9], tx_exp, places=6)
                        self.assertAlmostEqual(item_m[10], ty_exp, places=6)
                        self.assertAlmostEqual(asm_m[9], tx_exp, places=6)
                        self.assertAlmostEqual(asm_m[10], ty_exp, places=6)
                        self.assertEqual(
                            grid.resolve_plate_for_point(tx_exp, ty_exp, len(exp_origins), bed[0], bed[1], base_origin=base),
                            i,
                        )
                        mi_meta = {
                            m.attrib["key"]: m.attrib["value"]
                            for m in plate_els[i].findall("model_instance/metadata")
                        }
                        self.assertEqual(mi_meta["object_id"], items[i].attrib["objectid"])
                        self.assertEqual(mi_meta["instance_id"], asm_items[i].attrib["instance_id"])
                        expected_layout[str(i + 1)] = {
                            "origin": [ex, ey],
                            "width_mm": bed[0],
                            "depth_mm": bed[1],
                            "height_mm": bed[2],
                        }

                    rep = validator.validate_3mf(out, expected_plates_layout=expected_layout)
                    self.assertTrue(rep["valid"], rep["issues"])


if __name__ == "__main__":
    unittest.main()
