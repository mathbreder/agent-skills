"""Bambu Studio project preparation with explicit local profiles and validation.

Never sends a job to a printer. No vendor profile, credentials or copied upstream code.
"""
import argparse
import json
import math
import subprocess
import sys
import tempfile
import zipfile
from decimal import Decimal, InvalidOperation
from pathlib import Path
from xml.etree import ElementTree as ET

from common import publish
from slicer_export import detect, export, parse_printable_plates

# Process-only starting points, not calibrated profiles or strength guarantees.
PRESETS = {
    "default": {"layer_height": "0.20", "wall_loops": "3", "sparse_infill_density": "20%", "sparse_infill_pattern": "gyroid"},
    "solid": {"layer_height": "0.20", "wall_loops": "4", "sparse_infill_density": "100%", "sparse_infill_pattern": "rectilinear"},
    "fast": {"layer_height": "0.28", "wall_loops": "2", "sparse_infill_density": "10%", "sparse_infill_pattern": "gyroid"},
    "fine": {"layer_height": "0.12", "wall_loops": "3", "sparse_infill_density": "20%", "sparse_infill_pattern": "gyroid"},
    "strong": {"layer_height": "0.20", "wall_loops": "5", "sparse_infill_density": "40%", "sparse_infill_pattern": "cubic"},
}
# Explicit allowlist: never alter machine, temperature, custom G-code, network or motion limits.
ALLOWED = {
    "layer_height", "initial_layer_print_height", "wall_loops", "top_shell_layers",
    "bottom_shell_layers", "sparse_infill_density", "sparse_infill_pattern",
    "enable_support", "support_type", "brim_type", "brim_width",
    "ironing_type", "ironing_flow", "ironing_speed", "ironing_pattern",
    "ironing_spacing", "ironing_direction", "ironing_inset",
}
PATTERNS = {"gyroid", "cubic", "rectilinear", "zig-zag", "grid", "honeycomb", "concentric"}


def unique_pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate profile key: {key}")
        obj[key] = value
    return obj


def read_json(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique_pairs)
    if not isinstance(data, dict):
        raise ValueError("profile must be a JSON object")
    return data


def scalar(value):
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float, str)):
        text = str(value)
        if text and all(ord(c) >= 32 and ord(c) != 127 for c in text):
            if isinstance(value, float) and not math.isfinite(value):
                raise ValueError("non-finite setting")
            return text
    raise ValueError("setting must be a finite scalar")


def number(value, *, percent=False):
    text = scalar(value)
    if percent:
        if not text.endswith("%"):
            raise ValueError("percentage requires % suffix")
        text = text[:-1]
    try:
        result = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError("invalid numeric setting") from exc
    if not result.is_finite():
        raise ValueError("non-finite numeric setting")
    return result


def check_value(key, value):
    value = scalar(value)
    if key in {"layer_height", "initial_layer_print_height", "ironing_spacing", "ironing_speed"}:
        if number(value) <= 0:
            raise ValueError(f"{key} must be positive")
    elif key in {"wall_loops", "top_shell_layers", "bottom_shell_layers"}:
        n = number(value)
        if n < 0 or n != n.to_integral_value() or (key == "wall_loops" and n < 1):
            raise ValueError(f"invalid layer count: {key}")
    elif key in {"sparse_infill_density", "ironing_flow"}:
        if not 0 <= number(value, percent=True) <= 100:
            raise ValueError(f"{key} outside 0-100%")
    elif key in {"brim_width", "ironing_inset"}:
        if number(value) < 0:
            raise ValueError(f"{key} must be non-negative")
    elif key == "ironing_direction":
        number(value)
    elif key == "enable_support" and value not in {"0", "1"}:
        raise ValueError("enable_support requires 0 or 1")
    elif key == "sparse_infill_pattern" and value not in PATTERNS:
        raise ValueError("unsupported infill pattern in this helper")
    elif key == "ironing_type" and value not in {"no ironing", "top", "topmost", "all solid"}:
        raise ValueError("unknown ironing mode")
    return value


def prepare(process, preset=None, overrides=None):
    profile = read_json(process)
    if profile.get("type") != "process":
        raise ValueError("expected a Bambu process profile with type=process")
    if profile.get("inherits"):
        raise ValueError("use a fully resolved process profile; inheritance is version-specific")
    if preset is not None and preset not in PRESETS:
        raise ValueError("unknown preset")
    changes = dict(PRESETS[preset]) if preset else {}
    if overrides is not None:
        if not isinstance(overrides, dict):
            raise ValueError("overrides must be a JSON object")
        changes.update(overrides)
    applied = {}
    for key, value in changes.items():
        if key not in ALLOWED:
            raise ValueError(f"unsupported process override: {key}")
        if key not in profile or not isinstance(profile[key], (str, int, float, bool)):
            raise ValueError(f"setting missing or non-scalar in base profile: {key}")
        applied[key] = check_value(key, value)
        # Bambu exported process profiles typically use strings.
        profile[key] = applied[key]
    if "sparse_infill_density" in applied or "sparse_infill_pattern" in applied:
        if number(profile.get("sparse_infill_density", ""), percent=True) == 100:
            if profile.get("sparse_infill_pattern") not in {"rectilinear", "zig-zag"}:
                raise ValueError("100% infill requires an explicit supported solid-compatible pattern")
    return profile, applied


def validate_profile(path, expected):
    data = read_json(path)
    if data.get("type") != expected or data.get("inherits"):
        raise ValueError(f"use a fully resolved {expected} profile")
    return data


def equivalent(actual, expected):
    # Compare numeric formatting (0.20 vs 0.2) but not different units or enums.
    actual, expected = scalar(actual), scalar(expected)
    if actual == expected:
        return True
    try:
        if actual.endswith("%") != expected.endswith("%"):
            return False
        return number(actual, percent=actual.endswith("%")) == number(expected, percent=expected.endswith("%"))
    except ValueError:
        return False


def verify_project(path, report, applied, plate_names=None, sequence=None):
    with zipfile.ZipFile(path) as archive:
        data = json.loads(archive.read("Metadata/project_settings.config"), object_pairs_hook=unique_pairs)
    if not isinstance(data, dict):
        raise ValueError("invalid embedded project settings")
    for key, expected in applied.items():
        if key not in data or not equivalent(data[key], expected):
            raise ValueError(f"export did not preserve requested setting: {key}")
    plates = report["plates_metadata"]
    if plate_names is not None and [p["name"] for p in plates] != plate_names:
        raise ValueError("native plate names/order differ; use a verified slicer template")
    if sequence is not None:
        for plate in plates:
            effective = plate.get("print_sequence") or data.get("print_sequence")
            if effective != sequence:
                raise ValueError("native print sequence differs; configure it in the slicer before export")


def make_project(inputs, output, *, binary, machine, process, filaments,
                 expected_plates, expected_objects, preset=None, overrides=None,
                 arrange=False, orient=False, slice_all=False, assemble=None,
                 plate_names=None, sequence=None, timeout=600, expected_layout=None,
                 expected_printable_plates=None):
    validate_profile(machine, "machine")
    for path in filaments:
        validate_profile(path, "filament")
    if not filaments:
        raise ValueError("at least one filament profile is required")
    if plate_names is not None and len(plate_names) != expected_plates:
        raise ValueError("expected plate name count differs from expected plates")
    if sequence == "by object" and slice_all:
        raise ValueError("sequential slicing requires manual clearance validation in the GUI")
    # Never publish a sliced project with unknown or sequential effective order.
    required_sequence = "by layer" if slice_all else sequence
    profile, applied = prepare(process, preset, overrides)
    with tempfile.TemporaryDirectory(prefix="bambu-profiles-") as tmp:
        prepared = Path(tmp) / "process.json"
        prepared.write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")
        return export(binary, inputs, output, settings=(machine, prepared), filaments=filaments,
                      arrange=arrange, orient=orient, ensure_on_bed=True, slice_all=slice_all,
                      assemble=assemble, expected_plates=expected_plates, expected_objects=expected_objects,
                      timeout=timeout, expected_layout=expected_layout,
                      expected_printable_plates=expected_printable_plates, verify=lambda path, report:
                      verify_project(path, report, applied, plate_names, required_sequence))


def parse_overrides(values):
    overrides = {}
    for raw in values:
        key, sep, value = raw.partition("=")
        if not sep or not key or key in overrides:
            raise ValueError("use unique --setting key=value overrides")
        overrides[key] = value
    return overrides


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list-presets")
    pre = sub.add_parser("prepare-process", help="write a new process JSON without slicing")
    pre.add_argument("--process", required=True, type=Path)
    pre.add_argument("--output", required=True, type=Path)
    native = sub.add_parser("export", help="native project export")
    native.add_argument("inputs", nargs="*", type=Path)
    native.add_argument("--output", required=True, type=Path)
    native.add_argument("--executable")
    native.add_argument("--machine", required=True, type=Path)
    native.add_argument("--process", required=True, type=Path)
    native.add_argument("--filament", required=True, action="append", type=Path)
    native.add_argument("--arrange", action="store_true")
    native.add_argument("--orient", action="store_true")
    native.add_argument("--slice", action="store_true")
    native.add_argument("--assemble-list", type=Path)
    native.add_argument("--expected-plates", required=True, type=int)
    native.add_argument("--expected-objects", required=True, type=int)
    native.add_argument("--expect-plate-name", action="append")
    native.add_argument("--expect-sequence", choices=("by layer", "by object"))
    native.add_argument("--expected-printable-plate", action="append", metavar="ID:COUNT",
                        help="approved printable instance count for each printable plate; repeat")
    native.add_argument("--expected-layout", type=Path, help="approved JSON layout plan")
    native.add_argument("--timeout", type=int, default=600)
    for command in (pre, native):
        command.add_argument("--preset", choices=PRESETS)
        command.add_argument("--setting", action="append", default=[])
    args = parser.parse_args(argv)
    try:
        if args.command == "list-presets":
            print(json.dumps(PRESETS, indent=2))
            return 0
        overrides = parse_overrides(args.setting)
        if args.command == "prepare-process":
            profile, applied = prepare(args.process, args.preset, overrides)
            if args.output.suffix.lower() != ".json":
                raise ValueError("output must be JSON")
            with tempfile.TemporaryDirectory(prefix="bambu-process-") as tmp:
                source = Path(tmp) / "process.json"
                source.write_text(json.dumps(profile, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
                publish(source, args.output)
            print(json.dumps({"output": str(args.output), "applied": applied}, ensure_ascii=False, indent=2))
        else:
            from native_layout import load_plan
            result = make_project(args.inputs, args.output, binary=detect("bambu", args.executable),
                                  machine=args.machine, process=args.process, filaments=args.filament,
                                  expected_plates=args.expected_plates, expected_objects=args.expected_objects,
                                  preset=args.preset, overrides=overrides, arrange=args.arrange,
                                  orient=args.orient, slice_all=args.slice, assemble=args.assemble_list,
                                  plate_names=args.expect_plate_name, sequence=args.expect_sequence,
                                  timeout=args.timeout,
                                  expected_layout=load_plan(args.expected_layout)
                                  if args.expected_layout else None,
                                  expected_printable_plates=parse_printable_plates(args.expected_printable_plate))
            print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, zipfile.BadZipFile, ET.ParseError) as exc:
        print(f"Bambu project preparation failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
