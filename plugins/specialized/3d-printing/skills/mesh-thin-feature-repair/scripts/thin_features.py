"""Scan binary STL sections and propose localized, topology-preserving FDM thickening."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import linear_sum_assignment
from scipy.spatial import cKDTree

from mesh_geometry import Mesh, digest, load_stl, topology, update_normals, valid, write_stl


def read_plan(path):
    with Path(path).open(encoding="utf-8") as handle:
        plan = json.load(handle)
    if not isinstance(plan, dict) or not isinstance(plan.get("regions"), list) or not plan["regions"]:
        raise ValueError("plan needs nonempty regions")
    step = float(plan["step_mm"])
    if not math.isfinite(step) or step < .02 or step > 1:
        raise ValueError("step_mm must be 0.02–1")
    names = set()
    for region in plan["regions"]:
        name = region["name"]
        box = np.asarray(region["bounds_xyh_mm"], dtype=float)
        width = float(region["target_width_mm"])
        max_shift = float(region["max_shift_mm"])
        if (not isinstance(name, str) or not name or name in names or box.shape != (2, 3)
                or not np.isfinite(box).all() or np.any(box[1] <= box[0])
                or not math.isfinite(width) or not .1 <= width <= 3
                or not math.isfinite(max_shift) or not 0 < max_shift <= width):
            raise ValueError("invalid region name, bounds, target or displacement budget")
        names.add(name)
    return plan


def sample_heights(mesh, start, stop, step, offset):
    if not all(math.isfinite(i) for i in [start, stop, step, offset]) or step < .02 or step > 1:
        raise ValueError("invalid scan parameters")
    if start < 0 or stop <= start or stop > mesh.height + .001 or not 0 <= offset < step:
        raise ValueError("invalid scan interval or offset")
    h = np.arange(start + offset, stop, step)
    if len(h) > 10_000:
        raise ValueError("slice budget exceeded")
    return h


def scan(mesh, start, stop, step, offset, maximum):
    return [q for h in sample_heights(mesh, start, stop, step, offset)
            for q in mesh.sections(float(h)) if q["width"] <= maximum]


def match_tracks(mesh, plan):
    step = float(plan["step_mm"])
    tracks = []
    for region in plan["regions"]:
        lo, hi = np.asarray(region["bounds_xyh_mm"], dtype=float)
        target = float(region["target_width_mm"])
        prev = []
        for h in sample_heights(mesh, lo[2], min(hi[2], mesh.height), step, step/2):
            current = []
            for q in mesh.sections(float(h)):
                c = np.asarray(q["center"])
                if (np.all(c >= lo[:2]) and np.all(c <= hi[:2])
                        and .0007 < q["area"] <= np.prod(q["extent"])*1.005
                        and q["width"] <= target*1.22 and max(q["extent"]) <= target*2.5):
                    current.append(q)
            used, nxt = set(), []
            if prev and current:
                a = np.array([tr[-1]["center"] for tr in prev])
                b = np.array([q["center"] for q in current])
                cost = np.linalg.norm(a[:, None]-b[None, :], axis=2)
                rows, cols = linear_sum_assignment(cost)
                for i, j in zip(rows, cols):
                    if cost[i, j] < max(step*4, .65*target):
                        prev[i].append(current[j])
                        nxt.append(prev[i])
                        used.add(j)
            for j, q in enumerate(current):
                if j not in used:
                    tr = [q]
                    tracks.append((region, tr))
                    nxt.append(tr)
            prev = nxt
    return tracks


def fields(tracks):
    for region, track in tracks:
        if len(track) < 2:
            continue  # isolated terminal slices are not reliable missing-feature evidence
        target = float(region["target_width_mm"])
        h = np.array([q["h"] for q in track])
        c = np.array([q["center"] for q in track])
        width = np.array([q["width"] for q in track])
        sig = np.clip(np.array([max(q["extent"]) for q in track])*.62 + .14*target,
                      .35*target, .7*target)
        strength = np.minimum(1.9, np.maximum(0, target/np.maximum(width, .2*target)-1)*1.18)
        if strength.max() < .04:
            continue
        if len(h) > 2:
            strength = gaussian_filter1d(strength, .9, mode="nearest")
            sig = gaussian_filter1d(sig, .8, mode="nearest")
        pad = .43*target
        s0 = np.clip((c[1]-c[0])/(h[1]-h[0]), -1.3, 1.3)
        s1 = np.clip((c[-1]-c[-2])/(h[-1]-h[-2]), -1.3, 1.3)
        hh = np.r_[h[0]-pad, h, h[-1]+pad]
        cc = np.vstack([c[0]-s0*pad*.35, c, c[-1]+s1*pad*.35])
        yield (region, hh, PchipInterpolator(hh, cc, axis=0),
               PchipInterpolator(hh, np.r_[0, strength, 0]),
               PchipInterpolator(hh, np.r_[sig[0], sig, sig[-1]]))


def warp(mesh, plan):
    tracks = match_tracks(mesh, plan)
    ff = list(fields(tracks))
    v = mesh.v.astype(float).copy()
    h = v[:, 2]-mesh.zmin
    original = v.copy()
    p0 = np.column_stack((original[:, :2], h))
    # Four modest radial substeps; local compact support and no Z displacement.
    for _ in range(4):
        for region, hh, center, strength, sigma in ff:
            lo, hi = np.asarray(region["bounds_xyh_mm"], dtype=float)
            # Hard region bounds are conservative; taper to zero before the boundary.
            inside = (h > hh[0]) & (h < hh[-1])
            inside &= np.all((p0 > lo) & (p0 < hi), axis=1)
            idx = np.flatnonzero(inside)
            if not len(idx):
                continue
            hc = h[idx]
            d = v[idx, :2]-center(hc)
            r2 = np.sum(d*d, axis=1)/sigma(hc)**2
            kernel = np.exp(-r2/2)*np.maximum(0, 1-r2/6.25)**2
            dist = np.min(np.minimum(p0[idx]-lo, hi-p0[idx]), axis=1)
            fade = np.clip(dist/(.25*float(region["target_width_mm"])), 0, 1)
            fade = fade*fade*(3-2*fade)
            k = np.expm1(np.log1p(np.maximum(0, strength(hc)))/4)*kernel*fade
            v[idx, :2] += k[:, None]*d
            delta = v[idx, :2]-original[idx, :2]
            norm = np.linalg.norm(delta, axis=1)
            limit = float(region["max_shift_mm"])
            v[idx, :2] = original[idx, :2]+delta*np.minimum(1, limit/np.maximum(norm, 1e-12))[:, None]
    data = mesh.data.copy()
    data["v"] = v[mesh.f]
    changed = np.any(data["v"] != mesh.data["v"], axis=(1, 2))
    update_normals(data, changed)
    return data, len(ff)


def verify_pair(a, b, same_topology):
    x, y = topology(a), topology(b)
    report = {"source": x, "candidate": y}
    if not valid(x) or not valid(y) or x["components"] != y["components"]:
        raise ValueError(f"topology/volume gate failed: {report}")
    if same_topology:
        if len(a) != len(b):
            raise ValueError("face count changed")
        # Verify correspondence: vertex equivalence must not change across face slots.
        _, ia = np.unique(a["v"].reshape(-1, 3), axis=0, return_inverse=True)
        _, ib = np.unique(b["v"].reshape(-1, 3), axis=0, return_inverse=True)
        mapping = np.unique(np.column_stack((ia, ib)), axis=0)
        if len(mapping) != x["vertices"] or len(mapping) != y["vertices"]:
            raise ValueError("vertex correspondence changed")
        d = b["v"].astype(float)-a["v"]
        report.update(changed_triangles=int(np.count_nonzero(np.any(d != 0, axis=(1, 2)))),
                      maximum_shift_mm=float(np.linalg.norm(d, axis=2).max()),
                      z_unchanged=bool(np.array_equal(a["v"][:, :, 2], b["v"][:, :, 2])))
    return report


def backoff(source, candidate, collision_report, inner, outer):
    """Revert towards original near new intersections. Recheck BVH after every attempt."""
    if not 0 <= inner < outer or not math.isfinite(outer):
        raise ValueError("require 0 <= inner < outer")
    verify_pair(source, candidate, True)
    ids = np.asarray(collision_report["candidate_face_indices"])
    if ids.ndim != 1 or not len(ids) or ids.dtype.kind not in "iu" or ids.min() < 0 or ids.max() >= len(candidate):
        raise ValueError("invalid collision face indices")
    v, index, inv = np.unique(source["v"].reshape(-1, 3), axis=0, return_index=True, return_inverse=True)
    cv = candidate["v"].reshape(-1, 3)[index].astype(float)
    near = source["v"][ids].reshape(-1, 3)
    dist = cKDTree(near).query(v, k=1)[0]
    w = np.clip((dist-inner)/(outer-inner), 0, 1)
    w = w*w*(3-2*w)
    vv = v.astype(float)+w[:, None]*(cv-v)
    data = source.copy()
    data["v"] = vv[inv.reshape(-1, 3)]
    update_normals(data, np.any(source["v"] != data["v"], axis=(1, 2)))
    return data


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("scan")
    s.add_argument("source"); s.add_argument("--start", type=float, default=0)
    s.add_argument("--stop", type=float); s.add_argument("--step", type=float, required=True)
    s.add_argument("--offset", type=float); s.add_argument("--max-width", type=float, required=True)
    s = sub.add_parser("reinforce")
    s.add_argument("source"); s.add_argument("plan"); s.add_argument("output")
    s = sub.add_parser("verify")
    s.add_argument("source"); s.add_argument("candidate"); s.add_argument("--same-topology", action="store_true")
    s = sub.add_parser("backoff")
    s.add_argument("source"); s.add_argument("candidate"); s.add_argument("collision_report"); s.add_argument("output")
    s.add_argument("--inner", type=float, required=True); s.add_argument("--outer", type=float, required=True)
    args = p.parse_args()
    src = load_stl(args.source)
    if args.command == "scan":
        m = Mesh(src)
        result = {"source_sha256": digest(args.source), "z_origin_mm": m.zmin,
                  "height_mm": m.height, "sections": scan(m, args.start, args.stop or m.height,
                  args.step, args.offset if args.offset is not None else args.step/2, args.max_width)}
    elif args.command == "reinforce":
        data, n = warp(Mesh(src), read_plan(args.plan))
        result = verify_pair(src, data, True)
        if not result["changed_triangles"] or not result["z_unchanged"]:
            raise ValueError("no effective local change or Z changed")
        write_stl(args.output, data)
        result.update(tracks=n, candidate_sha256=digest(args.output), source_sha256=digest(args.source))
    elif args.command == "verify":
        result = verify_pair(src, load_stl(args.candidate), args.same_topology)
        result.update(source_sha256=digest(args.source), candidate_sha256=digest(args.candidate))
    else:
        with Path(args.collision_report).open(encoding="utf-8") as handle:
            report = json.load(handle)
        if (report["source_sha256"] != digest(args.source) or
                report["candidate_sha256"] != digest(args.candidate) or report["mode"] != "same-topology"):
            raise ValueError("collision report is stale or not for a same-topology candidate")
        data = backoff(src, load_stl(args.candidate), report, args.inner, args.outer)
        result = verify_pair(src, data, True)
        write_stl(args.output, data)
        result.update(source_sha256=digest(args.source), candidate_sha256=digest(args.output))
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
