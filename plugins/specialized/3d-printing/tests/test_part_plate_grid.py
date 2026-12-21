"""Independent tests for OrcaSlicer/Bambu PartPlate grid formulas and printer geometry."""
import math
import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import part_plate_grid as grid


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


if __name__ == "__main__":
    unittest.main()
