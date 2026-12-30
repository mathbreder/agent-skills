"""Replace one isolated, inclined terminal tip with a taper and rounded cap."""
from __future__ import annotations

import argparse
import json
import math

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from mesh_geometry import digest, load_stl, records, topology, valid, write_stl


def clip(data, center, axis, bounds):
    t = data["v"].astype(float)
    d = (t-center)@axis
    in_bounds = np.all((t >= bounds[0]) & (t <= bounds[1]), axis=(1, 2))
    selected = in_bounds & (d.max(axis=1) > 0)
    if not selected.any():
        raise ValueError("no selected triangles beyond cut plane")
    if np.any(np.abs(d[selected]) < 1e-9):
        raise ValueError("cut goes through vertex; move cut plane slightly")
    crossing = selected & (d.min(axis=1) < 0)
    if not crossing.any():
        raise ValueError("cut must cross tip root")
    # Reject disconnected pieces accidentally selected by the ROI.
    v, iv = np.unique(data["v"][selected].reshape(-1, 3), axis=0, return_inverse=True)
    f = iv.reshape(-1, 3)
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    g = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(v), len(v)))
    if connected_components(g, directed=False, return_labels=False) != 1:
        raise ValueError("ROI includes multiple disconnected patches")
    clipped, boundary = [], []
    for tri, dd in zip(t[crossing], d[crossing]):
        poly, hits = [], []
        for i in range(3):
            j = (i+1)%3
            if dd[i] < 0:
                poly.append(tri[i].astype(np.float32))
            if (dd[i] < 0) != (dd[j] < 0):
                x, y, dx, dy = tri[i], tri[j], dd[i], dd[j]
                if tuple(x) > tuple(y):
                    x, y, dx, dy = y, x, dy, dx
                q = np.asarray(x+dx/(dx-dy)*(y-x), dtype=np.float32)
                poly.append(q); hits.append(tuple(q))
        for i in range(1, len(poly)-1):
            clipped.append([poly[0], poly[i], poly[i+1]])
        for i in range(len(poly)):
            a, b = tuple(poly[i]), tuple(poly[(i+1)%len(poly)])
            if a in hits and b in hits:
                boundary.append((a, b)); break
        else:
            raise ValueError("could not identify cut boundary")
    nxt = dict(boundary)
    if len(nxt) != len(boundary) or not nxt:
        raise ValueError("non-simple directed boundary")
    start = next(iter(nxt)); loop = [start]; q = nxt[start]
    while q != start:
        if q not in nxt or len(loop) >= len(nxt):
            raise ValueError("open or branching cut boundary")
        loop.append(q); q = nxt[q]
    if len(loop) != len(nxt):
        raise ValueError("multiple cut loops; choose a single isolated tip")
    base = np.array(loop, dtype=np.float32)
    return data[~selected], records(clipped), base


def rebuild(data, center, axis, bounds, length, width, cap_length, preserve_z=False):
    center = np.asarray(center, dtype=float); axis = np.asarray(axis, dtype=float)
    bounds = np.asarray(bounds, dtype=float)
    if (center.shape != (3,) or axis.shape != (3,) or bounds.shape != (2, 3)
            or not np.isfinite(np.r_[center, axis, bounds.ravel()]).all()
            or np.linalg.norm(axis) == 0 or np.any(bounds[1] <= bounds[0])
            or not all(math.isfinite(x) and x > 0 for x in (length, width, cap_length))
            or cap_length >= length):
        raise ValueError("invalid cut, axis, bounds or dimensions")
    axis /= np.linalg.norm(axis)
    keep, clipped, base = clip(data, center, axis, bounds)
    ref = np.eye(3)[np.argmin(np.abs(axis))]
    u = np.cross(axis, ref); u /= np.linalg.norm(u)
    v = np.cross(axis, u)
    basis = np.array([u, v])
    uv = (base-center)@basis.T
    r = np.linalg.norm(uv, axis=1)
    r0 = np.median(r)
    if not 0 < width/2 <= r0 or r.min() < .15*r0:
        raise ValueError("target must taper from centered, non-degenerate base ring")
    # Require a star-shaped boundary about the chosen axis, ordered clockwise.
    angles = np.arctan2(uv[:, 1], uv[:, 0])
    increments = (np.roll(angles, -1)-angles+np.pi)%(2*np.pi)-np.pi
    if not np.all(increments < 1e-6) or abs(increments.sum()+2*np.pi) > .01:
        raise ValueError("cut ring not clockwise and star-shaped around axis")
    if len(base)*max(2, math.ceil(length/.09)) > 300_000:
        raise ValueError("ring budget exceeded")
    vectors = uv@basis

    def rings(axial):
        straight = axial-cap_length
        if straight <= 0:
            raise ValueError("cap is longer than replacement tip")
        out = [base]
        for s in np.linspace(0, straight, max(2, math.ceil(straight/.09)+1))[1:]:
            f = s/straight
            # Smooth taper; preserve original ring exactly at s=0.
            scale = (1-f)*(1-width/(2*r0))+width/(2*r0)
            out.append(np.asarray(center+s*axis+scale*vectors, dtype=np.float32))
        for theta in np.linspace(0, np.pi/2, 18)[1:-1]:
            s = straight+cap_length*np.sin(theta)
            scale = width/(2*r0)*np.cos(theta)
            out.append(np.asarray(center+s*axis+scale*vectors, dtype=np.float32))
        tip = np.asarray(center+axial*axis, dtype=np.float32)
        return out, tip

    if preserve_z:
        if axis[2] <= .1:
            raise ValueError("preserve-zmax requires upward-facing tip")
        target = float(data["v"][:, :, 2].max())
        if float(keep["v"][:, :, 2].max()) >= target-1e-5:
            raise ValueError("selected tip is not the sole highest feature")
        lo, hi = cap_length*1.0001, length*2
        def top(l):
            rr, p = rings(l)
            return max(max(x[:, 2].max() for x in rr), p[2])
        if not top(lo) <= target <= top(hi):
            raise ValueError("preserve-zmax not bracketed by requested length")
        for _ in range(30):
            mid = (lo+hi)/2
            if top(mid) < target:
                lo = mid
            else:
                hi = mid
        length = (lo+hi)/2
    rr, tip = rings(length)
    new = []
    for a, b in zip(rr[:-1], rr[1:]):
        for i in range(len(a)):
            j = (i+1)%len(a)
            new.extend([[a[j], a[i], b[i]], [a[j], b[i], b[j]]])
    for i in range(len(base)):
        j = (i+1)%len(base)
        new.append([rr[-1][j], rr[-1][i], tip])
    out = np.concatenate([keep, clipped, records(new)])
    before, after = topology(data), topology(out)
    if not valid(before) or not valid(after) or before["components"] != after["components"]:
        raise ValueError(f"cut/rebuild failed closed mesh gate: {before}, {after}")
    if after["signed_volume_mm3"] <= before["signed_volume_mm3"]:
        raise ValueError("replacement did not increase total volume")
    return out, {"source": before, "candidate": after, "untouched_triangles": len(keep),
                 "cut_ring_vertices": len(base), "base_median_diameter_mm": float(2*r0),
                 "tip_median_diameter_mm": width, "length_mm": length}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source"); p.add_argument("output")
    p.add_argument("--center", nargs=3, type=float, required=True, metavar=("X", "Y", "Z"))
    p.add_argument("--axis", nargs=3, type=float, required=True, metavar=("DX", "DY", "DZ"))
    p.add_argument("--bounds", nargs=6, type=float, required=True,
                   metavar=("XMIN", "YMIN", "ZMIN", "XMAX", "YMAX", "ZMAX"))
    p.add_argument("--length", type=float, required=True)
    p.add_argument("--tip-width", type=float, required=True)
    p.add_argument("--cap-length", type=float, required=True)
    p.add_argument("--preserve-zmax", action="store_true")
    args = p.parse_args()
    out, result = rebuild(load_stl(args.source), args.center, args.axis, np.array(args.bounds).reshape(2,3),
                          args.length, args.tip_width, args.cap_length, args.preserve_zmax)
    write_stl(args.output, out)
    result.update(source_sha256=digest(args.source), candidate_sha256=digest(args.output))
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
