"""Small, dependency-free STL reader and geometric checks (millimetres assumed)."""
import io
import math
import stat
import re
import struct
from pathlib import Path

MAX_BYTES = 256 * 1024 * 1024
MAX_TRIANGLES = 500_000
MAX_BATCH_TRIANGLES = 1_000_000
MAX_LINE = 4096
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


def ascii_lines(data):
    """Read bounded nonempty lines without building an unbounded line list."""
    with io.TextIOWrapper(io.BytesIO(data), encoding="utf-8-sig", newline=None) as stream:
        while True:
            line = stream.readline(MAX_LINE + 1)
            if not line:
                break
            if len(line) > MAX_LINE:
                raise ValueError("ASCII STL line limit exceeded")
            if line.strip():
                yield line.strip()


def read_stl(path):
    path = Path(path)
    info = path.stat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("STL must be a regular file")
    if info.st_size > MAX_BYTES:
        raise ValueError("STL exceeds size limit")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("STL exceeds size limit")
    triangles = []
    if len(data) >= 84 and 84 + 50 * struct.unpack_from("<I", data, 80)[0] == len(data):
        count = struct.unpack_from("<I", data, 80)[0]
        if count > MAX_TRIANGLES:
            raise ValueError("STL triangle limit exceeded")
        for offset in range(84, len(data), 50):
            v = struct.unpack_from("<12f", data, offset)
            triangles.append(checked_triangle((v[3:6], v[6:9], v[9:12])))
    else:
        lines = iter(ascii_lines(data))
        if not next(lines, "").lower().startswith("solid"):
            raise ValueError("invalid or truncated STL")
        for first in lines:
            if first.lower().startswith("endsolid"):
                if next(lines, None) is not None:
                    raise ValueError("unexpected content after ASCII STL endsolid")
                break
            if len(triangles) >= MAX_TRIANGLES:
                raise ValueError("STL triangle limit exceeded")
            f = [first] + [next(lines, "") for _ in range(6)]
            if not (f[0].lower().startswith("facet normal ") and f[1].lower() == "outer loop"
                    and f[5].lower() == "endloop" and f[6].lower() == "endfacet"):
                raise ValueError("invalid or incomplete ASCII STL facet")
            vertices = [VERTEX.fullmatch(line) for line in f[2:5]]
            if not all(vertices):
                raise ValueError("invalid ASCII STL vertex")
            triangles.append(checked_triangle([tuple(map(float, match.groups())) for match in vertices]))
        else:
            raise ValueError("invalid or truncated STL: missing endsolid")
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
    if not all(math.isfinite(hi[i] - lo[i]) for i in range(3)):
        raise ValueError("mesh bounds overflow")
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
