"""Read-only validation of the source-derived Orca/Bambu sliced package dialect.

Checks association and bounded text structure, not firmware semantics or print safety.
"""
import collections
import hashlib
import re

from inspect_3mf import REL, MAX_BUILD_ITEMS, MAX_PLATES, MAX_MEMBER, member_path, object_id, parse

MODEL_CONFIG = "Metadata/model_settings.config"
MODEL_RELS = "Metadata/_rels/model_settings.config.rels"
SLICE_INFO = "Metadata/slice_info.config"
GCODE_REL = "http://schemas.bambulab.com/package/2021/gcode"
DIALECT = "bbs-plate-gcode-v1"
MAX_LINE = 1024 * 1024
INSTANCE = re.compile(r"[0-9]{1,10}\Z")
COMMAND = re.compile(r"^[GMT][0-9]+(?:[.\sA-Z;]|$)", re.I)
MARKERS = {
    "; HEADER_BLOCK_START": ("initial", "header"),
    "; HEADER_BLOCK_END": ("header", "after_header"),
    "; EXECUTABLE_BLOCK_START": ("after_header", "executable"),
    "; EXECUTABLE_BLOCK_END": ("executable", "after_executable"),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def plate_id(raw):
    value = object_id(raw)
    require(raw == value and int(value) <= MAX_PLATES, "invalid or noncanonical sliced plate ID")
    return value


def instance_index(raw):
    require(isinstance(raw, str) and INSTANCE.fullmatch(raw), "invalid sliced instance index")
    value = int(raw)
    require(value < MAX_BUILD_ITEMS and str(value) == raw, "invalid sliced instance index")
    return value


def metadata(node):
    values = {}
    for entry in node.findall("metadata"):
        key, value = entry.get("key"), entry.get("value")
        require(key is not None and value is not None and key not in values,
                "missing or duplicate slice metadata key")
        values[key] = value
    return values


def read_gcode(archive, name):
    info = archive.getinfo(name)
    require(not info.is_dir() and 0 < info.file_size <= MAX_MEMBER,
            f"empty or oversized G-code: {name}")
    state = "initial"
    config_return = None
    config_seen = False
    command_seen = False
    count = 0
    sha = hashlib.sha256()
    md5 = hashlib.md5(usedforsecurity=False) if name + ".md5" in archive.namelist() else None
    with archive.open(info) as stream:
        while True:
            raw = stream.readline(MAX_LINE + 1)
            if not raw:
                break  # full read also verifies the ZIP member CRC
            count += len(raw)
            require(count <= info.file_size and count <= MAX_MEMBER and len(raw) <= MAX_LINE,
                    f"G-code size or line limit exceeded: {name}")
            require(raw.endswith(b"\n"), f"unterminated G-code line: {name}")
            sha.update(raw)
            if md5 is not None:
                md5.update(raw)
            try:
                decoded = raw.decode("utf-8")
                line = decoded.strip()
            except UnicodeError as exc:
                raise ValueError(f"invalid UTF-8 G-code: {name}") from exc
            require(not any(ord(c) < 32 and c not in "\t\r\n" or ord(c) == 127 for c in decoded),
                    f"invalid control character in G-code: {name}")
            if line in MARKERS:
                before, after = MARKERS[line]
                require(state == before, f"unexpected G-code block marker: {name}")
                state = after
            elif line == "; CONFIG_BLOCK_START":
                require(state in ("after_header", "after_executable") and not config_seen,
                        f"unexpected G-code config block: {name}")
                config_return = state
                state = "config"
                config_seen = True
            elif line == "; CONFIG_BLOCK_END":
                require(state == "config", f"unexpected G-code config end: {name}")
                state = config_return
            elif line and not line.startswith(";"):
                require(state == "executable", f"unexpected text outside G-code executable block: {name}")
                if COMMAND.match(line):
                    command_seen = True
    require(count == info.file_size and state == "after_executable" and command_seen,
            f"incomplete G-code blocks or missing executable command: {name}")
    if md5 is not None:
        checksum_info = archive.getinfo(name + ".md5")
        require(checksum_info.file_size == 32, f"invalid G-code MD5 sidecar: {name}")
        with archive.open(checksum_info) as stream:
            checksum = stream.read(33)
        require(checksum.lower() == md5.hexdigest().encode("ascii"),
                f"G-code MD5 mismatch: {name}")
    return {"path": name, "bytes": count, "sha256": sha.hexdigest(),
            "md5_checked": md5 is not None}


def plate_inventory(build, plates):
    """Map each plate to its count of printable build instances, including zeros.

    Both source exporters use root resource IDs and zero-based per-object
    instance indices; plater_id and slice_info index are one-based.
    """
    require(plates, "sliced export lacks plate metadata")
    by_key = {}
    next_index = collections.Counter()
    for oid, printable in build:
        key = (oid, next_index[oid])
        next_index[oid] += 1
        by_key[key] = printable
    seen_instances, seen_plates = set(), set()
    inventory = {}
    for plate in plates:
        pid = plate_id(plate["id"])
        require(pid not in seen_plates, f"duplicate sliced plate ID: {pid}")
        seen_plates.add(pid)
        printable_count = 0
        for instance in plate["instances"]:
            key = (object_id(instance["object_id"]), instance_index(instance["instance_id"]))
            require(key not in seen_instances and key in by_key,
                    f"duplicate or unmapped sliced instance: {key}")
            seen_instances.add(key)
            printable_count += int(by_key[key])
        inventory[pid] = printable_count
    require(seen_instances == set(by_key), "unassigned sliced build instance")
    return inventory


def verify_plate_gcode(archive, names, budget, plates, inventory):
    """Require one G-code per plate with printable build instances, and no extras."""
    required = {}
    skipped = []
    for plate in plates:
        pid = plate["id"]
        printable_count = inventory[pid]
        raw = plate["gcode"]
        if printable_count == 0:
            require(raw in (None, ""), f"unexpected G-code association for nonprintable or empty plate {pid}")
            skipped.append(pid)
            continue
        require(raw, f"missing G-code association for printable plate {pid}")
        # The pinned writers store a package-root-relative metadata value,
        # not a URI relative to model_settings.config. Verify the actual
        # declared value against the documented producer naming contract.
        path = member_path(raw)
        require(raw == path and path == f"Metadata/plate_{pid}.gcode",
                f"unsupported or mismatched G-code association for plate {pid}")
        require(path not in required.values(), "duplicate plate G-code association")
        required[pid] = path
    require(required, "sliced export has no printable plates")
    actual = {name for name in names if name.lower().endswith(".gcode")}
    require(actual == set(required.values()), "missing or orphaned G-code member(s)")
    require(MODEL_RELS in names and SLICE_INFO in names, "missing sliced package relationship or slice info")
    rels = parse(archive, MODEL_RELS, budget)
    require(rels.tag == REL + "Relationships", "unsupported G-code relationships root")
    targets, ids = set(), set()
    for relation in rels:
        rid = relation.get("Id")
        require(relation.tag == REL + "Relationship" and relation.get("Type") == GCODE_REL
                and relation.get("TargetMode", "Internal") == "Internal" and rid and rid not in ids,
                "invalid, duplicate or external G-code relationship")
        ids.add(rid)
        target = member_path(relation.get("Target"), MODEL_CONFIG)
        require(target not in targets, "duplicate G-code relationship target")
        targets.add(target)
    require(targets == set(required.values()), "G-code relationship targets differ from plate associations")
    info = parse(archive, SLICE_INFO, budget)
    require(info.tag == "config", "unsupported slice info root")
    indices = set()
    for plate in info.findall("plate"):
        pid = plate_id(metadata(plate).get("index"))
        require(pid not in indices, "duplicate slice info index")
        indices.add(pid)
    require(indices == set(required), "slice info indices differ from printable plates")
    sidecars = {name for name in names if name.lower().endswith(".gcode.md5")}
    require(sidecars <= {path + ".md5" for path in required.values()}, "orphaned G-code MD5 sidecar")
    return {"dialect": DIALECT,
            "plates": [{"id": pid, **read_gcode(archive, path)}
                       for pid, path in sorted(required.items(), key=lambda row: int(row[0]))],
            "empty_or_nonprintable_plates": sorted(skipped, key=int),
            "status": "plate associations and G-code text structure verified; not print safety"}
