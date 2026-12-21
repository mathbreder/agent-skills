"""Headless OrcaSlicer CLI helper, inherits resolver, and bounded .opc extractor (stdlib only).

Source contract (docs/native-3mf-source-audit.md):
  - OrcaSlicer commit 77e54242 src/OrcaSlicer.cpp (exit codes L198-247, --info L6426-6431,
    --arrange L5148, --slice L6532, load_config_file L2267-2519)
  - OrcaSlicer #14718 / PR #15438: older CLI builds did NOT resolve multi-level `inherits`.

Safety rules:
  - Always operates on disposable temp copies and isolated --datadir.
  - Never mutates user profiles or communicates with any printer.
  - Explicitly refuses to treat --info success as plate preservation or sliceability proof.
  - Disables automatic rearrangement via --arrange 0 when preservation is required.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import tracemalloc
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from common import candidates, executable, publish, run
from inspect_3mf import (
    Budget,
    MAX_ARCHIVE,
    MAX_MEMBER,
    MAX_MEMBERS,
    MAX_TOTAL,
    REL,
    inspect as inspect_archive,
    member_path,
    parse as safe_parse_xml,
    safe_segments,
)
import native_layout
import sliced_gcode

# Exact constants from pinned OrcaSlicer 77e54242 src/libslic3r/Utils.hpp L38-90
ORCA_EXIT_CODES: dict[int, str] = {
    0: "CLI_SUCCESS",
    -1: "CLI_ENVIRONMENT_ERROR",
    -2: "CLI_INVALID_PARAMS",
    -3: "CLI_FILE_NOTFOUND",
    -4: "CLI_FILELIST_INVALID_ORDER",
    -5: "CLI_CONFIG_FILE_ERROR",
    -6: "CLI_DATA_FILE_ERROR",
    -7: "CLI_INVALID_PRINTER_TECH",
    -8: "CLI_UNSUPPORTED_OPERATION",
    -9: "CLI_COPY_OBJECTS_ERROR",
    -10: "CLI_SCALE_TO_FIT_ERROR",
    -11: "CLI_EXPORT_STL_ERROR",
    -12: "CLI_EXPORT_OBJ_ERROR",
    -13: "CLI_EXPORT_3MF_ERROR",
    -14: "CLI_OUT_OF_MEMORY",
    -15: "CLI_3MF_NOT_SUPPORT_MACHINE_CHANGE",
    -16: "CLI_3MF_NEW_MACHINE_NOT_SUPPORTED",
    -17: "CLI_PROCESS_NOT_COMPATIBLE",
    -18: "CLI_INVALID_VALUES_IN_3MF",
    -19: "CLI_POSTPROCESS_NOT_SUPPORTED",
    -20: "CLI_PRINTABLE_SIZE_REDUCED",
    -21: "CLI_OBJECT_ARRANGE_FAILED",
    -22: "CLI_OBJECT_ORIENT_FAILED",
    -23: "CLI_MODIFIED_PARAMS_TO_PRINTER",
    -24: "CLI_FILE_VERSION_NOT_SUPPORTED",
    -25: "CLI_EXPORT_STATISTICS_ERROR",
    -50: "CLI_NO_SUITABLE_OBJECTS",
    -51: "CLI_VALIDATE_ERROR",
    -52: "CLI_OBJECTS_PARTLY_INSIDE",
    -53: "CLI_EXPORT_CACHE_DIRECTORY_CREATE_FAILED",
    -54: "CLI_EXPORT_CACHE_WRITE_FAILED",
    -55: "CLI_IMPORT_CACHE_NOT_FOUND",
    -56: "CLI_IMPORT_CACHE_DATA_CAN_NOT_USE",
    -57: "CLI_IMPORT_CACHE_LOAD_FAILED",
    -58: "CLI_SLICING_TIME_EXCEEDS_LIMIT",
    -59: "CLI_TRIANGLE_COUNT_EXCEEDS_LIMIT",
    -60: "CLI_NO_SUITABLE_OBJECTS_AFTER_SKIP",
    -61: "CLI_FILAMENT_NOT_MATCH_BED_TYPE",
    -62: "CLI_FILAMENTS_DIFFERENT_TEMP",
    -63: "CLI_OBJECT_COLLISION_IN_SEQ_PRINT",
    -64: "CLI_OBJECT_COLLISION_IN_LAYER_PRINT",
    -65: "CLI_SPIRAL_MODE_INVALID_PARAMS",
    -66: "CLI_FILAMENT_CAN_NOT_MAP",
    -67: "CLI_ONLY_ONE_TPU_SUPPORTED",
    -68: "CLI_FILAMENTS_NOT_SUPPORTED_BY_EXTRUDER",
    -69: "CLI_MIXED_FILAMENT_INVALID",
    -100: "CLI_SLICING_ERROR",
    -101: "CLI_GCODE_PATH_CONFLICTS",
    -102: "CLI_GCODE_PATH_IN_UNPRINTABLE_AREA",
}


def decode_exit_code(returncode: int) -> dict[str, Any]:
    """Decode raw subprocess exit code into canonical pinned OrcaSlicer enum name.

    Handles direct signed negative codes, POSIX 8-bit unsigned wrap (128..255),
    and Windows 32-bit unsigned two's-complement wrap (0x80000000..0xFFFFFFFF).
    """
    if returncode in ORCA_EXIT_CODES:
        return {
            "raw_returncode": returncode,
            "canonical_code": returncode,
            "exit_name": ORCA_EXIT_CODES[returncode],
        }
    if 0x80000000 <= returncode <= 0xFFFFFFFF:
        signed32 = returncode - 0x100000000
        if signed32 in ORCA_EXIT_CODES:
            return {
                "raw_returncode": returncode,
                "canonical_code": signed32,
                "exit_name": ORCA_EXIT_CODES[signed32],
            }
    if 128 <= returncode <= 255:
        signed8 = returncode - 256
        if signed8 in ORCA_EXIT_CODES:
            return {
                "raw_returncode": returncode,
                "canonical_code": signed8,
                "exit_name": ORCA_EXIT_CODES[signed8],
            }
    return {
        "raw_returncode": returncode,
        "canonical_code": None,
        "exit_name": "UNKNOWN_EXIT_CODE",
    }

BOOKKEEPING_KEYS = frozenset({
    "inherits",
    "compatible_printers",
    "compatible_prints",
    "compatible_printers_condition",
    "compatible_prints_condition",
    "inherits_group",
    "print_compatible_printers",
})

FLAG_RE = re.compile(r"(?<![A-Za-z0-9_])--[a-z][a-z0-9-]*")


def detect_orca_binary(explicit: str | None = None) -> str:
    return executable(
        explicit,
        "ORCASLICER",
        ("orca-slicer", "orca-slicer.exe", "OrcaSlicer"),
        candidates("OrcaSlicer", ("orca-slicer", "orca-slicer.exe", "OrcaSlicer"), "OrcaSlicer"),
    )


def _load_json_obj(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"profile must be a JSON object: {path}")
    return data


def _validate_finite_json(value: Any, path_label: str) -> None:
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f"non-finite numeric value in {path_label}")
    if isinstance(value, list):
        for item in value:
            _validate_finite_json(item, path_label)
    elif isinstance(value, dict):
        for k, v in value.items():
            _validate_finite_json(v, f"{path_label}.{k}")


def resolve_profile_chain(
    profile_path: str | Path,
    search_dirs: list[str | Path] | None = None,
    *,
    strip_bookkeeping: bool = True,
) -> dict[str, Any]:
    """Recursively resolve `inherits` root-to-leaf, detecting cycles and missing parents.

    Returns {
      "effective": <merged dict with inherits removed when strip_bookkeeping=True>,
      "chain": [<root_name>, ..., <leaf_name>],
      "files": [<root_path>, ..., <leaf_path>],
      "bookkeeping_stripped": [<keys>],
    }.
    """
    leaf = Path(profile_path).resolve(strict=True)
    dirs = [leaf.parent] + [Path(d).resolve() for d in (search_dirs or [])]

    def find_parent(name: str, current_dir: Path) -> Path:
        # Directory-scoped first (matches OrcaSlicer #14718 recommendation to avoid cross-vendor collisions)
        scoped = current_dir / f"{name}.json"
        if scoped.is_file():
            return scoped.resolve()
        for base in dirs:
            candidate = base / f"{name}.json"
            if candidate.is_file():
                return candidate.resolve()
            # Also allow one level of vendor subdir search
            if base.is_dir():
                matches = sorted(base.rglob(f"{name}.json"))
                if len(matches) == 1:
                    return matches[0].resolve()
                if len(matches) > 1:
                    raise ValueError(
                        f"ambiguous inherits parent {name!r}: found {len(matches)} matches across search_dirs"
                    )
        raise ValueError(f"missing inherits parent preset: {name!r}")

    active: list[Path] = []
    ordered_files: list[Path] = []
    ordered_names: list[str] = []

    def walk(path: Path) -> None:
        if path in active:
            cycle = " -> ".join(p.stem for p in active + [path])
            raise ValueError(f"cyclic profile inheritance detected: {cycle}")
        data = _load_json_obj(path)
        _validate_finite_json(data, str(path))
        active.append(path)
        parent_name = data.get("inherits")
        if parent_name:
            if not isinstance(parent_name, str) or not parent_name.strip():
                raise ValueError(f"invalid 'inherits' value in {path}: {parent_name!r}")
            parent_path = find_parent(parent_name.strip(), path.parent)
            walk(parent_path)
        active.pop()
        ordered_files.append(path)
        ordered_names.append(str(data.get("name") or path.stem))

    walk(leaf)

    effective: dict[str, Any] = {}
    for fp in ordered_files:
        effective.update(_load_json_obj(fp))

    stripped: list[str] = []
    if strip_bookkeeping:
        for key in sorted(BOOKKEEPING_KEYS):
            if key in effective:
                stripped.append(key)
                effective.pop(key, None)

    return {
        "effective": effective,
        "chain": ordered_names,
        "files": [str(p) for p in ordered_files],
        "bookkeeping_stripped": stripped,
    }


def inspect_opc(opc_path: str | Path) -> dict[str, Any]:
    """List and validate member paths in a bounded .opc / .3mf archive without extracting."""
    p = Path(opc_path)
    if not p.is_file():
        raise ValueError(f"OPC archive not found: {p}")
    if p.stat().st_size > MAX_ARCHIVE:
        raise ValueError("OPC archive exceeds size limit")
    with zipfile.ZipFile(p) as archive:
        infos = archive.infolist()
        if len(infos) > MAX_MEMBERS:
            raise ValueError("OPC member count exceeds limit")
        members = []
        for info in infos:
            safe_segments(info.filename, directory=info.is_dir())
            if info.file_size > MAX_MEMBER:
                raise ValueError(f"OPC member exceeds size limit: {info.filename}")
            members.append({"name": info.filename, "size": info.file_size, "is_dir": info.is_dir()})
    return {"archive": str(p), "member_count": len(members), "members": members}


def extract_opc(opc_path: str | Path, dest_dir: str | Path) -> list[str]:
    """Atomically extract bounded .opc contents into a NEW dest_dir (no clobber/symlinks/ZipSlip)."""
    p = Path(opc_path)
    dest = Path(dest_dir)
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(f"destination already exists: {dest}")
    if not dest.parent.is_dir():
        raise ValueError(f"destination parent directory does not exist: {dest.parent}")
    if not p.is_file():
        raise ValueError(f"OPC archive not found: {p}")
    if p.stat().st_size > MAX_ARCHIVE:
        raise ValueError("OPC archive exceeds size limit")

    with zipfile.ZipFile(p) as archive:
        infos = archive.infolist()
        if len(infos) > MAX_MEMBERS:
            raise ValueError("OPC member count exceeds limit")
        # Full preflight validation before creating any file on disk
        planned: list[tuple[zipfile.ZipInfo, str]] = []
        seen_files: set[str] = set()
        total_declared = 0
        for info in infos:
            mode_bits = info.external_attr >> 16
            if stat.S_ISLNK(mode_bits):
                raise ValueError(f"OPC archive contains unsupported symlink entry: {info.filename}")
            safe_name = safe_segments(info.filename, directory=info.is_dir())
            if info.file_size < 0 or info.file_size > MAX_MEMBER:
                raise ValueError(f"OPC member exceeds size limit: {info.filename}")
            total_declared += info.file_size
            if total_declared > MAX_TOTAL:
                raise ValueError("OPC uncompressed archive exceeds size limit")
            if not info.is_dir():
                folded = safe_name.casefold()
                if folded in seen_files:
                    raise ValueError(f"OPC archive contains duplicate path: {info.filename}")
                seen_files.add(folded)
            planned.append((info, safe_name))

        staging = Path(tempfile.mkdtemp(dir=dest.parent, prefix=".opc-extract-"))
        staging_resolved = staging.resolve()
        extracted_rel: list[str] = []
        total_written = 0
        try:
            for info, safe_name in planned:
                target = (staging_resolved / safe_name).resolve()
                if not target.is_relative_to(staging_resolved):
                    raise ValueError(f"OPC extraction escapes destination: {info.filename}")
                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    member_written = 0
                    with archive.open(info) as src, target.open("xb") as out:
                        while True:
                            chunk = src.read(65536)
                            if not chunk:
                                break
                            member_written += len(chunk)
                            total_written += len(chunk)
                            if member_written > MAX_MEMBER:
                                raise ValueError(f"OPC member exceeds streamed size limit: {info.filename}")
                            if total_written > MAX_TOTAL:
                                raise ValueError("OPC uncompressed stream exceeds size limit")
                            out.write(chunk)
                    extracted_rel.append(safe_name)
            if dest.exists() or dest.is_symlink():
                raise FileExistsError(f"destination already exists: {dest}")
            os.rename(staging, dest)
        except BaseException:
            shutil.rmtree(staging, ignore_errors=True)
            raise
    return [str(dest / rel) for rel in extracted_rel]


def probe_cli(binary: str, timeout: int = 30) -> dict[str, Any]:
    """Probe advertised CLI flags via --help without modifying any files."""
    res = run([binary, "--help"], timeout)
    combined = (res.stdout or "") + "\n" + (res.stderr or "")
    flags = sorted(set(FLAG_RE.findall(combined)))
    help_empty = not combined.strip()
    decoded = decode_exit_code(res.returncode)
    if res.returncode == 0 and flags:
        status = "advertised"
    elif res.returncode == 0 and help_empty:
        status = "empty_help_unverified"
    else:
        status = "probe_failed"
    return {
        "binary": binary,
        "returncode": res.returncode,
        "canonical_exit_code": decoded["canonical_code"],
        "exit_name": decoded["exit_name"],
        "help_empty": help_empty,
        "flag_probe_status": status,
        "flags": flags,
        "supports_arrange_flag": "--arrange" in flags,
        "supports_slice_flag": "--slice" in flags,
        "supports_export_3mf": "--export-3mf" in flags,
        "supports_datadir": "--datadir" in flags,
        "supports_load_settings": "--load-settings" in flags,
        "supports_load_filaments": "--load-filaments" in flags,
        "supports_info": "--info" in flags,
        "help_excerpt": combined[:2000],
    }


def parse_slice_info(archive_path: str | Path) -> list[dict[str, Any]]:
    """Parse Metadata/slice_info.config from a sliced .3mf archive."""
    with zipfile.ZipFile(archive_path) as archive:
        if "Metadata/slice_info.config" not in archive.namelist():
            return []
        root = ET.fromstring(archive.read("Metadata/slice_info.config"))
    plates: list[dict[str, Any]] = []
    for plate_el in root.findall("plate"):
        meta = {m.get("key"): m.get("value") for m in plate_el.findall("metadata") if m.get("key")}
        filaments = [dict(f.attrib) for f in plate_el.findall("filament")]
        plates.append({
            "index": meta.get("index"),
            "prediction_seconds": meta.get("prediction"),
            "weight_grams": meta.get("weight"),
            "filaments": filaments,
            "metadata": meta,
        })
    return plates


def compare_layout_and_materials(
    input_3mf: str | Path,
    output_3mf: str | Path,
    *,
    tolerance_mm: float = 0.1,
) -> dict[str, Any]:
    """Compare plate membership, names, extruder bindings, and world bounds between input and output 3MFs."""
    diffs: list[str] = []
    in_desc = native_layout.describe(inspect_archive(input_3mf, detailed=True))
    out_desc = native_layout.describe(inspect_archive(output_3mf, detailed=True))

    in_plates = {p["id"]: p for p in in_desc["plates"]}
    out_plates = {p["id"]: p for p in out_desc["plates"]}
    if set(in_plates) != set(out_plates):
        diffs.append(f"plate IDs differ: input={sorted(in_plates)} output={sorted(out_plates)}")
    else:
        for pid in sorted(in_plates):
            ip, op = in_plates[pid], out_plates[pid]
            if ip["name"] != op["name"]:
                diffs.append(f"plate {pid}: name differs ({ip['name']!r} vs {op['name']!r})")
            if len(ip["instances"]) != len(op["instances"]):
                diffs.append(f"plate {pid}: instance count differs ({len(ip['instances'])} vs {len(op['instances'])})")
                continue
            for i_inst, o_inst in zip(ip["instances"], op["instances"]):
                if i_inst["name"] != o_inst["name"]:
                    diffs.append(f"plate {pid}: object name differs ({i_inst['name']!r} vs {o_inst['name']!r})")
                if i_inst["extruder"] != o_inst["extruder"]:
                    diffs.append(
                        f"plate {pid} {i_inst['name']}: extruder differs ({i_inst['extruder']} vs {o_inst['extruder']})"
                    )
                i_parts = [(p["name"], p["extruder"], p["subtype"]) for p in i_inst["parts"]]
                o_parts = [(p["name"], p["extruder"], p["subtype"]) for p in o_inst["parts"]]
                if i_parts != o_parts:
                    diffs.append(f"plate {pid} {i_inst['name']}: part material/subtype bindings differ")
                if (i_inst["object_id"], i_inst["instance_id"]) != (o_inst["object_id"], o_inst["instance_id"]):
                    diffs.append(
                        f"plate {pid} {i_inst['name']}: instance identity differs "
                        f"({(i_inst['object_id'], i_inst['instance_id'])} vs {(o_inst['object_id'], o_inst['instance_id'])})"
                    )
                if i_inst.get("geometry_sha256") != o_inst.get("geometry_sha256"):
                    diffs.append(f"plate {pid} {i_inst['name']}: geometry fingerprint differs")
                if i_inst.get("printable") != o_inst.get("printable"):
                    diffs.append(f"plate {pid} {i_inst['name']}: printable flag differs")
                i_tf, o_tf = list(i_inst["transform"]), list(o_inst["transform"])
                if len(i_tf) != 12 or len(o_tf) != 12:
                    diffs.append(f"plate {pid} {i_inst['name']}: transform is not a 12-value affine matrix")
                else:
                    # First nine values are the linear (rotation/scale) part; last three are translation.
                    lin_delta = max(abs(a - b) for a, b in zip(i_tf[:9], o_tf[:9]))
                    trans_delta = max(abs(a - b) for a, b in zip(i_tf[9:], o_tf[9:]))
                    if lin_delta > 1e-4:
                        diffs.append(
                            f"plate {pid} {i_inst['name']}: orientation/scale matrix changed (max delta {lin_delta:.6f})"
                        )
                    if trans_delta > tolerance_mm:
                        diffs.append(
                            f"plate {pid} {i_inst['name']}: translation shifted by {trans_delta:.4f} mm > {tolerance_mm:.4f} mm"
                        )
                ilo, ihi = i_inst["world_bounds"]
                olo, ohi = o_inst["world_bounds"]
                max_delta = max(abs(a - b) for a, b in zip(ilo + ihi, olo + ohi))
                if max_delta > tolerance_mm:
                    diffs.append(
                        f"plate {pid} {i_inst['name']}: world bounds shifted by {max_delta:.4f} mm > {tolerance_mm:.4f} mm"
                    )
    return {
        "preserved": len(diffs) == 0,
        "tolerance_mm": tolerance_mm,
        "diffs": diffs,
    }


def verify_sliced_output(output_3mf: str | Path, *, plate_index: int = 0) -> dict[str, Any]:
    """Verify G-code associations, text structure, and slice_info.config on a sliced .3mf."""
    out_path = Path(output_3mf)
    if plate_index == 0:
        report = inspect_archive(out_path, detailed=True, verify_sliced=True)
        return {
            "mode": "all_plates",
            "sliced_gcode": report["sliced_plates"],
            "slice_info": parse_slice_info(out_path),
        }

    pid_str = str(plate_index)
    expected_gcode = f"Metadata/plate_{pid_str}.gcode"
    budget = Budget()
    with zipfile.ZipFile(out_path) as archive:
        names = set(archive.namelist())
        if expected_gcode not in names:
            raise ValueError(f"missing expected G-code for plate {pid_str}: {expected_gcode}")
        if sliced_gcode.MODEL_CONFIG not in names or sliced_gcode.MODEL_RELS not in names or sliced_gcode.SLICE_INFO not in names:
            raise ValueError("missing sliced package metadata/rels/slice_info")
        cfg = safe_parse_xml(archive, sliced_gcode.MODEL_CONFIG, budget)
        matched_plate = False
        for plate_el in cfg.findall("plate"):
            meta = sliced_gcode.metadata(plate_el)
            if meta.get("plater_id") == pid_str:
                matched_plate = True
                if meta.get("gcode_file") != expected_gcode:
                    raise ValueError(
                        f"plate {pid_str}: expected gcode_file={expected_gcode!r}, got {meta.get('gcode_file')!r}"
                    )
        if not matched_plate:
            raise ValueError(f"plate {pid_str} not found in {sliced_gcode.MODEL_CONFIG}")
        rels = safe_parse_xml(archive, sliced_gcode.MODEL_RELS, budget)
        if rels.tag != REL + "Relationships":
            raise ValueError("invalid model_settings.config.rels root")
        targets = {
            member_path(r.get("Target"), sliced_gcode.MODEL_CONFIG)
            for r in rels
            if r.tag == REL + "Relationship" and r.get("Type") == sliced_gcode.GCODE_REL
        }
        if expected_gcode not in targets:
            raise ValueError(f"missing G-code relationship target for plate {pid_str}: {expected_gcode}")
        slice_info = parse_slice_info(out_path)
        if not any(str(p.get("index")) == pid_str for p in slice_info):
            raise ValueError(f"slice_info.config missing entry for plate {pid_str}")
        gcode_report = sliced_gcode.read_gcode(archive, expected_gcode)
    return {
        "mode": "single_plate",
        "plate_index": plate_index,
        "plate_gcode": gcode_report,
        "slice_info": slice_info,
    }


def _read_src_plate_ids(src_3mf: Path) -> set[str]:
    if not zipfile.is_zipfile(src_3mf):
        return set()
    budget = Budget()
    with zipfile.ZipFile(src_3mf) as archive:
        if "Metadata/model_settings.config" not in archive.namelist():
            return set()
        cfg = safe_parse_xml(archive, "Metadata/model_settings.config", budget)
    ids: set[str] = set()
    for plate_el in cfg.findall("plate"):
        meta = {m.get("key"): m.get("value") for m in plate_el.findall("metadata") if m.get("key")}
        if meta.get("plater_id"):
            ids.add(str(meta["plater_id"]))
    return ids


def run_cli_operation(
    binary: str,
    input_3mf: str | Path,
    output_3mf: str | Path | None = None,
    *,
    mode: str = "export",  # "export" | "slice" | "info"
    plate_index: int = 0,
    preserve_layout: bool = True,
    arrange: bool = False,
    settings_files: list[str | Path] | None = None,
    filament_files: list[str | Path] | None = None,
    profile_search_dirs: list[str | Path] | None = None,
    verified_flag_contract: dict[str, Any] | None = None,
    verify_output: bool = True,
    layout_tolerance_mm: float = 0.1,
    timeout: int = 300,
) -> dict[str, Any]:
    """Run OrcaSlicer CLI strictly on disposable temp copies, flattened profiles, and isolated --datadir."""
    if mode not in ("export", "slice", "info"):
        raise ValueError(f"unsupported CLI mode: {mode!r}")
    if isinstance(plate_index, bool) or not isinstance(plate_index, int) or plate_index < 0:
        raise ValueError(f"plate_index must be a non-negative integer (0=all, N=plate N), got {plate_index!r}")
    src = Path(input_3mf).resolve(strict=True)
    if preserve_layout and arrange:
        raise ValueError("cannot combine preserve_layout=True with arrange=True")
    if mode == "slice" and plate_index > 0:
        src_plates = _read_src_plate_ids(src)
        if src_plates and str(plate_index) not in src_plates:
            raise ValueError(
                f"plate_index {plate_index} not found in source project plates: {sorted(src_plates)}"
            )

    probe = probe_cli(binary, min(timeout, 30))
    if probe["flag_probe_status"] == "advertised":
        effective_flags = set(probe["flags"])
        flag_source = "probed_help"
    elif (
        probe["help_empty"]
        and isinstance(verified_flag_contract, dict)
        and isinstance(verified_flag_contract.get("version"), str)
        and verified_flag_contract["version"].strip()
        and isinstance(verified_flag_contract.get("verified_flags"), list)
        and verified_flag_contract["verified_flags"]
    ):
        effective_flags = {str(f) for f in verified_flag_contract["verified_flags"]}
        flag_source = f"verified_contract:{verified_flag_contract['version'].strip()}"
    else:
        raise ValueError(
            "CLI --help returned no verifiable flags; refusing unverified execution "
            "(supply an explicit verified_flag_contract for builds with empty --help)"
        )

    required_flags = ["--datadir"]
    if mode == "info":
        required_flags.append("--info")
    elif mode == "export":
        required_flags.extend(["--export-3mf", "--arrange"])
    elif mode == "slice":
        required_flags.extend(["--slice", "--export-3mf", "--arrange"])
    if settings_files:
        required_flags.append("--load-settings")
    if filament_files:
        required_flags.append("--load-filaments")

    missing_flags = [f for f in required_flags if f not in effective_flags]
    if missing_flags:
        raise ValueError(
            f"CLI does not support required flag(s) ({flag_source}): {', '.join(missing_flags)}"
        )

    tracemalloc.start()
    t0 = time.perf_counter()
    try:
        with tempfile.TemporaryDirectory(prefix="orca-cli-isolated-") as tmp:
            tmp_path = Path(tmp)
            datadir = tmp_path / "datadir"
            datadir.mkdir()
            disposable_in = tmp_path / src.name
            shutil.copy2(src, disposable_in)
            disposable_out = tmp_path / ("out.gcode.3mf" if mode == "slice" else "out.3mf")

            resolved_settings_paths: list[str] = []
            resolved_settings_chains: list[list[str]] = []
            resolved_filament_paths: list[str] = []
            resolved_filament_chains: list[list[str]] = []
            if settings_files or filament_files:
                resolved_dir = tmp_path / "resolved_profiles"
                resolved_dir.mkdir()
                for idx, sf in enumerate(settings_files or [], 1):
                    resolved = resolve_profile_chain(sf, search_dirs=profile_search_dirs, strip_bookkeeping=True)
                    if "inherits" in resolved["effective"]:
                        raise ValueError(f"resolved settings profile #{idx} still contains 'inherits'")
                    out_json = resolved_dir / f"settings_{idx}_{Path(sf).stem}.json"
                    out_json.write_text(json.dumps(resolved["effective"], ensure_ascii=False, indent=2), encoding="utf-8")
                    resolved_settings_paths.append(str(out_json))
                    resolved_settings_chains.append(resolved["chain"])
                for idx, ff in enumerate(filament_files or [], 1):
                    resolved = resolve_profile_chain(ff, search_dirs=profile_search_dirs, strip_bookkeeping=True)
                    if "inherits" in resolved["effective"]:
                        raise ValueError(f"resolved filament profile #{idx} still contains 'inherits'")
                    out_json = resolved_dir / f"filament_{idx}_{Path(ff).stem}.json"
                    out_json.write_text(json.dumps(resolved["effective"], ensure_ascii=False, indent=2), encoding="utf-8")
                    resolved_filament_paths.append(str(out_json))
                    resolved_filament_chains.append(resolved["chain"])

            cmd = [binary, "--datadir", str(datadir)]
            if resolved_settings_paths:
                cmd += ["--load-settings", ";".join(resolved_settings_paths)]
            if resolved_filament_paths:
                cmd += ["--load-filaments", ";".join(resolved_filament_paths)]
            if mode == "info":
                cmd += ["--info", str(disposable_in)]
            else:
                cmd += ["--arrange", "1" if arrange else "0"]
                if mode == "slice":
                    cmd += ["--slice", str(plate_index)]
                cmd += ["--export-3mf", str(disposable_out), str(disposable_in)]

            res = run(cmd, timeout, cwd=str(tmp_path))
            wall_s = time.perf_counter() - t0
            _, peak_bytes = tracemalloc.get_traced_memory()
            decoded = decode_exit_code(res.returncode)

            report: dict[str, Any] = {
                "mode": mode,
                "command": cmd,
                "flag_source": flag_source,
                "returncode": res.returncode,
                "canonical_exit_code": decoded["canonical_code"],
                "exit_name": decoded["exit_name"],
                "wall_time_s": round(wall_s, 4),
                "python_peak_bytes": peak_bytes,
                "stdout_excerpt": (res.stdout or "")[:2000],
                "stderr_excerpt": (res.stderr or "")[:2000],
                "resolved_settings_chains": resolved_settings_chains,
                "resolved_filament_chains": resolved_filament_chains,
                "verification_failed": False,
                "acceptance_sufficient": False,
            }

            if mode == "info":
                report["notice"] = (
                    "CLI --info does NOT establish plate preservation, material bindings, "
                    "or sliceability; never use --info alone for acceptance."
                )
                return report

            if res.returncode != 0 or not disposable_out.is_file():
                report["verification_failed"] = True
                report["error"] = "CLI execution failed or produced no output archive"
                return report

            if verify_output:
                try:
                    layout_cmp = compare_layout_and_materials(
                        disposable_in, disposable_out, tolerance_mm=layout_tolerance_mm
                    )
                    report["layout_comparison"] = layout_cmp
                    if preserve_layout and not layout_cmp["preserved"]:
                        report["verification_failed"] = True
                        report["error"] = "CLI output did not preserve layout or material bindings"
                except ValueError as exc:
                    report["layout_comparison"] = {"preserved": False, "diffs": [str(exc)]}
                    report["verification_failed"] = True
                    report["error"] = f"layout/material verification failed: {exc}"

            if mode == "slice":
                report["slice_info"] = parse_slice_info(disposable_out)
                if verify_output:
                    try:
                        report["gcode_verification"] = verify_sliced_output(
                            disposable_out, plate_index=plate_index
                        )
                    except (ValueError, KeyError, zipfile.BadZipFile, ET.ParseError) as exc:
                        report["gcode_verification"] = {"verified": False, "error": str(exc)}
                        report["verification_failed"] = True
                        report["error"] = f"sliced G-code verification failed: {exc}"

            if report["verification_failed"]:
                return report

            if output_3mf is not None:
                dest = Path(output_3mf)
                publish(disposable_out, dest)
                report["output"] = str(dest)

            report["acceptance_sufficient"] = False  # requires independent validator + native reopen
            return report
    finally:
        tracemalloc.stop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    res_cmd = sub.add_parser("resolve-profile", help="Flatten inherits chain into a new JSON file")
    res_cmd.add_argument("profile", type=Path)
    res_cmd.add_argument("--search-dir", action="append", default=[])
    res_cmd.add_argument("--output", type=Path)

    opc_cmd = sub.add_parser("inspect-opc", help="List and validate .opc archive entries")
    opc_cmd.add_argument("archive", type=Path)

    ext_cmd = sub.add_parser("extract-opc", help="Safely extract .opc archive entries")
    ext_cmd.add_argument("archive", type=Path)
    ext_cmd.add_argument("--dest", required=True, type=Path)

    probe_cmd = sub.add_parser("probe", help="Probe installed OrcaSlicer CLI flags")
    probe_cmd.add_argument("--executable")

    args = parser.parse_args(argv)
    try:
        if args.command == "resolve-profile":
            out = resolve_profile_chain(args.profile, args.search_dir)
            if args.output:
                if args.output.exists() or args.output.is_symlink():
                    raise FileExistsError(f"output already exists: {args.output}")
                args.output.write_text(
                    json.dumps(out["effective"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
                )
            print(json.dumps({"chain": out["chain"], "files": out["files"], "bookkeeping_stripped": out["bookkeeping_stripped"]}, indent=2))
        elif args.command == "inspect-opc":
            print(json.dumps(inspect_opc(args.archive), indent=2))
        elif args.command == "extract-opc":
            files = extract_opc(args.archive, args.dest)
            print(json.dumps({"extracted_count": len(files), "dest": str(args.dest)}, indent=2))
        elif args.command == "probe":
            print(json.dumps(probe_cli(detect_orca_binary(args.executable)), indent=2))
        return 0
    except (OSError, ValueError, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        print(f"Orca CLI error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
