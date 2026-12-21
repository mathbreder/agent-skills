"""Multi-plate 2D/FDM nesting engine with compatibility partitioning & benchmark harness (stdlib only).

Strategies (deterministic with explicit seed, bounded time budget, cooperative cancellation):
  - `maxrects`: rectangular MaxRects baseline (BSSF heuristic + allowed discrete rotations).
  - `nfp_polygon`: exact true-shape concave polygon placement using candidate contact points
    + exact 2D triangle-set collision & clearance checks.
  - `cavity_raster_vector`: conservative raster search (error bound = cell_size * sqrt(2))
    supporting part-in-through-hole placement when true through-hole geometry permits,
    ALWAYS confirmed by an independent exact vector check (rejects covered cavities!).

Safety & integrity rules:
  - Preserves source meshes (never silently repairs, tilts, mirrors, or scales).
  - Partitions items by effective machine, bed type, material thermal group, process profile,
    and print sequence, with configurable color/purge and height/risk policies.
  - Reserves per-object brim/support expansion, global skirt margin, dynamic prime tower
    footprint, bed exclusion polygons, plate count limit, and sequential gantry clearance.
  - Reports unplaced items, timeout/cancellation, measured wall time, and peak Python allocation.
"""
from __future__ import annotations

import math
import random
import time
import tracemalloc
from pathlib import Path
from typing import Any, Callable, Sequence

import geometry_2d as g2d
from mesh import bounds as mesh_bounds, indexed as mesh_indexed, read_stl

MAX_PLATE_COUNT = 36
MAX_RASTER_CELLS = 250_000


def _validate_positive_finite(val: float, name: str) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val) or val <= 0.0:
        raise ValueError(f"{name} must be a finite positive number")
    return float(val)


def _validate_nonneg_finite(val: float, name: str) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val) or val < 0.0:
        raise ValueError(f"{name} must be a finite non-negative number")
    return float(val)


def partition_items_for_fdm(
    items: Sequence[dict[str, Any]],
    *,
    group_by_color: bool = False,
    group_by_height_risk: bool = False,
    height_risk_threshold_mm: float = 80.0,
    max_thermal_delta_c: float = 20.0,
    force_shared_plate: bool = False,
    require_explicit_metadata: bool = False,
) -> list[dict[str, Any]]:
    """Partition items into FDM-compatible plate groups.

    Required effective compatibility fields:
      machine, bed_type, material_thermal_group (or alias `material`), process_profile, print_sequence.
    Optionally partitions by color/purge policy and tall-part risk policy (configurable, NOT universal).
    Never silently defaults missing material to PLA; uses "UNSPECIFIED" when omitted and marks
    the group `compatibility_status="provisional_unverified"` (or raises if require_explicit_metadata=True).
    If force_shared_plate=True and incompatible thermal/machine items are mixed, raises ValueError.
    """
    if not items:
        return []
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    group_missing: dict[tuple[Any, ...], set[str]] = {}
    for item in items:
        missing: list[str] = []
        raw_machine = item.get("machine")
        raw_bed = item.get("bed_type")
        raw_thermal = item.get("material_thermal_group") or item.get("material")
        raw_process = item.get("process_profile")
        raw_sequence = item.get("print_sequence")

        if not raw_machine:
            missing.append("machine")
        if not raw_bed:
            missing.append("bed_type")
        if not raw_thermal:
            missing.append("material_thermal_group")
        if not raw_process:
            missing.append("process_profile")
        if not raw_sequence:
            missing.append("print_sequence")

        if missing and require_explicit_metadata:
            raise ValueError(
                f"item {item.get('name')!r} missing required explicit FDM metadata: {', '.join(missing)}"
            )

        machine = str(raw_machine or "UNSPECIFIED")
        bed_type = str(raw_bed or "UNSPECIFIED")
        thermal_group = str(raw_thermal or "UNSPECIFIED")
        process = str(raw_process or "UNSPECIFIED")
        sequence = str(raw_sequence or "by layer")
        if sequence not in ("by layer", "by object"):
            raise ValueError(f"unsupported print_sequence: {sequence!r}")
        key_parts: list[Any] = [machine, bed_type, thermal_group, process, sequence]
        if group_by_color:
            key_parts.append(str(item.get("color") or item.get("extruder") or "UNSPECIFIED"))
        if group_by_height_risk:
            h = float(item.get("height_mm", 0.0))
            key_parts.append("tall" if h >= height_risk_threshold_mm else "standard")
        key = tuple(key_parts)
        groups.setdefault(key, []).append(item)
        group_missing.setdefault(key, set()).update(missing)

    if force_shared_plate and len(groups) > 1:
        keys_desc = [str(k) for k in sorted(groups)]
        raise ValueError(f"incompatible FDM items cannot share one plate: {keys_desc}")

    # Also validate bed_temp_c spread inside each group if provided
    result: list[dict[str, Any]] = []
    for key in sorted(groups):
        members = groups[key]
        temps = [float(m["bed_temp_c"]) for m in members if m.get("bed_temp_c") is not None]
        if len(temps) >= 2 and (max(temps) - min(temps)) > max_thermal_delta_c:
            raise ValueError(
                f"group {key} has incompatible bed temperatures: {min(temps)}C..{max(temps)}C "
                f"(delta > {max_thermal_delta_c}C)"
            )
        missing_fields = sorted(group_missing[key])
        result.append({
            "key": {
                "machine": key[0],
                "bed_type": key[1],
                "material_thermal_group": key[2],
                "process_profile": key[3],
                "print_sequence": key[4],
                "extra": list(key[5:]),
            },
            "compatibility_status": "provisional_unverified" if missing_fields else "explicit_metadata",
            "missing_metadata_fields": missing_fields,
            "items": members,
        })
    return result


def _apply_optional_3d_transform(
    vertices: Sequence[tuple[float, float, float]],
    *,
    scale: Sequence[float] | None = None,
    rotation_deg: Sequence[float] | None = None,
) -> list[tuple[float, float, float]]:
    sx, sy, sz = (1.0, 1.0, 1.0)
    if scale is not None:
        if len(scale) != 3:
            raise ValueError("scale must have 3 positive finite values")
        sx, sy, sz = (_validate_positive_finite(float(v), "scale") for v in scale)
    rx, ry, rz = (0.0, 0.0, 0.0)
    if rotation_deg is not None:
        if len(rotation_deg) != 3:
            raise ValueError("rotation_deg must have 3 finite values")
        rx, ry, rz = (float(v) for v in rotation_deg)
        if not all(math.isfinite(a) for a in (rx, ry, rz)):
            raise ValueError("rotation_deg values must be finite")
    if (sx, sy, sz) == (1.0, 1.0, 1.0) and (rx, ry, rz) == (0.0, 0.0, 0.0):
        return list(vertices)
    ax, ay, az = math.radians(rx), math.radians(ry), math.radians(rz)
    cx, sx_a = math.cos(ax), math.sin(ax)
    cy, sy_a = math.cos(ay), math.sin(ay)
    cz, sz_a = math.cos(az), math.sin(az)
    r00, r01, r02 = cz * cy, cz * sy_a * sx_a - sz_a * cx, cz * sy_a * cx + sz_a * sx_a
    r10, r11, r12 = sz_a * cy, sz_a * sy_a * sx_a + cz * cx, sz_a * sy_a * cx - cz * sx_a
    r20, r21, r22 = -sy_a, cy * sx_a, cy * cx
    out: list[tuple[float, float, float]] = []
    for x, y, z in vertices:
        vx, vy, vz = x * sx, y * sy, z * sz
        out.append((
            r00 * vx + r01 * vy + r02 * vz,
            r10 * vx + r11 * vy + r12 * vz,
            r20 * vx + r21 * vy + r22 * vz,
        ))
    return out


def _load_3d_part_triangles(part_spec: dict[str, Any]) -> tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]]:
    if "path" in part_spec and part_spec["path"]:
        stl_path = Path(part_spec["path"])
        if not stl_path.is_file():
            raise ValueError(f"STL file not found: {stl_path}")
        tris_3d = read_stl(stl_path)
        verts, faces = mesh_indexed(tris_3d)
        return verts, faces
    if "vertices" in part_spec and "faces" in part_spec:
        verts = [(float(v[0]), float(v[1]), float(v[2])) for v in part_spec["vertices"]]
        faces = [(int(f[0]), int(f[1]), int(f[2])) for f in part_spec["faces"]]
        return verts, faces
    raise ValueError(f"part spec requires 'path' or 'vertices'+'faces': {part_spec.get('name')!r}")


def _normalize_allowed_rotations(raw: Any, item_name: str) -> list[tuple[float, float, float]]:
    if raw is None:
        return [(0.0, 0.0, 0.0), (0.0, 0.0, 90.0)]
    if not isinstance(raw, (list, tuple)) or not raw:
        raise ValueError(f"invalid allowed_rotations_deg on item {item_name!r}")
    out: list[tuple[float, float, float]] = []
    for entry in raw:
        if isinstance(entry, bool):
            raise ValueError(f"invalid allowed_rotations_deg on item {item_name!r}")
        if isinstance(entry, (int, float)):
            rz = float(entry)
            if not math.isfinite(rz):
                raise ValueError(f"invalid allowed_rotations_deg on item {item_name!r}")
            out.append((0.0, 0.0, rz))
        elif isinstance(entry, (list, tuple)) and len(entry) == 3:
            if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in entry):
                raise ValueError(f"invalid allowed_rotations_deg on item {item_name!r}")
            rx, ry, rz = float(entry[0]), float(entry[1]), float(entry[2])
            if not all(math.isfinite(a) for a in (rx, ry, rz)):
                raise ValueError(f"invalid allowed_rotations_deg on item {item_name!r}")
            out.append((rx, ry, rz))
        else:
            raise ValueError(f"invalid allowed_rotations_deg on item {item_name!r}")
    return out


def _prepare_item_geometry(item: dict[str, Any]) -> tuple[list[g2d.Tri2D], float | None, list[tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]]] | None]:
    """Extract base XY triangles, base height, and optional 3D meshes (with base scale/rotation applied)."""
    if "xy_tris" in item:
        return list(item["xy_tris"]), None, None
    scale = item.get("scale")
    rot = item.get("rotation_deg")
    if "parts" in item and item["parts"]:
        all_xy: list[g2d.Tri2D] = []
        meshes_3d: list[tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]]] = []
        min_z, max_z = math.inf, -math.inf
        for part in item["parts"]:
            verts, faces = _load_3d_part_triangles(part)
            t_verts = _apply_optional_3d_transform(verts, scale=scale, rotation_deg=rot)
            lo, hi = mesh_bounds(t_verts)
            min_z = min(min_z, lo[2])
            max_z = max(max_z, hi[2])
            all_xy.extend(g2d.project_mesh_xy_triangles(t_verts, faces))
            meshes_3d.append((t_verts, faces))
        if not all_xy:
            raise ValueError(f"item {item.get('name')!r} produced empty XY projection from parts")
        return all_xy, max_z - min_z, meshes_3d
    if "path" in item and item["path"]:
        verts, faces = _load_3d_part_triangles(item)
        t_verts = _apply_optional_3d_transform(verts, scale=scale, rotation_deg=rot)
        lo, hi = mesh_bounds(t_verts)
        xy = g2d.project_mesh_xy_triangles(t_verts, faces)
        if not xy:
            raise ValueError(f"item {item.get('name')!r} produced empty XY projection from {item['path']!r}")
        return xy, hi[2] - lo[2], [(t_verts, faces)]
    if "vertices" in item and "faces" in item:
        verts, faces = _load_3d_part_triangles(item)
        t_verts = _apply_optional_3d_transform(verts, scale=scale, rotation_deg=rot)
        lo, hi = mesh_bounds(t_verts)
        xy = g2d.project_mesh_xy_triangles(t_verts, faces)
        if not xy:
            raise ValueError(f"item {item.get('name')!r} produced empty XY projection")
        return xy, hi[2] - lo[2], [(t_verts, faces)]
    if "width_mm" in item and "depth_mm" in item:
        w = _validate_positive_finite(float(item["width_mm"]), "width_mm")
        d = _validate_positive_finite(float(item["depth_mm"]), "depth_mm")
        return [((0.0, 0.0), (w, 0.0), (w, d)), ((0.0, 0.0), (w, d), (0.0, d))], None, None
    raise ValueError(
        f"item {item.get('name')!r} needs 'xy_tris', 'parts', 'path', 'vertices'+'faces', or 'width_mm'+'depth_mm'"
    )


def _evaluate_candidate_orientation(
    item: dict[str, Any],
    rot_xyz: tuple[float, float, float],
) -> tuple[list[g2d.Tri2D], float, float, float, float, float]:
    """Return (norm_tris, width, depth, orig_min_x, orig_min_y, oriented_height_mm)."""
    rx, ry, rz = rot_xyz
    if rx == 0.0 and ry == 0.0:
        norm_tris, w, d, bx0, by0 = _normalize_tris_with_offset(item["local_tris"], rz)
        return norm_tris, w, d, bx0, by0, item["height_mm"]
    meshes_3d = item.get("meshes_3d")
    if not meshes_3d:
        raise ValueError(f"3D rotation candidate {rot_xyz!r} on {item['name']!r} requires 3D mesh geometry")
    all_xy: list[g2d.Tri2D] = []
    min_z, max_z = math.inf, -math.inf
    for verts, faces in meshes_3d:
        t_verts = _apply_optional_3d_transform(verts, rotation_deg=rot_xyz)
        lo, hi = mesh_bounds(t_verts)
        min_z = min(min_z, lo[2])
        max_z = max(max_z, hi[2])
        all_xy.extend(g2d.project_mesh_xy_triangles(t_verts, faces))
    if not all_xy:
        raise ValueError(f"3D rotation {rot_xyz!r} on {item['name']!r} produced empty XY projection")
    norm_tris, w, d, bx0, by0 = _normalize_tris_with_offset(all_xy, 0.0)
    return norm_tris, w, d, bx0, by0, max_z - min_z


def _format_rotation_output(rot_xyz: tuple[float, float, float]) -> float | list[float]:
    rx, ry, rz = rot_xyz
    if rx == 0.0 and ry == 0.0:
        return rz
    return [rx, ry, rz]


def extract_item_footprint(item: dict[str, Any]) -> tuple[list[g2d.Tri2D], float | None]:
    """Extract full transformed XY triangle silhouette and optional Z height from an item spec.

    Supported inputs:
      1. `xy_tris` (pre-projected 2D triangles)
      2. `parts` (list of part dicts with `path` or `vertices`+`faces`, loaded via mesh.py)
      3. `path` (single STL file path loaded via mesh.py)
      4. `vertices` + `faces` (inline 3D mesh)
      5. `width_mm` + `depth_mm` (explicit synthetic rectangular fallback only)
    """
    xy, height, _ = _prepare_item_geometry(item)
    return xy, height


def _item_local_xy_tris(item: dict[str, Any]) -> list[g2d.Tri2D]:
    return extract_item_footprint(item)[0]


def _normalize_tris_with_offset(tris: Sequence[g2d.Tri2D], angle_deg: float) -> tuple[list[g2d.Tri2D], float, float, float, float]:
    """Rotate triangles around origin, then shift so bbox min corner is (0, 0).

    Returns (shifted_tris, width, depth, orig_min_x, orig_min_y).
    """
    rot = g2d.transform_triangles_2d(tris, 0.0, 0.0, angle_deg)
    bx0, by0, bx1, by1 = g2d.shape_bbox(rot)
    shifted = [
        (
            (t[0][0] - bx0, t[0][1] - by0),
            (t[1][0] - bx0, t[1][1] - by0),
            (t[2][0] - bx0, t[2][1] - by0),
        )
        for t in rot
    ]
    return shifted, bx1 - bx0, by1 - by0, bx0, by0


def _item_margin(item: dict[str, Any]) -> float:
    brim = _validate_nonneg_finite(float(item.get("brim_mm", 0.0)), "brim_mm")
    support = _validate_nonneg_finite(float(item.get("support_margin_mm", 0.0)), "support_margin_mm")
    return brim + support


def _normalize_tris(tris: Sequence[g2d.Tri2D], angle_deg: float) -> tuple[list[g2d.Tri2D], float, float]:
    """Rotate triangles around origin, then shift so bbox min corner is (0, 0)."""
    rot = g2d.transform_triangles_2d(tris, 0.0, 0.0, angle_deg)
    bx0, by0, bx1, by1 = g2d.shape_bbox(rot)
    shifted = [
        (
            (t[0][0] - bx0, t[0][1] - by0),
            (t[1][0] - bx0, t[1][1] - by0),
            (t[2][0] - bx0, t[2][1] - by0),
        )
        for t in rot
    ]
    return shifted, bx1 - bx0, by1 - by0


def _total_tri_area(tris: Sequence[g2d.Tri2D]) -> float:
    # Conservative sum (may overcount overlapping projected triangles, used for ordering/metrics)
    return sum(g2d.triangle_area(t) for t in tris)


def _bed_and_obstacles(
    bed_width_mm: float,
    bed_depth_mm: float,
    *,
    bed_polygon: Sequence[g2d.Point2D] | None = None,
    exclude_polygons: Sequence[Sequence[g2d.Point2D]] = (),
    prime_tower_polygon: Sequence[g2d.Point2D] | None = None,
) -> tuple[list[g2d.Point2D], list[list[g2d.Tri2D]]]:
    bed_poly = list(bed_polygon) if bed_polygon else [
        (0.0, 0.0), (bed_width_mm, 0.0), (bed_width_mm, bed_depth_mm), (0.0, bed_depth_mm)
    ]
    obstacles: list[list[g2d.Tri2D]] = []
    for poly in exclude_polygons:
        if poly:
            obstacles.append(g2d.polygon_to_triangles(poly))
    if prime_tower_polygon:
        obstacles.append(g2d.polygon_to_triangles(prime_tower_polygon))
    return bed_poly, obstacles


def _fits_on_plate(
    placed_tris: Sequence[g2d.Tri2D],
    item_margin: float,
    item_height_mm: float,
    plate_placed: Sequence[dict[str, Any]],
    bed_poly: Sequence[g2d.Point2D],
    obstacles: Sequence[Sequence[g2d.Tri2D]],
    *,
    skirt_margin_mm: float,
    clearance_mm: float,
    sequential_gantry_radius_mm: float | None,
    sequential_height_to_rod_mm: float | None,
    sequential_height_to_lid_mm: float | None,
    max_height_mm: float | None,
) -> bool:
    if max_height_mm is not None and item_height_mm > max_height_mm + 1e-6:
        return False
    if sequential_height_to_lid_mm is not None and item_height_mm > sequential_height_to_lid_mm + 1e-6:
        return False
    if sequential_height_to_rod_mm is not None and plate_placed:
        placed_over_rod = any(p["height_mm"] > sequential_height_to_rod_mm + 1e-6 for p in plate_placed)
        if placed_over_rod:
            return False
        if item_height_mm > sequential_height_to_rod_mm + 1e-6 and any(
            p["height_mm"] > sequential_height_to_rod_mm + 1e-6 for p in plate_placed
        ):
            return False

    if not g2d.polygon_contains_shape(bed_poly, placed_tris, margin_mm=skirt_margin_mm + item_margin):
        return False
    for obs in obstacles:
        viol, _ = g2d.shapes_within_clearance(placed_tris, obs, clearance_mm + item_margin)
        if viol:
            return False
    for other in plate_placed:
        req = clearance_mm + item_margin + other["margin_mm"]
        if sequential_gantry_radius_mm is not None:
            req = max(req, sequential_gantry_radius_mm)
        viol, _ = g2d.shapes_within_clearance(placed_tris, other["xy_tris"], req)
        if viol:
            return False
    return True


def _maxrects_pack_plate(
    candidates: list[dict[str, Any]],
    bed_width: float,
    bed_depth: float,
    *,
    bed_poly: Sequence[g2d.Point2D],
    obstacles: Sequence[Sequence[g2d.Tri2D]],
    clearance_mm: float,
    skirt_margin_mm: float,
    max_height_mm: float | None,
    seq_radius: float | None,
    seq_h_rod: float | None,
    seq_h_lid: float | None,
    deadline: float,
    cancel_fn: Callable[[], bool] | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], bool]:
    """MaxRects BSSF placement for a single plate."""
    usable_x0 = skirt_margin_mm
    usable_y0 = skirt_margin_mm
    usable_w = bed_width - 2.0 * skirt_margin_mm
    usable_d = bed_depth - 2.0 * skirt_margin_mm
    if usable_w <= 0.0 or usable_d <= 0.0:
        return [], list(candidates), False

    free_rects: list[tuple[float, float, float, float]] = [(usable_x0, usable_y0, usable_w, usable_d)]
    placed: list[dict[str, Any]] = []
    remaining: list[dict[str, Any]] = []
    timed_out = False

    def split_free_rect(fr: tuple[float, float, float, float], used: tuple[float, float, float, float]) -> list[tuple[float, float, float, float]]:
        fx, fy, fw, fd = fr
        ux, uy, uw, ud = used
        if ux >= fx + fw or ux + uw <= fx or uy >= fy + fd or uy + ud <= fy:
            return [fr]
        out: list[tuple[float, float, float, float]] = []
        if ux > fx:
            out.append((fx, fy, ux - fx, fd))
        if ux + uw < fx + fw:
            out.append((ux + uw, fy, (fx + fw) - (ux + uw), fd))
        if uy > fy:
            out.append((fx, fy, fw, uy - fy))
        if uy + ud < fy + fd:
            out.append((fx, uy + ud, fw, (fy + fd) - (uy + ud)))
        return [r for r in out if r[2] > 1e-6 and r[3] > 1e-6]

    def prune(rects: list[tuple[float, float, float, float]]) -> list[tuple[float, float, float, float]]:
        keep = []
        for i, a in enumerate(rects):
            contained = False
            for j, b in enumerate(rects):
                if i != j and a[0] >= b[0] - 1e-9 and a[1] >= b[1] - 1e-9 and a[0] + a[2] <= b[0] + b[2] + 1e-9 and a[1] + a[3] <= b[1] + b[3] + 1e-9:
                    contained = True
                    break
            if not contained:
                keep.append(a)
        return keep

    for item in candidates:
        if time.perf_counter() > deadline or (cancel_fn and cancel_fn()):
            timed_out = True
            remaining.append(item)
            continue
        best: tuple[float, float, float, float, float, tuple[float, float, float], list[g2d.Tri2D], float, float, float, float, float] | None = None
        req_pad = clearance_mm + item["margin_mm"]
        if seq_radius is not None:
            req_pad = max(req_pad, seq_radius)
        for rot_xyz in item["allowed_rotations_xyz"]:
            norm_tris, w, d, bx0, by0, cand_h = _evaluate_candidate_orientation(item, rot_xyz)
            rw = w + req_pad
            rd = d + req_pad
            for fx, fy, fw, fd in free_rects:
                if rw <= fw + 1e-9 and rd <= fd + 1e-9:
                    short_side = min(fw - rw, fd - rd)
                    long_side = max(fw - rw, fd - rd)
                    score = short_side * 1000.0 + long_side
                    if best is None or score < best[0]:
                        tx = fx + 0.5 * item["margin_mm"]
                        ty = fy + 0.5 * item["margin_mm"]
                        cand_tris = g2d.transform_triangles_2d(norm_tris, tx, ty, 0.0)
                        if _fits_on_plate(
                            cand_tris, item["margin_mm"], cand_h, placed,
                            bed_poly, obstacles,
                            skirt_margin_mm=skirt_margin_mm,
                            clearance_mm=clearance_mm,
                            sequential_gantry_radius_mm=seq_radius,
                            sequential_height_to_rod_mm=seq_h_rod,
                            sequential_height_to_lid_mm=seq_h_lid,
                            max_height_mm=max_height_mm,
                        ):
                            best = (score, fx, fy, rw, rd, rot_xyz, cand_tris, tx, ty, bx0, by0, cand_h)
        if best is None:
            remaining.append(item)
            continue
        _, fx, fy, rw, rd, rot_xyz, cand_tris, tx, ty, bx0, by0, cand_h = best
        placed.append({
            "name": item["name"],
            "x": tx,
            "y": ty,
            "mesh_translation_xy": [tx - bx0, ty - by0],
            "rotation_deg": _format_rotation_output(rot_xyz),
            "rotation_xyz_deg": list(rot_xyz),
            "margin_mm": item["margin_mm"],
            "height_mm": cand_h,
            "xy_tris": cand_tris,
            "source_item": item["source"],
        })
        used_rect = (fx, fy, rw, rd)
        new_free: list[tuple[float, float, float, float]] = []
        for fr in free_rects:
            new_free.extend(split_free_rect(fr, used_rect))
        free_rects = prune(new_free)

    return placed, remaining, timed_out


def _iter_nfp_probes(
    placed: Sequence[dict[str, Any]],
    x_min: float,
    y_min: float,
    x_max: float,
    y_max: float,
    w: float,
    d: float,
    step: float,
    clearance_mm: float,
    item_margin: float,
    seq_radius: float | None,
):
    yield (x_min, y_min)
    for p_obj in placed:
        pbx0, pby0, pbx1, pby1 = g2d.shape_bbox(p_obj["xy_tris"])
        gap = clearance_mm + item_margin + p_obj["margin_mm"] + 0.01
        if seq_radius is not None:
            gap = max(gap, seq_radius + 0.01)
        yield (pbx1 + gap, max(y_min, pby0))
        yield (max(x_min, pbx0), pby1 + gap)
        yield (pbx1 + gap, max(y_min, pby1 - d))
        yield (max(x_min, pbx1 - w), pby1 + gap)
    y = y_min
    while y <= y_max + 1e-9:
        x = x_min
        while x <= x_max + 1e-9:
            yield (x, y)
            x += step
        y += step


def _polygon_or_cavity_pack_plate(
    candidates: list[dict[str, Any]],
    bed_width: float,
    bed_depth: float,
    *,
    strategy: str,  # "nfp_polygon" | "cavity_raster_vector"
    bed_poly: Sequence[g2d.Point2D],
    obstacles: Sequence[Sequence[g2d.Tri2D]],
    clearance_mm: float,
    skirt_margin_mm: float,
    raster_cell_mm: float,
    max_height_mm: float | None,
    seq_radius: float | None,
    seq_h_rod: float | None,
    seq_h_lid: float | None,
    deadline: float,
    cancel_fn: Callable[[], bool] | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], bool, bool, float, dict[str, int]]:
    """True-shape concave or cavity-aware conservative-raster + exact-vector placement for a single plate."""
    step = raster_cell_mm if strategy == "cavity_raster_vector" else max(4.0, raster_cell_mm * 1.5)
    raster_error_bound = (raster_cell_mm * math.sqrt(2.0)) if strategy == "cavity_raster_vector" else 0.0
    placed: list[dict[str, Any]] = []
    remaining: list[dict[str, Any]] = []
    timed_out = False
    cancelled = False
    raster_pruned = 0
    vector_checked = 0

    # Build conservative occupancy grid for cavity_raster_vector
    occupied_cells: set[tuple[int, int]] = set()
    if strategy == "cavity_raster_vector":
        for obs in obstacles:
            cells, _ = g2d.conservative_rasterize(obs, (0.0, 0.0), bed_width, bed_depth, raster_cell_mm)
            occupied_cells.update(cells)

    for item in candidates:
        if cancel_fn and cancel_fn():
            cancelled = True
            timed_out = True
            remaining.append(item)
            continue
        if time.perf_counter() > deadline:
            timed_out = True
            remaining.append(item)
            continue

        best_placement: tuple[float, float, float, tuple[float, float, float], list[g2d.Tri2D], float, float, float] | None = None

        for rot_xyz in item["allowed_rotations_xyz"]:
            norm_tris, w, d, bx0, by0, cand_h = _evaluate_candidate_orientation(item, rot_xyz)
            x_min = skirt_margin_mm + item["margin_mm"]
            y_min = skirt_margin_mm + item["margin_mm"]
            x_max = bed_width - skirt_margin_mm - item["margin_mm"] - w
            y_max = bed_depth - skirt_margin_mm - item["margin_mm"] - d
            if x_max < x_min - 1e-9 or y_max < y_min - 1e-9:
                continue

            if strategy == "cavity_raster_vector":
                cand_cells, _ = g2d.conservative_rasterize(norm_tris, (0.0, 0.0), w, d, raster_cell_mm)
                c_min = max(0, int(math.ceil((x_min - 1e-9) / raster_cell_mm)))
                r_min = max(0, int(math.ceil((y_min - 1e-9) / raster_cell_mm)))
                c_max = int(math.floor((x_max + 1e-9) / raster_cell_mm))
                r_max = int(math.floor((y_max + 1e-9) / raster_cell_mm))
                for r0 in range(r_min, r_max + 1):
                    if cancel_fn and cancel_fn():
                        cancelled = True
                        timed_out = True
                        break
                    if time.perf_counter() > deadline:
                        timed_out = True
                        break
                    ty = r0 * raster_cell_mm
                    for c0 in range(c_min, c_max + 1):
                        if (c0 + r0) & 31 == 0:
                            if cancel_fn and cancel_fn():
                                cancelled = True
                                timed_out = True
                                break
                            if time.perf_counter() > deadline:
                                timed_out = True
                                break
                        tx = c0 * raster_cell_mm
                        score = ty * 1000.0 + tx
                        if best_placement is not None and score >= best_placement[0]:
                            continue
                        if any((c0 + dc, r0 + dr) in occupied_cells for dc, dr in cand_cells):
                            raster_pruned += 1
                            continue
                        vector_checked += 1
                        cand_tris = g2d.transform_triangles_2d(norm_tris, tx, ty, 0.0)
                        if _fits_on_plate(
                            cand_tris, item["margin_mm"], cand_h, placed,
                            bed_poly, obstacles,
                            skirt_margin_mm=skirt_margin_mm,
                            clearance_mm=clearance_mm,
                            sequential_gantry_radius_mm=seq_radius,
                            sequential_height_to_rod_mm=seq_h_rod,
                            sequential_height_to_lid_mm=seq_h_lid,
                            max_height_mm=max_height_mm,
                        ):
                            best_placement = (score, tx, ty, rot_xyz, cand_tris, bx0, by0, cand_h)
                    if timed_out:
                        break
            else:
                for tx, ty in _iter_nfp_probes(
                    placed, x_min, y_min, x_max, y_max, w, d, step,
                    clearance_mm, item["margin_mm"], seq_radius,
                ):
                    if cancel_fn and cancel_fn():
                        cancelled = True
                        timed_out = True
                        break
                    if time.perf_counter() > deadline:
                        timed_out = True
                        break
                    if not (x_min - 1e-9 <= tx <= x_max + 1e-9 and y_min - 1e-9 <= ty <= y_max + 1e-9):
                        continue
                    score = ty * 1000.0 + tx  # bottom-left compactness
                    if best_placement is not None and score >= best_placement[0]:
                        continue

                    vector_checked += 1
                    cand_tris = g2d.transform_triangles_2d(norm_tris, tx, ty, 0.0)
                    if _fits_on_plate(
                        cand_tris, item["margin_mm"], cand_h, placed,
                        bed_poly, obstacles,
                        skirt_margin_mm=skirt_margin_mm,
                        clearance_mm=clearance_mm,
                        sequential_gantry_radius_mm=seq_radius,
                        sequential_height_to_rod_mm=seq_h_rod,
                        sequential_height_to_lid_mm=seq_h_lid,
                        max_height_mm=max_height_mm,
                    ):
                        best_placement = (score, tx, ty, rot_xyz, cand_tris, bx0, by0, cand_h)

            if timed_out:
                break

        if best_placement is None:
            remaining.append(item)
            continue
        _, tx, ty, rot_xyz, cand_tris, bx0, by0, cand_h = best_placement
        placed.append({
            "name": item["name"],
            "x": tx,
            "y": ty,
            "mesh_translation_xy": [tx - bx0, ty - by0],
            "rotation_deg": _format_rotation_output(rot_xyz),
            "rotation_xyz_deg": list(rot_xyz),
            "margin_mm": item["margin_mm"],
            "height_mm": cand_h,
            "xy_tris": cand_tris,
            "source_item": item["source"],
        })
        if strategy == "cavity_raster_vector":
            cells, _ = g2d.conservative_rasterize(cand_tris, (0.0, 0.0), bed_width, bed_depth, raster_cell_mm)
            occupied_cells.update(cells)

    raster_stats = {
        "raster_pruned_candidates": raster_pruned,
        "vector_verified_candidates": vector_checked,
        "occupied_cell_count": len(occupied_cells),
    }
    return placed, remaining, timed_out, cancelled, raster_error_bound, raster_stats


def nest_items(
    items: Sequence[dict[str, Any]],
    bed_size_mm: tuple[float, float, float],
    *,
    strategy: str = "maxrects",
    clearance_mm: float = 2.0,
    skirt_margin_mm: float = 0.0,
    bed_polygon: Sequence[g2d.Point2D] | None = None,
    exclude_polygons: Sequence[Sequence[g2d.Point2D]] = (),
    prime_tower_polygon: Sequence[g2d.Point2D] | None = None,
    max_plates: int = MAX_PLATE_COUNT,
    print_sequence: str = "by layer",
    sequential_gantry_radius_mm: float | None = None,
    sequential_height_to_rod_mm: float | None = None,
    sequential_height_to_lid_mm: float | None = None,
    allow_unverified_sequential_heuristic: bool = False,
    seed: int = 42,
    time_budget_s: float = 10.0,
    raster_cell_mm: float = 4.0,
    cancel_fn: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Pack items onto 1..max_plates build plates using the requested deterministic strategy."""
    if strategy not in ("maxrects", "nfp_polygon", "cavity_raster_vector"):
        raise ValueError(f"unknown nesting strategy: {strategy!r}")
    bed_w, bed_d, bed_h = (_validate_positive_finite(float(v), "bed_size_mm") for v in bed_size_mm)
    clearance_mm = _validate_nonneg_finite(clearance_mm, "clearance_mm")
    skirt_margin_mm = _validate_nonneg_finite(skirt_margin_mm, "skirt_margin_mm")
    time_budget_s = _validate_positive_finite(time_budget_s, "time_budget_s")
    raster_cell_mm = _validate_positive_finite(raster_cell_mm, "raster_cell_mm")
    if isinstance(max_plates, bool) or not isinstance(max_plates, int) or not (1 <= max_plates <= MAX_PLATE_COUNT):
        raise ValueError(f"max_plates must be an integer in [1, {MAX_PLATE_COUNT}], got {max_plates!r}")
    if strategy != "maxrects":
        step = raster_cell_mm if strategy == "cavity_raster_vector" else max(4.0, raster_cell_mm * 1.5)
        est_cells = int(math.ceil(bed_w / step)) * int(math.ceil(bed_d / step))
        if est_cells > MAX_RASTER_CELLS:
            raise ValueError(
                f"raster/grid cell count {est_cells} exceeds MAX_RASTER_CELLS ({MAX_RASTER_CELLS}); increase raster_cell_mm"
            )
    if print_sequence not in ("by layer", "by object"):
        raise ValueError(f"unsupported print_sequence: {print_sequence!r}")
    if sequential_gantry_radius_mm is not None:
        sequential_gantry_radius_mm = _validate_positive_finite(
            sequential_gantry_radius_mm, "sequential_gantry_radius_mm"
        )
    if sequential_height_to_rod_mm is not None:
        sequential_height_to_rod_mm = _validate_positive_finite(
            sequential_height_to_rod_mm, "sequential_height_to_rod_mm"
        )
    if sequential_height_to_lid_mm is not None:
        sequential_height_to_lid_mm = _validate_positive_finite(
            sequential_height_to_lid_mm, "sequential_height_to_lid_mm"
        )
    if print_sequence == "by object" and (
        sequential_gantry_radius_mm is None
        or sequential_height_to_rod_mm is None
        or sequential_height_to_lid_mm is None
    ):
        raise ValueError(
            "sequential 'by object' nesting requires sequential_gantry_radius_mm, "
            "sequential_height_to_rod_mm, and sequential_height_to_lid_mm"
        )
    if (
        sequential_height_to_rod_mm is not None
        and sequential_height_to_lid_mm is not None
        and sequential_height_to_rod_mm > sequential_height_to_lid_mm
    ):
        raise ValueError("sequential_height_to_rod_mm must be <= sequential_height_to_lid_mm")

    seq_radius = sequential_gantry_radius_mm if print_sequence == "by object" else None
    seq_h_rod = sequential_height_to_rod_mm if print_sequence == "by object" else None
    seq_h_lid = sequential_height_to_lid_mm if print_sequence == "by object" else None

    bed_poly, obstacles = _bed_and_obstacles(
        bed_w, bed_d,
        bed_polygon=bed_polygon,
        exclude_polygons=exclude_polygons,
        prime_tower_polygon=prime_tower_polygon,
    )

    # Start budget & memory tracking BEFORE item preprocessing / STL loading
    tracemalloc.start()
    t0 = time.perf_counter()
    deadline = t0 + time_budget_s
    plates_out: list[dict[str, Any]] = []
    any_timeout = False
    was_cancelled = False
    raster_err = 0.0
    total_raster_stats = {
        "raster_pruned_candidates": 0,
        "vector_verified_candidates": 0,
        "occupied_cell_count": 0,
    }
    unplaced_names_from_prep: list[str] = []

    try:
        prepared: list[dict[str, Any]] = []
        for idx, src in enumerate(items):
            if cancel_fn and cancel_fn():
                was_cancelled = True
                any_timeout = True
                unplaced_names_from_prep.extend(str(rem.get("name") or f"item_{j}") for j, rem in enumerate(items[idx:], idx))
                break
            if time.perf_counter() > deadline:
                any_timeout = True
                unplaced_names_from_prep.extend(str(rem.get("name") or f"item_{j}") for j, rem in enumerate(items[idx:], idx))
                break
            item_name = str(src.get("name") or f"item_{idx}")
            local_tris, derived_height, meshes_3d = _prepare_item_geometry(src)
            bx0, by0, bx1, by1 = g2d.shape_bbox(local_tris)
            rots_xyz = _normalize_allowed_rotations(src.get("allowed_rotations_deg"), item_name)
            explicit_h_raw = src.get("height_mm")
            if derived_height is not None and explicit_h_raw is not None:
                explicit_h = _validate_nonneg_finite(float(explicit_h_raw), "height_mm")
                if abs(explicit_h - derived_height) > 1e-3:
                    raise ValueError(
                        f"item {item_name!r}: explicit height_mm={explicit_h} differs from mesh height {derived_height:.6f}"
                    )
                height_val = derived_height
            elif derived_height is not None:
                height_val = derived_height
            elif explicit_h_raw is not None:
                height_val = _validate_nonneg_finite(float(explicit_h_raw), "height_mm")
            else:
                height_val = 0.0
            prepared.append({
                "orig_index": idx,
                "name": item_name,
                "local_tris": local_tris,
                "meshes_3d": meshes_3d,
                "bbox_area": (bx1 - bx0) * (by1 - by0),
                "height_mm": height_val,
                "margin_mm": _item_margin(src),
                "allowed_rotations_xyz": rots_xyz,
                "source": src,
            })

        # Deterministic largest-first ordering with seed tie-breaker
        rng = random.Random(seed)
        prepared.sort(key=lambda x: (-x["bbox_area"], -x["height_mm"], rng.random()))

        unplaced = list(prepared)
        while unplaced and len(plates_out) < max_plates and not any_timeout:
            if cancel_fn and cancel_fn():
                was_cancelled = True
                any_timeout = True
                break
            if time.perf_counter() > deadline:
                any_timeout = True
                break
            if strategy == "maxrects":
                placed, still_unplaced, timed_out = _maxrects_pack_plate(
                    unplaced, bed_w, bed_d,
                    bed_poly=bed_poly, obstacles=obstacles,
                    clearance_mm=clearance_mm, skirt_margin_mm=skirt_margin_mm,
                    max_height_mm=bed_h,
                    seq_radius=seq_radius, seq_h_rod=seq_h_rod, seq_h_lid=seq_h_lid,
                    deadline=deadline, cancel_fn=cancel_fn,
                )
            else:
                placed, still_unplaced, timed_out, cancelled, r_err, r_stats = _polygon_or_cavity_pack_plate(
                    unplaced, bed_w, bed_d,
                    strategy=strategy,
                    bed_poly=bed_poly, obstacles=obstacles,
                    clearance_mm=clearance_mm, skirt_margin_mm=skirt_margin_mm,
                    raster_cell_mm=raster_cell_mm,
                    max_height_mm=bed_h,
                    seq_radius=seq_radius, seq_h_rod=seq_h_rod, seq_h_lid=seq_h_lid,
                    deadline=deadline, cancel_fn=cancel_fn,
                )
                raster_err = max(raster_err, r_err)
                total_raster_stats["raster_pruned_candidates"] += r_stats["raster_pruned_candidates"]
                total_raster_stats["vector_verified_candidates"] += r_stats["vector_verified_candidates"]
                total_raster_stats["occupied_cell_count"] = max(
                    total_raster_stats["occupied_cell_count"], r_stats["occupied_cell_count"]
                )
                if cancelled:
                    was_cancelled = True
            if timed_out:
                any_timeout = True
            if not placed:
                break
            plates_out.append({
                "plate_index": len(plates_out),
                "placements": [
                    {
                        "name": p["name"],
                        "x": round(p["x"], 6),
                        "y": round(p["y"], 6),
                        "mesh_translation_xy": [
                            round(p["mesh_translation_xy"][0], 6),
                            round(p["mesh_translation_xy"][1], 6),
                        ],
                        "rotation_deg": p["rotation_deg"],
                        "rotation_xyz_deg": p["rotation_xyz_deg"],
                        "margin_mm": p["margin_mm"],
                        "height_mm": p["height_mm"],
                        "xy_tris": p["xy_tris"],
                        "source_item": p["source_item"],
                    }
                    for p in placed
                ],
            })
            unplaced = still_unplaced

        wall_s = time.perf_counter() - t0
        _, peak_bytes = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    all_unplaced = [u["name"] for u in unplaced] + unplaced_names_from_prep
    bed_area = bed_w * bed_d
    total_placed_bbox_area = sum(
        (g2d.shape_bbox(p["xy_tris"])[2] - g2d.shape_bbox(p["xy_tris"])[0])
        * (g2d.shape_bbox(p["xy_tris"])[3] - g2d.shape_bbox(p["xy_tris"])[1])
        for pl in plates_out
        for p in pl["placements"]
    )
    total_bed_area = max(1.0, len(plates_out) * bed_area)
    utilization = total_placed_bbox_area / total_bed_area

    if print_sequence == "by object":
        if any(len(pl["placements"]) > 1 for pl in plates_out):
            sequential_accepted = False
            sequential_status = (
                "heuristic_only_unverified"
                if allow_unverified_sequential_heuristic
                else "unsupported_unverified"
            )
            accepted = False
        else:
            sequential_accepted = True
            sequential_status = "single_object_plates_only"
            accepted = len(all_unplaced) == 0 and not any_timeout and not was_cancelled
    else:
        sequential_accepted = True
        sequential_status = "not_applicable"
        accepted = len(all_unplaced) == 0 and not any_timeout and not was_cancelled

    return {
        "strategy": strategy,
        "seed": seed,
        "plate_count": len(plates_out),
        "placed_count": sum(len(pl["placements"]) for pl in plates_out),
        "unplaced_count": len(all_unplaced),
        "unplaced": all_unplaced,
        "plates": plates_out,
        "bbox_utilization": round(utilization, 6),
        "raster_error_bound_mm": round(raster_err, 6) if raster_err else 0.0,
        "raster_stats": total_raster_stats,
        "timed_out": any_timeout,
        "cancelled": was_cancelled,
        "accepted": accepted,
        "sequential_accepted": sequential_accepted,
        "sequential_acceptance_status": sequential_status,
        "wall_time_s": round(wall_s, 6),
        "python_peak_bytes": peak_bytes,
        "print_sequence": print_sequence,
        "notice": (
            "Geometric utilization is distinct from slice time/material per accepted piece. "
            "Sequential 'by object' multi-object layouts are never accepted without verified printer "
            "swept toolhead volume and slicer execution order."
        ),
    }


def _benchmark_signature(run_result: dict[str, Any]) -> tuple[Any, ...]:
    placements_sig = tuple(
        tuple(
            (p["name"], p["x"], p["y"], tuple(p["rotation_xyz_deg"]) if "rotation_xyz_deg" in p else p["rotation_deg"])
            for p in pl["placements"]
        )
        for pl in run_result["plates"]
    )
    return (
        run_result["plate_count"],
        run_result["placed_count"],
        run_result["unplaced_count"],
        tuple(run_result["unplaced"]),
        bool(run_result.get("timed_out", False)),
        bool(run_result.get("cancelled", False)),
        bool(run_result.get("accepted", False)),
        run_result.get("sequential_acceptance_status"),
        run_result["bbox_utilization"],
        placements_sig,
    )


def benchmark_strategies(
    items: Sequence[dict[str, Any]],
    bed_size_mm: tuple[float, float, float],
    strategies: Sequence[str] = ("maxrects", "nfp_polygon", "cavity_raster_vector"),
    *,
    seed: int = 42,
    time_budget_s: float = 10.0,
    clearance_mm: float = 2.0,
    skirt_margin_mm: float = 0.0,
    raster_cell_mm: float = 4.0,
    repeat: int = 2,
) -> dict[str, Any]:
    """Compare nesting strategies on identical inputs/constraints, verifying full repeatability."""
    if isinstance(repeat, bool) or not isinstance(repeat, int) or repeat < 1:
        raise ValueError("repeat must be an integer >= 1")
    results: list[dict[str, Any]] = []
    for strat in strategies:
        runs = [
            nest_items(
                items, bed_size_mm,
                strategy=strat, seed=seed, time_budget_s=time_budget_s,
                clearance_mm=clearance_mm, skirt_margin_mm=skirt_margin_mm,
                raster_cell_mm=raster_cell_mm,
            )
            for _ in range(repeat)
        ]
        first = runs[0]
        sigs = [_benchmark_signature(r) for r in runs]
        deterministic = all(s == sigs[0] for s in sigs[1:])
        results.append({
            "strategy": strat,
            "plate_count": first["plate_count"],
            "placed_count": first["placed_count"],
            "unplaced_count": first["unplaced_count"],
            "bbox_utilization": first["bbox_utilization"],
            "wall_time_s": first["wall_time_s"],
            "python_peak_bytes": first["python_peak_bytes"],
            "timed_out": first["timed_out"],
            "cancelled": first.get("cancelled", False),
            "accepted": first.get("accepted", False),
            "sequential_acceptance_status": first.get("sequential_acceptance_status"),
            "deterministic_repeat": deterministic,
            "runs": [
                {
                    "plate_count": r["plate_count"],
                    "placed_count": r["placed_count"],
                    "unplaced_count": r["unplaced_count"],
                    "unplaced": list(r["unplaced"]),
                    "timed_out": bool(r.get("timed_out", False)),
                    "cancelled": bool(r.get("cancelled", False)),
                    "accepted": bool(r.get("accepted", False)),
                    "sequential_acceptance_status": r.get("sequential_acceptance_status"),
                    "bbox_utilization": r["bbox_utilization"],
                    "wall_time_s": r["wall_time_s"],
                    "python_peak_bytes": r["python_peak_bytes"],
                }
                for r in runs
            ],
        })
    return {
        "bed_size_mm": list(bed_size_mm),
        "input_item_count": len(items),
        "seed": seed,
        "clearance_mm": clearance_mm,
        "results": results,
        "disclaimer": "Synthetic local measurements; not extrapolated from 2D sheet-cutting benchmarks.",
    }
