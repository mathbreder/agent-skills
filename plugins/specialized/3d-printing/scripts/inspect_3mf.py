"""Inspect core/production model resources and slicer plate metadata without extraction."""
import argparse
import collections
import json
import math
import posixpath
import sys
import zipfile
from pathlib import PurePosixPath
from xml.etree import ElementTree as ET

CORE = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
PROD = "{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}"
REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
MODEL_REL = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"
MAX_TOTAL = 512 * 1024 * 1024


def parse(archive, member):
    data = archive.read(member)
    if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
        raise ValueError("DTD/entity declarations not supported")
    return ET.fromstring(data)


def member_path(raw, current=""):
    if not raw or "\\" in raw or ":" in raw or ".." in PurePosixPath(raw).parts:
        raise ValueError("unsafe package relationship path")
    return raw.lstrip("/") if raw.startswith("/") else posixpath.join(posixpath.dirname(current), raw)


def transform(node):
    value = node.get("transform")
    if value is None:
        return None
    numbers = [float(v) for v in value.split()]
    if len(numbers) != 12 or not all(map(math.isfinite, numbers)):
        raise ValueError("invalid transform")
    return numbers


def inspect(path):
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        names = [i.filename for i in infos]
        if len(set(names)) != len(names) or sum(i.file_size for i in infos) > MAX_TOTAL:
            raise ValueError("duplicate entries or archive size limit exceeded")
        if any(member_path(n) != n for n in names):
            raise ValueError("unsafe archive member")
        parse(archive, "[Content_Types].xml")
        relationships = parse(archive, "_rels/.rels")
        roots = [member_path(r.get("Target")) for r in relationships.findall(REL+"Relationship")
                 if r.get("Type") == MODEL_REL and r.get("TargetMode") != "External"]
        if len(roots) != 1:
            raise ValueError("expected exactly one root model relationship")
        root = roots[0]
        resources = {}
        models = {}
        for part in sorted(n for n in names if n.endswith(".model")):
            doc = parse(archive, part)
            if doc.tag != CORE+"model":
                raise ValueError(f"unsupported model namespace: {part}")
            models[part] = doc
            for obj in doc.findall(CORE+"resources/"+CORE+"object"):
                oid = obj.get("id")
                key = (part, oid)
                if not oid or not oid.isdigit() or int(oid) <= 0 or key in resources:
                    raise ValueError("invalid or duplicate object id")
                mesh, components = obj.find(CORE+"mesh"), obj.find(CORE+"components")
                if (mesh is None) == (components is None):
                    raise ValueError("expected mesh or components")
                data = {"name": obj.get("name"), "triangles": 0, "bounds": None, "components": []}
                if mesh is not None:
                    vertices = [tuple(float(v.get(k)) for k in ("x","y","z"))
                                for v in mesh.findall(CORE+"vertices/"+CORE+"vertex")]
                    faces = [tuple(int(t.get(k)) for k in ("v1","v2","v3"))
                             for t in mesh.findall(CORE+"triangles/"+CORE+"triangle")]
                    if not vertices or not faces or any(not all(map(math.isfinite,v)) for v in vertices):
                        raise ValueError("empty or non-finite mesh")
                    if any(len(set(f)) != 3 or any(i < 0 or i >= len(vertices) for i in f) for f in faces):
                        raise ValueError("invalid triangle indices")
                    from mesh import bounds, checked_triangle
                    for f in faces:
                        checked_triangle(tuple(vertices[i] for i in f))
                    data.update(triangles=len(faces), bounds=bounds(vertices))
                else:
                    for c in components.findall(CORE+"component"):
                        target = member_path(c.get(PROD+"path"), part) if c.get(PROD+"path") else part
                        data["components"].append((target, c.get("objectid")))
                        transform(c)
                    if not data["components"]:
                        raise ValueError("empty component object")
                resources[key] = data
        def visit(key, stack=()):
            if key in stack or key not in resources:
                raise ValueError("cyclic or missing object/component reference")
            obj = resources[key]
            return obj["triangles"] + sum(visit(child, stack+(key,)) for child in obj["components"])
        for key in resources:
            visit(key)
        items = []
        for item in models[root].findall(CORE+"build/"+CORE+"item"):
            target = member_path(item.get(PROD+"path"), root) if item.get(PROD+"path") else root
            key = (target, item.get("objectid"))
            triangles = visit(key)
            obj = resources[key]
            items.append({"id": key[1], "part": key[0], "name": obj["name"] or key[1],
                          "triangles": triangles, "local_bounds": obj["bounds"], "transform": transform(item)})
        if not items:
            raise ValueError("no build items")
        plates = []
        if "Metadata/model_settings.config" in names:
            settings = parse(archive, "Metadata/model_settings.config")
            for plate in settings.findall("plate"):
                meta = {m.get("key"): m.get("value") for m in plate.findall("metadata")}
                instances = []
                for instance in plate.findall("model_instance"):
                    values = {m.get("key"): m.get("value") for m in instance.findall("metadata")}
                    instances.append({"object_id": values.get("object_id"), "instance_id": values.get("instance_id")})
                plates.append({"id": meta.get("plater_id"), "name": meta.get("plater_name"), "print_sequence": meta.get("print_sequence"), "instances": instances})
        # This is file metadata, not proof of slicer placement or successful slicing.
        return {"unit": models[root].get("unit", "millimeter"), "items": items,
                "plates_metadata": plates, "has_project_settings": "Metadata/project_settings.config" in names,
                "gcode_entries": sorted(n for n in names if n.lower().endswith(".gcode"))}


def compare(first, second):
    a, b = inspect(first), inspect(second)
    def counts(report):
        return collections.Counter((i["name"], i["triangles"]) for i in report["items"])
    return {"first": a, "second": b,
            "same_name_triangle_counts": counts(a) == counts(b),
            "same_plate_instance_counts": sorted(len(p["instances"]) for p in a["plates_metadata"]) ==
                                          sorted(len(p["instances"]) for p in b["plates_metadata"]),
            "note": "summary comparison, not geometric equivalence or verified plate placement"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first")
    parser.add_argument("second", nargs="?")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(compare(args.first, args.second) if args.second else inspect(args.first),
                         ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError, zipfile.BadZipFile, RecursionError) as exc:
        print(f"3MF inspection failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
