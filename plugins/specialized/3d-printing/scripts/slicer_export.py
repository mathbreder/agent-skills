"""Export a native project using the selected slicer's documented CLI."""
import argparse
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from xml.etree import ElementTree as ET
from pathlib import Path

from common import candidates, executable, publish, run
from inspect_3mf import inspect, MAX_BUILD_ITEMS
from sliced_gcode import plate_id
from mesh import read_stl

APPS = {
    "orca": ("OrcaSlicer", ("orca-slicer", "orca-slicer.exe", "OrcaSlicer"), "OrcaSlicer", "ORCASLICER"),
    "bambu": ("BambuStudio", ("bambu-studio", "bambu-studio.exe", "BambuStudio"), "BambuStudio", "BAMBU_STUDIO"),
}


def detect(kind, explicit=None):
    app, names, mac, env = APPS[kind]
    return executable(explicit, env, names, candidates(app, names, mac))


def profile_list(paths):
    result = []
    for path in paths:
        path = Path(path).resolve(strict=True)
        if ";" in str(path) or not path.is_file() or path.suffix.lower() != ".json":
            raise ValueError("expected JSON profile without semicolon in path")
        if not isinstance(json.loads(path.read_text(encoding="utf-8")), dict):
            raise ValueError("profile must be a JSON object")
        result.append(str(path))
    return ";".join(result)


def parse_printable_plates(values):
    """Parse an independent approved plate-ID:printable-count expectation."""
    if values is None:
        return None
    result = {}
    for value in values:
        pid, sep, raw_count = value.partition(":")
        if (not sep or not re.fullmatch(r"[1-9][0-9]{0,4}", raw_count)
                or pid in result):
            raise ValueError("use unique --expected-printable-plate ID:COUNT values")
        result[plate_id(pid)] = int(raw_count)
    return result


def validate_printable_expectation(expected, expected_plates, expected_objects):
    if (not isinstance(expected, dict) or not expected or len(expected) > expected_plates):
        raise ValueError("independent printable plate expectation must contain printable plates")
    for pid, count in expected.items():
        plate_id(pid)
        if type(count) is not int or not 0 < count <= MAX_BUILD_ITEMS:
            raise ValueError("invalid expected printable instance count")
    if sum(expected.values()) > min(expected_objects, MAX_BUILD_ITEMS):
        raise ValueError("expected printable instance count exceeds expected objects")
    return dict(expected)


def export(binary, inputs, output, *, settings=(), filaments=(), arrange=False,
           slice_all=False, assemble=None, expected_plates, expected_objects, timeout=600,
           orient=False, ensure_on_bed=False, verify=None, expected_layout=None,
           expected_printable_plates=None):
    output = Path(output).absolute()
    if output.exists() or output.is_symlink() or output.suffix.lower() != ".3mf":
        raise ValueError("output must be a new .3mf file")
    if expected_plates < 1 or expected_objects < 1:
        raise ValueError("expected counts must be positive")
    if bool(inputs) == bool(assemble):
        raise ValueError("choose inputs or a version-specific assemble list")
    inputs = [Path(x).resolve(strict=True) for x in inputs]
    if not slice_all and expected_printable_plates is not None:
        raise ValueError("expected printable plates are only supported for sliced export")
    # The candidate cannot define its own required outputs. A sole native
    # source without arrangement can supply its original printable inventory;
    # otherwise require an independent plan or explicit approved counts.
    expected_printable = None
    infer_printable = (slice_all and expected_printable_plates is None and expected_layout is None
                       and not arrange and not orient and len(inputs) == 1
                       and inputs[0].suffix.lower() == ".3mf")
    if slice_all and expected_printable_plates is not None:
        expected_printable = validate_printable_expectation(
            expected_printable_plates, expected_plates, expected_objects)
    elif slice_all and expected_layout is None and not infer_printable:
        raise ValueError("sliced export requires an independent printable plate expectation "
                         "(--expected-printable-plate or --expected-layout)")
    for path in inputs:
        if path.suffix.lower() == ".stl":
            read_stl(path)
        elif path.suffix.lower() == ".3mf":
            if infer_printable:
                try:
                    source_report = inspect(path, inspect_printable=True)
                except ValueError as exc:
                    raise ValueError("cannot establish printable plate inventory from native input; "
                                     "supply an independent printable plate expectation or layout") from exc
                expected_printable = validate_printable_expectation(
                    source_report["printable_plates"], expected_plates, expected_objects)
            else:
                inspect(path)
        else:
            raise ValueError("input must be STL or 3MF")
    if not (len(inputs) == 1 and inputs[0].suffix.lower() == ".3mf"):
        if len(settings) != 2 or not filaments:
            raise ValueError("new projects require machine/process and filament profiles")
    args = []
    if settings:
        args += ["--load-settings", profile_list(settings)]
    if filaments:
        args += ["--load-filaments", profile_list(filaments)]
    if arrange:
        args += ["--arrange", "1"]
    if orient:
        args += ["--orient", "1"]
    if ensure_on_bed:
        args += ["--ensure-on-bed"]
    if slice_all:
        args += ["--slice", "0"]
    if assemble:
        assemble = Path(assemble).resolve(strict=True)
        if not isinstance(json.loads(assemble.read_text(encoding="utf-8")), (list, dict)):
            raise ValueError("assemble list must be JSON object or array")
        args += ["--load-assemble-list", str(assemble)]
    help_result = run([binary, "--help"], min(timeout, 60))
    help_text = help_result.stdout + "\n" + help_result.stderr
    for flag in [a for a in args if a.startswith("--")] + ["--export-3mf"]:
        if not re.search(r"(?<![\w-])" + re.escape(flag) + r"(?![\w-])", help_text):
            raise ValueError(f"slicer CLI does not advertise {flag}")
    with tempfile.TemporaryDirectory(prefix="slicer-export-") as tmp:
        target = Path(tmp) / ("output.gcode.3mf" if slice_all else "output.3mf")
        result = run([binary, *args, "--export-3mf", str(target), *map(str, inputs)],
                     timeout, cwd=tmp)
        if result.returncode or not target.is_file():
            raise ValueError(f"slicer export failed (exit {result.returncode}); output not published")
        report = inspect(target, verify_sliced=slice_all)
        if not report["has_project_settings"]:
            raise ValueError("native project settings not found")
        plates = report["plates_metadata"]
        if len(plates) != expected_plates or len(report["items"]) != expected_objects:
            raise ValueError("exported plate or object count differs from requested count")
        if sum(len(p["instances"]) for p in plates) != expected_objects:
            raise ValueError("plate instance count differs from requested object count")
        layout_result = None
        if expected_layout is not None:
            from native_layout import verify_file
            layout_result = verify_file(target, expected_layout)
        if slice_all and expected_printable is not None:
            if report["printable_plates"] != expected_printable:
                raise ValueError("printable plate inventory differs from independent expectation: "
                                 f"expected {expected_printable}, observed {report['printable_plates']}")
            report["expected_printable_plates"] = expected_printable
        if verify is not None:
            verify(target, report)
        publish(target, output)
    return {"output": str(output), "inspection": report,
            "layout_verification": layout_result,
            "status": ("strict file layout verified; reopen in target slicer before printing"
                       if layout_result else "structural/count checks only; exact plate membership unverified")}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="*", type=Path)
    parser.add_argument("--slicer", required=True, choices=APPS)
    parser.add_argument("--executable")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--settings", nargs=2, type=Path, metavar=("MACHINE","PROCESS"))
    parser.add_argument("--filament", action="append", type=Path, default=[])
    parser.add_argument("--arrange", action="store_true")
    parser.add_argument("--slice-all", action="store_true")
    parser.add_argument("--assemble-list", type=Path)
    parser.add_argument("--expected-plates", required=True, type=int)
    parser.add_argument("--expected-objects", required=True, type=int)
    parser.add_argument("--expected-printable-plate", action="append", metavar="ID:COUNT",
                        help="approved printable instance count for each printable plate; repeat")
    parser.add_argument("--expected-layout", type=Path, help="independent approved JSON layout plan")
    parser.add_argument("--timeout", type=int, default=600)
    args = parser.parse_args(argv)
    try:
        from native_layout import load_plan
        result = export(detect(args.slicer, args.executable), args.inputs, args.output,
                        settings=args.settings or (), filaments=args.filament, arrange=args.arrange,
                        slice_all=args.slice_all, assemble=args.assemble_list,
                        expected_plates=args.expected_plates, expected_objects=args.expected_objects,
                        timeout=args.timeout, expected_layout=load_plan(args.expected_layout)
                        if args.expected_layout else None,
                        expected_printable_plates=parse_printable_plates(args.expected_printable_plate))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, subprocess.SubprocessError, KeyError, TypeError, zipfile.BadZipFile, ET.ParseError) as exc:
        print(f"Native export failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
