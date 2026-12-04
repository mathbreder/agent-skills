"""Small, dependency-free STL reader and geometric checks (millimetres assumed)."""
import math
import re
import struct
from pathlib import Path

MAX_BYTES = 256 * 1024 * 1024
NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
VERTEX = re.compile(r"vertex\s+(" + NUMBER + r")\s+(" + NUMBER + r")\s+(" + NUMBER + r")", re.I)


def checked_triangle(triangle):
    if len(triangle) != 3 or any(len(v) != 3 or not all(map(math.isfinite, v)) for v in triangle):
        raise ValueError("invalid triangle coordinates")
    a, b, c = triangle
    u, v = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
    cross = (u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0])
    if not all(map(math.isfinite, cross)) or not any(cross):
        raise ValueError("degenerate or overflowing triangle")
    return tuple(tuple(v) for v in triangle)


def read_stl(path):
    path = Path(path)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("STL exceeds size limit")
    data = path.read_bytes()
    triangles = []
    if len(data) >= 84 and 84 + 50 * struct.unpack_from("<I", data, 80)[0] == len(data):
        for offset in range(84, len(data), 50):
            v = struct.unpack_from("<12f", data, offset)
            triangles.append(checked_triangle((v[3:6], v[6:9], v[9:12])))
    else:
        text = data.decode("utf-8-sig", errors="strict")
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        if not lines or not lines[0].lower().startswith("solid") or not lines[-1].lower().startswith("endsolid"):
            raise ValueError("invalid or truncated STL")
        facets = lines[1:-1]
        if len(facets) % 7:
            raise ValueError("incomplete ASCII STL facet")
        for i in range(0, len(facets), 7):
            f = facets[i:i+7]
            if not (f[0].lower().startswith("facet normal ") and f[1].lower() == "outer loop"
                    and f[5].lower() == "endloop" and f[6].lower() == "endfacet"):
                raise ValueError("invalid ASCII STL facet")
            vertices = [VERTEX.fullmatch(line) for line in f[2:5]]
            if not all(vertices):
                raise ValueError("invalid ASCII STL vertex")
            triangles.append(checked_triangle([tuple(map(float, m.groups())) for m in vertices]))
    if not triangles:
        raise ValueError("empty STL")
    return triangles


def indexed(triangles):
    vertices, faces, seen = [], [], {}
    for triangle in triangles:
        face = []
        for vertex in triangle:
            if vertex not in seen:
                seen[vertex] = len(vertices)
                vertices.append(vertex)
            face.append(seen[vertex])
        faces.append(tuple(face))
    return vertices, faces


def bounds(vertices):
    if not vertices:
        raise ValueError("empty mesh")
    lo = tuple(min(v[i] for v in vertices) for i in range(3))
    hi = tuple(max(v[i] for v in vertices) for i in range(3))
    return lo, hi


def statistics(triangles):
    vertices, faces = indexed(triangles)
    lo, hi = bounds(vertices)
    edges = {}
    for a, b, c in faces:
        for x, y in ((a,b), (b,c), (c,a)):
            key = tuple(sorted((x,y)))
            count, balance = edges.get(key, (0,0))
            edges[key] = count+1, balance+(1 if x < y else -1)
    return {"triangles": len(faces), "vertices": len(vertices), "min": lo, "max": hi,
            "size": tuple(hi[i]-lo[i] for i in range(3)),
            "boundary_edges": sum(n == 1 for n, _ in edges.values()),
            "nonmanifold_edges": sum(n > 2 for n, _ in edges.values()),
            "orientation_conflicts": sum(n == 2 and b != 0 for n, b in edges.values())}
