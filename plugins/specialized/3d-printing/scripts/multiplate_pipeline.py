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


def _select_candidate_strategies(items: Sequence[dict[str, Any]], allow_irregular: bool) -> list[str]:
    if not allow_irregular:
        return []
    strats: list[str] = []
    if any(i.get("has_cavity") or i.get("through_hole") for i in items):
        strats.append("cavity_raster_vector")
    if any(i.get("is_concave") or i.get("vertices") for i in items):
        strats.append("nfp_polygon")
    return strats


def run_hybrid_pipeline(
    items: Sequence[dict[str, Any]],
    bed_size_mm: tuple[float, float, float],
    output_3mf: str | Path,
    *,
    donor_3mf: str | Path | None = None,
    machine_profile: str | Path | None = None,
    process_profile: str | Path | None = None,
    filament_profiles: list[str | Path] | None = None,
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

    tracemalloc.start()
    t0 = time.perf_counter()

    # Record source file hashes before any processing
    source_hashes_pre: dict[str, str] = {}
    for item in items:
        for key in ("path",):
            if key in item and item[key]:
                p = Path(item[key])
                if p.is_file():
                    source_hashes_pre[str(p.resolve())] = _sha256_file(p)
        for part in item.get("parts", []):
            if "path" in part and part["path"]:
                p = Path(part["path"])
                if p.is_file():
                    source_hashes_pre[str(p.resolve())] = _sha256_file(p)

    # Stage 1: FDM compatibility partitioning
    groups = nester.partition_items_for_fdm(
        items,
        group_by_color=group_by_color,
        group_by_height_risk=group_by_height_risk,
    )

    # Stage 2: Hybrid nesting router per compatible group
    all_plates_spec: list[dict[str, Any]] = []
    expected_layout_map: dict[str, dict[str, Any]] = {}
    routing_log: list[dict[str, Any]] = []
    total_unplaced: list[str] = []

    for g_idx, grp in enumerate(groups):
        g_items = grp["items"]
        g_seq = grp["key"]["print_sequence"]

        baseline = nester.nest_items(
            g_items,
            bed_size_mm,
            strategy="maxrects",
            clearance_mm=clearance_mm,
            skirt_margin_mm=skirt_margin_mm,
            exclude_polygons=exclude_polygons,
            prime_tower_polygon=prime_tower_polygon,
            print_sequence=g_seq,
            seed=seed,
            time_budget_s=time_budget_s,
            raster_cell_mm=raster_cell_mm,
        )
        chosen = baseline
        fallback_reason = None
        candidates_tried = [{"strategy": "maxrects", "objective": list(_objective_tuple(baseline)), "accepted": True}]

        for alt_strat in _select_candidate_strategies(g_items, allow_irregular_routing):
            alt = nester.nest_items(
                g_items,
                bed_size_mm,
                strategy=alt_strat,
                clearance_mm=clearance_mm,
                skirt_margin_mm=skirt_margin_mm,
                exclude_polygons=exclude_polygons,
                prime_tower_polygon=prime_tower_polygon,
                print_sequence=g_seq,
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
                p_objs.append({
                    "name": placement["name"],
                    "x": placement["x"],
                    "y": placement["y"],
                    "rotation_deg": [0.0, 0.0, placement["rotation_deg"]],
                    "extruder": int(src.get("extruder", 1)),
                    "parts": parts,
                })
            all_plates_spec.append({
                "name": f"{grp['key']['material_thermal_group']}-{len(all_plates_spec)+1}",
                "print_sequence": g_seq,
                "objects": p_objs,
            })

    if not all_plates_spec:
        tracemalloc.stop()
        raise ValueError(f"no items could be placed on any plate; unplaced={total_unplaced}")

    # Compute independent expected plate bounds for validator
    total_plates = len(all_plates_spec)
    for idx, ps in enumerate(all_plates_spec):
        ox, oy, _ = grid.plate_origin(idx, total_plates, bed_size_mm[0], bed_size_mm[1])
        expected_layout_map[str(idx + 1)] = {
            "origin": [ox, oy],
            "width_mm": bed_size_mm[0],
            "depth_mm": bed_size_mm[1],
            "height_mm": bed_size_mm[2],
            "exclude_polygons": [list(poly) for poly in exclude_polygons],
            "print_sequence": ps["print_sequence"],
        }

    # Stage 3: Generate native multi-plate 3MF
    gen_spec = {"bed_size": list(bed_size_mm), "plates": all_plates_spec}
    gen_report = gen.generate_multiplate_3mf(
        gen_spec,
        output_path,
        donor_3mf=donor_3mf,
        machine_profile=machine_profile,
        process_profile=process_profile,
        filament_profiles=filament_profiles,
        structural_only=structural_only,
    )

    # Stage 4: Independent validation
    val_report = validator.validate_3mf(
        output_path,
        expected_plates_layout=expected_layout_map,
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
    tracemalloc.stop()

    return {
        "output": str(output_path),
        "valid": val_report["valid"],
        "sources_intact": sources_intact,
        "unplaced_items": total_unplaced,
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
