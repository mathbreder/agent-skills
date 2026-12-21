"""Reproducible headless OrcaSlicer acceptance gate & paired 4-way benchmark (stdlib only).

Tracks:
  - Child-process peak RSS / Working Set (Windows K32GetProcessMemoryInfo / POSIX ru_maxrss)
  - SHA-256 hashes of every input, profile, round-trip, sliced archive, and per-plate G-code
  - Exact expected-plan vs observed-layout comparison via native_layout.verify & orca_cli.compare_layout_and_materials
  - Effective Metadata/project_settings.config read-back & per-plate slice_info.config (time + weight)
  - Strict separation between headless synthetic checks, real calibrated profiles, and manual GUI reopen

Never mutates user profiles, sends commands to any printer, or leaks personal paths.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any

import geometry_2d as g2d
import inspect_3mf
import native_3mf_generator as gen
import native_layout
import orca_cli
import part_plate_grid as grid
import plate_nester as nester
import validate_3mf_multiplate as validator

DEFAULT_VERIFIED_FLAGS = (
    "--datadir",
    "--arrange",
    "--slice",
    "--export-3mf",
    "--info",
    "--load-settings",
    "--load-filaments",
)

EFFECTIVE_SETTINGS_KEYS = (
    "printer_model",
    "printable_area",
    "printable_height",
    "layer_height",
    "filament_type",
    "filament_settings_id",
    "filament_density",
    "filament_diameter",
    "nozzle_temperature",
    "nozzle_temperature_initial_layer",
    "hot_plate_temp",
    "extruder_count",
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _sanitize_arg(arg: str, replacements: list[tuple[str, str]]) -> str:
    out = arg
    for raw, label in replacements:
        if raw:
            out = out.replace(raw, label)
    return out


def _sanitize_cmd(cmd: list[str], binary: str, tmp_dir: Path) -> list[str]:
    repls = [(str(binary), "<ORCA_BIN>"), (str(tmp_dir), "<TMP>")]
    return [_sanitize_arg(c, repls) for c in cmd]


def run_measured(
    command: list[str],
    timeout: int,
    *,
    cwd: str | None = None,
) -> tuple[int, str, str, float, int | None]:
    """Execute subprocess without shell, returning (rc, stdout, stderr, wall_s, peak_rss_bytes)."""
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    t0 = time.perf_counter()
    if os.name == "nt":
        from ctypes import wintypes

        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        proc = subprocess.Popen(
            command,
            shell=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=cwd,
        )
        try:
            stdout, stderr = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            stdout, stderr = proc.communicate()
            wall_s = time.perf_counter() - t0
            return -999, stdout or "", stderr or "timeout", round(wall_s, 4), None
        peak_rss: int | None = None
        try:
            pmc = PROCESS_MEMORY_COUNTERS()
            pmc.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
            ok = ctypes.windll.kernel32.K32GetProcessMemoryInfo(
                int(proc._handle), ctypes.byref(pmc), pmc.cb
            )
            if ok:
                peak_rss = int(pmc.PeakWorkingSetSize)
        except (AttributeError, OSError):
            peak_rss = None
        wall_s = time.perf_counter() - t0
        return proc.returncode, stdout or "", stderr or "", round(wall_s, 4), peak_rss

    import resource

    before_kb = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    proc = subprocess.Popen(
        command,
        shell=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=cwd,
    )
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        stdout, stderr = proc.communicate()
        wall_s = time.perf_counter() - t0
        return -999, stdout or "", stderr or "timeout", round(wall_s, 4), None
    after_kb = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    wall_s = time.perf_counter() - t0
    mult = 1 if sys.platform == "darwin" else 1024
    peak_rss = int(max(before_kb, after_kb) * mult)
    return proc.returncode, stdout or "", stderr or "", round(wall_s, 4), peak_rss


def _cube_part(sx: float, sy: float, sz: float, name: str, extruder: int = 1) -> dict[str, Any]:
    verts = [
        (0.0, 0.0, 0.0), (sx, 0.0, 0.0), (sx, sy, 0.0), (0.0, sy, 0.0),
        (0.0, 0.0, sz), (sx, 0.0, sz), (sx, sy, sz), (0.0, sy, sz),
    ]
    faces = [
        (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7),
        (0, 1, 5), (0, 5, 4), (2, 3, 7), (2, 7, 6),
        (0, 4, 7), (0, 7, 3), (1, 2, 6), (1, 6, 5),
    ]
    return {"name": name, "vertices": verts, "faces": faces, "extruder": extruder}


def write_synthetic_profiles_with_density(target_dir: Path) -> tuple[Path, Path, list[Path]]:
    """Write complete synthetic machine/process/filament JSONs including physical density & layer_gcode."""
    target_dir.mkdir(parents=True, exist_ok=True)
    machine = target_dir / "machine.json"
    process = target_dir / "process.json"
    fil_pla = target_dir / "filament_pla.json"
    fil_petg = target_dir / "filament_petg.json"
    machine.write_text(json.dumps({
        "type": "machine",
        "from": "User",
        "name": "Synthetic Test 220",
        "printer_model": "SYNTHETIC-220",
        "printable_area": ["0x0", "220x0", "220x220", "0x220"],
        "printable_height": "250",
        "nozzle_diameter": ["0.4", "0.4"],
        "extruder_colour": ["#FF0000", "#00AAFF"],
        "machine_start_gcode": "G28\nG92 E0\n",
        "machine_end_gcode": "M104 S0\nM140 S0\n",
        "layer_gcode": "G92 E0\n",
        "layer_change_gcode": "G92 E0\n",
        "before_layer_gcode": ";BEFORE_LAYER_CHANGE\n",
        "change_filament_gcode": "G92 E0\n",
        "machine_max_speed_x": ["500", "500"],
        "machine_max_speed_y": ["500", "500"],
        "machine_max_speed_z": ["12", "12"],
        "machine_max_speed_e": ["60", "60"],
        "machine_max_acceleration_x": ["5000", "5000"],
        "machine_max_acceleration_y": ["5000", "5000"],
        "machine_max_acceleration_z": ["500", "500"],
        "machine_max_acceleration_e": ["5000", "5000"],
        "machine_max_acceleration_extruding": ["5000", "5000"],
        "machine_max_acceleration_retracting": ["5000", "5000"],
        "machine_max_acceleration_travel": ["5000", "5000"],
        "use_relative_e_distances": "1",
        "retraction_length": ["0.8", "0.8"],
        "retraction_speed": ["30", "30"],
    }, indent=2), encoding="utf-8")
    process.write_text(json.dumps({
        "type": "process",
        "from": "User",
        "name": "Synthetic 0.20mm",
        "layer_height": "0.2",
        "initial_layer_print_height": "0.2",
        "line_width": "0.42",
        "initial_layer_line_width": "0.5",
        "outer_wall_line_width": "0.42",
        "inner_wall_line_width": "0.45",
        "sparse_infill_line_width": "0.45",
        "internal_solid_infill_line_width": "0.42",
        "top_surface_line_width": "0.42",
        "wall_loops": "2",
        "top_shell_layers": "4",
        "bottom_shell_layers": "3",
        "sparse_infill_density": "15%",
        "sparse_infill_pattern": "gyroid",
        "print_sequence": "by layer",
        "enable_prime_tower": "0",
    }, indent=2), encoding="utf-8")
    fil_pla.write_text(json.dumps({
        "type": "filament",
        "from": "User",
        "name": "Synthetic PLA 1.24",
        "filament_type": ["PLA"],
        "filament_density": ["1.24"],
        "filament_diameter": ["1.75"],
        "filament_colour": ["#FF0000"],
        "nozzle_temperature": ["210"],
        "nozzle_temperature_initial_layer": ["210"],
        "hot_plate_temp": ["60"],
        "hot_plate_temp_initial_layer": ["60"],
        "filament_flow_ratio": ["0.98"],
        "filament_max_volumetric_speed": ["15"],
    }, indent=2), encoding="utf-8")
    fil_petg.write_text(json.dumps({
        "type": "filament",
        "from": "User",
        "name": "Synthetic PETG 1.27",
        "filament_type": ["PETG"],
        "filament_density": ["1.27"],
        "filament_diameter": ["1.75"],
        "filament_colour": ["#00AAFF"],
        "nozzle_temperature": ["240"],
        "nozzle_temperature_initial_layer": ["240"],
        "hot_plate_temp": ["80"],
        "hot_plate_temp_initial_layer": ["80"],
        "filament_flow_ratio": ["0.96"],
        "filament_max_volumetric_speed": ["12"],
    }, indent=2), encoding="utf-8")
    return machine, process, [fil_pla, fil_petg]


def _read_effective_settings(archive_path: Path) -> dict[str, Any]:
    with zipfile.ZipFile(archive_path) as zf:
        if "Metadata/project_settings.config" not in zf.namelist():
            return {}
        cfg = json.loads(zf.read("Metadata/project_settings.config").decode("utf-8"))
    return {k: cfg[k] for k in EFFECTIVE_SETTINGS_KEYS if k in cfg}


def _build_native_layout_plan(archive_path: Path, bed_size: tuple[float, float, float]) -> dict[str, Any]:
    desc = native_layout.describe(inspect_3mf.inspect(archive_path, detailed=True))
    n_plates = len(desc["plates"])
    plates_plan = []
    for idx, pl in enumerate(desc["plates"]):
        lo, hi = grid.plate_world_box(idx, n_plates, bed_size[0], bed_size[1], bed_size[2])
        plates_plan.append({
            "id": pl["id"],
            "name": pl["name"],
            "world_box": [lo, hi],
            "instances": [
                {
                    "object_id": inst["object_id"],
                    "instance_id": inst["instance_id"],
                    "name": inst["name"],
                    "geometry_sha256": inst["geometry_sha256"],
                    "extruder": inst["extruder"],
                    "parts": inst["parts"],
                    "transform": inst["transform"],
                    "printable": inst["printable"],
                }
                for inst in pl["instances"]
            ],
        })
    return {
        "schema": 1,
        "dialect": native_layout.DIALECT,
        "tolerance_mm": 0.1,
        "plates": plates_plan,
    }


def _build_expected_validator_layout(plate_count: int, bed_size: tuple[float, float, float]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for idx in range(plate_count):
        ox, oy, _ = grid.plate_origin(idx, plate_count, bed_size[0], bed_size[1])
        out[str(idx + 1)] = {
            "origin": [ox, oy],
            "width_mm": bed_size[0],
            "depth_mm": bed_size[1],
            "height_mm": bed_size[2],
        }
    return out


def _default_acceptance_spec() -> dict[str, Any]:
    return {
        "bed_size": [220.0, 220.0, 250.0],
        "plates": [
            {
                "name": "Plate Alpha",
                "objects": [
                    {"name": "AlphaCube", "x": 40.0, "y": 95.0, "extruder": 1, "parts": [_cube_part(30.0, 30.0, 15.0, "alpha_body", 1)]},
                    {"name": "AlphaRot", "x": 150.0, "y": 95.0, "extruder": 2, "parts": [_cube_part(30.0, 30.0, 20.0, "rot_body", 2)]},
                ],
            },
            {
                "name": "Plate Beta",
                "objects": [
                    {"name": "BetaBlock", "x": 90.0, "y": 97.5, "extruder": 1, "parts": [_cube_part(40.0, 25.0, 12.0, "beta_body", 1)]},
                ],
            },
        ],
    }


def _default_benchmark_batch() -> list[dict[str, Any]]:
    def prism(poly, h):
        tris = g2d.polygon_to_triangles(poly)
        verts: list[tuple[float, float, float]] = []
        vmap: dict[tuple[float, float, float], int] = {}

        def vid(x, y, z):
            k = (float(x), float(y), float(z))
            if k not in vmap:
                vmap[k] = len(verts)
                verts.append(k)
            return vmap[k]

        faces = []
        for a, b, c in tris:
            faces.append((vid(a[0], a[1], h), vid(b[0], b[1], h), vid(c[0], c[1], h)))
            faces.append((vid(a[0], a[1], 0.0), vid(c[0], c[1], 0.0), vid(b[0], b[1], 0.0)))
        for i in range(len(poly)):
            a, b = poly[i], poly[(i + 1) % len(poly)]
            a0, b0, b1, a1 = vid(a[0], a[1], 0.0), vid(b[0], b[1], 0.0), vid(b[0], b[1], h), vid(a[0], a[1], h)
            faces.append((a0, b0, b1))
            faces.append((a0, b1, a1))
        return verts, faces

    l_poly = [(0, 0), (40, 0), (40, 12), (12, 12), (12, 40), (0, 40)]
    lv, lf = prism(l_poly, 15.0)
    bv, bf = _cube_part(30.0, 20.0, 12.0, "box")["vertices"], _cube_part(30.0, 20.0, 12.0, "box")["faces"]
    items = [
        {"name": f"L{i+1}", "vertices": lv, "faces": lf, "is_concave": True, "allowed_rotations_deg": [0, 90, 180, 270], "extruder": 1}
        for i in range(4)
    ] + [
        {"name": f"Box{i+1}", "vertices": bv, "faces": bf, "allowed_rotations_deg": [0, 90], "extruder": 1}
        for i in range(2)
    ]
    return items


def run_acceptance_gate(
    binary: str,
    *,
    machine_profile: str | Path | None = None,
    process_profile: str | Path | None = None,
    filament_profiles: list[str | Path] | None = None,
    donor_3mf: str | Path | None = None,
    use_synthetic_with_density: bool = False,
    profile_origin: str | None = None,
    verified_contract_version: str | None = None,
    gui_reopen_3mf: str | Path | None = None,
    artifacts_dir: str | Path | None = None,
    timeout: int = 120,
) -> dict[str, Any]:
    """Run reproducible end-to-end headless acceptance gate and optional GUI-reopen diff."""
    if use_synthetic_with_density:
        origin_label = "synthetic_with_physical_density"
    else:
        origin_label = profile_origin or "real_calibrated"

    flag_contract = (
        {"version": verified_contract_version, "verified_flags": list(DEFAULT_VERIFIED_FLAGS)}
        if verified_contract_version else None
    )

    with tempfile.TemporaryDirectory(prefix="orca-accept-") as tmp:
        tmp_path = Path(tmp)
        datadir = tmp_path / "datadir"
        datadir.mkdir()

        if use_synthetic_with_density:
            mp, pp, fps = write_synthetic_profiles_with_density(tmp_path / "profiles")
        else:
            mp = Path(machine_profile) if machine_profile else None
            pp = Path(process_profile) if process_profile else None
            fps = [Path(f) for f in (filament_profiles or [])]

        spec = _default_acceptance_spec()
        bed_size = tuple(float(v) for v in spec["bed_size"])
        input_3mf = tmp_path / "input.3mf"
        gen.generate_multiplate_3mf(
            spec, input_3mf,
            donor_3mf=donor_3mf,
            machine_profile=mp,
            process_profile=pp,
            filament_profiles=fps or None,
        )
        expected_layout_map = _build_expected_validator_layout(len(spec["plates"]), bed_size)  # type: ignore[arg-type]
        expected_native_plan = _build_native_layout_plan(input_3mf, bed_size)  # type: ignore[arg-type]
        input_settings = _read_effective_settings(input_3mf)

        pre_val = validator.validate_3mf(input_3mf, expected_plates_layout=expected_layout_map)
        pre_ok = (
            bool(pre_val["valid"])
            and pre_val["summary"]["bed_bounds_status"] == "validated"
            and pre_val["summary"]["material_validation_status"] == "verified"
        )

        # Round-trip (--arrange 0 --export-3mf)
        rt_3mf = tmp_path / "roundtrip.3mf"
        rt_cmd = [binary, "--datadir", str(datadir), "--arrange", "0", "--export-3mf", str(rt_3mf), str(input_3mf)]
        rt_rc, rt_out, rt_err, rt_wall, rt_rss = run_measured(rt_cmd, timeout, cwd=str(tmp_path))
        rt_decoded = orca_cli.decode_exit_code(rt_rc)
        rt_cmp: dict[str, Any] = {"preserved": False, "diffs": ["roundtrip missing"]}
        rt_plan_ok = False
        rt_val: dict[str, Any] = {}
        rt_settings: dict[str, Any] = {}
        if rt_rc == 0 and rt_3mf.is_file():
            rt_cmp = orca_cli.compare_layout_and_materials(input_3mf, rt_3mf, tolerance_mm=0.1)
            try:
                native_layout.verify(inspect_3mf.inspect(rt_3mf, detailed=True), expected_native_plan)
                rt_plan_ok = True
            except ValueError as exc:
                rt_cmp["diffs"].append(f"native_layout.verify: {exc}")
            rt_val = validator.validate_3mf(rt_3mf, expected_plates_layout=expected_layout_map, strict_opc=False)
            rt_settings = _read_effective_settings(rt_3mf)

        rt_ok = rt_rc == 0 and rt_3mf.is_file() and bool(rt_cmp["preserved"]) and rt_plan_ok and bool(rt_val.get("valid"))

        # Headless multi-plate slice (--arrange 0 --slice 0 --export-3mf)
        sliced_3mf = tmp_path / "sliced.gcode.3mf"
        sl_cmd = [binary, "--datadir", str(datadir), "--arrange", "0", "--slice", "0", "--export-3mf", str(sliced_3mf), str(input_3mf)]
        sl_rc, sl_out, sl_err, sl_wall, sl_rss = run_measured(sl_cmd, timeout, cwd=str(tmp_path))
        sl_decoded = orca_cli.decode_exit_code(sl_rc)
        sl_gcode_ok = False
        sl_info: list[dict[str, Any]] = []
        sl_gcode_hashes: list[dict[str, Any]] = []
        sl_error: str | None = None
        if sl_rc == 0 and sliced_3mf.is_file():
            try:
                ver = orca_cli.verify_sliced_output(sliced_3mf, plate_index=0)
                sl_info = ver["slice_info"]
                sl_gcode_hashes = ver["sliced_gcode"]["plates"]
                sl_gcode_ok = (
                    len(sl_info) == len(spec["plates"])
                    and all(bool(p.get("prediction_seconds")) and bool(p.get("weight_grams")) for p in sl_info)
                )
                if not sl_gcode_ok:
                    sl_error = "slice_info missing non-empty prediction_seconds or weight_grams on one or more plates"
            except (ValueError, KeyError, zipfile.BadZipFile) as exc:
                sl_error = str(exc)
        else:
            sl_error = "slice command failed or produced no archive"

        sl_ok = sl_rc == 0 and sliced_3mf.is_file() and sl_gcode_ok

        # Optional GUI reopen comparison gate
        if gui_reopen_3mf is not None:
            gui_path = Path(gui_reopen_3mf)
            if not gui_path.is_file():
                gui_gate: dict[str, Any] = {"status": "fail", "error": "gui_reopen_3mf not found"}
            else:
                g_cmp = orca_cli.compare_layout_and_materials(input_3mf, gui_path, tolerance_mm=0.1)
                g_plan_ok = True
                g_err: str | None = None
                try:
                    native_layout.verify(inspect_3mf.inspect(gui_path, detailed=True), expected_native_plan)
                except ValueError as exc:
                    g_plan_ok = False
                    g_err = str(exc)
                g_ok = bool(g_cmp["preserved"]) and g_plan_ok
                gui_gate = {
                    "status": "pass" if g_ok else "fail",
                    "layout_comparison": g_cmp,
                    "native_layout_verified": g_plan_ok,
                    "error": g_err,
                    "sha256": _sha256_file(gui_path),
                }
        else:
            gui_gate = {"status": "pending_manual_interactive_gui"}

        artifacts: dict[str, dict[str, Any]] = {
            "input.3mf": {"bytes": input_3mf.stat().st_size, "sha256": _sha256_file(input_3mf)},
        }
        if rt_3mf.is_file():
            artifacts["roundtrip.3mf"] = {"bytes": rt_3mf.stat().st_size, "sha256": _sha256_file(rt_3mf)}
        if sliced_3mf.is_file():
            artifacts["sliced.gcode.3mf"] = {"bytes": sliced_3mf.stat().st_size, "sha256": _sha256_file(sliced_3mf)}

        headless_passed = pre_ok and rt_ok and sl_ok
        full_accepted = (
            headless_passed
            and origin_label == "real_calibrated"
            and gui_gate["status"] == "pass"
        )

        report = {
            "environment": {
                "os": platform.platform(),
                "python": platform.python_version(),
                "profile_origin": origin_label,
                "verified_flag_contract": flag_contract,
            },
            "artifacts": artifacts,
            "effective_settings_input": input_settings,
            "effective_settings_roundtrip": rt_settings,
            "expected_plan": expected_native_plan,
            "pre_validation": {
                "ok": pre_ok,
                "error_count": pre_val["error_count"],
                "warning_count": pre_val["warning_count"],
                "bed_bounds_status": pre_val["summary"]["bed_bounds_status"],
                "material_validation_status": pre_val["summary"]["material_validation_status"],
            },
            "headless_roundtrip": {
                "ok": rt_ok,
                "command": _sanitize_cmd(rt_cmd, binary, tmp_path),
                "returncode": rt_rc,
                "exit_name": rt_decoded["exit_name"],
                "wall_time_s": rt_wall,
                "peak_rss_bytes": rt_rss,
                "layout_comparison": rt_cmp,
                "native_layout_verified": rt_plan_ok,
                "validator_valid": rt_val.get("valid"),
                "validator_error_count": rt_val.get("error_count"),
                "validator_warning_count": rt_val.get("warning_count"),
                "validator_warning_codes": sorted({i["code"] for i in rt_val.get("issues", []) if i["severity"] == "warning"}),
            },
            "headless_slice": {
                "ok": sl_ok,
                "command": _sanitize_cmd(sl_cmd, binary, tmp_path),
                "returncode": sl_rc,
                "exit_name": sl_decoded["exit_name"],
                "wall_time_s": sl_wall,
                "peak_rss_bytes": sl_rss,
                "error": sl_error,
                "slice_info": sl_info,
                "gcode_plates": sl_gcode_hashes,
                "stderr_excerpt": sl_err[:500],
            },
            "gui_reopen_gate": gui_gate,
            "headless_acceptance_passed": headless_passed,
            "full_issue_106_accepted": full_accepted,
        }
        if artifacts_dir is not None:
            art_root = Path(artifacts_dir)
            art_root.mkdir(parents=True, exist_ok=True)
            for src_art in (input_3mf, rt_3mf, sliced_3mf):
                if src_art.is_file():
                    (art_root / src_art.name).write_bytes(src_art.read_bytes())
            (art_root / "expected_native_plan.json").write_text(
                json.dumps(expected_native_plan, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            (art_root / "acceptance_report.json").write_text(
                json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        return report


def run_paired_benchmark(
    binary: str,
    *,
    machine_profile: str | Path | None = None,
    process_profile: str | Path | None = None,
    filament_profiles: list[str | Path] | None = None,
    use_synthetic_with_density: bool = False,
    seed: int = 42,
    clearance_mm: float = 2.0,
    time_budget_s: float = 5.0,
    raster_cell_mm: float = 5.0,
    timeout: int = 120,
) -> dict[str, Any]:
    """Run paired 4-way benchmark (maxrects, nfp_polygon, cavity_raster_vector, native --arrange 1)."""
    bed_size = (220.0, 220.0, 250.0)
    batch = _default_benchmark_batch()
    rows: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="orca-bench-") as tmp:
        tmp_path = Path(tmp)
        datadir = tmp_path / "datadir"
        datadir.mkdir()
        if use_synthetic_with_density:
            mp, pp, fps = write_synthetic_profiles_with_density(tmp_path / "profiles")
        else:
            mp = Path(machine_profile) if machine_profile else None
            pp = Path(process_profile) if process_profile else None
            fps = [Path(f) for f in (filament_profiles or [])]

        for label in ("maxrects", "nfp_polygon", "cavity_raster_vector", "native_arrange"):
            if label == "native_arrange":
                nest_res = nester.nest_items(
                    batch, bed_size,
                    strategy="maxrects", seed=seed, clearance_mm=clearance_mm,
                    time_budget_s=time_budget_s, raster_cell_mm=raster_cell_mm,
                )
                arrange_flag = "1"
            else:
                nest_res = nester.nest_items(
                    batch, bed_size,
                    strategy=label, seed=seed, clearance_mm=clearance_mm,
                    time_budget_s=time_budget_s, raster_cell_mm=raster_cell_mm,
                )
                arrange_flag = "0"

            plates_spec = [
                {
                    "name": f"Plate {idx+1}",
                    "objects": [
                        {
                            "name": p["name"],
                            "x": p.get("mesh_translation_xy", [p["x"], p["y"]])[0],
                            "y": p.get("mesh_translation_xy", [p["x"], p["y"]])[1],
                            "rotation_deg": p.get("rotation_xyz_deg", [0.0, 0.0, p["rotation_deg"]]),
                            "extruder": 1,
                            "parts": [{"name": p["name"], "vertices": p["source_item"]["vertices"], "faces": p["source_item"]["faces"], "extruder": 1}],
                        }
                        for p in pl["placements"]
                    ],
                }
                for idx, pl in enumerate(nest_res["plates"])
            ]
            in_3mf = tmp_path / f"{label}_in.3mf"
            sl_3mf = tmp_path / f"{label}_sliced.gcode.3mf"
            gen.generate_multiplate_3mf(
                {"bed_size": list(bed_size), "plates": plates_spec},
                in_3mf, machine_profile=mp, process_profile=pp, filament_profiles=fps or None,
            )
            cmd = [binary, "--datadir", str(datadir), "--arrange", arrange_flag, "--slice", "0", "--export-3mf", str(sl_3mf), str(in_3mf)]
            rc, _, err, sl_wall, sl_rss = run_measured(cmd, timeout, cwd=str(tmp_path))
            decoded = orca_cli.decode_exit_code(rc)

            gcode_ok = False
            sl_info: list[dict[str, Any]] = []
            total_pred = 0.0
            total_weight = 0.0
            if rc == 0 and sl_3mf.is_file():
                try:
                    ver = orca_cli.verify_sliced_output(sl_3mf, plate_index=0)
                    sl_info = ver["slice_info"]
                    gcode_ok = True
                    for p in sl_info:
                        if p.get("prediction_seconds"):
                            total_pred += float(p["prediction_seconds"])
                        if p.get("weight_grams"):
                            total_weight += float(p["weight_grams"])
                except (ValueError, KeyError, zipfile.BadZipFile):
                    gcode_ok = False

            rows.append({
                "strategy": label,
                "arrange_flag": arrange_flag,
                "plate_count": len(sl_info) if sl_info else nest_res["plate_count"],
                "placed_count": nest_res["placed_count"],
                "unplaced_count": nest_res["unplaced_count"],
                "timed_out": nest_res["timed_out"],
                "bbox_utilization": nest_res["bbox_utilization"],
                "solver_wall_time_s": nest_res["wall_time_s"],
                "solver_python_peak_bytes": nest_res["python_peak_bytes"],
                "slicer_returncode": rc,
                "slicer_exit_name": decoded["exit_name"],
                "slicer_wall_time_s": sl_wall,
                "slicer_peak_rss_bytes": sl_rss,
                "gcode_verified": gcode_ok,
                "total_prediction_seconds": round(total_pred, 2) if sl_info else None,
                "total_weight_grams": round(total_weight, 2) if sl_info else None,
                "slice_info": sl_info,
                "stderr_excerpt": err[:300] if rc != 0 else "",
            })

    return {
        "environment": {
            "os": platform.platform(),
            "python": platform.python_version(),
            "profile_origin": "synthetic_with_physical_density" if use_synthetic_with_density else "real_calibrated",
        },
        "batch": {
            "item_count": len(batch),
            "bed_size_mm": list(bed_size),
            "clearance_mm": clearance_mm,
            "seed": seed,
            "time_budget_s": time_budget_s,
            "raster_cell_mm": raster_cell_mm,
        },
        "results": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--executable", help="Path to OrcaSlicer binary")
        p.add_argument("--machine-profile", type=Path)
        p.add_argument("--process-profile", type=Path)
        p.add_argument("--filament-profile", action="append", type=Path)
        p.add_argument("--synthetic-with-density", action="store_true")
        p.add_argument("--timeout", type=int, default=120)

    g = sub.add_parser("gate", help="Run reproducible headless acceptance gate")
    add_common(g)
    g.add_argument("--donor-3mf", type=Path)
    g.add_argument("--verified-contract-version")
    g.add_argument("--gui-reopen-3mf", type=Path)
    g.add_argument("--artifacts-dir", type=Path)

    b = sub.add_parser("benchmark", help="Run paired 4-way benchmark on identical batch")
    add_common(b)
    b.add_argument("--seed", type=int, default=42)
    b.add_argument("--clearance-mm", type=float, default=2.0)
    b.add_argument("--time-budget-s", type=float, default=5.0)
    b.add_argument("--raster-cell-mm", type=float, default=5.0)

    args = parser.parse_args(argv)
    try:
        binary = orca_cli.detect_orca_binary(args.executable)
        if args.command == "gate":
            rep = run_acceptance_gate(
                binary,
                machine_profile=args.machine_profile,
                process_profile=args.process_profile,
                filament_profiles=args.filament_profile,
                donor_3mf=args.donor_3mf,
                use_synthetic_with_density=args.synthetic_with_density,
                verified_contract_version=args.verified_contract_version,
                gui_reopen_3mf=args.gui_reopen_3mf,
                artifacts_dir=args.artifacts_dir,
                timeout=args.timeout,
            )
            print(json.dumps(rep, ensure_ascii=False, indent=2))
            return 0 if rep["headless_acceptance_passed"] else 1
        rep = run_paired_benchmark(
            binary,
            machine_profile=args.machine_profile,
            process_profile=args.process_profile,
            filament_profiles=args.filament_profile,
            use_synthetic_with_density=args.synthetic_with_density,
            seed=args.seed,
            clearance_mm=args.clearance_mm,
            time_budget_s=args.time_budget_s,
            raster_cell_mm=args.raster_cell_mm,
            timeout=args.timeout,
        )
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"Acceptance runner error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
