"""Create a standard 3MF geometry package for one rectangular build area."""
import argparse
import json
import math
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from common import publish
from mesh import MAX_BATCH_TRIANGLES, read_stl, indexed, bounds, statistics

CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
REL = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"
MODEL_REL = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"
ET.register_namespace("", CORE)


def q(tag):
    return f"{{{CORE}}}{tag}"


def xml(element):
    return ET.tostring(element, encoding="utf-8", xml_declaration=True)


def arrange(items, bed, gap):
    if len(bed) != 3 or not all(math.isfinite(v) and v > 0 for v in bed) or not math.isfinite(gap) or gap < 0:
        raise ValueError("bed dimensions must be positive; gap non-negative")
    x = y = gap
    row_height = 0
    placed = []
    for item in items:  # preserve requested order; shelf layout, no rotation.
        lo, hi = item["bounds"]
        w, h, z = (hi[i]-lo[i] for i in range(3))
        if w+2*gap > bed[0] or h+2*gap > bed[1] or z > bed[2]:
            raise ValueError(f"object exceeds bed: {item['name']}")
        if x+w+gap > bed[0]:
            x, y, row_height = gap, y+row_height+gap, 0
        if y+h+gap > bed[1]:
            raise ValueError(f"objects do not fit one bed: {item['name']}")
        placed.append((item, (x-lo[0], y-lo[1], -lo[2])))
        x += w+gap
        row_height = max(row_height, h)
    return placed


def build(inputs, output, bed, gap=4, strict=False, *, backend="core"):
    if backend not in ("core", "lib3mf"):
        raise ValueError("unknown 3MF backend")
    output = Path(output)
    if output.suffix.lower() != ".3mf" or output.exists() or output.is_symlink():
        raise ValueError("output must be a new .3mf file")
    if not inputs:
        raise ValueError("at least one STL is required")
    from inspect_3mf import MAX_BUILD_ITEMS
    if len(inputs) > MAX_BUILD_ITEMS:
        raise ValueError("3MF build item limit exceeded")
    items = []
    total_triangles = 0
    for filename in inputs:
        path = Path(filename)
        triangles = read_stl(path)
        total_triangles += len(triangles)
        if total_triangles > MAX_BATCH_TRIANGLES:
            raise ValueError("3MF input triangle budget exceeded")
        stats = statistics(triangles)
        if strict and any(stats[k] for k in ("boundary_edges", "nonmanifold_edges", "orientation_conflicts")):
            raise ValueError(f"mesh edge checks failed: {path.name}")
        vertices, faces = indexed(triangles)
        items.append({"name": path.stem, "vertices": vertices, "faces": faces,
                      "bounds": bounds(vertices), "mesh": stats})
    placed = arrange(items, bed, gap)
    with tempfile.TemporaryDirectory(prefix="3mf-core-") as tmp:
        target = Path(tmp) / "geometry.3mf"
        library_version = None
        if backend == "lib3mf":
            from lib3mf_backend import write
            library_version = write(placed, target)
        else:
            write_core(placed, target)
        verify_layout(target, placed, bed)
        publish(target, output)
    return {"output": str(output), "kind": "core geometry (not a slicer project)",
            "bed_mm": bed, "gap_mm": gap, "backend": backend,
            "lib3mf_version": library_version,
            "objects": [{"name": item["name"], "translation": pos, "mesh": item["mesh"]} for item, pos in placed]}


def write_core(placed, target):
    model = ET.Element(q("model"), {"unit": "millimeter", "{http://www.w3.org/XML/1998/namespace}lang": "en-US"})
    resources = ET.SubElement(model, q("resources"))
    build_list = ET.SubElement(model, q("build"))
    for oid, (item, translation) in enumerate(placed, 1):
        obj = ET.SubElement(resources, q("object"), id=str(oid), name=item["name"], type="model")
        mesh = ET.SubElement(obj, q("mesh"))
        verts = ET.SubElement(mesh, q("vertices"))
        for x, y, z in item["vertices"]:
            ET.SubElement(verts, q("vertex"), x=str(x), y=str(y), z=str(z))
        faces = ET.SubElement(mesh, q("triangles"))
        for a, b, c in item["faces"]:
            ET.SubElement(faces, q("triangle"), v1=str(a), v2=str(b), v3=str(c))
        transform = "1 0 0 0 1 0 0 0 1 " + " ".join(map(str, translation))
        ET.SubElement(build_list, q("item"), objectid=str(oid), transform=transform)
    types = ET.Element("Types", xmlns=CT)
    ET.SubElement(types, "Default", Extension="rels", ContentType="application/vnd.openxmlformats-package.relationships+xml")
    ET.SubElement(types, "Default", Extension="model", ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml")
    rels = ET.Element("Relationships", xmlns=REL)
    ET.SubElement(rels, "Relationship", Target="/3D/3dmodel.model", Id="rel0", Type=MODEL_REL)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", xml(types))
        archive.writestr("_rels/.rels", xml(rels))
        archive.writestr("3D/3dmodel.model", xml(model))


def verify_layout(target, placed, bed):
    """Check identity, local bounds and translation after either writer."""
    from inspect_3mf import inspect
    report = inspect(target)
    if (report["unit"] != "millimeter" or len(report["items"]) != len(placed)
            or report["plates_metadata"] or report["has_project_settings"]
            or report["gcode_entries"]):
        raise ValueError("generated Core 3MF has unexpected units, items or native metadata")
    tolerance = 0.0001  # millimetres; account for native single precision.
    identity = [1, 0, 0, 0, 1, 0, 0, 0, 1]
    for actual, (item, translation) in zip(report["items"], placed):
        if actual["name"] != item["name"] or actual["triangles"] != len(item["faces"]):
            raise ValueError("exported object name or triangle count differs")
        matrix = actual["transform"] if actual["transform"] is not None else identity + [0, 0, 0]
        expected = identity + list(translation)
        if any(not math.isclose(a, e, rel_tol=0, abs_tol=tolerance) for a, e in zip(matrix, expected)):
            raise ValueError("exported object transform differs")
        if actual["local_bounds"] is None:
            raise ValueError("exported mesh bounds unavailable")
        for actual_corner, expected_corner in zip(actual["local_bounds"], item["bounds"]):
            if any(not math.isclose(a, e, rel_tol=0, abs_tol=tolerance)
                   for a, e in zip(actual_corner, expected_corner)):
                raise ValueError("exported mesh bounds differ")
        low, high = actual["local_bounds"]
        if any(low[i] + matrix[9+i] < -tolerance or
               high[i] + matrix[9+i] > bed[i] + tolerance for i in range(3)):
            raise ValueError("exported object outside requested bed")
        if abs(low[2] + matrix[11]) > tolerance:
            raise ValueError("exported object is not on the bed")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--bed", required=True, nargs=3, type=float, metavar=("X","Y","Z"))
    parser.add_argument("--gap", type=float, default=4)
    parser.add_argument("--strict-mesh", action="store_true")
    parser.add_argument("--backend", choices=("core", "lib3mf"), default="core")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(build(args.inputs, args.output, args.bed, args.gap, args.strict_mesh, backend=args.backend), ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile, ET.ParseError) as exc:
        print(f"3MF generation failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
