"""Bounded Core/Production 3MF inspection, without extracting or executing content."""
import argparse
import collections
import hashlib
import itertools
import struct
import json
import math
import posixpath
import re
import stat
import sys
import unicodedata
import zipfile
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree as ET
from xml.parsers import expat

CORE = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
PROD = "{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}"
REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
MODEL_REL = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"
MAX_ARCHIVE = 512 * 1024 * 1024
MAX_TOTAL = 512 * 1024 * 1024
MAX_MEMBER = 256 * 1024 * 1024
MAX_MEMBERS = 4096
MAX_XML = 64 * 1024 * 1024
MAX_XML_ELEMENTS = 2_000_000  # across all parsed XML members
MAX_XML_DEPTH = 64
MAX_ATTRIBUTES = 64
MAX_MODELS = 256
MAX_OBJECTS = 50_000
MAX_VERTICES = 1_500_000
MAX_TRIANGLES = 1_000_000
MAX_COMPONENTS = 100_000
MAX_COMPONENT_DEPTH = 64
MAX_EXPANDED_TRIANGLES = 10_000_000  # per resource AND all build items
MAX_BUILD_ITEMS = 10_000
MAX_PLATES = 1024
MAX_PLATE_INSTANCES = 50_000
ID = re.compile(r"[0-9]{1,10}\Z")
BAD_ESCAPE = re.compile(r"%(?![0-9A-Fa-f]{2})")


class Budget:
    def __init__(self):
        self.counts = collections.Counter()

    def add(self, kind, limit, amount=1):
        self.counts[kind] += amount
        if self.counts[kind] > limit:
            raise ValueError(f"{kind} limit exceeded")


def reject_dtd(*_args):
    raise ValueError("DTD/entity declarations not supported")


def parse(archive, member, budget):
    # A bounded, encoding-aware Expat preflight rejects DTDs before processing
    # their internal/external subsets. No textual byte-pattern bypass via UTF-16.
    info = archive.getinfo(member)
    if info.file_size > MAX_XML:
        raise ValueError("XML member size limit exceeded")
    with archive.open(info) as stream:
        data = stream.read(MAX_XML + 1)
    if len(data) > MAX_XML or len(data) != info.file_size:
        raise ValueError("XML member size limit exceeded or size mismatch")
    parser = expat.ParserCreate()
    depth = 0

    def start(_name, attributes):
        nonlocal depth
        depth += 1
        if depth > MAX_XML_DEPTH:
            raise ValueError("XML depth limit exceeded")
        if len(attributes) > MAX_ATTRIBUTES:
            raise ValueError("XML attribute limit exceeded")
        budget.add("XML element", MAX_XML_ELEMENTS)

    def end(_name):
        nonlocal depth
        depth -= 1

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.StartDoctypeDeclHandler = reject_dtd
    parser.EntityDeclHandler = reject_dtd
    parser.ExternalEntityRefHandler = reject_dtd
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    try:
        parser.Parse(data, True)
    except expat.ExpatError as exc:
        raise ValueError(f"invalid or unsupported XML in {member}: {exc}") from exc
    return ET.fromstring(data)


def safe_segments(raw, *, directory=False):
    """Check literal and decoded URI path segments; do not alias or extract names."""
    if not isinstance(raw, str) or not raw or len(raw) > 1024 or BAD_ESCAPE.search(raw):
        raise ValueError("unsafe package relationship path")
    value = raw[:-1] if directory and raw.endswith("/") else raw
    segments = value.split("/")
    for part in segments:
        try:
            decoded = unquote(part, errors="strict")
        except UnicodeError as exc:
            raise ValueError("unsafe package relationship path") from exc
        for candidate in (part, decoded):
            if (not candidate or candidate in (".", "..")
                    or any(char in candidate for char in "\\/:?#")
                    or any(unicodedata.category(char) == "Cc" for char in candidate)):
                raise ValueError("unsafe package relationship path")
        # Reject encoded percent to avoid double-decoding ambiguity.
        if "%" in decoded:
            raise ValueError("unsafe package relationship path")
    return value


def member_path(raw, current=""):
    if not isinstance(raw, str) or not raw:
        raise ValueError("unsafe package relationship path")
    absolute = raw.startswith("/")
    relative = safe_segments(raw[1:] if absolute else raw)
    return relative if absolute else posixpath.join(posixpath.dirname(current), relative)


def archive_members(archive):
    infos = archive.infolist()
    if len(infos) > MAX_MEMBERS:
        raise ValueError("archive member count limit exceeded")
    names, aliases = set(), set()
    total = 0
    for info in infos:
        name = info.filename
        if info.orig_filename != name:
            raise ValueError("unsafe archive member")
        canonical = safe_segments(name, directory=info.is_dir())
        alias = unicodedata.normalize("NFC", unquote(canonical)).casefold()
        if name in names or alias in aliases:
            raise ValueError("duplicate or ambiguous archive entries")
        names.add(name)
        aliases.add(alias)
        mode = (info.external_attr >> 16) & 0xFFFF
        kind = stat.S_IFMT(mode) if info.create_system == 3 else 0
        if (kind not in (0, stat.S_IFDIR if info.is_dir() else stat.S_IFREG)
                or (info.is_dir() and info.file_size != 0)
                or info.flag_bits & 1
                or info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
            raise ValueError("unsupported archive member type, encryption or compression")
        if info.file_size > MAX_MEMBER:
            raise ValueError("archive member size limit exceeded")
        total += info.file_size
        if total > MAX_TOTAL:
            raise ValueError("archive size limit exceeded")
    return names


def object_id(raw):
    if not isinstance(raw, str) or not ID.fullmatch(raw):
        raise ValueError("invalid object id or reference")
    value = int(raw)
    if not 1 <= value <= 0xFFFFFFFF:
        raise ValueError("invalid object id or reference")
    return str(value)


def transform(node):
    value = node.get("transform")
    if value is None:
        return None
    numbers = [float(v) for v in value.split()]
    if len(numbers) != 12 or not all(map(math.isfinite, numbers)):
        raise ValueError("invalid transform")
    return numbers


def mesh_data(mesh, budget, *, detailed=False):
    from mesh import bounds, checked_triangle
    vertices = []
    digest = hashlib.sha256(b"3mf-indexed-mesh-v1\0") if detailed else None
    for vertex in mesh.iterfind(CORE+"vertices/"+CORE+"vertex"):
        budget.add("vertex", MAX_VERTICES)
        try:
            coords = tuple(float(vertex.get(k)) for k in ("x", "y", "z"))
        except (TypeError, ValueError) as exc:
            raise ValueError("invalid mesh vertex") from exc
        if not all(map(math.isfinite, coords)):
            raise ValueError("non-finite mesh vertex")
        vertices.append(coords)
        if digest is not None:
            digest.update(b'V' + struct.pack('>3d', *coords))
    count = 0
    for triangle in mesh.iterfind(CORE+"triangles/"+CORE+"triangle"):
        budget.add("triangle", MAX_TRIANGLES)
        try:
            face = tuple(int(triangle.get(k)) for k in ("v1", "v2", "v3"))
        except (ValueError, TypeError) as exc:
            raise ValueError("invalid triangle indices") from exc
        if len(set(face)) != 3 or any(i < 0 or i >= len(vertices) for i in face):
            raise ValueError("invalid triangle indices")
        checked_triangle(tuple(vertices[i] for i in face))
        count += 1
        if digest is not None:
            digest.update(b'F' + struct.pack('>3I', *face))
    if not vertices or not count:
        raise ValueError("empty mesh")
    return count, bounds(vertices), digest.hexdigest() if digest is not None else None


IDENTITY = (1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0)


def transformed_bounds(box, matrix):
    """Conservative axis-aligned envelope under the 3MF row-vector convention."""
    if box is None:
        raise ValueError("missing component bounds")
    matrix = IDENTITY if matrix is None else matrix
    corners = []
    for x, y, z in itertools.product(*zip(*box)):
        point = tuple(x*matrix[i] + y*matrix[i+3] + z*matrix[i+6] + matrix[i+9]
                      for i in range(3))
        if not all(map(math.isfinite, point)):
            raise ValueError("transformed bounds overflow")
        corners.append(point)
    from mesh import bounds
    return bounds(corners)


def union_bounds(first, second):
    if first is None:
        return second
    return (tuple(min(a, b) for a, b in zip(first[0], second[0])),
            tuple(max(a, b) for a, b in zip(first[1], second[1])))


def resolve_resources(resources, *, detailed=False):
    """Memoize count and longest depth; preserve repeated component multiplicity."""
    cache, active = {}, set()

    def visit(key, depth=1):
        if depth > MAX_COMPONENT_DEPTH:
            raise ValueError("component depth limit exceeded")
        if key in active or key not in resources:
            raise ValueError("cyclic or missing object/component reference")
        if key in cache:
            count, height = cache[key][:2]
            if depth + height - 1 > MAX_COMPONENT_DEPTH:
                raise ValueError("component depth limit exceeded")
            return cache[key]
        active.add(key)
        obj = resources[key]
        count, height = obj["triangles"], 1
        envelope = obj["bounds"] if detailed else None
        fingerprint = obj.get("fingerprint")
        digest = hashlib.sha256(b"3mf-component-list-v1\0") if detailed and obj["components"] else None
        for index, child in enumerate(obj["components"]):
            child_count, child_height, child_box, child_hash = visit(child, depth + 1)
            if digest is not None:
                matrix = obj["component_transforms"][index]
                envelope = union_bounds(envelope, transformed_bounds(child_box, matrix))
                digest.update(bytes.fromhex(child_hash))
                digest.update(struct.pack(">12d", *(IDENTITY if matrix is None else matrix)))
            count += child_count
            if count > MAX_EXPANDED_TRIANGLES:
                raise ValueError("expanded triangle limit exceeded")
            height = max(height, child_height + 1)
        if count > MAX_EXPANDED_TRIANGLES:
            raise ValueError("expanded triangle limit exceeded")
        active.remove(key)
        if digest is not None:
            fingerprint = digest.hexdigest()
        cache[key] = count, height, envelope, fingerprint
        return cache[key]

    for key in resources:
        visit(key)
    return cache if detailed else {key: result[0] for key, result in cache.items()}


def inspect(path, *, detailed=False, verify_sliced=False, inspect_printable=False):
    inspect_printable = inspect_printable or verify_sliced
    path = Path(path)
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_ARCHIVE:
        raise ValueError("archive must be a regular file within compressed size limit")
    budget = Budget()
    with zipfile.ZipFile(path) as archive:
        names = archive_members(archive)
        parse(archive, "[Content_Types].xml", budget)
        relationships = parse(archive, "_rels/.rels", budget)
        roots = [member_path(r.get("Target")) for r in relationships.findall(REL+"Relationship")
                 if r.get("Type") == MODEL_REL and r.get("TargetMode") != "External"]
        if len(roots) != 1:
            raise ValueError("expected exactly one root model relationship")
        root = roots[0]
        parts = sorted(n for n in names if n.endswith(".model"))
        if root not in parts:
            raise ValueError("missing root model member")
        if len(parts) > MAX_MODELS:
            raise ValueError("model member count limit exceeded")
        resources = {}
        build = None
        unit = None
        for part in parts:
            doc = parse(archive, part, budget)
            if doc.tag != CORE+"model":
                raise ValueError(f"unsupported model namespace: {part}")
            if detailed and doc.get("unit", "millimeter") != "millimeter":
                raise ValueError("native layout verification requires millimeter model units")
            if part == root:
                unit = doc.get("unit", "millimeter")
                build = doc.find(CORE+"build")
            for obj in doc.iterfind(CORE+"resources/"+CORE+"object"):
                budget.add("object", MAX_OBJECTS)
                key = (part, object_id(obj.get("id")))
                if key in resources:
                    raise ValueError("invalid or duplicate object id")
                meshes, components = obj.findall(CORE+"mesh"), obj.findall(CORE+"components")
                if len(meshes) + len(components) != 1:
                    raise ValueError("expected mesh or components")
                data = {"name": obj.get("name"), "triangles": 0, "bounds": None, "components": [],
                        "component_transforms": [], "fingerprint": None}
                if meshes:
                    data["triangles"], data["bounds"], data["fingerprint"] = mesh_data(
                        meshes[0], budget, detailed=detailed)
                else:
                    for component in components[0].iterfind(CORE+"component"):
                        budget.add("component", MAX_COMPONENTS)
                        raw = component.get(PROD+"path")
                        target = member_path(raw, part) if raw is not None else part
                        data["components"].append((target, object_id(component.get("objectid"))))
                        matrix = transform(component)
                        if detailed:
                            data["component_transforms"].append(matrix)
                    if not data["components"]:
                        raise ValueError("empty component object")
                resources[key] = data
            # Retain only the root build subtree, not each complete model DOM.
            del doc
        counts = resolve_resources(resources, detailed=detailed)
        items = []
        sliced_build = []
        if build is None:
            raise ValueError("no build items")
        for item in build.iterfind(CORE+"item"):
            budget.add("build item", MAX_BUILD_ITEMS)
            raw = item.get(PROD+"path")
            target = member_path(raw, root) if raw is not None else root
            key = (target, object_id(item.get("objectid")))
            if key not in counts:
                raise ValueError("cyclic or missing object/component reference")
            triangles = counts[key][0] if detailed else counts[key]
            budget.add("expanded build triangle", MAX_EXPANDED_TRIANGLES, triangles)
            obj = resources[key]
            items.append({"id": key[1], "part": key[0], "name": obj["name"] or key[1],
                          "triangles": triangles, "local_bounds": obj["bounds"], "transform": transform(item)})
            if detailed or inspect_printable:
                printable = item.get("printable", "1")
                if printable not in ("0", "1", "false", "true"):
                    raise ValueError("invalid build item printable value")
                if inspect_printable:
                    if key[0] != root:
                        raise ValueError("unsupported non-root build item in sliced dialect")
                    sliced_build.append((key[1], printable in ("1", "true")))
            if detailed:
                items[-1].update(geometry_sha256=counts[key][3],
                                 world_bounds=transformed_bounds(counts[key][2], items[-1]["transform"]),
                                 printable=printable in ("1", "true"))
        if not items:
            raise ValueError("no build items")
        plates = []
        native_objects = {}
        sliced_plates = []
        if "Metadata/model_settings.config" in names:
            settings = parse(archive, "Metadata/model_settings.config", budget)
            if inspect_printable and settings.tag != "config":
                raise ValueError("unsupported sliced model settings root")

            def metadata(node):
                result = {}
                for entry in node.iterfind("metadata"):
                    key, value = entry.get("key"), entry.get("value")
                    if (detailed or inspect_printable) and (key is None or value is None or key in result):
                        raise ValueError("missing or duplicate native metadata key")
                    result[key] = value
                return result

            if detailed:
                for obj in settings.iterfind("object"):
                    budget.add("native object", MAX_OBJECTS)
                    oid = object_id(obj.get("id"))
                    if oid in native_objects:
                        raise ValueError("duplicate native object metadata")
                    values = metadata(obj)
                    part_details = []
                    for part in obj.iterfind("part"):
                        budget.add("native part", MAX_COMPONENTS)
                        part_values = metadata(part)
                        part_details.append({"id": object_id(part.get("id")),
                                             "name": part_values.get("name"),
                                             "subtype": part.get("subtype"),
                                             "extruder": part_values.get("extruder"),
                                             "source_file": part_values.get("source_file")})
                    native_objects[oid] = {"name": values.get("name"),
                                           "extruder": values.get("extruder"),
                                           "parts": part_details}
            for plate in settings.iterfind("plate"):
                budget.add("plate", MAX_PLATES)
                meta = metadata(plate)
                instances = []
                for instance in plate.iterfind("model_instance"):
                    budget.add("plate instance", MAX_PLATE_INSTANCES)
                    values = metadata(instance)
                    instances.append({"object_id": values.get("object_id"), "instance_id": values.get("instance_id")})
                plates.append({"id": meta.get("plater_id"), "name": meta.get("plater_name"), "print_sequence": meta.get("print_sequence"), "instances": instances})
                if inspect_printable:
                    sliced_plates.append({"id": meta.get("plater_id"), "gcode": meta.get("gcode_file"),
                                          "instances": instances})
        # File metadata is not proof of slicer placement or successful slicing.
        result = {"unit": unit, "items": items,
                  "plates_metadata": plates, "has_project_settings": "Metadata/project_settings.config" in names,
                  "gcode_entries": sorted(n for n in names if n.lower().endswith(".gcode"))}
        if detailed:
            result.update(root_model=root, native_objects=native_objects)
        if inspect_printable:
            from sliced_gcode import plate_inventory, verify_plate_gcode
            inventory = plate_inventory(sliced_build, sliced_plates)
            result["printable_plates"] = {pid: count for pid, count in inventory.items() if count}
            if verify_sliced:
                result["sliced_plates"] = verify_plate_gcode(archive, names, budget, sliced_plates, inventory)
        return result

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
