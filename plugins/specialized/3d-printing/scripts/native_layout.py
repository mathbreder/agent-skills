"""Strict opt-in native layout verification for a documented BBS/Orca dialect."""
import argparse
import collections
import json
import math
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from inspect_3mf import IDENTITY, inspect, object_id, MAX_BUILD_ITEMS, MAX_PLATES

DIALECT = "orca-bbs-root-instance-order-v1"
MAX_PLAN_BYTES = 16 * 1024 * 1024
LINEAR_TOLERANCE = 1e-6
ID = re.compile(r"[0-9]{1,10}\Z")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fields(value, keys, label):
    require(isinstance(value, dict) and set(value) == set(keys), f"{label}: unexpected or missing fields")


def nonnegative_id(raw):
    require(isinstance(raw, str) and ID.fullmatch(raw), "invalid native instance id")
    value = int(raw)
    require(value < MAX_BUILD_ITEMS, "native instance id out of range")
    return value


def numeric(value):
    require(type(value) in (int, float) and math.isfinite(value) and abs(value) <= 1e9,
            "expected bounded finite number")
    return float(value)


def vector(raw, size):
    require(isinstance(raw, list) and len(raw) == size, "invalid layout vector")
    return [numeric(value) for value in raw]


def box(raw):
    require(isinstance(raw, list) and len(raw) == 2, "expected rectangular world_box")
    lo, hi = (vector(c, 3) for c in raw)
    require(all(a < b for a, b in zip(lo, hi)), "invalid world_box")
    return lo, hi


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate plan key: {key}")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"invalid plan constant: {value}")


def load_plan(path):
    with Path(path).open("rb") as stream:
        data = stream.read(MAX_PLAN_BYTES + 1)
    require(len(data) <= MAX_PLAN_BYTES, "layout plan size limit exceeded")
    return json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique_pairs,
                      parse_constant=reject_constant)


def describe(report):
    """Map native object_id + zero-based per-object instance_id to root build items.

    This mapping is intentionally restricted to the pinned exporter dialect.
    No guessing from display names, count equality, or global build order.
    """
    require(report.get("has_project_settings") and report.get("plates_metadata"),
            "expected native project metadata")
    require(report.get("unit") == "millimeter" and "native_objects" in report,
            "detailed millimeter inspection required")
    root = report["root_model"]
    objects = report["native_objects"]
    by_key, per_object = {}, collections.Counter()
    for item in report["items"]:
        require(item["part"] == root, "unsupported non-root build item in native dialect")
        oid = item["id"]
        require(oid in objects, f"missing native object metadata: {oid}")
        index = per_object[oid]
        per_object[oid] += 1
        by_key[oid, index] = item
    require(set(objects) == set(per_object), "unmapped native object metadata")
    seen_instances, seen_plates = set(), set()
    plates = []
    for plate in report["plates_metadata"]:
        pid = object_id(plate["id"])
        require(pid not in seen_plates, f"duplicate plate id: {pid}")
        seen_plates.add(pid)
        instances = []
        for entry in plate["instances"]:
            oid = object_id(entry["object_id"])
            index = nonnegative_id(entry["instance_id"])
            key = (oid, index)
            require(key not in seen_instances, f"duplicate native instance: {key}")
            require(key in by_key, f"unmapped native instance: {key}")
            seen_instances.add(key)
            item = by_key[key]
            obj = objects[oid]
            instances.append({"object_id": oid, "instance_id": index,
                              "name": obj["name"] or item["name"],
                              "geometry_sha256": item["geometry_sha256"],
                              "extruder": obj["extruder"], "parts": obj["parts"],
                              "transform": list(IDENTITY if item["transform"] is None else item["transform"]),
                              "printable": item["printable"],
                              "world_bounds": item["world_bounds"]})
        plates.append({"id": pid, "name": plate["name"],
                       "instances": sorted(instances, key=lambda i: (i["object_id"], i["instance_id"]))})
    require(seen_instances == set(by_key), "unassigned build instance (outside all plates or unsupported dialect)")
    return {"dialect": DIALECT, "plates": plates,
            "status": "observed file metadata and conservative bounds; not an approved layout plan"}


def verify(report, plan):
    fields(plan, ("schema", "dialect", "tolerance_mm", "plates"), "layout plan")
    require(type(plan["schema"]) is int and plan["schema"] == 1 and plan["dialect"] == DIALECT,
            "unsupported layout plan schema/dialect")
    tolerance = numeric(plan["tolerance_mm"])
    require(0 <= tolerance <= 0.1, "tolerance_mm must be between zero and 0.1")
    expected = plan["plates"]
    require(isinstance(expected, list) and 0 < len(expected) <= MAX_PLATES, "invalid expected plates")
    observed = describe(report)["plates"]
    actual = {p["id"]: p for p in observed}
    seen = set()
    expected_count = 0
    for plate in expected:
        fields(plate, ("id", "name", "world_box", "instances"), "expected plate")
        pid = object_id(plate["id"])
        require(pid == plate["id"] and pid not in seen and pid in actual,
                "unexpected, duplicate or noncanonical expected plate id")
        seen.add(pid)
        got = actual[pid]
        require(plate["name"] == got["name"], f"plate {pid}: name differs")
        lo, hi = box(plate["world_box"])
        wanted = plate["instances"]
        require(isinstance(wanted, list), "expected instances must be a list")
        expected_count += len(wanted)
        require(expected_count <= MAX_BUILD_ITEMS, "expected instance count limit exceeded")
        by_key = {(v["object_id"], v["instance_id"]): v for v in got["instances"]}
        expected_keys = set()
        for instance in wanted:
            fields(instance, ("object_id", "instance_id", "name", "geometry_sha256",
                              "extruder", "parts", "transform", "printable"), "expected instance")
            oid, index = instance["object_id"], instance["instance_id"]
            require(object_id(oid) == oid and type(index) is int and 0 <= index < MAX_BUILD_ITEMS,
                    "invalid expected instance identity")
            key = (oid, index)
            require(key not in expected_keys and key in by_key, f"plate {pid}: membership differs: {key}")
            expected_keys.add(key)
            item = by_key[key]
            require(type(instance["printable"]) is bool and instance["printable"],
                    "expected production instance must be printable")
            for field in ("name", "geometry_sha256", "extruder", "parts", "printable"):
                require(instance[field] == item[field], f"plate {pid} instance {key}: {field} differs")
            matrix = vector(instance["transform"], 12)
            require(all(abs(a-b) <= (LINEAR_TOLERANCE if i < 9 else tolerance)
                        for i, (a, b) in enumerate(zip(matrix, item["transform"]))),
                    f"plate {pid} instance {key}: transform differs")
            lower, upper = item["world_bounds"]
            require(all(lower[i] >= lo[i] - tolerance and upper[i] <= hi[i] + tolerance
                        for i in range(3)), f"plate {pid} instance {key}: bounds outside world_box")
        require(expected_keys == set(by_key), f"plate {pid}: unexpected instance(s)")
    require(seen == set(actual), "unexpected plate(s)")
    return {"status": "strict file layout verified; live slicer reopening required",
            "dialect": DIALECT, "plates": len(observed), "instances": expected_count,
            "limitations": ["Ordered geometry fingerprints, not general geometric equivalence.",
                            "Raw object/part extruder metadata, not effective material or painted assignments.",
                            "Conservative rectangular envelopes, not collision, clearance or printability proof."]}


def verify_file(path, plan):
    return verify(inspect(path, detailed=True), plan)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    obs = sub.add_parser("describe")
    obs.add_argument("project", type=Path)
    check = sub.add_parser("verify")
    check.add_argument("project", type=Path)
    check.add_argument("plan", type=Path)
    args = parser.parse_args(argv)
    try:
        result = (describe(inspect(args.project, detailed=True)) if args.command == "describe"
                  else verify_file(args.project, load_plan(args.plan)))
        print(json.dumps(result, ensure_ascii=True, indent=2, allow_nan=False))
        return 0
    except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError,
            ET.ParseError, zipfile.BadZipFile) as exc:
        print(f"Native layout verification failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
