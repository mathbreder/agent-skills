"""Independent oracle tests for plate_nester.py & geometry_2d.py."""
from __future__ import annotations

import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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


def _ind_cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _ind_point_in_tri(p, tri):
    a, b, c = tri
    d1, d2, d3 = _ind_cross(a, b, p), _ind_cross(b, c, p), _ind_cross(c, a, p)
    has_neg = (d1 < -1e-9) or (d2 < -1e-9) or (d3 < -1e-9)
    has_pos = (d1 > 1e-9) or (d2 > 1e-9) or (d3 > 1e-9)
    return not (has_neg and has_pos)


def _ind_point_to_seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    denom = dx * dx + dy * dy
    if denom <= 1e-18:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / denom))
    return math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy))


def _ind_on_seg(a, b, p):
    return (
        min(a[0], b[0]) - 1e-9 <= p[0] <= max(a[0], b[0]) + 1e-9
        and min(a[1], b[1]) - 1e-9 <= p[1] <= max(a[1], b[1]) + 1e-9
    )


def _ind_segs_intersect(a, b, c, d):
    d1 = _ind_cross(a, b, c)
    d2 = _ind_cross(a, b, d)
    d3 = _ind_cross(c, d, a)
    d4 = _ind_cross(c, d, b)
    if ((d1 > 1e-9 and d2 < -1e-9) or (d1 < -1e-9 and d2 > 1e-9)) and (
        (d3 > 1e-9 and d4 < -1e-9) or (d3 < -1e-9 and d4 > 1e-9)
    ):
        return True
    if abs(d1) <= 1e-9 and _ind_on_seg(a, b, c):
        return True
    if abs(d2) <= 1e-9 and _ind_on_seg(a, b, d):
        return True
    if abs(d3) <= 1e-9 and _ind_on_seg(c, d, a):
        return True
    if abs(d4) <= 1e-9 and _ind_on_seg(c, d, b):
        return True
    return False


def _ind_tri_tri_dist(t1, t2):
    # Check intersection / containment first
    for p in t1:
        if _ind_point_in_tri(p, t2):
            return 0.0
    for p in t2:
        if _ind_point_in_tri(p, t1):
            return 0.0
    e1 = [(t1[i], t1[(i + 1) % 3]) for i in range(3)]
    e2 = [(t2[i], t2[(i + 1) % 3]) for i in range(3)]
    for a, b in e1:
        for c, d in e2:
            if _ind_segs_intersect(a, b, c, d):
                return 0.0
    best = math.inf
    for p in t1:
        for c, d in e2:
            best = min(best, _ind_point_to_seg_dist(p, c, d))
    for p in t2:
        for a, b in e1:
            best = min(best, _ind_point_to_seg_dist(p, a, b))
    return best


def _ind_shapes_dist(tris_a, tris_b):
    best = math.inf
    for ta in tris_a:
        for tb in tris_b:
            d = _ind_tri_tri_dist(ta, tb)
            if d == 0.0:
                return 0.0
            if d < best:
                best = d
    return best


def _ind_point_in_poly(p, poly):
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if _ind_point_to_seg_dist(p, (x1, y1), (x2, y2)) <= 1e-9:
            return True
        if (y1 > p[1]) != (y2 > p[1]):
            x_int = x1 + (p[1] - y1) * (x2 - x1) / (y2 - y1)
            if p[0] < x_int:
                inside = not inside
    return inside


def _ind_poly_edge_dist(p, poly):
    return min(_ind_point_to_seg_dist(p, poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly)))


def _ind_poly_to_tris(poly):
    # Fan triangulation for convex/simple test fixture polygons (used only for independent oracle)
    return [(poly[0], poly[i], poly[i + 1]) for i in range(1, len(poly) - 1)]


def _independent_oracle_verify_layout(
    nest_result: dict,
    bed_size_mm: tuple[float, float, float] | None = None,
    *,
    bed_polygon=None,
    exclude_polygons=(),
    prime_tower_polygon=None,
    clearance_mm: float = 0.0,
    skirt_margin_mm: float = 0.0,
) -> None:
    """Self-contained independent 2D geometry oracle (never imports geometry_2d)."""
    bed_w, bed_d, bed_h = bed_size_mm if bed_size_mm is not None else (None, None, None)
    bed_poly = list(bed_polygon) if bed_polygon is not None else (
        [(0.0, 0.0), (bed_w, 0.0), (bed_w, bed_d), (0.0, bed_d)] if bed_w is not None else None
    )
    obstacles = [_ind_poly_to_tris(poly) for poly in exclude_polygons if poly]
    if prime_tower_polygon:
        obstacles.append(_ind_poly_to_tris(prime_tower_polygon))

    for pl in nest_result["plates"]:
        ps = pl["placements"]
        for p in ps:
            if bed_h is not None and p["height_mm"] > bed_h + 1e-6:
                raise AssertionError(f"Oracle height violation: {p['name']} h={p['height_mm']} > {bed_h}")
            if bed_poly is not None:
                req_edge = skirt_margin_mm + p["margin_mm"]
                for tri in p["xy_tris"]:
                    for v in tri:
                        if not _ind_point_in_poly(v, bed_poly):
                            raise AssertionError(f"Oracle bed escape on plate {pl['plate_index']}: {p['name']} vertex {v}")
                        if req_edge > 0.0 and _ind_poly_edge_dist(v, bed_poly) < req_edge - 1e-5:
                            raise AssertionError(
                                f"Oracle bed edge margin violation on plate {pl['plate_index']}: {p['name']} vertex {v}"
                            )
            for obs_idx, obs_tris in enumerate(obstacles):
                req_obs = clearance_mm + p["margin_mm"]
                dist = _ind_shapes_dist(p["xy_tris"], obs_tris)
                if dist == 0.0 or dist <= req_obs - 1e-5:
                    raise AssertionError(
                        f"Oracle obstacle #{obs_idx} violation on plate {pl['plate_index']}: {p['name']} dist={dist:.4f} <= {req_obs:.4f}"
                    )
        for i in range(len(ps)):
            for j in range(i + 1, len(ps)):
                a, b = ps[i], ps[j]
                req = clearance_mm + a["margin_mm"] + b["margin_mm"]
                dist = _ind_shapes_dist(a["xy_tris"], b["xy_tris"])
                if dist == 0.0 or dist <= req - 1e-5:
                    raise AssertionError(
                        f"Oracle collision on plate {pl['plate_index']}: {a['name']} vs {b['name']} "
                        f"dist={dist:.4f} <= req={req:.4f}"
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

        # Verify each strategy through independent self-contained oracle
        for strat in ("maxrects", "nfp_polygon"):
            res = nester.nest_items(items, (120.0, 120.0, 200.0), strategy=strat, seed=7, clearance_mm=2.0)
            _independent_oracle_verify_layout(res, (120.0, 120.0, 200.0), clearance_mm=2.0)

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
        self.assertGreater(res["raster_stats"]["raster_pruned_candidates"], 0)
        self.assertGreater(res["raster_stats"]["vector_verified_candidates"], 0)
        _independent_oracle_verify_layout(res, (110.0, 110.0, 200.0), clearance_mm=2.0)

    def test_independent_oracle_catches_containment_and_touching_and_golden_distances(self):
        def sq_tris(x0, y0, x1, y1):
            return [((x0, y0), (x1, y0), (x1, y1)), ((x0, y0), (x1, y1), (x0, y1))]

        # Containment without edge crossings -> dist == 0.0
        nested_in = {
            "plates": [{
                "plate_index": 0,
                "placements": [
                    {"name": "Outer", "height_mm": 10.0, "margin_mm": 0.0, "xy_tris": sq_tris(0, 0, 40, 40)},
                    {"name": "Inner", "height_mm": 10.0, "margin_mm": 0.0, "xy_tris": sq_tris(10, 10, 20, 20)},
                ],
            }]
        }
        with self.assertRaisesRegex(AssertionError, "Oracle collision"):
            _independent_oracle_verify_layout(nested_in, (100, 100, 100), clearance_mm=0.0)

        # Exact touching -> dist == 0.0 fails clearance > 0
        touching = {
            "plates": [{
                "plate_index": 0,
                "placements": [
                    {"name": "Left", "height_mm": 10.0, "margin_mm": 0.0, "xy_tris": sq_tris(0, 0, 20, 20)},
                    {"name": "Right", "height_mm": 10.0, "margin_mm": 0.0, "xy_tris": sq_tris(20, 0, 40, 20)},
                ],
            }]
        }
        with self.assertRaisesRegex(AssertionError, "Oracle collision"):
            _independent_oracle_verify_layout(touching, (100, 100, 100), clearance_mm=0.5)

        # Golden analytical gap == 2.0 mm passes clearance == 1.0 mm
        self.assertAlmostEqual(_ind_shapes_dist(sq_tris(0, 0, 20, 20), sq_tris(22, 0, 42, 20)), 2.0, places=6)
        spaced = {
            "plates": [{
                "plate_index": 0,
                "placements": [
                    {"name": "Left", "height_mm": 10.0, "margin_mm": 0.0, "xy_tris": sq_tris(0, 0, 20, 20)},
                    {"name": "Right", "height_mm": 10.0, "margin_mm": 0.0, "xy_tris": sq_tris(22, 0, 42, 20)},
                ],
            }]
        }
        _independent_oracle_verify_layout(spaced, (100, 100, 100), clearance_mm=1.0)

    def test_oblique_raster_aliasing_conservative_cavity_erosion_and_disallowed_rotation(self):
        # 1) Oblique 45-degree thin diagonal bar: conservative rasterization must NEVER miss sample points
        diag_tri = ((5.0, 5.0), (45.0, 45.0), (44.0, 46.0))
        cell = 4.0
        occ, err_bound = g2d.conservative_rasterize([diag_tri], (0.0, 0.0), 60.0, 60.0, cell)
        self.assertAlmostEqual(err_bound, cell * math.sqrt(2.0), places=6)
        for k in range(41):
            t = k / 40.0
            sx = 5.0 + t * 40.0
            sy = 5.0 + t * 40.0
            self.assertIn((int(sx // cell), int(sy // cell)), occ)

        # 2) Conservative cavity erosion: 68x68 plug cannot fit inside 70x70 through-hole with clearance 2.0
        bars = [
            [(0, 0), (100, 0), (100, 15), (0, 15)],
            [(0, 85), (100, 85), (100, 100), (0, 100)],
            [(0, 15), (15, 15), (15, 85), (0, 85)],
            [(85, 15), (100, 15), (100, 85), (85, 85)],
        ]
        ring_tris = [t for b in bars for t in g2d.polygon_to_triangles(b)]
        res_tight = nester.nest_items(
            [
                {"name": "Frame", "xy_tris": ring_tris, "height_mm": 10.0, "allowed_rotations_deg": [0]},
                {"name": "TooWidePlug", "width_mm": 68.0, "depth_mm": 68.0, "height_mm": 10.0, "allowed_rotations_deg": [0]},
            ],
            (110.0, 110.0, 200.0), strategy="cavity_raster_vector", clearance_mm=2.0, raster_cell_mm=5.0,
        )
        self.assertEqual(res_tight["plate_count"], 2)
        _independent_oracle_verify_layout(res_tight, (110.0, 110.0, 200.0), clearance_mm=2.0)

        # 3) Disallowed rotation prevents placement; allowing 90 deg succeeds
        bar_item = [{"name": "Bar", "width_mm": 80.0, "depth_mm": 20.0, "height_mm": 10.0, "allowed_rotations_deg": [0]}]
        self.assertEqual(nester.nest_items(bar_item, (50.0, 100.0, 100.0))["unplaced"], ["Bar"])
        bar_rot = [{"name": "Bar", "width_mm": 80.0, "depth_mm": 20.0, "height_mm": 10.0, "allowed_rotations_deg": [0, 90]}]
        res_bar = nester.nest_items(bar_rot, (50.0, 100.0, 100.0))
        self.assertEqual(res_bar["placed_count"], 1)
        _independent_oracle_verify_layout(res_bar, (50.0, 100.0, 100.0))

        # 4) Exclusion zone + prime tower + skirt margin verified by independent oracle
        excl = [[(0.0, 0.0), (25.0, 0.0), (25.0, 25.0), (0.0, 25.0)]]
        tower = [(80.0, 80.0), (100.0, 80.0), (100.0, 100.0), (80.0, 100.0)]
        res_obs = nester.nest_items(
            [{"name": "P1", "width_mm": 20.0, "depth_mm": 20.0, "height_mm": 10.0}, {"name": "P2", "width_mm": 20.0, "depth_mm": 20.0, "height_mm": 10.0}],
            (120.0, 120.0, 200.0),
            strategy="nfp_polygon",
            clearance_mm=2.0, skirt_margin_mm=5.0, exclude_polygons=excl, prime_tower_polygon=tower,
        )
        self.assertEqual(res_obs["placed_count"], 2)
        _independent_oracle_verify_layout(
            res_obs, (120.0, 120.0, 200.0),
            exclude_polygons=excl, prime_tower_polygon=tower, clearance_mm=2.0, skirt_margin_mm=5.0,
        )

    def test_sequential_fail_closed_and_invalid_gantry_configs(self):
        items = [
            {"name": "S1", "width_mm": 10.0, "depth_mm": 10.0, "height_mm": 30.0},
            {"name": "S2", "width_mm": 10.0, "depth_mm": 10.0, "height_mm": 30.0},
        ]
        # Both taller than rod=25 -> cannot share a sequential plate regardless of order
        res_split = nester.nest_items(
            items, (220.0, 220.0, 200.0),
            print_sequence="by object",
            sequential_gantry_radius_mm=40.0,
            sequential_height_to_rod_mm=25.0,
            sequential_height_to_lid_mm=100.0,
        )
        self.assertEqual(res_split["plate_count"], 2)
        self.assertEqual(res_split["sequential_acceptance_status"], "single_object_plates_only")
        self.assertTrue(res_split["accepted"])

        # Two short parts sharing one sequential plate -> fail closed (unsupported_unverified)
        short = [
            {"name": "A", "width_mm": 10.0, "depth_mm": 10.0, "height_mm": 10.0},
            {"name": "B", "width_mm": 10.0, "depth_mm": 10.0, "height_mm": 10.0},
        ]
        res_multi = nester.nest_items(
            short, (220.0, 220.0, 200.0),
            print_sequence="by object",
            sequential_gantry_radius_mm=40.0,
            sequential_height_to_rod_mm=25.0,
            sequential_height_to_lid_mm=100.0,
        )
        self.assertEqual(res_multi["plate_count"], 1)
        self.assertFalse(res_multi["sequential_accepted"])
        self.assertFalse(res_multi["accepted"])
        self.assertEqual(res_multi["sequential_acceptance_status"], "unsupported_unverified")

        # Invalid gantry configs fail closed
        for kwargs in (
            dict(sequential_gantry_radius_mm=0.0, sequential_height_to_rod_mm=25.0, sequential_height_to_lid_mm=100.0),
            dict(sequential_gantry_radius_mm=40.0, sequential_height_to_rod_mm=-1.0, sequential_height_to_lid_mm=100.0),
            dict(sequential_gantry_radius_mm=40.0, sequential_height_to_rod_mm=120.0, sequential_height_to_lid_mm=100.0),
            dict(sequential_gantry_radius_mm=40.0, sequential_height_to_rod_mm=25.0, sequential_height_to_lid_mm=float("inf")),
        ):
            with self.assertRaises(ValueError):
                nester.nest_items(short, (220.0, 220.0, 200.0), print_sequence="by object", **kwargs)

    def test_3d_rotation_recomputes_z_height_and_rejects_underestimated_height_mm(self):
        def box(sx, sy, sz):
            verts = [
                (0, 0, 0), (sx, 0, 0), (sx, sy, 0), (0, sy, 0),
                (0, 0, sz), (sx, 0, sz), (sx, sy, sz), (0, sy, sz),
            ]
            faces = [
                (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7),
                (0, 1, 5), (0, 5, 4), (2, 3, 7), (2, 7, 6),
                (0, 4, 7), (0, 7, 3), (1, 2, 6), (1, 6, 5),
            ]
            return verts, faces

        v_tall, f_tall = box(10.0, 10.0, 60.0)
        # Tall box exceeds bed_h=30 under Z-only rotation
        res_zonly = nester.nest_items(
            [{"name": "Tall", "vertices": v_tall, "faces": f_tall, "allowed_rotations_deg": [0]}],
            (120.0, 120.0, 30.0), strategy="maxrects",
        )
        self.assertEqual(res_zonly["unplaced"], ["Tall"])

        # Same tall box fits when rotated 90 deg around Y (new height = 10 <= 30)
        res_rot = nester.nest_items(
            [{"name": "Tall", "vertices": v_tall, "faces": f_tall, "allowed_rotations_deg": [[0, 90, 0]]}],
            (120.0, 120.0, 30.0), strategy="maxrects",
        )
        self.assertEqual(res_rot["placed_count"], 1)
        self.assertAlmostEqual(res_rot["plates"][0]["placements"][0]["height_mm"], 10.0, places=4)

        # Flat box tilted up becomes 60 > 30 and must be rejected
        v_flat, f_flat = box(60.0, 10.0, 10.0)
        res_tilt = nester.nest_items(
            [{"name": "Flat", "vertices": v_flat, "faces": f_flat, "allowed_rotations_deg": [[0, 90, 0]]}],
            (120.0, 120.0, 30.0), strategy="maxrects",
        )
        self.assertEqual(res_tilt["unplaced"], ["Flat"])

        # Deliberately underestimated height_mm rejected
        with self.assertRaisesRegex(ValueError, "differs from mesh height"):
            nester.nest_items(
                [{"name": "Lie", "vertices": v_tall, "faces": f_tall, "height_mm": 5.0}],
                (120.0, 120.0, 100.0), strategy="maxrects",
            )

    def test_budget_covers_preprocessing_and_parameter_bounds(self):
        items = [{"name": "A", "width_mm": 10, "depth_mm": 10}, {"name": "B", "width_mm": 10, "depth_mm": 10}]
        res_cancel = nester.nest_items(items, (120.0, 120.0, 100.0), cancel_fn=lambda: True)
        self.assertTrue(res_cancel["cancelled"])
        self.assertTrue(res_cancel["timed_out"])
        self.assertFalse(res_cancel["accepted"])
        self.assertEqual(res_cancel["placed_count"], 0)
        self.assertEqual(res_cancel["unplaced"], ["A", "B"])

        for bad_mp in (0, -1, 37, True, 2.5):
            with self.assertRaises(ValueError):
                nester.nest_items(items, (120.0, 120.0, 100.0), max_plates=bad_mp)  # type: ignore[arg-type]
        for bad_cell in (0.0, -1.0, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                nester.nest_items(items, (120.0, 120.0, 100.0), strategy="cavity_raster_vector", raster_cell_mm=bad_cell)
        with self.assertRaisesRegex(ValueError, "MAX_RASTER_CELLS"):
            nester.nest_items(items, (220.0, 220.0, 250.0), strategy="cavity_raster_vector", raster_cell_mm=0.01)

    def test_benchmark_repeatability_detects_timeout_and_acceptance_divergence(self):
        base = {
            "strategy": "maxrects", "seed": 42, "plate_count": 1, "placed_count": 1,
            "unplaced_count": 0, "unplaced": [], "plates": [{"plate_index": 0, "placements": [{"name": "A", "x": 0.0, "y": 0.0, "rotation_deg": 0.0, "rotation_xyz_deg": [0.0, 0.0, 0.0]}]}],
            "bbox_utilization": 0.1, "timed_out": False, "cancelled": False, "accepted": True,
            "sequential_acceptance_status": "not_applicable", "wall_time_s": 0.01, "python_peak_bytes": 100,
        }
        diverged = {**base, "timed_out": True, "accepted": False}
        with patch.object(nester, "nest_items", side_effect=[base, diverged]):
            bench = nester.benchmark_strategies(
                [{"name": "A", "width_mm": 10, "depth_mm": 10}],
                (100.0, 100.0, 100.0),
                strategies=("maxrects",), repeat=2,
            )
        row = bench["results"][0]
        self.assertFalse(row["deterministic_repeat"])
        self.assertEqual(len(row["runs"]), 2)
        self.assertFalse(row["runs"][0]["timed_out"])
        self.assertTrue(row["runs"][1]["timed_out"])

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
