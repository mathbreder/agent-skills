"""Hybrid multi-plate generation, independent validation & optional isolated slicing pipeline.

Stage contract:
  STL + metadata
    -> source SHA-256 snapshot (immutability guard)
    -> FDM compatibility partition (`plate_nester.partition_items_for_fdm`)
    -> hybrid nesting router:
         * ALWAYS runs & validates `maxrects` baseline first
         * conditionally runs `nfp_polygon` / `cavity_raster_vector` within budget
         * accepts optimized candidate ONLY if independent validation passes AND objective improves
    -> native multi-plate 3MF generation (`native_3mf_generator.generate_multiplate_3mf`)
    -> independent validation (`validate_3mf_multiplate.validate_3mf` + `native_layout.describe`)
    -> optional isolated headless OrcaSlicer CLI workers (`orca_cli.run_cli_operation`)
         with per-plate checkpointing (`batch_manifest.py`) and strict G-code check (`sliced_gcode`)
    -> post-run source SHA-256 verification (proves original inputs were untouched)

Never mutates original files, production queues, or printers.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import sys
import tempfile
import time
import tracemalloc
import zipfile
from pathlib import Path
from typing import Any, Sequence

import batch_manifest
from common import publish
import native_3mf_generator as gen
import native_layout
import orca_cli
import part_plate_grid as grid
import plate_nester as nester
import validate_3mf_multiplate as validator


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _archive_content_sha256(path: Path) -> str:
    """Deterministic digest of ZIP member names + bytes (ignores ZIP timestamps/compression)."""
    h = hashlib.sha256()
    with zipfile.ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            data = archive.read(name)
            h.update(name.encode("utf-8") + b"\0" + str(len(data)).encode() + b"\0")
            h.update(data)
    return h.hexdigest()


def _optional_file_sha256(path: Any) -> str | None:
    if path is None:
        return None
    p = Path(path)
    return _sha256_file(p) if p.is_file() else "missing"


def _slice_tool_fingerprint(slice_binary: Any, verified_flag_contract: Any) -> dict[str, Any] | None:
    if slice_binary is None:
        return None
    resolved = shutil.which(str(slice_binary)) or (str(slice_binary) if Path(str(slice_binary)).is_file() else None)
    stat_sig: list[int] | None = None
    if resolved:
        st = os.stat(resolved)
        stat_sig = [st.st_size, st.st_mtime_ns]
    return {
        "binary": str(slice_binary),
        "resolved": resolved,
        "size_mtime_ns": stat_sig,
        "verified_flag_contract": repr(verified_flag_contract),
    }


def _objective_tuple(nest_result: dict[str, Any]) -> tuple[int, int, float]:
    """Lower is better: (unplaced_count, plate_count, -bbox_utilization)."""
    return (
        int(nest_result["unplaced_count"]),
        int(nest_result["plate_count"]),
        -float(nest_result["bbox_utilization"]),
    )


def _select_candidate_strategies(
    items: Sequence[dict[str, Any]],
    allow_irregular: bool,
    *,
    force_polygon_candidate: bool = False,
) -> list[str]:
    if not allow_irregular:
        return []
    strats: list[str] = []
    if any(i.get("has_cavity") or i.get("through_hole") for i in items):
        strats.append("cavity_raster_vector")
    if force_polygon_candidate or any(
        i.get("is_concave") or i.get("vertices") or i.get("path") or i.get("parts") for i in items
    ):
        strats.append("nfp_polygon")
    return strats


def _euler_xyz_mat(rx_deg: float, ry_deg: float, rz_deg: float) -> list[list[float]]:
    ax, ay, az = math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)
    cx, sx = math.cos(ax), math.sin(ax)
    cy, sy = math.cos(ay), math.sin(ay)
    cz, sz = math.cos(az), math.sin(az)
    return [
        [cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx],
        [sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx],
        [-sy, cy * sx, cy * cx],
    ]


def _mat3_mul(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _mat_to_euler_xyz_deg(m: list[list[float]]) -> list[float]:
    sy = max(-1.0, min(1.0, -m[2][0]))
    ry = math.asin(sy)
    if abs(math.cos(ry)) > 1e-6:
        rx = math.atan2(m[2][1], m[2][2])
        rz = math.atan2(m[1][0], m[0][0])
    else:
        rx = math.atan2(-m[1][2], m[1][1])
        rz = 0.0
    return [round(math.degrees(a), 6) for a in (rx, ry, rz)]


def _compose_euler_xyz_deg(
    base_deg: Sequence[float] | None,
    extra_deg: Sequence[float] | float,
) -> list[float]:
    b = (0.0, 0.0, 0.0)
    if base_deg is not None and len(base_deg) == 3:
        b = (float(base_deg[0]), float(base_deg[1]), float(base_deg[2]))
    if isinstance(extra_deg, (int, float)):
        e = (0.0, 0.0, float(extra_deg))
    else:
        e = (float(extra_deg[0]), float(extra_deg[1]), float(extra_deg[2]))
    if b == (0.0, 0.0, 0.0):
        return [e[0], e[1], e[2]]
    if e == (0.0, 0.0, 0.0):
        return [b[0], b[1], b[2]]
    return _mat_to_euler_xyz_deg(_mat3_mul(_euler_xyz_mat(*e), _euler_xyz_mat(*b)))


def _placement_to_gen_object(placement: dict[str, Any]) -> dict[str, Any]:
    src = placement["source_item"]
    parts = src.get("parts")
    if not parts:
        if "path" in src:
            parts = [{"path": src["path"], "name": src.get("name", "part"), "extruder": src.get("extruder", 1)}]
        elif "vertices" in src and "faces" in src:
            parts = [{"vertices": src["vertices"], "faces": src["faces"], "name": src.get("name", "part"), "extruder": src.get("extruder", 1)}]
        else:
            raise ValueError(f"item {src.get('name')!r} lacks geometry ('parts', 'path', or 'vertices'+'faces')")
    tx, ty = placement.get("mesh_translation_xy", [placement["x"], placement["y"]])
    extra_rot = placement.get("rotation_xyz_deg") if "rotation_xyz_deg" in placement else placement["rotation_deg"]
    composed_rot = _compose_euler_xyz_deg(src.get("rotation_deg"), extra_rot)
    obj_entry: dict[str, Any] = {
        "name": placement["name"],
        "x": tx,
        "y": ty,
        "rotation_deg": composed_rot,
        "extruder": int(src.get("extruder", 1)),
        "parts": parts,
    }
    if src.get("scale") is not None:
        obj_entry["scale"] = list(src["scale"])
    return obj_entry


def _build_group_plates_spec(nest_result: dict[str, Any], grp: dict[str, Any], start_index: int) -> list[dict[str, Any]]:
    g_seq = grp["key"]["print_sequence"]
    plates_spec: list[dict[str, Any]] = []
    for offset, pl in enumerate(nest_result["plates"]):
        p_objs = [_placement_to_gen_object(placement) for placement in pl["placements"]]
        plates_spec.append({
            "name": f"{grp['key']['material_thermal_group']}-{start_index + offset + 1}",
            "print_sequence": g_seq,
            "objects": p_objs,
        })
    return plates_spec


def _build_expected_layout_map(
    plates_spec: Sequence[dict[str, Any]],
    effective_bed_size: tuple[float, float, float],
    effective_base_origin: tuple[float, float],
    effective_bed_polygon: Sequence[tuple[float, float]] | None,
    effective_exclude_polygons: Sequence[Sequence[tuple[float, float]]],
) -> dict[str, dict[str, Any]]:
    layout_map: dict[str, dict[str, Any]] = {}
    total_plates = len(plates_spec)
    for idx, ps in enumerate(plates_spec):
        ox, oy, _ = grid.plate_origin(
            idx, total_plates, effective_bed_size[0], effective_bed_size[1],
            base_origin=effective_base_origin,
        )
        entry: dict[str, Any] = {
            "origin": [ox, oy],
            "width_mm": effective_bed_size[0],
            "depth_mm": effective_bed_size[1],
            "height_mm": effective_bed_size[2],
            "exclude_polygons": [list(poly) for poly in effective_exclude_polygons],
            "print_sequence": ps["print_sequence"],
        }
        if effective_bed_polygon is not None:
            entry["bed_polygon"] = [list(pt) for pt in effective_bed_polygon]
        layout_map[str(idx + 1)] = entry
    return layout_map


def _validate_nesting_candidate(
    nest_result: dict[str, Any],
    grp: dict[str, Any],
    *,
    effective_bed_size: tuple[float, float, float],
    effective_base_origin: tuple[float, float],
    effective_bed_polygon: Sequence[tuple[float, float]] | None,
    effective_exclude_polygons: Sequence[Sequence[tuple[float, float]]],
    effective_printer_geom: dict[str, Any],
    donor_3mf: str | Path | None,
    machine_profile: str | Path | None,
    process_profile: str | Path | None,
    filament_profiles: list[str | Path] | None,
    structural_only: bool,
    clearance_mm: float,
    skirt_margin_mm: float,
    prime_tower_polygon: Sequence[tuple[float, float]] | None,
) -> dict[str, Any]:
    plates_spec = _build_group_plates_spec(nest_result, grp, 0)
    if not plates_spec:
        return {"valid": False, "error_count": 1, "issues": [{"code": "CANDIDATE_EMPTY", "severity": "error"}]}
    layout_map = _build_expected_layout_map(
        plates_spec, effective_bed_size, effective_base_origin,
        effective_bed_polygon, effective_exclude_polygons,
    )
    with tempfile.TemporaryDirectory(prefix="hybrid-cand-") as ctmp:
        cand_3mf = Path(ctmp) / "candidate.3mf"
        gen.generate_multiplate_3mf(
            {"bed_size": list(effective_bed_size), "plates": plates_spec},
            cand_3mf,
            donor_3mf=donor_3mf,
            machine_profile=machine_profile,
            process_profile=process_profile,
            filament_profiles=filament_profiles,
            structural_only=structural_only,
            base_origin=effective_base_origin,
        )
        return validator.validate_3mf(
            cand_3mf,
            expected_plates_layout=layout_map,
            printer_geometry=effective_printer_geom or None,
            clearance_mm=clearance_mm,
            global_skirt_margin_mm=skirt_margin_mm,
            prime_tower_polygon=list(prime_tower_polygon) if prime_tower_polygon else None,
            allow_structural_only=structural_only,
        )


def _stable_inline_sources_hash(items: Sequence[dict[str, Any]]) -> str:
    payload = [
        {
            "name": i.get("name"),
            "width_mm": i.get("width_mm"),
            "depth_mm": i.get("depth_mm"),
            "height_mm": i.get("height_mm"),
            "material": i.get("material_thermal_group") or i.get("material"),
            "rotation_deg": i.get("rotation_deg"),
        }
        for i in items
    ]
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def _resolve_printer_geometry(
    *,
    donor_3mf: str | Path | None = None,
    machine_profile: str | Path | None = None,
    printer_geometry: dict[str, Any] | None = None,
    sequential_gantry_radius_mm: float | None = None,
    sequential_height_to_rod_mm: float | None = None,
    sequential_height_to_lid_mm: float | None = None,
) -> dict[str, Any]:
    """Resolve effective printer geometry & sequential gantry clearance from profiles or explicit args."""
    resolved: dict[str, Any] = {}

    def _merge_profile_dict(data: dict[str, Any]) -> None:
        if data.get("printable_area") and data.get("printable_height"):
            resolved.update(grid.parse_printer_geometry(data))
            return
        for src_key, dst_key in (
            ("extruder_clearance_radius", "extruder_clearance_radius_mm"),
            ("extruder_clearance_height_to_rod", "extruder_clearance_height_to_rod_mm"),
            ("extruder_clearance_height_to_lid", "extruder_clearance_height_to_lid_mm"),
        ):
            raw = data.get(src_key)
            if raw not in (None, ""):
                val = raw[0] if isinstance(raw, list) and raw else raw
                resolved[dst_key] = float(val)

    if donor_3mf is not None and Path(donor_3mf).is_file():
        with zipfile.ZipFile(donor_3mf) as archive:
            if "Metadata/project_settings.config" in archive.namelist():
                donor_cfg = json.loads(archive.read("Metadata/project_settings.config").decode("utf-8"))
                if isinstance(donor_cfg, dict):
                    _merge_profile_dict(donor_cfg)

    if machine_profile is not None and Path(machine_profile).is_file():
        mp_cfg = json.loads(Path(machine_profile).read_text(encoding="utf-8"))
        if isinstance(mp_cfg, dict):
            _merge_profile_dict(mp_cfg)

    if printer_geometry:
        resolved.update(printer_geometry)

    if sequential_gantry_radius_mm is not None:
        resolved["extruder_clearance_radius_mm"] = float(sequential_gantry_radius_mm)
    if sequential_height_to_rod_mm is not None:
        resolved["extruder_clearance_height_to_rod_mm"] = float(sequential_height_to_rod_mm)
    if sequential_height_to_lid_mm is not None:
        resolved["extruder_clearance_height_to_lid_mm"] = float(sequential_height_to_lid_mm)

    return resolved


def run_hybrid_pipeline(
    items: Sequence[dict[str, Any]],
    bed_size_mm: tuple[float, float, float],
    output_3mf: str | Path,
    *,
    donor_3mf: str | Path | None = None,
    machine_profile: str | Path | None = None,
    process_profile: str | Path | None = None,
    filament_profiles: list[str | Path] | None = None,
    printer_geometry: dict[str, Any] | None = None,
    sequential_gantry_radius_mm: float | None = None,
    sequential_height_to_rod_mm: float | None = None,
    sequential_height_to_lid_mm: float | None = None,
    require_explicit_metadata: bool | None = None,
    structural_only: bool = False,
    clearance_mm: float = 2.0,
    skirt_margin_mm: float = 0.0,
    exclude_polygons: Sequence[Sequence[tuple[float, float]]] = (),
    prime_tower_polygon: Sequence[tuple[float, float]] | None = None,
    group_by_color: bool = False,
    group_by_height_risk: bool = False,
    allow_irregular_routing: bool = True,
    seed: int = 42,
    time_budget_s: float = 10.0,
    raster_cell_mm: float = 4.0,
    slice_binary: str | None = None,
    slice_output_dir: str | Path | None = None,
    diagnostic_output_dir: str | Path | None = None,
    verified_flag_contract: dict[str, Any] | None = None,
    allow_partial_order: bool = False,
    manifest_path: str | Path | None = None,
) -> dict[str, Any]:
    """Execute the full hybrid pipeline with staged gating and per-plate checkpoints."""
    output_path = Path(output_3mf)
    if output_path.exists() or output_path.is_symlink():
        raise FileExistsError(f"output already exists: {output_path}")
    if not items:
        raise ValueError("pipeline requires at least one input item")

    enforce_explicit = (not structural_only) if require_explicit_metadata is None else bool(require_explicit_metadata)

    tracemalloc.start()
    t0 = time.perf_counter()
    nesting_deadline = t0 + max(0.05, float(time_budget_s))
    stage_timings: dict[str, float] = {}
    try:
        # Record source file hashes before any processing
        source_hashes_pre: dict[str, str] = {}
        for item in items:
            if item.get("path"):
                p = Path(item["path"])
                if p.is_file():
                    source_hashes_pre[str(p.resolve())] = _sha256_file(p)
            for part in item.get("parts", []):
                if part.get("path"):
                    p = Path(part["path"])
                    if p.is_file():
                        source_hashes_pre[str(p.resolve())] = _sha256_file(p)

        # Stage 1: FDM compatibility partitioning
        t_part = time.perf_counter()
        groups = nester.partition_items_for_fdm(
            items,
            group_by_color=group_by_color,
            group_by_height_risk=group_by_height_risk,
            require_explicit_metadata=enforce_explicit,
        )
        stage_timings["partition"] = round(time.perf_counter() - t_part, 4)

        # Resolve effective printer geometry & upfront sequential precondition
        effective_printer_geom = _resolve_printer_geometry(
            donor_3mf=donor_3mf,
            machine_profile=machine_profile,
            printer_geometry=printer_geometry,
            sequential_gantry_radius_mm=sequential_gantry_radius_mm,
            sequential_height_to_rod_mm=sequential_height_to_rod_mm,
            sequential_height_to_lid_mm=sequential_height_to_lid_mm,
        )
        seq_radius = effective_printer_geom.get("extruder_clearance_radius_mm")
        seq_h_rod = effective_printer_geom.get("extruder_clearance_height_to_rod_mm")
        seq_h_lid = effective_printer_geom.get("extruder_clearance_height_to_lid_mm")
        if any(g["key"]["print_sequence"] == "by object" for g in groups):
            missing_seq = [
                name for name, val in (
                    ("extruder_clearance_radius_mm", seq_radius),
                    ("extruder_clearance_height_to_rod_mm", seq_h_rod),
                    ("extruder_clearance_height_to_lid_mm", seq_h_lid),
                )
                if val is None
            ]
            if missing_seq:
                raise ValueError(
                    "sequential 'by object' pipeline requires printer gantry clearance precondition(s): "
                    + ", ".join(missing_seq)
                    + " (supply via machine_profile, donor_3mf, printer_geometry, or explicit sequential_* args)"
                )

        effective_bed_size: tuple[float, float, float] = (
            float(effective_printer_geom["width_mm"]),
            float(effective_printer_geom["depth_mm"]),
            float(effective_printer_geom["height_mm"]),
        ) if all(k in effective_printer_geom for k in ("width_mm", "depth_mm", "height_mm")) else bed_size_mm
        raw_bo = effective_printer_geom.get("base_origin", (0.0, 0.0))
        effective_base_origin: tuple[float, float] = (float(raw_bo[0]), float(raw_bo[1]))
        effective_bed_polygon = effective_printer_geom.get("bed_polygon")
        effective_exclude_polygons: list[Sequence[tuple[float, float]]] = [
            *(effective_printer_geom.get("exclude_polygons") or ()),
            *exclude_polygons,
        ]
        force_poly_cand = bool(
            (effective_bed_polygon is not None and not effective_printer_geom.get("is_rectangular", True))
            or effective_exclude_polygons
        )

        # Stage 2: Hybrid nesting router per compatible group (shared global deadline + candidate validation)
        t_nest = time.perf_counter()
        all_plates_spec: list[dict[str, Any]] = []
        routing_log: list[dict[str, Any]] = []
        compatibility_warnings: list[dict[str, Any]] = []
        total_unplaced: list[str] = []
        nesting_budget_exceeded = False

        for g_idx, grp in enumerate(groups):
            g_items = grp["items"]
            g_seq = grp["key"]["print_sequence"]
            if grp["compatibility_status"] != "explicit_metadata":
                compatibility_warnings.append({
                    "group_index": g_idx,
                    "status": grp["compatibility_status"],
                    "missing_metadata_fields": grp["missing_metadata_fields"],
                })

            rem_budget = nesting_deadline - time.perf_counter()
            if rem_budget <= 0:
                # Fail closed: never start new nesting work once the global budget is spent.
                skipped_names = [str(it.get("name")) for it in g_items]
                total_unplaced.extend(skipped_names)
                nesting_budget_exceeded = True
                routing_log.append({
                    "group_index": g_idx,
                    "group_key": grp["key"],
                    "compatibility_status": grp["compatibility_status"],
                    "missing_metadata_fields": grp["missing_metadata_fields"],
                    "selected_strategy": None,
                    "fallback_reason": "global_time_budget_exhausted_before_baseline",
                    "candidates_tried": [],
                    "bbox_utilization": 0.0,
                    "unplaced": skipped_names,
                    "seed": seed,
                })
                continue
            baseline = nester.nest_items(
                g_items,
                effective_bed_size,
                strategy="maxrects",
                clearance_mm=clearance_mm,
                skirt_margin_mm=skirt_margin_mm,
                bed_polygon=effective_bed_polygon,
                exclude_polygons=effective_exclude_polygons,
                prime_tower_polygon=prime_tower_polygon,
                print_sequence=g_seq,
                sequential_gantry_radius_mm=seq_radius,
                sequential_height_to_rod_mm=seq_h_rod,
                sequential_height_to_lid_mm=seq_h_lid,
                seed=seed,
                time_budget_s=rem_budget,
                raster_cell_mm=raster_cell_mm,
            )
            base_val = _validate_nesting_candidate(
                baseline, grp,
                effective_bed_size=effective_bed_size,
                effective_base_origin=effective_base_origin,
                effective_bed_polygon=effective_bed_polygon,
                effective_exclude_polygons=effective_exclude_polygons,
                effective_printer_geom=effective_printer_geom,
                donor_3mf=donor_3mf,
                machine_profile=machine_profile,
                process_profile=process_profile,
                filament_profiles=filament_profiles,
                structural_only=structural_only,
                clearance_mm=clearance_mm,
                skirt_margin_mm=skirt_margin_mm,
                prime_tower_polygon=prime_tower_polygon,
            )
            chosen = baseline
            chosen_val = base_val
            fallback_reason = None
            candidates_tried: list[dict[str, Any]] = [{
                "strategy": "maxrects",
                "objective": list(_objective_tuple(baseline)),
                "timed_out": baseline["timed_out"],
                "validated": bool(base_val["valid"]),
                "validation_error_count": base_val["error_count"],
                "accepted": True,
            }]

            for alt_strat in _select_candidate_strategies(
                g_items, allow_irregular_routing, force_polygon_candidate=force_poly_cand
            ):
                remaining = nesting_deadline - time.perf_counter()
                if remaining <= 0.05:
                    candidates_tried.append({
                        "strategy": alt_strat,
                        "accepted": False,
                        "skipped_reason": "global_time_budget_exhausted",
                    })
                    if fallback_reason is None:
                        fallback_reason = "global_time_budget_exhausted"
                    continue
                alt = nester.nest_items(
                    g_items,
                    effective_bed_size,
                    strategy=alt_strat,
                    clearance_mm=clearance_mm,
                    skirt_margin_mm=skirt_margin_mm,
                    bed_polygon=effective_bed_polygon,
                    exclude_polygons=effective_exclude_polygons,
                    prime_tower_polygon=prime_tower_polygon,
                    print_sequence=g_seq,
                    sequential_gantry_radius_mm=seq_radius,
                    sequential_height_to_rod_mm=seq_h_rod,
                    sequential_height_to_lid_mm=seq_h_lid,
                    seed=seed,
                    time_budget_s=remaining,
                    raster_cell_mm=raster_cell_mm,
                )
                alt_obj = _objective_tuple(alt)
                cur_obj = _objective_tuple(chosen)
                if not alt["timed_out"] and alt_obj < cur_obj:
                    alt_val = _validate_nesting_candidate(
                        alt, grp,
                        effective_bed_size=effective_bed_size,
                        effective_base_origin=effective_base_origin,
                        effective_bed_polygon=effective_bed_polygon,
                        effective_exclude_polygons=effective_exclude_polygons,
                        effective_printer_geom=effective_printer_geom,
                        donor_3mf=donor_3mf,
                        machine_profile=machine_profile,
                        process_profile=process_profile,
                        filament_profiles=filament_profiles,
                        structural_only=structural_only,
                        clearance_mm=clearance_mm,
                        skirt_margin_mm=skirt_margin_mm,
                        prime_tower_polygon=prime_tower_polygon,
                    )
                    # Only a candidate that independently validates may replace the baseline.
                    accept_alt = alt_val["valid"] is True
                    cand_entry: dict[str, Any] = {
                        "strategy": alt_strat,
                        "objective": list(alt_obj),
                        "timed_out": alt["timed_out"],
                        "validated": bool(alt_val["valid"]),
                        "validation_error_count": alt_val["error_count"],
                        "accepted": accept_alt,
                    }
                    if accept_alt:
                        chosen = alt
                        chosen_val = alt_val
                    else:
                        cand_entry["rejection_reason"] = "failed_independent_validation"
                        fallback_reason = "candidate_failed_independent_validation"
                    candidates_tried.append(cand_entry)
                else:
                    candidates_tried.append({
                        "strategy": alt_strat,
                        "objective": list(alt_obj),
                        "timed_out": alt["timed_out"],
                        "validated": None,
                        "accepted": False,
                    })
                    if fallback_reason is None:
                        fallback_reason = "candidate_did_not_improve_baseline"

            total_unplaced.extend(chosen["unplaced"])
            routing_log.append({
                "group_index": g_idx,
                "group_key": grp["key"],
                "compatibility_status": grp["compatibility_status"],
                "missing_metadata_fields": grp["missing_metadata_fields"],
                "selected_strategy": chosen["strategy"],
                "fallback_reason": fallback_reason,
                "candidates_tried": candidates_tried,
                "bbox_utilization": chosen["bbox_utilization"],
                "unplaced": chosen["unplaced"],
                "seed": seed,
            })

            all_plates_spec.extend(_build_group_plates_spec(chosen, grp, len(all_plates_spec)))

        stage_timings["nesting_routing"] = round(time.perf_counter() - t_nest, 4)

        if not all_plates_spec:
            raise ValueError(f"no items could be placed on any plate; unplaced={total_unplaced}")

        total_plates = len(all_plates_spec)
        expected_layout_map = _build_expected_layout_map(
            all_plates_spec, effective_bed_size, effective_base_origin,
            effective_bed_polygon, effective_exclude_polygons,
        )

        # Stage 3 & 4: Generate into staging temp file and independently validate BEFORE publishing
        published = False
        diagnostic_output: str | None = None
        slice_reports: list[dict[str, Any]] = []
        slicing_valid = True
        persisted_slice_dir: str | None = None

        with tempfile.TemporaryDirectory(prefix="hybrid-stage-") as stage_tmp:
            staged_3mf = Path(stage_tmp) / "staged.3mf"
            t_gen = time.perf_counter()
            gen_spec = {"bed_size": list(effective_bed_size), "plates": all_plates_spec}
            gen_report = gen.generate_multiplate_3mf(
                gen_spec,
                staged_3mf,
                donor_3mf=donor_3mf,
                machine_profile=machine_profile,
                process_profile=process_profile,
                filament_profiles=filament_profiles,
                structural_only=structural_only,
                base_origin=effective_base_origin,
            )
            stage_timings["generation"] = round(time.perf_counter() - t_gen, 4)
            staged_content_sha256 = _archive_content_sha256(staged_3mf)

            t_val = time.perf_counter()
            val_report = validator.validate_3mf(
                staged_3mf,
                expected_plates_layout=expected_layout_map,
                printer_geometry=effective_printer_geom or None,
                clearance_mm=clearance_mm,
                global_skirt_margin_mm=skirt_margin_mm,
                prime_tower_polygon=list(prime_tower_polygon) if prime_tower_polygon else None,
                allow_structural_only=structural_only,
            )
            stage_timings["validation"] = round(time.perf_counter() - t_val, 4)

            artifact_valid = bool(val_report["valid"])
            order_complete = len(total_unplaced) == 0
            can_publish_native = artifact_valid and (order_complete or allow_partial_order)

            if can_publish_native:
                publish(staged_3mf, output_path)
                published = True
            elif diagnostic_output_dir is not None:
                diag_dir = Path(diagnostic_output_dir)
                diag_dir.mkdir(parents=True, exist_ok=True)
                diag_path = diag_dir / f"{output_path.stem}.invalid_diagnostic.3mf"
                if not diag_path.exists() and not diag_path.is_symlink():
                    publish(staged_3mf, diag_path)
                diagnostic_output = str(diag_path)

        # Prepare per-plate resumable manifest (intent -> observed checkpoints)
        manifest_doc: dict[str, Any] | None = None
        mp: Path | None = Path(manifest_path) if manifest_path is not None else None
        stable_sources = source_hashes_pre or {"inline": _stable_inline_sources_hash(items)}
        prior_items: dict[str, Any] = {}
        if mp is not None:
            if mp.is_file():
                prior_doc = batch_manifest.load(mp)
                prior_items = prior_doc.get("items", {})
            manifest_doc = {
                "version": batch_manifest.VERSION,
                "batch_id": output_path.stem,
                "items": {},
            }
            for pid, ps in enumerate(all_plates_spec, 1):
                pkey = f"plate_{pid}"
                plate_plan = {
                    "sources": stable_sources,
                    "components": [o["name"] for o in ps["objects"]],
                    "transforms": [
                        {"name": o["name"], "x": o["x"], "y": o["y"], "rotation_deg": o["rotation_deg"]}
                        for o in ps["objects"]
                    ],
                    "profiles": {"mode": gen_report["profile_mode"], "print_sequence": ps["print_sequence"]},
                    "native_3mf_content_sha256": staged_content_sha256,
                    "profile_inputs": {
                        "machine": _optional_file_sha256(machine_profile),
                        "process": _optional_file_sha256(process_profile),
                        "filaments": [_optional_file_sha256(p) for p in (filament_profiles or [])],
                        "donor_3mf": _optional_file_sha256(donor_3mf),
                    },
                    "slice_tool": _slice_tool_fingerprint(slice_binary, verified_flag_contract),
                    "output_kind": "sliced_3mf" if slice_binary is not None else "native_3mf",
                }
                if pkey in prior_items:
                    entry = batch_manifest.replan(prior_items[pkey], plate_plan)
                else:
                    entry = batch_manifest.new_item(plate_plan)
                entry["checks"]["geometry"] = {
                    "state": "pass" if artifact_valid else "fail",
                    "evidence": "validate_3mf_multiplate",
                }
                entry["checks"]["layout"] = {
                    "state": "pass" if artifact_valid else "fail",
                    "evidence": "validate_3mf_multiplate",
                }
                if slice_binary is None:
                    entry["checks"]["slice"] = {"state": "not_applicable", "evidence": "slicing_not_requested"}
                    entry["checks"]["artifact"] = {
                        "state": "pass" if published else "fail",
                        "evidence": "staged_publish" if published else "gated_not_published",
                    }
                    if published:
                        entry["outputs"]["native_3mf"] = str(output_path)
                        entry["outputs"]["native_3mf_sha256"] = _sha256_file(output_path)
                manifest_doc["items"][pkey] = entry
            mp.parent.mkdir(parents=True, exist_ok=True)
            batch_manifest.save(mp, manifest_doc)

        # Stage 5: Optional isolated OrcaSlicer CLI slicing worker with per-plate checkpoints
        if slice_binary is not None:
            if not can_publish_native:
                slicing_valid = False
                if manifest_doc is not None and mp is not None:
                    for pid in range(1, total_plates + 1):
                        entry = manifest_doc["items"][f"plate_{pid}"]
                        entry["checks"]["slice"] = {"state": "fail", "evidence": "refused_invalid_native_3mf"}
                        entry["checks"]["artifact"] = {"state": "fail", "evidence": "gated_not_published"}
                    batch_manifest.save(mp, manifest_doc)
                raise ValueError(
                    f"refusing to slice invalid or incomplete 3MF: artifact_valid={artifact_valid}, "
                    f"order_complete={order_complete}, errors={val_report['error_count']}"
                )

            t_slice = time.perf_counter()
            slice_dir = Path(slice_output_dir) if slice_output_dir is not None else (output_path.parent / f"{output_path.stem}_slices")
            slice_dir.mkdir(parents=True, exist_ok=True)
            persisted_slice_dir = str(slice_dir)

            for pid in range(1, total_plates + 1):
                pkey = f"plate_{pid}"
                out_sliced = slice_dir / f"plate_{pid}.gcode.3mf"
                entry = manifest_doc["items"][pkey] if manifest_doc is not None else None

                # Resume verified unchanged plate from checkpoint
                if (
                    entry is not None
                    and entry["checks"]["slice"]["state"] == "pass"
                    and entry["outputs"].get("sliced_3mf")
                    and Path(entry["outputs"]["sliced_3mf"]).is_file()
                    and entry["outputs"].get("sliced_3mf_sha256")
                    and batch_manifest.file_hash(entry["outputs"]["sliced_3mf"]) == entry["outputs"]["sliced_3mf_sha256"]
                ):
                    try:
                        resumed_path = Path(entry["outputs"]["sliced_3mf"])
                        g_ver = orca_cli.verify_sliced_output(resumed_path, plate_index=pid)
                        slice_reports.append({
                            "plater_id": pid,
                            "ok": True,
                            "resumed_from_checkpoint": True,
                            "output": str(resumed_path),
                            "sha256": entry["outputs"]["sliced_3mf_sha256"],
                            "gcode_verification": g_ver,
                        })
                        continue
                    except (ValueError, KeyError, zipfile.BadZipFile):
                        pass

                # Intent checkpoint BEFORE worker call
                if entry is not None and mp is not None and manifest_doc is not None:
                    entry["job"] = {"state": "running", "plate_id": pid}
                    batch_manifest.save(mp, manifest_doc)

                sr = orca_cli.run_cli_operation(
                    slice_binary,
                    output_path,
                    out_sliced,
                    mode="slice",
                    plate_index=pid,
                    preserve_layout=True,
                    verified_flag_contract=verified_flag_contract,
                    verify_output=True,
                )
                plate_ok = (
                    sr.get("returncode") == 0
                    and not sr.get("verification_failed")
                    and out_sliced.is_file()
                )
                g_ver = sr.get("gcode_verification")
                if plate_ok and not g_ver:
                    try:
                        g_ver = orca_cli.verify_sliced_output(out_sliced, plate_index=pid)
                    except (ValueError, KeyError, zipfile.BadZipFile) as exc:
                        plate_ok = False
                        sr["error"] = f"sliced G-code verification failed: {exc}"

                sr_record: dict[str, Any] = {
                    "plater_id": pid,
                    "ok": plate_ok,
                    "resumed_from_checkpoint": False,
                    **sr,
                }
                if g_ver is not None:
                    sr_record["gcode_verification"] = g_ver
                if plate_ok:
                    sr_record["sha256"] = batch_manifest.file_hash(out_sliced)
                slice_reports.append(sr_record)

                # Observed checkpoint AFTER worker call
                if entry is not None and mp is not None and manifest_doc is not None:
                    entry["job"] = {"state": "terminal", "plate_id": pid}
                    entry["observed"] = {
                        "returncode": sr.get("returncode"),
                        "exit_name": sr.get("exit_name"),
                    }
                    if plate_ok:
                        entry["checks"]["slice"] = {"state": "pass", "evidence": "orca_cli+verify_sliced_output"}
                        entry["checks"]["artifact"] = {"state": "pass", "evidence": "persisted_plate_slice"}
                        entry["outputs"]["sliced_3mf"] = str(out_sliced)
                        entry["outputs"]["sliced_3mf_sha256"] = sr_record["sha256"]
                    else:
                        entry["checks"]["slice"] = {"state": "fail", "evidence": sr.get("error") or f"exit_{sr.get('returncode')}"}
                        entry["checks"]["artifact"] = {"state": "fail", "evidence": "plate_slice_failed"}
                        entry["errors"].append({"plate_id": pid, "reason": sr.get("error") or "slice_failed"})
                    batch_manifest.save(mp, manifest_doc)

            slicing_valid = all(r["ok"] for r in slice_reports)
            stage_timings["slicing"] = round(time.perf_counter() - t_slice, 4)

        # Verify original input files were NOT mutated
        sources_intact = all(_sha256_file(Path(p)) == digest for p, digest in source_hashes_pre.items())

        wall_s = time.perf_counter() - t0
        _, peak_bytes = tracemalloc.get_traced_memory()
        overall_valid = artifact_valid and slicing_valid and (order_complete or allow_partial_order)

        return {
            "output": str(output_path) if published else None,
            "published": published,
            "diagnostic_output": diagnostic_output,
            "slice_output_dir": persisted_slice_dir,
            "manifest_path": str(mp) if mp is not None else None,
            "valid": overall_valid,
            "artifact_valid": artifact_valid,
            "order_complete": order_complete,
            "slicing_valid": slicing_valid,
            "sources_intact": sources_intact,
            "unplaced_items": total_unplaced,
            "compatibility_warnings": compatibility_warnings,
            "routing": routing_log,
            "generation": gen_report,
            "validation": val_report,
            "slicing": slice_reports,
            "metrics": {
                "wall_time_s": round(wall_s, 4),
                "stage_timings_s": stage_timings,
                "python_peak_bytes": peak_bytes,
                "plate_count": total_plates,
                "nesting_budget_exceeded": nesting_budget_exceeded,
                "note": "Geometric utilization and slice time/material per piece are tracked separately.",
            },
        }
    finally:
        tracemalloc.stop()
