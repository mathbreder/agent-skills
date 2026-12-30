"""Small, bounded binary-STL and horizontal-section helpers (millimeters)."""
from __future__ import annotations

import hashlib
import struct
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import ConvexHull, QhullError

DTYPE = np.dtype([("normal", "<f4", (3,)), ("v", "<f4", (3, 3)), ("attr", "<u2")])
MAX_FACES = 3_000_000


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else _digest(handle)


def _digest(handle):
    result = hashlib.sha256()
    for block in iter(lambda: handle.read(1024 * 1024), b""):
        result.update(block)
    return result.hexdigest()


def load_stl(path):
    path = Path(path)
    with path.open("rb") as handle:
        header = handle.read(84)
        if len(header) != 84:
            raise ValueError("truncated STL")
        count = struct.unpack("<I", header[80:84])[0]
        if not 0 < count <= MAX_FACES or path.stat().st_size != 84 + 50 * count:
            raise ValueError("expected bounded, exact-size binary STL (convert ASCII first)")
        data = np.fromfile(handle, dtype=DTYPE, count=count)
    if len(data) != count or not np.isfinite(data["v"]).all():
        raise ValueError("invalid or non-finite STL vertices")
    return data


def records(triangles):
    t = np.asarray(triangles, dtype=np.float32)
    data = np.zeros(len(t), dtype=DTYPE)
    data["v"] = t
    update_normals(data, np.ones(len(t), dtype=bool))
    return data


def update_normals(data, changed):
    t = data["v"][changed].astype(float)
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    lengths = np.linalg.norm(n, axis=1)
    if not np.all(np.isfinite(lengths) & (lengths > 0)):
        raise ValueError("non-finite or degenerate changed triangle")
    data["normal"][changed] = n / lengths[:, None]


def write_stl(path, data):
    if not 0 < len(data) <= MAX_FACES:
        raise ValueError("output face budget exceeded")
    path = Path(path)
    # Exclusive creation; never overwrite input or an earlier candidate.
    with path.open("xb") as handle:
        handle.write(b"Localized FDM geometry repair".ljust(80, b"\0"))
        handle.write(struct.pack("<I", len(data)))
        data.tofile(handle)


def topology(data):
    vertices, inv = np.unique(data["v"].reshape(-1, 3), axis=0, return_inverse=True)
    faces = inv.reshape(-1, 3)
    ed = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    edges, ei, counts = np.unique(np.sort(ed, axis=1), axis=0, return_inverse=True, return_counts=True)
    orient = np.bincount(ei, weights=np.where(ed[:, 0] < ed[:, 1], 1, -1))
    t = data["v"].astype(float)
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    graph = coo_matrix((np.ones(len(edges), dtype=np.uint8), (edges[:, 0], edges[:, 1])),
                       shape=(len(vertices), len(vertices)))
    components = connected_components(graph, directed=False, return_labels=False)
    # Translate near origin to reduce cancellation.
    t -= vertices.mean(axis=0, dtype=float)
    volume = np.einsum("ij,ij->", t[:, 0], np.cross(t[:, 1], t[:, 2])) / 6
    return {"triangles": len(t), "vertices": len(vertices), "components": int(components),
            "nonmanifold_edges": int(np.count_nonzero(counts != 2)),
            "orientation_mismatches": int(np.count_nonzero(orient)),
            "degenerate_triangles": int(np.count_nonzero(np.linalg.norm(n, axis=1) == 0)),
            "bounds_mm": [vertices.min(axis=0).tolist(), vertices.max(axis=0).tolist()],
            "signed_volume_mm3": float(volume)}


def valid(stats):
    return (stats["nonmanifold_edges"] == stats["orientation_mismatches"]
            == stats["degenerate_triangles"] == 0 and stats["signed_volume_mm3"] > 0)


class Mesh:
    def __init__(self, data):
        self.data = data
        self.v, inv = np.unique(data["v"].reshape(-1, 3), axis=0, return_inverse=True)
        self.f = inv.reshape(-1, 3)
        self.z = self.v[:, 2].astype(float)
        self.zmin = float(self.z.min())
        self.height = float(np.ptp(self.z))
        self.zlo = self.z[self.f].min(axis=1)
        self.zhi = self.z[self.f].max(axis=1)

    def sections(self, height):
        """Exterior CCW loops only; h is relative to mesh minimum Z, not slicer layer ID."""
        z = self.zmin + height
        # Deterministic infinitesimal displacement avoids vertex-on-plane ambiguity.
        if np.any(self.z == z):
            z = np.nextafter(z, np.inf)
        f = self.f[(self.zlo < z) & (self.zhi > z)]
        if not len(f):
            return []
        fz = self.z[f]
        crossing = (fz[:, [0, 1, 2]] < z) != (fz[:, [1, 2, 0]] < z)
        if not np.all(crossing.sum(axis=1) == 2):
            raise ValueError("ambiguous section")
        e = np.stack([f[:, [0, 1, 2]], f[:, [1, 2, 0]]], axis=2)[crossing]
        edge, inv = np.unique(np.sort(e, axis=1), axis=0, return_inverse=True)
        ed = inv.reshape(-1, 2)
        v1, v2 = self.v[edge[:, 0]].astype(float), self.v[edge[:, 1]].astype(float)
        p = v1[:, :2] + (v2[:, :2] - v1[:, :2]) * ((z-v1[:, 2])/(v2[:, 2]-v1[:, 2]))[:, None]
        t = self.v[f].astype(float)
        norm = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])[:, :2]
        delta = p[ed[:, 1]] - p[ed[:, 0]]
        flip = (delta[:, 1]*norm[:, 0]-delta[:, 0]*norm[:, 1]) < 0
        ed[flip] = ed[flip, ::-1]
        g = coo_matrix((np.ones(len(ed)), (ed[:, 0], ed[:, 1])), shape=(len(p), len(p)))
        n, labels = connected_components(g, directed=False)
        out = []
        for i in range(n):
            es = ed[labels[ed[:, 0]] == i]
            ids = np.unique(es)
            if len(ids) < 3:
                continue
            if (len(ids) != len(es) or len(np.unique(es[:, 0])) != len(ids)
                    or len(np.unique(es[:, 1])) != len(ids)):
                raise ValueError("open or branching cross-section")
            pp = p[ids]
            lo, hi = pp.min(axis=0), pp.max(axis=0)
            # Translate before shoelace calculation; sign distinguishes holes.
            a, b = p[es[:, 0]]-lo, p[es[:, 1]]-lo
            area = float(np.sum(a[:, 0]*b[:, 1]-a[:, 1]*b[:, 0])/2)
            if area <= 0:
                continue
            try:
                hull = pp[ConvexHull(pp).vertices]
            except QhullError:
                continue
            d = np.roll(hull, -1, axis=0)-hull
            nn = np.column_stack((d[:, 1], -d[:, 0]))/np.linalg.norm(d, axis=1)[:, None]
            width = float(np.ptp(hull @ nn.T, axis=0).min())
            out.append({"h": height, "center": ((lo+hi)/2).tolist(),
                        "bounds_xy": [lo.tolist(), hi.tolist()], "extent": (hi-lo).tolist(),
                        "width": width, "area": area, "vertices": len(ids)})
        return out
