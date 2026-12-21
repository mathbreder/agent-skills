"""Version-specific OrcaSlicer/Bambu PartPlate grid layout and printer geometry parser.

Source contract: OrcaSlicer commit 77e5424215e16acd2ddee605e65001cd0a8078bf
  - src/slic3r/GUI/PartPlate.hpp L62 (MAX_PLATE_COUNT = 36), L64-76 (compute_colum_count)
  - src/slic3r/GUI/PartPlate.cpp L133 (LOGICAL_PART_PLATE_GAP = 1.0 / 5.0)
  - src/slic3r/GUI/PartPlate.cpp L6027-6076 (compute_origin, compute_shape_position)
  - src/slic3r/GUI/PartPlate.cpp L7064-7078 (plate_stride_x, plate_stride_y)

All coordinates are in millimetres. Fails closed on nonfinite, negative, or degenerate inputs.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

MAX_PLATE_COUNT = 36
DEFAULT_GAP_RATIO = 0.2  # LOGICAL_PART_PLATE_GAP = 1.0 / 5.0


def _finite(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


def _positive(value: Any, name: str) -> float:
    result = _finite(value, name)
    if result <= 0.0:
        raise ValueError(f"{name} must be positive")
    return result


def _nonnegative(value: Any, name: str) -> float:
    result = _finite(value, name)
    if result < 0.0:
        raise ValueError(f"{name} must be non-negative")
    return result


def compute_column_count(plate_count: int) -> int:
    """Return grid column count matching PartPlate.hpp compute_colum_count(int)."""
    if isinstance(plate_count, bool) or not isinstance(plate_count, int):
        raise ValueError("plate_count must be an integer")
    if plate_count < 1:
        raise ValueError("plate_count must be >= 1")
    if plate_count > MAX_PLATE_COUNT:
        raise ValueError(f"plate_count {plate_count} exceeds MAX_PLATE_COUNT ({MAX_PLATE_COUNT})")
    root = math.sqrt(float(plate_count))
    rounded = round(root)
    return int(rounded + 1 if root > rounded else rounded)


def compute_plate_stride(width: float, depth: float, gap_ratio: float = DEFAULT_GAP_RATIO) -> tuple[float, float]:
    """Return (stride_x, stride_y) matching PartPlateList::plate_stride_x/y()."""
    w = _positive(width, "width")
    d = _positive(depth, "depth")
    g = _nonnegative(gap_ratio, "gap_ratio")
    sx = w * (1.0 + g)
    sy = d * (1.0 + g)
    if not (math.isfinite(sx) and math.isfinite(sy)):
        raise ValueError("plate stride overflow")
    return sx, sy


def plate_origin(
    plate_index_0: int,
    plate_count: int,
    width: float,
    depth: float,
    gap_ratio: float = DEFAULT_GAP_RATIO,
    *,
    base_origin: tuple[float, float] = (0.0, 0.0),
) -> tuple[float, float, float]:
    """Return (origin_x, origin_y, 0.0) for a 0-based plate index in an n-plate grid."""
    if isinstance(plate_index_0, bool) or not isinstance(plate_index_0, int):
        raise ValueError("plate_index_0 must be an integer")
    cols = compute_column_count(plate_count)
    if not 0 <= plate_index_0 < plate_count:
        raise ValueError(f"plate_index_0 {plate_index_0} out of range [0, {plate_count - 1}]")
    if len(base_origin) != 2:
        raise ValueError("base_origin must be a 2-tuple (x, y)")
    bx = _finite(base_origin[0], "base_origin[0]")
    by = _finite(base_origin[1], "base_origin[1]")
    sx, sy = compute_plate_stride(width, depth, gap_ratio)
    row = plate_index_0 // cols
    col = plate_index_0 % cols
    ox = bx + col * sx
    oy = by - row * sy
    if not (math.isfinite(ox) and math.isfinite(oy)):
        raise ValueError("plate origin overflow")
    return (ox, oy, 0.0)


def plate_world_box(
    plate_index_0: int,
    plate_count: int,
    width: float,
    depth: float,
    height: float,
    gap_ratio: float = DEFAULT_GAP_RATIO,
    *,
    base_origin: tuple[float, float] = (0.0, 0.0),
) -> tuple[list[float], list[float]]:
    """Return [[min_x, min_y, 0.0], [max_x, max_y, height]] in global world coordinates."""
    w = _positive(width, "width")
    d = _positive(depth, "depth")
    h = _positive(height, "height")
    ox, oy, oz = plate_origin(
        plate_index_0, plate_count, w, d, gap_ratio, base_origin=base_origin
    )
    hi = [ox + w, oy + d, oz + h]
    if not all(math.isfinite(v) for v in hi):
        raise ValueError("plate world box overflow")
    return ([ox, oy, oz], hi)


def local_to_global(
    local_xyz: tuple[float, float, float],
    plate_index_0: int,
    plate_count: int,
    width: float,
    depth: float,
    gap_ratio: float = DEFAULT_GAP_RATIO,
    *,
    base_origin: tuple[float, float] = (0.0, 0.0),
) -> tuple[float, float, float]:
    """Convert plate-local coordinates (mm) to global 3MF build coordinates (mm)."""
    if len(local_xyz) != 3:
        raise ValueError("local_xyz must have 3 coordinates")
    lx, ly, lz = (_finite(v, "local_xyz") for v in local_xyz)
    ox, oy, oz = plate_origin(
        plate_index_0, plate_count, width, depth, gap_ratio, base_origin=base_origin
    )
    out = (ox + lx, oy + ly, oz + lz)
    if not all(math.isfinite(v) for v in out):
        raise ValueError("coordinate conversion overflow")
    return out


def global_to_local(
    global_xyz: tuple[float, float, float],
    plate_index_0: int,
    plate_count: int,
    width: float,
    depth: float,
    gap_ratio: float = DEFAULT_GAP_RATIO,
    *,
    base_origin: tuple[float, float] = (0.0, 0.0),
) -> tuple[float, float, float]:
    """Convert global 3MF build coordinates (mm) to plate-local coordinates (mm)."""
    if len(global_xyz) != 3:
        raise ValueError("global_xyz must have 3 coordinates")
    gx, gy, gz = (_finite(v, "global_xyz") for v in global_xyz)
    ox, oy, oz = plate_origin(
        plate_index_0, plate_count, width, depth, gap_ratio, base_origin=base_origin
    )
    out = (gx - ox, gy - oy, gz - oz)
    if not all(math.isfinite(v) for v in out):
        raise ValueError("coordinate conversion overflow")
    return out


def resolve_plate_for_point(
    x: float,
    y: float,
    plate_count: int,
    width: float,
    depth: float,
    gap_ratio: float = DEFAULT_GAP_RATIO,
    *,
    base_origin: tuple[float, float] = (0.0, 0.0),
    tolerance_mm: float = 1e-6,
) -> int | None:
    """Return 0-based plate index containing (x, y) within tolerance, or None if in gap/outside."""
    px = _finite(x, "x")
    py = _finite(y, "y")
    tol = _nonnegative(tolerance_mm, "tolerance_mm")
    w = _positive(width, "width")
    d = _positive(depth, "depth")
    compute_column_count(plate_count)
    if len(base_origin) != 2:
        raise ValueError("base_origin must be a 2-tuple (x, y)")
    _finite(base_origin[0], "base_origin[0]")
    _finite(base_origin[1], "base_origin[1]")
    for idx in range(plate_count):
        ox, oy, _ = plate_origin(idx, plate_count, w, d, gap_ratio, base_origin=base_origin)
        hi_x = ox + w + tol
        hi_y = oy + d + tol
        lo_x = ox - tol
        lo_y = oy - tol
        if not all(math.isfinite(v) for v in (lo_x, lo_y, hi_x, hi_y)):
            raise ValueError("plate bounds overflow")
        if lo_x <= px <= hi_x and lo_y <= py <= hi_y:
            return idx
    return None


def _parse_point_list(raw: Any, name: str) -> list[tuple[float, float]]:
    """Parse Orca/Bambu point lists (['0x0', '220x0', ...] or [[0, 0], ...])."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError(f"{name} must be a list of points")
    points: list[tuple[float, float]] = []
    for entry in raw:
        if isinstance(entry, str):
            text = entry.strip()
            if not text:
                continue
            parts = text.split("x") if "x" in text else text.split(",")
            if len(parts) != 2:
                raise ValueError(f"invalid point string in {name}: {entry!r}")
            try:
                px, py = float(parts[0].strip()), float(parts[1].strip())
            except ValueError as exc:
                raise ValueError(f"invalid point coordinate in {name}: {entry!r}") from exc
        elif isinstance(entry, (list, tuple)) and len(entry) == 2:
            px = _finite(entry[0], f"{name}.x")
            py = _finite(entry[1], f"{name}.y")
        else:
            raise ValueError(f"unsupported point entry in {name}: {entry!r}")
        if not (math.isfinite(px) and math.isfinite(py)):
            raise ValueError(f"non-finite point in {name}")
        points.append((px, py))
    return points


def _parse_exclude_polygons(raw: Any) -> list[list[tuple[float, float]]]:
    """Parse bed_exclude_area as one polygon or a list of polygons."""
    if raw is None or raw == [] or raw == [""]:
        return []
    if not isinstance(raw, list):
        raise ValueError("bed_exclude_area must be a list")
    if isinstance(raw[0], str) or (
        isinstance(raw[0], (list, tuple)) and len(raw[0]) == 2 and isinstance(raw[0][0], (int, float))
    ):
        poly = _parse_point_list(raw, "bed_exclude_area")
        if len(poly) == 0:
            return []
        if len(poly) < 3:
            raise ValueError("bed_exclude_area polygon requires at least 3 points")
        return [poly]
    polygons: list[list[tuple[float, float]]] = []
    for entry in raw:
        poly = _parse_point_list(entry, "bed_exclude_area[]")
        if poly:
            if len(poly) < 3:
                raise ValueError("bed_exclude_area polygon requires at least 3 points")
            polygons.append(poly)
    return polygons


def _optional_positive_setting(profile: dict[str, Any], key: str) -> float | None:
    if key not in profile or profile[key] in (None, ""):
        return None
    raw = profile[key]
    if isinstance(raw, list):
        if not raw:
            return None
        raw = raw[0]
    try:
        value = float(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"invalid numeric profile setting {key}: {raw!r}") from exc
    if not math.isfinite(value) or value < 0.0:
        raise ValueError(f"profile setting {key} must be finite and non-negative")
    return value


def parse_printer_geometry(profile: dict[str, Any]) -> dict[str, Any]:
    """Extract printable bed polygon, dimensions, exclusions, height, and gantry clearance.

    Coordinate contract:
      - ``base_origin`` is ``(min_x, min_y)`` of the raw profile ``printable_area``.
      - ``bed_polygon`` and ``exclude_polygons`` are ALWAYS normalized to the plate-local
        frame ``(x - min_x, y - min_y)`` spanning ``[0..width_mm] x [0..depth_mm]``, so
        consumers adding ``origin`` once never double-translate shifted profiles.
      - ``raw_bed_polygon`` and ``raw_exclude_polygons`` preserve the original profile values.
    """
    if not isinstance(profile, dict):
        raise ValueError("printer profile must be a JSON object")
    printable_area = _parse_point_list(profile.get("printable_area"), "printable_area")
    if len(printable_area) < 3:
        raise ValueError("printable_area must define a polygon with at least 3 vertices")
    xs = [p[0] for p in printable_area]
    ys = [p[1] for p in printable_area]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    width = max_x - min_x
    depth = max_y - min_y
    if not (math.isfinite(width) and math.isfinite(depth) and width > 0.0 and depth > 0.0):
        raise ValueError("printable_area must have positive width and depth")
    height_raw = profile.get("printable_height")
    if height_raw is None or height_raw == "":
        raise ValueError("printable_height is required")
    if isinstance(height_raw, list):
        height_raw = height_raw[0]
    try:
        height = float(height_raw)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"invalid printable_height: {height_raw!r}") from exc
    height = _positive(height, "printable_height")

    # Normalize bed polygon and all exclusion polygons to local origin (min_x, min_y)
    raw_exclude_polygons = _parse_exclude_polygons(profile.get("bed_exclude_area"))
    local_bed_polygon = [(px - min_x, py - min_y) for px, py in printable_area]
    if not all(math.isfinite(x) and math.isfinite(y) for x, y in local_bed_polygon):
        raise ValueError("normalized bed_polygon overflow")
    local_exclude_polygons: list[list[tuple[float, float]]] = []
    for poly in raw_exclude_polygons:
        norm_poly = [(px - min_x, py - min_y) for px, py in poly]
        if not all(math.isfinite(x) and math.isfinite(y) for x, y in norm_poly):
            raise ValueError("normalized exclude_polygons overflow")
        local_exclude_polygons.append(norm_poly)

    return {
        "coordinate_frame": "local_normalized",
        "base_origin": (min_x, min_y),
        "width_mm": width,
        "depth_mm": depth,
        "height_mm": height,
        "bed_polygon": local_bed_polygon,
        "exclude_polygons": local_exclude_polygons,
        "raw_bed_polygon": printable_area,
        "raw_exclude_polygons": raw_exclude_polygons,
        "is_rectangular": len(printable_area) == 4
        and {round(p[0], 6) for p in printable_area} == {round(min_x, 6), round(max_x, 6)}
        and {round(p[1], 6) for p in printable_area} == {round(min_y, 6), round(max_y, 6)},
        "extruder_clearance_radius_mm": _optional_positive_setting(profile, "extruder_clearance_radius"),
        "extruder_clearance_height_to_rod_mm": _optional_positive_setting(
            profile, "extruder_clearance_height_to_rod"
        ),
        "extruder_clearance_height_to_lid_mm": _optional_positive_setting(
            profile, "extruder_clearance_height_to_lid"
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plates", required=True, type=int, help="Total number of plates (>= 1)")
    parser.add_argument("--width", required=True, type=float, help="Plate width in mm")
    parser.add_argument("--depth", required=True, type=float, help="Plate depth in mm")
    parser.add_argument("--height", type=float, default=250.0, help="Printable height in mm")
    parser.add_argument("--gap-ratio", type=float, default=DEFAULT_GAP_RATIO)
    parser.add_argument("--origin", nargs=2, type=float, default=(0.0, 0.0), metavar=("X", "Y"))
    args = parser.parse_args(argv)
    try:
        cols = compute_column_count(args.plates)
        sx, sy = compute_plate_stride(args.width, args.depth, args.gap_ratio)
        plates = []
        for idx in range(args.plates):
            ox, oy, oz = plate_origin(
                idx, args.plates, args.width, args.depth, args.gap_ratio, base_origin=tuple(args.origin)
            )
            plates.append({
                "index": idx,
                "plater_id": idx + 1,
                "row": idx // cols,
                "col": idx % cols,
                "origin": [ox, oy, oz],
                "world_box": plate_world_box(
                    idx,
                    args.plates,
                    args.width,
                    args.depth,
                    args.height,
                    args.gap_ratio,
                    base_origin=tuple(args.origin),
                ),
            })
        print(json.dumps({
            "cols": cols,
            "stride_mm": [sx, sy],
            "gap_ratio": args.gap_ratio,
            "plates": plates,
        }, indent=2))
        return 0
    except ValueError as exc:
        print(f"PartPlate grid error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
