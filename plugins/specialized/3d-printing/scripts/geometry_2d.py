"""Exact & conservative 2D geometry helpers for full transformed XY footprints (stdlib only).

All coordinates are in millimetres. Operates on the FULL transformed 3D triangle mesh
projected onto the XY plane (NOT just the first layer), so overhanging features and
covered cavities are accurately represented as solid occupancy.
"""
from __future__ import annotations

import math
from typing import Iterable, Sequence

Point2D = tuple[float, float]
Tri2D = tuple[Point2D, Point2D, Point2D]
BBox2D = tuple[float, float, float, float]  # (min_x, min_y, max_x, max_y)

EPS = 1e-9


def aabb_2d(points: Sequence[Point2D]) -> BBox2D:
    if not points:
        raise ValueError("cannot compute bbox of empty point set")
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return (min(xs), min(ys), max(xs), max(ys))


def bbox_overlaps(a: BBox2D, b: BBox2D, margin: float = 0.0) -> bool:
    return not (
        a[2] + margin < b[0] - EPS
        or b[2] + margin < a[0] - EPS
        or a[3] + margin < b[1] - EPS
        or b[3] + margin < a[1] - EPS
    )


def bbox_strict_overlaps(a: BBox2D, b: BBox2D) -> bool:
    return not (
        a[2] <= b[0] + EPS
        or b[2] <= a[0] + EPS
        or a[3] <= b[1] + EPS
        or b[3] <= a[1] + EPS
    )


def _orient(a: Point2D, b: Point2D, c: Point2D) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on_segment(a: Point2D, b: Point2D, p: Point2D, tol: float = EPS) -> bool:
    return (
        min(a[0], b[0]) - tol <= p[0] <= max(a[0], b[0]) + tol
        and min(a[1], b[1]) - tol <= p[1] <= max(a[1], b[1]) + tol
        and abs(_orient(a, b, p)) <= tol * (math.hypot(b[0] - a[0], b[1] - a[1]) + 1.0)
    )


def segments_intersect(a: Point2D, b: Point2D, c: Point2D, d: Point2D) -> bool:
    """Closed segment-segment intersection test (includes touching & collinear overlap)."""
    o1 = _orient(a, b, c)
    o2 = _orient(a, b, d)
    o3 = _orient(c, d, a)
    o4 = _orient(c, d, b)
    if (o1 > EPS and o2 < -EPS or o1 < -EPS and o2 > EPS) and (o3 > EPS and o4 < -EPS or o3 < -EPS and o4 > EPS):
        return True
    if _on_segment(a, b, c) or _on_segment(a, b, d) or _on_segment(c, d, a) or _on_segment(c, d, b):
        return True
    return False


def point_segment_distance(p: Point2D, a: Point2D, b: Point2D) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    len_sq = dx * dx + dy * dy
    if len_sq <= EPS * EPS:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / len_sq))
    proj_x = a[0] + t * dx
    proj_y = a[1] + t * dy
    return math.hypot(p[0] - proj_x, p[1] - proj_y)


def segment_distance(a: Point2D, b: Point2D, c: Point2D, d: Point2D) -> float:
    if segments_intersect(a, b, c, d):
        return 0.0
    return min(
        point_segment_distance(a, c, d),
        point_segment_distance(b, c, d),
        point_segment_distance(c, a, b),
        point_segment_distance(d, a, b),
    )


def point_in_triangle(p: Point2D, tri: Tri2D, tol: float = EPS) -> bool:
    a, b, c = tri
    o1 = _orient(a, b, p)
    o2 = _orient(b, c, p)
    o3 = _orient(c, a, p)
    if abs(_orient(a, b, c)) <= tol:
        return _on_segment(a, b, p, tol) or _on_segment(b, c, p, tol) or _on_segment(c, a, p, tol)
    has_neg = (o1 < -tol) or (o2 < -tol) or (o3 < -tol)
    has_pos = (o1 > tol) or (o2 > tol) or (o3 > tol)
    return not (has_neg and has_pos)


def triangle_area(tri: Tri2D) -> float:
    return 0.5 * abs(_orient(tri[0], tri[1], tri[2]))


def polygon_signed_area(poly: Sequence[Point2D]) -> float:
    n = len(poly)
    if n < 3:
        return 0.0
    total = 0.0
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        total += x1 * y2 - x2 * y1
    return 0.5 * total


def point_in_polygon(p: Point2D, poly: Sequence[Point2D], *, include_boundary: bool = True) -> bool:
    """Ray-casting point-in-polygon supporting arbitrary concave polygons."""
    n = len(poly)
    if n < 3:
        return False
    px, py = p
    inside = False
    for i in range(n):
        a = poly[i]
        b = poly[(i + 1) % n]
        if _on_segment(a, b, p):
            return include_boundary
        if (a[1] > py) != (b[1] > py):
            x_int = a[0] + (py - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if px < x_int:
                inside = not inside
    return inside


def triangles_intersect_2d(t1: Tri2D, t2: Tri2D) -> bool:
    """Exact 2D triangle-triangle intersection (handles touching and full containment)."""
    e1 = ((t1[0], t1[1]), (t1[1], t1[2]), (t1[2], t1[0]))
    e2 = ((t2[0], t2[1]), (t2[1], t2[2]), (t2[2], t2[0]))
    for a, b in e1:
        for c, d in e2:
            if segments_intersect(a, b, c, d):
                return True
    if point_in_triangle(t1[0], t2) or point_in_triangle(t2[0], t1):
        return True
    return False


def triangle_distance_2d(t1: Tri2D, t2: Tri2D) -> float:
    """Exact minimum Euclidean distance between two 2D triangles (0.0 if intersecting/touching)."""
    if triangles_intersect_2d(t1, t2):
        return 0.0
    e1 = ((t1[0], t1[1]), (t1[1], t1[2]), (t1[2], t1[0]))
    e2 = ((t2[0], t2[1]), (t2[1], t2[2]), (t2[2], t2[0]))
    best = math.inf
    for a, b in e1:
        for c, d in e2:
            dist = segment_distance(a, b, c, d)
            if dist < best:
                best = dist
    return best


def convex_hull(points: Iterable[Point2D]) -> list[Point2D]:
    """Andrew's monotone chain 2D convex hull."""
    pts = sorted(set((float(p[0]), float(p[1])) for p in points))
    if len(pts) <= 2:
        return pts
    lower: list[Point2D] = []
    for p in pts:
        while len(lower) >= 2 and _orient(lower[-2], lower[-1], p) <= EPS:
            lower.pop()
        lower.append(p)
    upper: list[Point2D] = []
    for p in reversed(pts):
        while len(upper) >= 2 and _orient(upper[-2], upper[-1], p) <= EPS:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def project_mesh_xy_triangles(
    vertices_3d: Sequence[tuple[float, float, float]],
    faces: Sequence[tuple[int, int, int]],
    *,
    min_area: float = 1e-10,
) -> list[Tri2D]:
    """Project ALL 3D mesh triangles onto XY (full silhouette including overhangs/roofs)."""
    result: list[Tri2D] = []
    for v1, v2, v3 in faces:
        a = (vertices_3d[v1][0], vertices_3d[v1][1])
        b = (vertices_3d[v2][0], vertices_3d[v2][1])
        c = (vertices_3d[v3][0], vertices_3d[v3][1])
        tri = (a, b, c)
        if triangle_area(tri) > min_area:
            result.append(tri)
    return result


def shape_bbox(tris: Sequence[Tri2D]) -> BBox2D:
    if not tris:
        raise ValueError("empty 2D triangle set")
    xs = [p[0] for tri in tris for p in tri]
    ys = [p[1] for tri in tris for p in tri]
    return (min(xs), min(ys), max(xs), max(ys))


def shapes_intersect(tris_a: Sequence[Tri2D], tris_b: Sequence[Tri2D]) -> bool:
    """Exact broad+narrow phase intersection check between two full XY triangle projections."""
    if not tris_a or not tris_b:
        return False
    if not bbox_overlaps(shape_bbox(tris_a), shape_bbox(tris_b)):
        return False
    boxes_a = [aabb_2d(t) for t in tris_a]
    boxes_b = [aabb_2d(t) for t in tris_b]
    for ta, ba in zip(tris_a, boxes_a):
        for tb, bb in zip(tris_b, boxes_b):
            if bbox_overlaps(ba, bb) and triangles_intersect_2d(ta, tb):
                return True
    return False


def shapes_min_distance(tris_a: Sequence[Tri2D], tris_b: Sequence[Tri2D]) -> float:
    """Exact minimum Euclidean distance between two XY triangle sets (0.0 if intersecting/touching)."""
    if not tris_a or not tris_b:
        return math.inf
    boxes_a = [aabb_2d(t) for t in tris_a]
    boxes_b = [aabb_2d(t) for t in tris_b]
    best = math.inf
    for ta, ba in zip(tris_a, boxes_a):
        for tb, bb in zip(tris_b, boxes_b):
            # Lower bound between two axis-aligned boxes
            dx = max(0.0, bb[0] - ba[2], ba[0] - bb[2])
            dy = max(0.0, bb[1] - ba[3], ba[1] - bb[3])
            if math.hypot(dx, dy) >= best - EPS:
                continue
            d = triangle_distance_2d(ta, tb)
            if d == 0.0:
                return 0.0
            if d < best:
                best = d
    return best


def shapes_within_clearance(
    tris_a: Sequence[Tri2D],
    tris_b: Sequence[Tri2D],
    required_clearance_mm: float,
) -> tuple[bool, float]:
    """Return (has_violation, actual_distance_mm).

    A violation occurs when shapes intersect, touch (distance == 0), or
    distance < required_clearance_mm - EPS.
    """
    if required_clearance_mm < 0.0 or not math.isfinite(required_clearance_mm):
        raise ValueError("required_clearance_mm must be finite and non-negative")
    if not tris_a or not tris_b:
        return (False, math.inf)
    ba = shape_bbox(tris_a)
    bb = shape_bbox(tris_b)
    if not bbox_overlaps(ba, bb, margin=required_clearance_mm):
        dx = max(0.0, bb[0] - ba[2], ba[0] - bb[2])
        dy = max(0.0, bb[1] - ba[3], ba[1] - bb[3])
        return (False, math.hypot(dx, dy))
    dist = shapes_min_distance(tris_a, tris_b)
    if required_clearance_mm == 0.0:
        return (dist <= EPS, dist)
    return (dist < required_clearance_mm - EPS, dist)


def point_in_shape(p: Point2D, tris: Sequence[Tri2D]) -> bool:
    for tri in tris:
        b = aabb_2d(tri)
        if b[0] - EPS <= p[0] <= b[2] + EPS and b[1] - EPS <= p[1] <= b[3] + EPS:
            if point_in_triangle(p, tri):
                return True
    return False


def polygon_to_triangles(poly: Sequence[Point2D]) -> list[Tri2D]:
    """Ear-clipping triangulation of a simple (convex or concave) polygon."""
    pts = list(poly)
    if len(pts) < 3:
        raise ValueError("polygon requires at least 3 vertices")
    if polygon_signed_area(pts) < 0:
        pts.reverse()
    tris: list[Tri2D] = []
    remaining = list(pts)
    guard = 0
    while len(remaining) > 3:
        guard += 1
        if guard > len(pts) * len(pts) + 10:
            raise ValueError("polygon triangulation failed (possibly self-intersecting)")
        ear_found = False
        n = len(remaining)
        for i in range(n):
            prev_p = remaining[(i - 1) % n]
            curr_p = remaining[i]
            next_p = remaining[(i + 1) % n]
            if _orient(prev_p, curr_p, next_p) <= EPS:
                continue
            cand = (prev_p, curr_p, next_p)
            if any(
                j not in ((i - 1) % n, i, (i + 1) % n) and point_in_triangle(remaining[j], cand)
                for j in range(n)
            ):
                continue
            tris.append(cand)
            remaining.pop(i)
            ear_found = True
            break
        if not ear_found:
            raise ValueError("polygon triangulation could not find a valid ear")
    tris.append((remaining[0], remaining[1], remaining[2]))
    return tris


def polygon_contains_shape(
    container_poly: Sequence[Point2D],
    tris: Sequence[Tri2D],
    *,
    margin_mm: float = 0.0,
) -> bool:
    """Return True iff every triangle vertex lies inside container_poly and no edge crosses/violates margin."""
    if not tris:
        return True
    edges_c = [(container_poly[i], container_poly[(i + 1) % len(container_poly)]) for i in range(len(container_poly))]
    for tri in tris:
        for v in tri:
            if not point_in_polygon(v, container_poly, include_boundary=(margin_mm == 0.0)):
                return False
            if margin_mm > 0.0:
                if min(point_segment_distance(v, ea, eb) for ea, eb in edges_c) < margin_mm - EPS:
                    return False
        for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
            for ea, eb in edges_c:
                if margin_mm > 0.0:
                    if segment_distance(a, b, ea, eb) < margin_mm - EPS:
                        return False
                else:
                    # Allow touching boundary when margin_mm == 0, disallow crossing outside
                    if segments_intersect(a, b, ea, eb):
                        mx, my = (a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5
                        if not point_in_polygon((mx, my), container_poly, include_boundary=True):
                            return False
    return True


def conservative_rasterize(
    tris: Sequence[Tri2D],
    origin_xy: Point2D,
    width_mm: float,
    depth_mm: float,
    cell_size_mm: float,
) -> tuple[set[tuple[int, int]], float]:
    """Conservatively rasterize a 2D triangle set onto a grid.

    Marks EVERY cell whose square overlaps any triangle (never misses geometry).
    Returns (occupied_cells, error_bound_mm) where error_bound_mm = cell_size * sqrt(2).
    """
    if cell_size_mm <= 0.0 or not math.isfinite(cell_size_mm):
        raise ValueError("cell_size_mm must be positive and finite")
    cols = max(1, int(math.ceil(width_mm / cell_size_mm)))
    rows = max(1, int(math.ceil(depth_mm / cell_size_mm)))
    ox, oy = origin_xy
    occupied: set[tuple[int, int]] = set()
    for tri in tris:
        b = aabb_2d(tri)
        c0 = max(0, int(math.floor((b[0] - ox) / cell_size_mm)))
        c1 = min(cols - 1, int(math.floor((b[2] - ox) / cell_size_mm)))
        r0 = max(0, int(math.floor((b[1] - oy) / cell_size_mm)))
        r1 = min(rows - 1, int(math.floor((b[3] - oy) / cell_size_mm)))
        for r in range(r0, r1 + 1):
            y0 = oy + r * cell_size_mm
            y1 = y0 + cell_size_mm
            for c in range(c0, c1 + 1):
                x0 = ox + c * cell_size_mm
                x1 = x0 + cell_size_mm
                cell_tris = (
                    ((x0, y0), (x1, y0), (x1, y1)),
                    ((x0, y0), (x1, y1), (x0, y1)),
                )
                if triangles_intersect_2d(tri, cell_tris[0]) or triangles_intersect_2d(tri, cell_tris[1]):
                    occupied.add((c, r))
    return occupied, cell_size_mm * math.sqrt(2.0)


def conservative_bbox_expand(box: BBox2D, margin_mm: float) -> BBox2D:
    if margin_mm < 0.0 or not math.isfinite(margin_mm):
        raise ValueError("margin_mm must be finite and non-negative")
    return (box[0] - margin_mm, box[1] - margin_mm, box[2] + margin_mm, box[3] + margin_mm)


def conservative_outward_offset_polygon(poly: Sequence[Point2D], offset_mm: float) -> list[Point2D]:
    """Conservative outward offset of a polygon by outward vertex normal push (superset)."""
    if offset_mm <= 0.0:
        return list(poly)
    pts = list(poly)
    n = len(pts)
    if n < 3:
        raise ValueError("polygon requires at least 3 vertices")
    ccw = polygon_signed_area(pts) >= 0.0
    out: list[Point2D] = []
    for i in range(n):
        p_prev = pts[(i - 1) % n]
        p_curr = pts[i]
        p_next = pts[(i + 1) % n]
        d1 = (p_curr[0] - p_prev[0], p_curr[1] - p_prev[1])
        d2 = (p_next[0] - p_curr[0], p_next[1] - p_curr[1])
        l1 = math.hypot(*d1) or 1.0
        l2 = math.hypot(*d2) or 1.0
        n1 = (d1[1] / l1, -d1[0] / l1) if ccw else (-d1[1] / l1, d1[0] / l1)
        n2 = (d2[1] / l2, -d2[0] / l2) if ccw else (-d2[1] / l2, d2[0] / l2)
        bx, by = n1[0] + n2[0], n1[1] + n2[1]
        bl = math.hypot(bx, by)
        if bl < EPS:
            nx, ny = n1
            scale = offset_mm
        else:
            nx, ny = bx / bl, by / bl
            dot = max(0.25, nx * n1[0] + ny * n1[1])
            scale = offset_mm / dot
        out.append((p_curr[0] + nx * scale, p_curr[1] + ny * scale))
    return out


def transform_points_2d(
    points: Sequence[Point2D],
    tx: float,
    ty: float,
    rotation_deg: float = 0.0,
) -> list[Point2D]:
    rad = math.radians(rotation_deg)
    c, s = math.cos(rad), math.sin(rad)
    return [(p[0] * c - p[1] * s + tx, p[0] * s + p[1] * c + ty) for p in points]


def transform_triangles_2d(
    tris: Sequence[Tri2D],
    tx: float,
    ty: float,
    rotation_deg: float = 0.0,
) -> list[Tri2D]:
    rad = math.radians(rotation_deg)
    c, s = math.cos(rad), math.sin(rad)
    out: list[Tri2D] = []
    for a, b, d in tris:
        out.append((
            (a[0] * c - a[1] * s + tx, a[0] * s + a[1] * c + ty),
            (b[0] * c - b[1] * s + tx, b[0] * s + b[1] * c + ty),
            (d[0] * c - d[1] * s + tx, d[0] * s + d[1] * c + ty),
        ))
    return out
