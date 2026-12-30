"""Run with Blender's Python: compare nonadjacent triangle intersections near edits.

This is a local BVH diagnostic, not an exact geometric proof or a slicer test.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from mathutils.bvhtree import BVHTree

# Blender distributions may lack SciPy, so this script intentionally imports only NumPy.
import hashlib
import struct

DTYPE = np.dtype([("normal", "<f4", (3,)), ("v", "<f4", (3, 3)), ("attr", "<u2")])


def load(path):
    with open(path, "rb") as f:
        header = f.read(84)
        if len(header) != 84:
            raise ValueError("invalid STL")
        n = struct.unpack("<I", header[80:])[0]
        if not 0 < n <= 3_000_000 or Path(path).stat().st_size != 84+50*n:
            raise ValueError("invalid binary STL size")
        t = np.fromfile(f, dtype=DTYPE, count=n)["v"]
    if not np.isfinite(t).all():
        raise ValueError("nonfinite mesh")
    return t


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()


def keys(t):
    return np.ascontiguousarray(t).reshape(-1, 9).view(np.dtype((np.void, 36))).ravel()


def overlaps(t, changed, lower, upper):
    # Any triangle intersecting a changed triangle must intersect the changed AABB.
    mask = np.all((t.max(axis=1) >= lower) & (t.min(axis=1) <= upper), axis=1)
    ids = np.flatnonzero(mask)
    if len(ids) > 400_000:
        raise ValueError("BVH region exceeds face budget; isolate a smaller repair")
    if not len(ids) or not changed[ids].any():
        return set()
    v, inv = np.unique(t[ids].reshape(-1, 3), axis=0, return_inverse=True)
    f = inv.reshape(-1, 3)
    bvh = BVHTree.FromPolygons(v.tolist(), f.tolist(), all_triangles=True, epsilon=0.0)
    pairs = np.asarray(bvh.overlap(bvh), dtype=np.int64).reshape(-1, 2)
    pairs = pairs[pairs[:, 0] < pairs[:, 1]]
    pairs = pairs[changed[ids[pairs]].any(axis=1)]
    # Exclude incident faces, whose expected shared boundaries meet by construction.
    shared = (f[pairs[:, 0], :, None] == f[pairs[:, 1], None, :]).any(axis=(1, 2))
    return set(map(tuple, ids[pairs[~shared]].tolist()))


def compare(old, new, mode):
    if mode == "same-topology":
        if len(old) != len(new):
            raise ValueError("face counts differ")
        _, ia = np.unique(old.reshape(-1, 3), axis=0, return_inverse=True)
        _, ib = np.unique(new.reshape(-1, 3), axis=0, return_inverse=True)
        mapping = np.unique(np.column_stack([ia, ib]), axis=0)
        if len(mapping) != len(np.unique(ia)) or len(mapping) != len(np.unique(ib)):
            raise ValueError("vertex equivalence changed")
        ca = cb = np.any(old != new, axis=(1, 2))
    else:
        ka, kb = keys(old), keys(new)
        ca, cb = ~np.isin(ka, kb), ~np.isin(kb, ka)
    if not np.any(cb) or not np.any(ca):
        raise ValueError("no changed triangles")
    lo = np.minimum(old[ca].min(axis=(0, 1)), new[cb].min(axis=(0, 1)))
    hi = np.maximum(old[ca].max(axis=(0, 1)), new[cb].max(axis=(0, 1)))
    before = overlaps(old, ca, lo, hi)
    after = overlaps(new, cb, lo, hi)
    # Changed topology has no stable face indices. Conservatively flag every
    # candidate intersection involving a changed face, not a count comparison.
    introduced = after-before if mode == "same-topology" else after
    return {"mode": mode, "source_local_pairs": len(before), "candidate_local_pairs": len(after),
            "new_or_changed_pairs": len(introduced),
            "candidate_face_indices": sorted({i for pair in introduced for i in pair}),
            "affected_bounds_mm": [lo.tolist(), hi.tolist()],
            "status": "pass" if not introduced else "fail"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source"); p.add_argument("candidate"); p.add_argument("report")
    p.add_argument("--mode", choices=["same-topology", "rebuilt"], required=True)
    args = p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else None)
    result = compare(load(args.source), load(args.candidate), args.mode)
    result.update(source_sha256=sha(args.source), candidate_sha256=sha(args.candidate))
    with Path(args.report).open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result))
    if result["status"] != "pass":
        sys.exit(2)


if __name__ == "__main__":
    main()
