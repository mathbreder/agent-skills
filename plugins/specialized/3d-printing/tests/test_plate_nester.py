"""Independent oracle tests for plate_nester.py & geometry_2d.py."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import geometry_2d as g2d
import plate_nester as nester


def _write_prism_ascii_stl(path: Path, poly_xy: list[tuple[float, float]], z0: float = 0.0, z1: float = 10.0) -> None:
    tris = g2d.polygon_to_triangles(poly_xy)
    lines = ["solid part"]
    def emit(a, b, c):
        lines.append("  facet normal 0 0 0")
        lines.append("    outer loop")
        for x, y, z in (a, b, c):
            lines.append(f"      vertex {x} {y} {z}")
        lines.append("    endloop")
        lines.append("  endfacet")
    for a, b, c in tris:
        emit((a[0], a[1], z1), (b[0], b[1], z1), (c[0], c[1], z1))
        emit((a[0], a[1], z0), (c[0], c[1], z0), (b[0], b[1], z0))
    n = len(poly_xy)
    for i in range(n):
        a, b = poly_xy[i], poly_xy[(i + 1) % n]
        emit((a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1))
        emit((a[0], a[1], z0), (b[0], b[1], z1), (a[0], a[1], z1))
    lines.append("endsolid part")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _oracle_verify_no_collisions(nest_result: dict, clearance_mm: float = 0.0) -> None:
    """Independent brute-force pairwise triangle distance oracle."""
    for pl in nest_result["plates"]:
        ps = pl["placements"]
        for i in range(len(ps)):
            for j in range(i + 1, len(ps)):
                a, b = ps[i], ps[j]
                req = clearance_mm + a["margin_mm"] + b["margin_mm"]
                viol, dist = g2d.shapes_within_clearance(a["xy_tris"], b["xy_tris"], req)
                if viol:
                    raise AssertionError(
                        f"Oracle collision on plate {pl['plate_index']}: {a['name']} vs {b['name']} "
                        f"dist={dist:.4f} < req={req:.4f}"
                    )


class PlateNesterTests(unittest.TestCase):
    def test_partition_by_thermal_group_and_force_reject(self):
        items = [
            {"name": "A", "width_mm": 20, "depth_mm": 20, "material_thermal_group": "PLA", "bed_temp_c": 60},
            {"name": "B", "width_mm": 20, "depth_mm": 20, "material_thermal_group": "ABS", "bed_temp_c": 100},
        ]
        groups = nester.partition_items_for_fdm(items)
        self.assertEqual(len(groups), 2)
        with self.assertRaisesRegex(ValueError, "incompatible FDM items"):
            nester.partition_items_for_fdm(items, force_shared_plate=True)

    def test_benchmark_two_plus_strategies_deterministic_and_oracle_valid(self):
        l_shape = g2d.polygon_to_triangles([(0, 0), (40, 0), (40, 12), (12, 12), (12, 40), (0, 40)])
        items = [
            {"name": f"L{i}", "xy_tris": l_shape, "height_mm": 15.0, "allowed_rotations_deg": [0, 90, 180, 270]}
            for i in range(4)
        ] + [
            {"name": f"Box{i}", "width_mm": 30.0, "depth_mm": 20.0, "height_mm": 10.0}
            for i in range(3)
        ]
        bench = nester.benchmark_strategies(
            items, (120.0, 120.0, 200.0),
            strategies=("maxrects", "nfp_polygon"),
            seed=7, time_budget_s=5.0, clearance_mm=2.0, repeat=2,
        )
        self.assertEqual(len(bench["results"]), 2)
        for row in bench["results"]:
            self.assertTrue(row["deterministic_repeat"])
            self.assertEqual(row["unplaced_count"], 0)

        # Verify each strategy through independent brute-force oracle
        for strat in ("maxrects", "nfp_polygon"):
            res = nester.nest_items(items, (120.0, 120.0, 200.0), strategy=strat, seed=7, clearance_mm=2.0)
            _oracle_verify_no_collisions(res, clearance_mm=2.0)

    def test_cavity_raster_places_small_part_inside_through_hole_and_reports_error_bound(self):
        # 100x100 frame with 60x60 through-hole
        bars = [
            [(0, 0), (100, 0), (100, 15), (0, 15)],
            [(0, 85), (100, 85), (100, 100), (0, 100)],
            [(0, 15), (15, 15), (15, 85), (0, 85)],
            [(85, 15), (100, 15), (100, 85), (85, 85)],
        ]
        ring_tris = [t for b in bars for t in g2d.polygon_to_triangles(b)]
        items = [
            {"name": "Frame", "xy_tris": ring_tris, "height_mm": 10.0, "allowed_rotations_deg": [0]},
            {"name": "Plug", "width_mm": 30.0, "depth_mm": 30.0, "height_mm": 10.0, "allowed_rotations_deg": [0]},
        ]
        res = nester.nest_items(
            items, (110.0, 110.0, 200.0),
            strategy="cavity_raster_vector", clearance_mm=2.0, raster_cell_mm=5.0, time_budget_s=5.0,
        )
        self.assertEqual(res["plate_count"], 1)
        self.assertEqual(res["placed_count"], 2)
        self.assertGreater(res["raster_error_bound_mm"], 0.0)
        _oracle_verify_no_collisions(res, clearance_mm=2.0)

    def test_oversized_item_reported_unplaced_and_sequential_requires_gantry(self):
        items = [{"name": "Huge", "width_mm": 500.0, "depth_mm": 500.0, "height_mm": 10.0}]
        res = nester.nest_items(items, (220.0, 220.0, 250.0), strategy="maxrects")
        self.assertEqual(res["unplaced"], ["Huge"])
        self.assertEqual(res["placed_count"], 0)

        with self.assertRaisesRegex(ValueError, "sequential"):
            nester.nest_items(
                [{"name": "Small", "width_mm": 10, "depth_mm": 10, "height_mm": 5}],
                (220.0, 220.0, 250.0),
                print_sequence="by object",
            )

    def test_no_silent_pla_default_and_explicit_metadata_mode(self):
        sparse_items = [{"name": "UnknownPart", "width_mm": 20, "depth_mm": 20}]
        groups = nester.partition_items_for_fdm(sparse_items)
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["key"]["material_thermal_group"], "UNSPECIFIED")
        self.assertEqual(groups[0]["compatibility_status"], "provisional_unverified")
        self.assertIn("material_thermal_group", groups[0]["missing_metadata_fields"])
        self.assertIn("machine", groups[0]["missing_metadata_fields"])
        self.assertIn("print_sequence", groups[0]["missing_metadata_fields"])
        with self.assertRaisesRegex(ValueError, "missing required explicit FDM metadata"):
            nester.partition_items_for_fdm(sparse_items, require_explicit_metadata=True)

    def test_extract_item_footprint_from_stl_path_and_parts(self):
        with tempfile.TemporaryDirectory(prefix="nester-stl-") as td:
            stl = Path(td) / "l_shape.stl"
            l_poly = [(10, 20), (50, 20), (50, 32), (22, 32), (22, 60), (10, 60)]
            _write_prism_ascii_stl(stl, l_poly, z0=0.0, z1=14.0)
            xy_path, h_path = nester.extract_item_footprint({"name": "L", "path": str(stl)})
            self.assertGreater(len(xy_path), 0)
            self.assertAlmostEqual(h_path, 14.0, places=5)

            xy_parts, h_parts = nester.extract_item_footprint({"name": "L2", "parts": [{"path": str(stl)}]})
            self.assertEqual(len(xy_parts), len(xy_path))
            self.assertAlmostEqual(h_parts, 14.0, places=5)


if __name__ == "__main__":
    unittest.main()
