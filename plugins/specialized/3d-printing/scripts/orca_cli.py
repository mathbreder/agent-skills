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
import subprocess
import sys
import tempfile
import time
import tracemalloc
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from common import candidates, executable, run
from inspect_3mf import MAX_ARCHIVE, MAX_MEMBER, MAX_MEMBERS, safe_segments

ORCA_EXIT_CODES: dict[int, str] = {
    0: "CLI_SUCCESS",
    1: "CLI_ENVIRONMENT_ERROR",
    2: "CLI_INVALID_PARAMS",
    3: "CLI_FILE_NOTFOUND",
    4: "CLI_FILELIST_INVALID_ORDER",
    5: "CLI_CONFIG_FILE_ERROR",
    6: "CLI_DATA_FILE_ERROR",
    7: "CLI_INVALID_PRINTER_TECH",
    8: "CLI_UNSUPPORTED_OPERATION",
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
    """Safely extract bounded .opc contents into dest_dir (rejecting ZipSlip/traversal/symlinks)."""
    p = Path(opc_path)
    dest = Path(dest_dir).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    if not p.is_file():
        raise ValueError(f"OPC archive not found: {p}")
    if p.stat().st_size > MAX_ARCHIVE:
        raise ValueError("OPC archive exceeds size limit")
    extracted: list[str] = []
    with zipfile.ZipFile(p) as archive:
        infos = archive.infolist()
        if len(infos) > MAX_MEMBERS:
            raise ValueError("OPC member count exceeds limit")
        for info in infos:
            safe_name = safe_segments(info.filename, directory=info.is_dir())
            if info.file_size > MAX_MEMBER:
                raise ValueError(f"OPC member exceeds size limit: {info.filename}")
            target = (dest / safe_name).resolve()
            if not target.is_relative_to(dest):
                raise ValueError(f"OPC extraction escapes destination: {info.filename}")
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info) as src, target.open("wb") as out:
                    shutil.copyfileobj(src, out)
                extracted.append(str(target))
    return extracted


def probe_cli(binary: str, timeout: int = 30) -> dict[str, Any]:
    """Probe advertised CLI flags via --help without modifying any files."""
    res = run([binary, "--help"], timeout)
    combined = (res.stdout or "") + "\n" + (res.stderr or "")
    flags = sorted(set(FLAG_RE.findall(combined)))
    return {
        "binary": binary,
        "returncode": res.returncode,
        "exit_name": ORCA_EXIT_CODES.get(res.returncode, "UNKNOWN_EXIT_CODE"),
        "flags": flags,
        "supports_arrange_flag": "--arrange" in flags,
        "supports_slice_flag": "--slice" in flags,
        "supports_export_3mf": "--export-3mf" in flags,
        "supports_datadir": "--datadir" in flags,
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
    timeout: int = 300,
) -> dict[str, Any]:
    """Run OrcaSlicer CLI strictly on disposable temp copies and an isolated --datadir."""
    if mode not in ("export", "slice", "info"):
        raise ValueError(f"unsupported CLI mode: {mode!r}")
    src = Path(input_3mf).resolve(strict=True)
    if preserve_layout and arrange:
        raise ValueError("cannot combine preserve_layout=True with arrange=True")

    probe = probe_cli(binary, min(timeout, 30))
    if preserve_layout and mode in ("export", "slice") and not probe["supports_arrange_flag"]:
        raise ValueError("CLI does not advertise --arrange; cannot guarantee layout preservation")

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

            cmd = [binary]
            if probe["supports_datadir"]:
                cmd += ["--datadir", str(datadir)]
            if settings_files:
                cmd += ["--load-settings", ";".join(str(Path(s).resolve()) for s in settings_files)]
            if filament_files:
                cmd += ["--load-filaments", ";".join(str(Path(f).resolve()) for f in filament_files)]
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

            report: dict[str, Any] = {
                "mode": mode,
                "command": cmd,
                "returncode": res.returncode,
                "exit_name": ORCA_EXIT_CODES.get(res.returncode, "UNKNOWN_EXIT_CODE"),
                "wall_time_s": round(wall_s, 4),
                "python_peak_bytes": peak_bytes,
                "stdout_excerpt": (res.stdout or "")[:2000],
                "stderr_excerpt": (res.stderr or "")[:2000],
                "acceptance_sufficient": False,
            }

            if mode == "info":
                report["notice"] = (
                    "CLI --info does NOT establish plate preservation, material bindings, "
                    "or sliceability; never use --info alone for acceptance."
                )
                return report

            if res.returncode != 0 or not disposable_out.is_file():
                report["error"] = "CLI execution failed or produced no output archive"
                return report

            if mode == "slice":
                report["slice_info"] = parse_slice_info(disposable_out)

            if output_3mf is not None:
                dest = Path(output_3mf)
                if dest.exists() or dest.is_symlink():
                    raise FileExistsError(f"output already exists: {dest}")
                shutil.copy2(disposable_out, dest)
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
