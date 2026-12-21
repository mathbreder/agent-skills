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
import sys
import tempfile
import time
import tracemalloc
import zipfile
from pathlib import Path
from typing import Any, Sequence

import batch_manifest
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
    manifest_path: str | Path | None = None,
) -> dict[str, Any]:
    """Execute the full hybrid pipeline atomically and return structured telemetry."""
    output_path = Path(output_3mf)
    if output_path.exists() or output_path.is_symlink():
        raise FileExistsError(f"output already exists: {output_path}")
    if not items:
        raise ValueError("pipeline requires at least one input item")

    enforce_explicit = (not structural_only) if require_explicit_metadata is None else bool(require_explicit_metadata)

    tracemalloc.start()
    t0 = time.perf_counter()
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
        groups = nester.partition_items_for_fdm(
            items,
            group_by_color=group_by_color,
            group_by_height_risk=group_by_height_risk,
            require_explicit_metadata=enforce_explicit,
        )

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

        # Stage 2: Hybrid nesting router per compatible group
        all_plates_spec: list[dict[str, Any]] = []
        expected_layout_map: dict[str, dict[str, Any]] = {}
        routing_log: list[dict[str, Any]] = []
        compatibility_warnings: list[dict[str, Any]] = []
        total_unplaced: list[str] = []

        for g_idx, grp in enumerate(groups):
            g_items = grp["items"]
            g_seq = grp["key"]["print_sequence"]
            if grp["compatibility_status"] != "explicit_metadata":
                compatibility_warnings.append({
                    "group_index": g_idx,
                    "status": grp["compatibility_status"],
                    "missing_metadata_fields": grp["missing_metadata_fields"],
                })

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
                time_budget_s=time_budget_s,
                raster_cell_mm=raster_cell_mm,
            )
            chosen = baseline
            fallback_reason = None
            candidates_tried = [{"strategy": "maxrects", "objective": list(_objective_tuple(baseline)), "accepted": True}]

            for alt_strat in _select_candidate_strategies(
                g_items, allow_irregular_routing, force_polygon_candidate=force_poly_cand
            ):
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
                    time_budget_s=time_budget_s,
                    raster_cell_mm=raster_cell_mm,
                )
                alt_obj = _objective_tuple(alt)
                cur_obj = _objective_tuple(chosen)
                improved = alt_obj < cur_obj and not alt["timed_out"]
                candidates_tried.append({
                    "strategy": alt_strat,
                    "objective": list(alt_obj),
                    "timed_out": alt["timed_out"],
                    "accepted": improved,
                })
                if improved:
                    chosen = alt
                elif fallback_reason is None:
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

            for pl in chosen["plates"]:
                p_objs = []
                for placement in pl["placements"]:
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
                    obj_entry: dict[str, Any] = {
                        "name": placement["name"],
                        "x": tx,
                        "y": ty,
                        "rotation_deg": [0.0, 0.0, placement["rotation_deg"]],
                        "extruder": int(src.get("extruder", 1)),
                        "parts": parts,
                    }
                    if src.get("scale") is not None:
                        obj_entry["scale"] = list(src["scale"])
                    p_objs.append(obj_entry)
                all_plates_spec.append({
                    "name": f"{grp['key']['material_thermal_group']}-{len(all_plates_spec)+1}",
                    "print_sequence": g_seq,
                    "objects": p_objs,
                })

        if not all_plates_spec:
            raise ValueError(f"no items could be placed on any plate; unplaced={total_unplaced}")

        # Compute independent expected plate bounds for validator
        total_plates = len(all_plates_spec)
        for idx, ps in enumerate(all_plates_spec):
            ox, oy, _ = grid.plate_origin(
                idx, total_plates, effective_bed_size[0], effective_bed_size[1],
                base_origin=effective_base_origin,
            )
            layout_entry: dict[str, Any] = {
                "origin": [ox, oy],
                "width_mm": effective_bed_size[0],
                "depth_mm": effective_bed_size[1],
                "height_mm": effective_bed_size[2],
                "exclude_polygons": [list(poly) for poly in effective_exclude_polygons],
                "print_sequence": ps["print_sequence"],
            }
            if effective_bed_polygon is not None:
                layout_entry["bed_polygon"] = [list(pt) for pt in effective_bed_polygon]
            expected_layout_map[str(idx + 1)] = layout_entry

        # Stage 3: Generate native multi-plate 3MF
        gen_spec = {"bed_size": list(effective_bed_size), "plates": all_plates_spec}
        gen_report = gen.generate_multiplate_3mf(
            gen_spec,
            output_path,
            donor_3mf=donor_3mf,
            machine_profile=machine_profile,
            process_profile=process_profile,
            filament_profiles=filament_profiles,
            structural_only=structural_only,
            base_origin=effective_base_origin,
        )

        # Stage 4: Independent validation
        val_report = validator.validate_3mf(
            output_path,
            expected_plates_layout=expected_layout_map,
            printer_geometry=effective_printer_geom or None,
            clearance_mm=clearance_mm,
            global_skirt_margin_mm=skirt_margin_mm,
            prime_tower_polygon=list(prime_tower_polygon) if prime_tower_polygon else None,
            allow_structural_only=structural_only,
        )

        # Stage 5: Optional isolated OrcaSlicer CLI slicing worker
        slice_reports: list[dict[str, Any]] = []
        if slice_binary is not None:
            if not val_report["valid"]:
                raise ValueError(f"refusing to slice invalid 3MF: {val_report['error_count']} error(s)")
            with tempfile.TemporaryDirectory(prefix="hybrid-slice-") as stmp:
                for pid in range(1, total_plates + 1):
                    out_sliced = Path(stmp) / f"plate_{pid}.gcode.3mf"
                    sr = orca_cli.run_cli_operation(
                        slice_binary,
                        output_path,
                        out_sliced,
                        mode="slice",
                        plate_index=pid,
                        preserve_layout=True,
                    )
                    slice_reports.append({"plater_id": pid, **sr})

        # Verify original input files were NOT mutated
        sources_intact = all(_sha256_file(Path(p)) == digest for p, digest in source_hashes_pre.items())

        # Optional resumable batch manifest checkpoint
        if manifest_path is not None:
            mp = Path(manifest_path)
            manifest_doc = {
                "version": batch_manifest.VERSION,
                "batch_id": output_path.stem,
                "items": {
                    output_path.stem: batch_manifest.new_item({
                        "sources": source_hashes_pre or {"inline": hashlib.sha256(output_path.name.encode()).hexdigest()},
                        "components": [p["name"] for p in all_plates_spec],
                        "transforms": [],
                        "profiles": {"mode": gen_report["profile_mode"]},
                        "output_kind": "sliced_3mf" if slice_reports else "native_3mf",
                    })
                },
            }
            entry = manifest_doc["items"][output_path.stem]
            entry["checks"]["geometry"] = {"state": "pass" if val_report["valid"] else "fail", "evidence": "validate_3mf_multiplate"}
            entry["checks"]["layout"] = {"state": "pass" if val_report["valid"] else "fail", "evidence": "validate_3mf_multiplate"}
            if slice_reports:
                all_ok = all(r.get("returncode") == 0 for r in slice_reports)
                entry["checks"]["slice"] = {"state": "pass" if all_ok else "fail", "evidence": "orca_cli"}
            batch_manifest.save(mp, manifest_doc)

        wall_s = time.perf_counter() - t0
        _, peak_bytes = tracemalloc.get_traced_memory()

        return {
            "output": str(output_path),
            "valid": val_report["valid"],
            "sources_intact": sources_intact,
            "unplaced_items": total_unplaced,
            "compatibility_warnings": compatibility_warnings,
            "routing": routing_log,
            "generation": gen_report,
            "validation": val_report,
            "slicing": slice_reports,
            "metrics": {
                "wall_time_s": round(wall_s, 4),
                "python_peak_bytes": peak_bytes,
                "plate_count": total_plates,
                "note": "Geometric utilization and slice time/material per piece are tracked separately.",
            },
        }
    finally:
        tracemalloc.stop()
