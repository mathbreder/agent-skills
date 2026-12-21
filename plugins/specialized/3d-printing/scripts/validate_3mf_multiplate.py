"""Independent multi-plate 3MF validator (OPC, references, matrices, and full 2D/3D geometry).

Design rules (docs/native-3mf-source-audit.md):
  - Strictly INDEPENDENT of native_3mf_generator.py (never imports generator code or shares grid formula).
  - Reuses bounded ZIP/XML security primitives from inspect_3mf.py (Expat DTD rejection, path checks).
  - Never double-applies <part><metadata key="matrix"> or <assemble_item> onto <component>/<item> transforms
    (verified against OrcaSlicer 77e54242 bbs_3mf.cpp L5047-5076, L5283-5398, L8446-8455).
  - Distinguishes broad-phase AABB overlap (potential only) from exact narrow-phase 2D triangle
    collision, containment without edge crossings, through-hole vs covered-cavity, and clearance.
  - Distinguishes universal Core/Production 3MF errors from version-specific native dialect warnings.
  - Explicitly notes that static checks, 2D checks, and CLI --info do NOT prove native slicer
    acceptance or physical print safety.
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import posixpath
import sys
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

import geometry_2d as g2d
from inspect_3mf import (
    CORE,
    IDENTITY,
    MAX_ARCHIVE,
    MAX_BUILD_ITEMS,
    MAX_COMPONENT_DEPTH,
    MAX_COMPONENTS,
    MAX_EXPANDED_TRIANGLES,
    MAX_MODELS,
    MAX_OBJECTS,
    MAX_PLATE_INSTANCES,
    MAX_PLATES,
    MAX_TRIANGLES,
    MAX_VERTICES,
    MODEL_REL,
    PROD,
    REL,
    Budget,
    archive_members,
    member_path,
    object_id,
    parse as safe_parse_xml,
)

CT_NS = "{http://schemas.openxmlformats.org/package/2006/content-types}"
GCODE_REL = "http://schemas.bambulab.com/package/2021/gcode"
MAX_WORLD_COORD_MM = 1e6
_FILAMENT_VECTOR_KEYS = (
    "filament_settings_id",
    "nozzle_temperature",
    "nozzle_temperature_initial_layer",
    "filament_colour",
    "filament_diameter",
    "filament_density",
    "hot_plate_temp",
)

TROUBLESHOOT = "../fdm-troubleshooting/SKILL.md"


def _issue(
    code: str,
    severity: str,
    scope: str,
    message: str,
    remediation: str,
    ref: str = TROUBLESHOOT,
) -> dict[str, str]:
    return {
        "code": code,
        "severity": severity,  # "error" | "warning" | "info"
        "scope": scope,        # "universal" | "production" | "native_dialect" | "geometry" | "sequential"
        "message": message,
        "remediation": remediation,
        "troubleshooting_ref": ref,
    }


def _det3_rowvec(m12: tuple[float, ...]) -> float:
    return (
        m12[0] * (m12[4] * m12[8] - m12[5] * m12[7])
        - m12[1] * (m12[3] * m12[8] - m12[5] * m12[6])
        + m12[2] * (m12[3] * m12[7] - m12[4] * m12[6])
    )


def _mul_12(local: tuple[float, ...], parent: tuple[float, ...]) -> tuple[float, ...]:
    """Compose two 3MF 12-value row-vector transforms: point' = (point * local) * parent."""
    def cell(r: int, c: int) -> float:
        return sum(local[r * 3 + k] * parent[k * 3 + c] for k in range(3))

    out = [cell(r, c) for r in range(3) for c in range(3)]
    tx = local[9] * parent[0] + local[10] * parent[3] + local[11] * parent[6] + parent[9]
    ty = local[9] * parent[1] + local[10] * parent[4] + local[11] * parent[7] + parent[10]
    tz = local[9] * parent[2] + local[10] * parent[5] + local[11] * parent[8] + parent[11]
    out.extend([tx, ty, tz])
    return tuple(out)


def _apply_12(pt: tuple[float, float, float], m12: tuple[float, ...]) -> tuple[float, float, float]:
    x, y, z = pt
    return (
        x * m12[0] + y * m12[3] + z * m12[6] + m12[9],
        x * m12[1] + y * m12[4] + z * m12[7] + m12[10],
        x * m12[2] + y * m12[5] + z * m12[8] + m12[11],
    )


def _apply_12_checked(
    pt: tuple[float, float, float],
    m12: tuple[float, ...],
    context: str,
    issues: list[dict[str, str]],
) -> tuple[float, float, float] | None:
    out = _apply_12(pt, m12)
    if not all(math.isfinite(c) for c in out):
        issues.append(_issue(
            "TRANSFORM_OVERFLOW_NON_FINITE", "error", "geometry",
            f"{context}: transformed vertex coordinate overflowed to non-finite value {out!r}",
            "Reduce source vertex magnitudes or transform scales so transformed coordinates stay finite.",
        ))
        return None
    if any(abs(c) > MAX_WORLD_COORD_MM for c in out):
        issues.append(_issue(
            "GEOM_COORD_SPAN_EXCEEDED", "error", "geometry",
            f"{context}: transformed vertex coordinate {out!r} exceeds limit {MAX_WORLD_COORD_MM:g} mm",
            "Verify unit scaling (mm) and transform translation/scale magnitudes.",
        ))
        return None
    return out


def _parse_positive_extruder(raw: str | None, context: str, issues: list[dict[str, str]]) -> int | None:
    if raw is None or not str(raw).strip():
        return None
    text = str(raw).strip()
    if not text.isdigit() or int(text) < 1:
        issues.append(_issue(
            "MATERIAL_INVALID_EXTRUDER", "error", "native_dialect",
            f"{context}: invalid extruder slot {raw!r} (expected positive 1-based integer)",
            "Set extruder metadata to a valid 1-based integer matching a configured filament slot.",
        ))
        return None
    return int(text)


def _parse_xy_point_list(raw: Any) -> list[tuple[float, float]] | None:
    if not isinstance(raw, list) or len(raw) < 3:
        return None
    pts: list[tuple[float, float]] = []
    for entry in raw:
        if isinstance(entry, str) and "x" in entry.lower():
            parts = entry.lower().split("x", 1)
            try:
                x, y = float(parts[0].strip()), float(parts[1].strip())
            except ValueError:
                return None
        elif isinstance(entry, (list, tuple)) and len(entry) == 2:
            if isinstance(entry[0], bool) or isinstance(entry[1], bool):
                return None
            try:
                x, y = float(entry[0]), float(entry[1])
            except (TypeError, ValueError):
                return None
        else:
            return None
        if not (math.isfinite(x) and math.isfinite(y)):
            return None
        pts.append((x, y))
    if abs(g2d.polygon_signed_area(pts)) <= 1e-9:
        return None
    return pts


def _derive_bed_from_settings(
    project_settings: dict[str, Any],
) -> tuple[list[tuple[float, float]] | None, list[list[tuple[float, float]]]]:
    bed_poly = _parse_xy_point_list(project_settings.get("printable_area"))
    excl_polys: list[list[tuple[float, float]]] = []
    raw_excl = project_settings.get("bed_exclude_area")
    if isinstance(raw_excl, list) and raw_excl:
        single = _parse_xy_point_list(raw_excl)
        if single is not None:
            excl_polys.append(single)
        else:
            for item in raw_excl:
                poly = _parse_xy_point_list(item)
                if poly is not None:
                    excl_polys.append(poly)
    return bed_poly, excl_polys


def _derive_bed_from_printer_geometry(
    printer_geometry: dict[str, Any] | None,
) -> tuple[list[tuple[float, float]] | None, list[list[tuple[float, float]]], tuple[float, float]]:
    if not isinstance(printer_geometry, dict):
        return None, [], (0.0, 0.0)
    origin_raw = printer_geometry.get("base_origin") or printer_geometry.get("origin") or (0.0, 0.0)
    origin = (0.0, 0.0)
    if isinstance(origin_raw, (list, tuple)) and len(origin_raw) == 2:
        try:
            ox, oy = float(origin_raw[0]), float(origin_raw[1])
            if math.isfinite(ox) and math.isfinite(oy):
                origin = (ox, oy)
        except (TypeError, ValueError):
            pass
    bed_poly = _parse_xy_point_list(printer_geometry.get("bed_polygon"))
    if bed_poly is None:
        w = printer_geometry.get("width_mm")
        d = printer_geometry.get("depth_mm")
        if w is not None and d is not None:
            try:
                wf, df = float(w), float(d)
                if math.isfinite(wf) and math.isfinite(df) and wf > 0.0 and df > 0.0:
                    bed_poly = [(0.0, 0.0), (wf, 0.0), (wf, df), (0.0, df)]
            except (TypeError, ValueError):
                pass
    excl_polys: list[list[tuple[float, float]]] = []
    for item in printer_geometry.get("exclude_polygons") or []:
        poly = _parse_xy_point_list(item)
        if poly is not None:
            excl_polys.append(poly)
    return bed_poly, excl_polys, origin


def _parse_matrix_12(raw: str | None, context: str, issues: list[dict[str, str]]) -> tuple[float, ...] | None:
    if raw is None:
        return IDENTITY
    tokens = raw.split()
    if len(tokens) != 12:
        issues.append(_issue(
            "TRANSFORM_INVALID_ARITY", "error", "universal",
            f"{context}: expected 12 transform values, got {len(tokens)}",
            "Supply exactly 12 finite numeric values in 3MF row-vector affine order.",
        ))
        return None
    try:
        vals = tuple(float(t) for t in tokens)
    except ValueError:
        issues.append(_issue(
            "TRANSFORM_NON_NUMERIC", "error", "universal",
            f"{context}: non-numeric token in 12-value transform",
            "Replace invalid transform tokens with finite floating-point numbers.",
        ))
        return None
    if not all(math.isfinite(v) for v in vals):
        issues.append(_issue(
            "TRANSFORM_NON_FINITE", "error", "universal",
            f"{context}: non-finite value in 12-value transform",
            "Remove NaN/Infinity values from transform matrix.",
        ))
        return None
    if abs(_det3_rowvec(vals)) < 1e-12:
        issues.append(_issue(
            "TRANSFORM_SINGULAR", "error", "geometry",
            f"{context}: singular/zero-volume linear transform (det~0)",
            "Ensure scale and rotation produce an invertible 3x3 linear transform.",
        ))
        return None
    return vals


def _parse_matrix_16(raw: str, context: str, issues: list[dict[str, str]]) -> tuple[float, ...] | None:
    tokens = raw.split()
    if len(tokens) != 16:
        issues.append(_issue(
            "PART_MATRIX_INVALID_ARITY", "error", "native_dialect",
            f"{context}: expected 16 values in <part matrix>, got {len(tokens)}",
            "Use a 16-value row-major 4x4 matrix in Metadata/model_settings.config.",
        ))
        return None
    try:
        vals = tuple(float(t) for t in tokens)
    except ValueError:
        issues.append(_issue(
            "PART_MATRIX_NON_NUMERIC", "error", "native_dialect",
            f"{context}: non-numeric token in 16-value <part matrix>",
            "Fix malformed numeric tokens in <part matrix>.",
        ))
        return None
    if not all(math.isfinite(v) for v in vals):
        issues.append(_issue(
            "PART_MATRIX_NON_FINITE", "error", "native_dialect",
            f"{context}: non-finite value in 16-value <part matrix>",
            "Remove NaN/Infinity values from <part matrix>.",
        ))
        return None
    if not (abs(vals[12]) < 1e-6 and abs(vals[13]) < 1e-6 and abs(vals[14]) < 1e-6 and abs(vals[15] - 1.0) < 1e-6):
        issues.append(_issue(
            "PART_MATRIX_NOT_AFFINE", "error", "native_dialect",
            f"{context}: bottom row of <part matrix> must be [0 0 0 1]",
            "Use a valid affine 4x4 row-major matrix.",
        ))
        return None
    return vals


def _check_content_types(
    archive: zipfile.ZipFile,
    names: set[str],
    budget: Budget,
    issues: list[dict[str, str]],
    *,
    strict_opc: bool = False,
) -> bool:
    if "[Content_Types].xml" not in names:
        issues.append(_issue(
            "OPC_MISSING_CONTENT_TYPES", "error", "universal",
            "missing [Content_Types].xml",
            "Add a valid OPC [Content_Types].xml declaring Default/Override types for every part.",
        ))
        return False
    doc = safe_parse_xml(archive, "[Content_Types].xml", budget)
    if doc.tag != CT_NS + "Types":
        issues.append(_issue(
            "OPC_INVALID_CONTENT_TYPES_ROOT", "error", "universal",
            f"unexpected [Content_Types].xml root tag: {doc.tag}",
            f"Use root element <Types xmlns=\"{CT_NS[1:-1]}\">.",
        ))
        return False
    defaults: dict[str, str] = {}
    overrides: dict[str, str] = {}
    for child in doc:
        if child.tag == CT_NS + "Default":
            ext = (child.get("Extension") or "").lower()
            ctype = child.get("ContentType") or ""
            if not ext or not ctype:
                issues.append(_issue(
                    "OPC_MALFORMED_CONTENT_TYPE", "error", "universal",
                    "Default content type missing Extension or ContentType",
                    "Provide non-empty Extension and ContentType attributes.",
                ))
            else:
                defaults[ext] = ctype
        elif child.tag == CT_NS + "Override":
            part_name = (child.get("PartName") or "").lstrip("/")
            ctype = child.get("ContentType") or ""
            if not part_name or not ctype:
                issues.append(_issue(
                    "OPC_MALFORMED_CONTENT_TYPE", "error", "universal",
                    "Override content type missing PartName or ContentType",
                    "Provide non-empty PartName and ContentType attributes.",
                ))
            else:
                overrides[part_name] = ctype
    for member in sorted(names):
        if member == "[Content_Types].xml" or member.endswith("/"):
            continue
        if member in overrides:
            continue
        basename = posixpath.basename(member)
        if basename.startswith(".") and "." not in basename[1:]:
            ext = basename[1:].lower()
        else:
            ext = posixpath.splitext(member)[1].lstrip(".").lower()
        if ext not in defaults:
            if not strict_opc and member.startswith("Metadata/") and ext == "config":
                issues.append(_issue(
                    "OPC_UNDECLARED_NATIVE_CONFIG_CONTENT_TYPE", "warning", "native_dialect",
                    f"native metadata config omits declared content type (observed in OrcaSlicer 2.0.0.0 exports): {member}",
                    "Add <Default Extension=\"config\" ContentType=\"application/xml\"/> for strict OPC compliance.",
                ))
            else:
                issues.append(_issue(
                    "OPC_UNDECLARED_CONTENT_TYPE", "error", "universal",
                    f"archive member has no declared content type: {member}",
                    f"Add a <Default Extension=\"{ext}\"> or <Override PartName=\"/{member}\"> entry.",
                ))
    return True


def _validate_rels_file(
    archive: zipfile.ZipFile,
    rels_member: str,
    owner_part: str,
    names: set[str],
    budget: Budget,
    issues: list[dict[str, str]],
) -> list[dict[str, str]]:
    """Validate an OPC .rels part for unique IDs, valid attributes, and existing internal targets."""
    doc = safe_parse_xml(archive, rels_member, budget)
    if doc.tag != REL + "Relationships":
        issues.append(_issue(
            "OPC_INVALID_RELS_ROOT", "error", "universal",
            f"{rels_member}: unexpected root tag {doc.tag}",
            f"Use <Relationships xmlns=\"{REL[1:-1]}\">.",
        ))
        return []
    seen_ids: set[str] = set()
    entries: list[dict[str, str]] = []
    for rel in doc:
        if rel.tag != REL + "Relationship":
            issues.append(_issue(
                "OPC_INVALID_REL_ELEMENT", "error", "universal",
                f"{rels_member}: unexpected child element {rel.tag}",
                "Only <Relationship> elements are valid inside <Relationships>.",
            ))
            continue
        rid = rel.get("Id") or ""
        rtype = rel.get("Type") or ""
        raw_target = rel.get("Target") or ""
        mode = rel.get("TargetMode", "Internal")
        if not rid or not rtype or not raw_target:
            issues.append(_issue(
                "OPC_MALFORMED_REL", "error", "universal",
                f"{rels_member}: Relationship missing Id, Type, or Target",
                "Specify non-empty Id, Type, and Target attributes.",
            ))
            continue
        if rid in seen_ids:
            issues.append(_issue(
                "OPC_DUPLICATE_REL_ID", "error", "universal",
                f"{rels_member}: duplicate Relationship Id {rid!r}",
                "Assign a unique Id to every Relationship in each .rels file.",
            ))
        seen_ids.add(rid)
        if mode != "Internal":
            issues.append(_issue(
                "OPC_EXTERNAL_REL_UNSUPPORTED", "error", "universal",
                f"{rels_member}: unsupported TargetMode={mode!r} on {rid!r}",
                "Use Internal package targets only.",
            ))
            continue
        try:
            resolved = member_path(raw_target, owner_part)
        except ValueError as exc:
            issues.append(_issue(
                "OPC_UNSAFE_REL_TARGET", "error", "universal",
                f"{rels_member}: unsafe target {raw_target!r} ({exc})",
                "Use normalized safe relative or package-absolute internal paths.",
            ))
            continue
        if resolved not in names:
            issues.append(_issue(
                "OPC_DANGLING_REL_TARGET", "error", "universal",
                f"{rels_member}: target does not exist in archive: {resolved}",
                "Ensure every relationship target points to an existing member inside the 3MF archive.",
            ))
        entries.append({"id": rid, "type": rtype, "target": resolved})
    return entries


def _parse_mesh(mesh_el: ET.Element, budget: Budget, context: str, issues: list[dict[str, str]]) -> dict[str, Any] | None:
    verts: list[tuple[float, float, float]] = []
    for v_el in mesh_el.iterfind(CORE + "vertices/" + CORE + "vertex"):
        budget.add("vertex", MAX_VERTICES)
        try:
            c = (float(v_el.get("x")), float(v_el.get("y")), float(v_el.get("z")))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            issues.append(_issue(
                "MESH_INVALID_VERTEX", "error", "geometry",
                f"{context}: invalid vertex coordinate",
                "Ensure every <vertex> has finite numeric x, y, z attributes.",
            ))
            return None
        if not all(math.isfinite(x) for x in c):
            issues.append(_issue(
                "MESH_NON_FINITE_VERTEX", "error", "geometry",
                f"{context}: non-finite vertex coordinate",
                "Remove NaN/Infinity vertices from source mesh.",
            ))
            return None
        verts.append(c)

    faces: list[tuple[int, int, int]] = []
    for t_el in mesh_el.iterfind(CORE + "triangles/" + CORE + "triangle"):
        budget.add("triangle", MAX_TRIANGLES)
        try:
            f = (int(t_el.get("v1")), int(t_el.get("v2")), int(t_el.get("v3")))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            issues.append(_issue(
                "MESH_INVALID_TRIANGLE", "error", "geometry",
                f"{context}: invalid triangle vertex index",
                "Ensure v1, v2, v3 are valid non-negative integer indices.",
            ))
            return None
        if len(set(f)) != 3 or any(i < 0 or i >= len(verts) for i in f):
            issues.append(_issue(
                "MESH_INDEX_OUT_OF_RANGE", "error", "geometry",
                f"{context}: triangle index out of range or degenerate: {f}",
                "Fix triangle indices to reference distinct existing vertices.",
            ))
            return None
        faces.append(f)

    if not verts or not faces:
        issues.append(_issue(
            "MESH_EMPTY", "error", "geometry",
            f"{context}: mesh has no vertices or triangles",
            "Provide a non-empty valid triangle mesh.",
        ))
        return None
    return {"vertices": verts, "faces": faces}


def _check_sequential_clearance(
    plate_id: str,
    instances: list[dict[str, Any]],
    printer_geometry: dict[str, Any],
    issues: list[dict[str, str]],
    *,
    allow_unverified_order: bool = False,
) -> str:
    """Validate 'by object' sequential printing clearance; fail closed if gantry params or order/volume unverified."""
    radius = printer_geometry.get("extruder_clearance_radius_mm")
    h_rod = printer_geometry.get("extruder_clearance_height_to_rod_mm")
    h_lid = printer_geometry.get("extruder_clearance_height_to_lid_mm")
    if radius is None or h_rod is None or h_lid is None:
        issues.append(_issue(
            "SEQUENTIAL_CONSTRAINTS_MISSING", "error", "sequential",
            f"plate {plate_id}: sequential 'by object' mode requires extruder_clearance_radius, "
            "extruder_clearance_height_to_rod, and extruder_clearance_height_to_lid",
            "Supply measured machine gantry clearance parameters or switch print_sequence to 'by layer'.",
        ))
        return "failed_closed_missing_params"
    if radius <= 0.0:
        issues.append(_issue(
            "SEQUENTIAL_INVALID_RADIUS", "error", "sequential",
            f"plate {plate_id}: extruder_clearance_radius must be > 0 for sequential mode",
            "Provide a positive measured gantry clearance radius.",
        ))
        return "failed_closed_invalid_params"
    tall_rod = [inst for inst in instances if inst["world_box"][1][2] > h_rod + 1e-6]
    # Check tall objects against rod/lid limits
    for idx, inst in enumerate(instances):
        max_z = inst["world_box"][1][2]
        if max_z > h_lid + 1e-6:
            issues.append(_issue(
                "SEQUENTIAL_HEIGHT_EXCEEDS_LID", "error", "sequential",
                f"plate {plate_id} object {inst['label']}: height {max_z:.2f} mm exceeds lid clearance {h_lid:.2f} mm",
                "Move tall part off sequential plate or use 'by layer' sequence.",
            ))
        if max_z > h_rod + 1e-6 and (len(tall_rod) > 1 or idx < len(instances) - 1):
            issues.append(_issue(
                "SEQUENTIAL_HEIGHT_EXCEEDS_ROD", "error", "sequential",
                f"plate {plate_id} object {inst['label']}: height {max_z:.2f} mm exceeds rod clearance {h_rod:.2f} mm before subsequent prints",
                "Print tallest object last (if order verified in slicer) or switch to 'by layer'.",
            ))
    # Pairwise swept gantry footprint approximation using measured radius
    for i in range(len(instances)):
        for j in range(i + 1, len(instances)):
            viol, dist = g2d.shapes_within_clearance(
                instances[i]["xy_tris"], instances[j]["xy_tris"], radius
            )
            if viol:
                issues.append(_issue(
                    "SEQUENTIAL_GANTRY_COLLISION", "error", "sequential",
                    f"plate {plate_id}: {instances[i]['label']} and {instances[j]['label']} "
                    f"distance {dist:.2f} mm < required gantry clearance radius {radius:.2f} mm",
                    "Increase object spacing to exceed machine extruder_clearance_radius or switch to 'by layer'.",
                ))
    if len(instances) <= 1:
        return "single_object_only"
    issues.append(_issue(
        "SEQUENTIAL_ORDER_AND_SWEPT_VOLUME_UNVERIFIED",
        "warning" if allow_unverified_order else "error",
        "sequential",
        f"plate {plate_id}: <model_instance> order does not prove actual slicer execution order, and "
        "pairwise XY radius + rod/lid height checks do not verify the full 3D swept toolhead/gantry volume",
        "Verify actual print order and swept collision volume inside OrcaSlicer/Bambu Studio, "
        "switch print_sequence to 'by layer', or explicitly pass allow_unverified_sequential_order=True for heuristic review only.",
    ))
    return "heuristic_only_unverified" if allow_unverified_order else "failed_closed_unsupported"


def validate_3mf(
    path: str | Path,
    *,
    expected_plates_layout: dict[str, dict[str, Any]] | None = None,
    printer_geometry: dict[str, Any] | None = None,
    clearance_mm: float = 0.0,
    per_object_brim_mm: dict[str, float] | None = None,
    per_object_support_margin_mm: dict[str, float] | None = None,
    global_skirt_margin_mm: float = 0.0,
    prime_tower_polygon: list[tuple[float, float]] | None = None,
    allow_empty_plates: bool = False,
    allow_structural_only: bool = True,
    strict_native_dialect: bool = False,
    strict_opc: bool = False,
    require_bed_bounds: bool = True,
    allow_unverified_sequential_order: bool = False,
    z_tolerance_mm: float = 0.05,
) -> dict[str, Any]:
    """Independently validate a multi-plate 3MF archive and return a structured report.

    Args:
        expected_plates_layout: Optional mapping of plater_id (str) -> {
            "origin": [ox, oy],
            "width_mm": w, "depth_mm": d, "height_mm": h,
            "bed_polygon": [[x, y], ...],          # optional local polygon
            "exclude_polygons": [[[x, y], ...]],   # optional local exclusions
            "print_sequence": "by layer" | "by object",
        }. Supplied independently of the generator.
    """
    issues: list[dict[str, str]] = []
    broad_phase_overlaps: list[dict[str, Any]] = []
    proven_collisions: list[dict[str, Any]] = []
    aabb_false_positives: list[dict[str, Any]] = []

    p = Path(path)
    if not p.is_file():
        issues.append(_issue("FILE_NOT_FOUND", "error", "universal", f"file not found: {p}", "Provide an existing .3mf path."))
        return _finalize(issues, broad_phase_overlaps, proven_collisions, aabb_false_positives, {})

    if p.stat().st_size > MAX_ARCHIVE:
        issues.append(_issue("ARCHIVE_TOO_LARGE", "error", "universal", "archive exceeds size limit", "Split project into smaller batches."))
        return _finalize(issues, broad_phase_overlaps, proven_collisions, aabb_false_positives, {})

    if clearance_mm < 0.0 or not math.isfinite(clearance_mm):
        raise ValueError("clearance_mm must be finite and non-negative")
    if global_skirt_margin_mm < 0.0 or not math.isfinite(global_skirt_margin_mm):
        raise ValueError("global_skirt_margin_mm must be finite and non-negative")

    budget = Budget()
    summary: dict[str, Any] = {
        "file": str(p),
        "root_model": None,
        "plates": [],
        "application": None,
        "orca_version": None,
        "profile_status": "missing",
        "material_validation_status": "unverified",
        "referenced_extruders": [],
        "filament_slot_count": None,
        "bed_bounds_status": "unvalidated",
        "sequential_validation_status": "not_applicable",
        "extension_case_warnings": 0,
    }

    with zipfile.ZipFile(p) as archive:
        names = archive_members(archive)

        # 1. Content Types
        _check_content_types(archive, names, budget, issues, strict_opc=strict_opc)

        # 2. Root & nested .rels validation (including Metadata/_rels/*.rels)
        if "_rels/.rels" not in names:
            issues.append(_issue("OPC_MISSING_ROOT_RELS", "error", "universal", "missing _rels/.rels", "Add _rels/.rels referencing the root 3D model."))
            return _finalize(issues, broad_phase_overlaps, proven_collisions, aabb_false_positives, summary)

        root_rels = _validate_rels_file(archive, "_rels/.rels", "", names, budget, issues)
        model_roots = [r["target"] for r in root_rels if r["type"] == MODEL_REL]
        if len(model_roots) != 1:
            issues.append(_issue(
                "OPC_ROOT_MODEL_COUNT", "error", "universal",
                f"expected exactly 1 root model relationship, found {len(model_roots)}",
                "Declare exactly one 3D model relationship in _rels/.rels.",
            ))
            return _finalize(issues, broad_phase_overlaps, proven_collisions, aabb_false_positives, summary)
        root_model = model_roots[0]
        summary["root_model"] = root_model

        # Validate all other .rels files in archive (3D/_rels/*.rels, Metadata/_rels/*.rels, etc.)
        owner_model_rels: dict[str, set[str]] = collections.defaultdict(set)
        owner_model_rels[""].update(model_roots)
        all_rel_targets: set[str] = {root_model}
        for rels_name in sorted(n for n in names if n.lower().endswith(".rels") and n != "_rels/.rels"):
            dir_part = posixpath.dirname(rels_name)
            owner_dir = posixpath.dirname(dir_part) if posixpath.basename(dir_part).lower() == "_rels" else ""
            owner_file = posixpath.splitext(posixpath.basename(rels_name))[0]
            owner_part = posixpath.join(owner_dir, owner_file) if owner_dir else owner_file
            entries = _validate_rels_file(archive, rels_name, owner_part, names, budget, issues)
            for e in entries:
                all_rel_targets.add(e["target"])
                if e["type"] == MODEL_REL:
                    owner_model_rels[owner_part].add(e["target"])

        # 3. Check model files (case-insensitive discovery, flag uppercase extension as dialect warning)
        model_parts = sorted(n for n in names if n.lower().endswith(".model"))
        for mp in model_parts:
            if not mp.endswith(".model"):
                summary["extension_case_warnings"] += 1
                issues.append(_issue(
                    "EXT_CASE_NON_LOWERCASE", "warning", "native_dialect",
                    f"model member uses non-lowercase extension: {mp}",
                    "Use lowercase '.model' for widest native slicer compatibility.",
                ))
        if root_model not in model_parts:
            issues.append(_issue("OPC_MISSING_ROOT_MODEL", "error", "universal", f"root model missing: {root_model}", "Include the root .model file in the archive."))
            return _finalize(issues, broad_phase_overlaps, proven_collisions, aabb_false_positives, summary)
        if len(model_parts) > MAX_MODELS:
            issues.append(_issue("MODEL_COUNT_EXCEEDED", "error", "universal", "too many .model parts", "Split project into smaller batches."))
            return _finalize(issues, broad_phase_overlaps, proven_collisions, aabb_false_positives, summary)

        # 4. Parse all .model files and resolve resources/components
        resources: dict[tuple[str, str], dict[str, Any]] = {}
        build_el: ET.Element | None = None
        for part in model_parts:
            doc = safe_parse_xml(archive, part, budget)
            if doc.tag != CORE + "model":
                issues.append(_issue("MODEL_INVALID_ROOT", "error", "universal", f"{part}: unexpected root tag {doc.tag}", "Use 3MF Core model namespace."))
                continue
            if doc.get("unit", "millimeter") != "millimeter":
                issues.append(_issue("MODEL_NON_MM_UNIT", "error", "geometry", f"{part}: unit must be 'millimeter'", "Export models in millimetre units."))
            if part == root_model:
                for meta in doc.iterfind(CORE + "metadata"):
                    mname = meta.get("name") or ""
                    if mname == "Application":
                        summary["application"] = (meta.text or "").strip()
                    elif mname == "OrcaSlicer":
                        summary["orca_version"] = (meta.text or "").strip()
                build_el = doc.find(CORE + "build")
            for obj_el in doc.iterfind(CORE + "resources/" + CORE + "object"):
                budget.add("object", MAX_OBJECTS)
                try:
                    oid = object_id(obj_el.get("id"))
                except ValueError:
                    issues.append(_issue("OBJECT_INVALID_ID", "error", "universal", f"{part}: invalid object id {obj_el.get('id')!r}", "Use canonical positive integer IDs."))
                    continue
                key = (part, oid)
                if key in resources:
                    issues.append(_issue("OBJECT_DUPLICATE_ID", "error", "universal", f"{part}: duplicate object id {oid}", "Assign unique object IDs within each model file."))
                    continue
                meshes = obj_el.findall(CORE + "mesh")
                comp_lists = obj_el.findall(CORE + "components")
                if len(meshes) + len(comp_lists) != 1:
                    issues.append(_issue("OBJECT_INVALID_CONTENT", "error", "universal", f"{part} object {oid}: must contain either <mesh> or <components>", "Provide valid mesh or component list."))
                    continue
                if meshes:
                    parsed = _parse_mesh(meshes[0], budget, f"{part}#obj{oid}", issues)
                    if parsed is None:
                        continue
                    resources[key] = {
                        "name": obj_el.get("name") or oid,
                        "mesh": parsed,
                        "components": [],
                    }
                else:
                    comps = []
                    for c_el in comp_lists[0].iterfind(CORE + "component"):
                        budget.add("component", MAX_COMPONENTS)
                        raw_path = c_el.get(PROD + "path")
                        # Check for non-canonical p: prefix only under strict native dialect if needed
                        target_part = part
                        if raw_path is not None:
                            try:
                                target_part = member_path(raw_path, part)
                            except ValueError as exc:
                                issues.append(_issue("PROD_UNSAFE_PATH", "error", "production", f"{part} obj {oid}: unsafe component path ({exc})", "Use valid package-absolute or relative path."))
                                continue
                            if target_part != part and target_part not in owner_model_rels.get(part, set()):
                                hint = (
                                    " (target appears under a different owner or non-model relationship type)"
                                    if target_part in all_rel_targets else ""
                                )
                                issues.append(_issue(
                                    "PROD_UNDECLARED_COMPONENT_REL", "error", "production",
                                    f"{part} obj {oid}: component target {target_part} lacks a 3D model Relationship owned by {part}{hint}",
                                    "Add a 3D model Relationship entry in the owning model's _rels/*.rels part.",
                                ))
                        try:
                            cid = object_id(c_el.get("objectid"))
                        except ValueError:
                            issues.append(_issue("COMPONENT_INVALID_ID", "error", "universal", f"{part} obj {oid}: invalid component objectid", "Use positive integer objectid."))
                            continue
                        mat = _parse_matrix_12(c_el.get("transform"), f"{part}#obj{oid}->comp({target_part}#{cid})", issues)
                        if mat is None:
                            continue
                        comps.append({"target": (target_part, cid), "transform": mat})
                    if not comps:
                        issues.append(_issue("COMPONENT_EMPTY", "error", "universal", f"{part} obj {oid}: empty <components>", "Add at least one valid component reference."))
                        continue
                    resources[key] = {
                        "name": obj_el.get("name") or oid,
                        "mesh": None,
                        "components": comps,
                    }

        # Check native Application tag (version-specific dialect, NOT universal!)
        app = summary["application"]
        if strict_native_dialect:
            if not app or not (app.startswith("BambuStudio-") or app.startswith("OrcaSlicer-")):
                issues.append(_issue(
                    "DIALECT_APPLICATION_TAG", "warning", "native_dialect",
                    f"Application metadata {app!r} does not use BambuStudio-/OrcaSlicer- prefix",
                    "Set Application metadata to a recognized version-specific prefix if targeting strict native import.",
                ))

        # 5. Flatten resource DAG to transformed 3D triangles (fails closed on cycles/missing)
        flat_cache: dict[tuple[str, str], list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]]] = {}
        active: set[tuple[str, str]] = set()

        def flatten_resource(key: tuple[str, str], depth: int = 1) -> list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]] | None:
            if depth > MAX_COMPONENT_DEPTH:
                issues.append(_issue("COMPONENT_DEPTH_EXCEEDED", "error", "universal", f"component nesting exceeds {MAX_COMPONENT_DEPTH}", "Flatten deeply nested components."))
                return None
            if key in active:
                issues.append(_issue("COMPONENT_CYCLE", "error", "universal", f"cyclic component reference at {key}", "Remove circular component references."))
                return None
            if key not in resources:
                issues.append(_issue("COMPONENT_MISSING_REF", "error", "universal", f"missing referenced object {key}", "Ensure every component/item points to an existing object mesh."))
                return None
            if key in flat_cache:
                return flat_cache[key]
            active.add(key)
            res = resources[key]
            out_tris: list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]] = []
            if res["mesh"] is not None:
                verts = res["mesh"]["vertices"]
                for a, b, c in res["mesh"]["faces"]:
                    out_tris.append((verts[a], verts[b], verts[c]))
            else:
                for comp in res["components"]:
                    child_tris = flatten_resource(comp["target"], depth + 1)
                    if child_tris is None:
                        active.remove(key)
                        return None
                    cm = comp["transform"]
                    for a, b, c in child_tris:
                        ctx = f"resource({key[0]}#{key[1]})->comp({comp['target'][0]}#{comp['target'][1]})"
                        ta = _apply_12_checked(a, cm, ctx, issues)
                        if ta is None:
                            active.remove(key)
                            return None
                        tb = _apply_12_checked(b, cm, ctx, issues)
                        if tb is None:
                            active.remove(key)
                            return None
                        tc = _apply_12_checked(c, cm, ctx, issues)
                        if tc is None:
                            active.remove(key)
                            return None
                        out_tris.append((ta, tb, tc))
                    if len(out_tris) > MAX_EXPANDED_TRIANGLES:
                        issues.append(_issue("EXPANDED_TRIANGLES_EXCEEDED", "error", "geometry", "expanded triangle budget exceeded", "Reduce mesh complexity."))
                        active.remove(key)
                        return None
            active.remove(key)
            flat_cache[key] = out_tris
            return out_tris

        # 6. Build items
        build_items: list[dict[str, Any]] = []
        per_obj_idx: collections.Counter[str] = collections.Counter()
        if build_el is None:
            issues.append(_issue("BUILD_MISSING", "error", "universal", "root model missing <build> element", "Add <build> with at least one <item>."))
        else:
            for item_el in build_el.iterfind(CORE + "item"):
                budget.add("build item", MAX_BUILD_ITEMS)
                raw_path = item_el.get(PROD + "path")
                target_part = root_model
                if raw_path is not None:
                    try:
                        target_part = member_path(raw_path, root_model)
                    except ValueError as exc:
                        issues.append(_issue("BUILD_UNSAFE_PATH", "error", "production", f"build item unsafe p:path ({exc})", "Use valid internal path."))
                        continue
                    if target_part != root_model and target_part not in owner_model_rels.get(root_model, set()):
                        hint = (
                            " (target appears under a different owner or non-model relationship type)"
                            if target_part in all_rel_targets else ""
                        )
                        issues.append(_issue(
                            "PROD_UNDECLARED_BUILD_ITEM_REL", "error", "production",
                            f"build item target {target_part} lacks a 3D model Relationship owned by {root_model}{hint}",
                            "Add a 3D model Relationship entry in the root model's _rels/*.rels part.",
                        ))
                try:
                    oid = object_id(item_el.get("objectid"))
                except ValueError:
                    issues.append(_issue("BUILD_INVALID_ID", "error", "universal", f"invalid build item objectid {item_el.get('objectid')!r}", "Use valid positive integer objectid."))
                    continue
                im = _parse_matrix_12(item_el.get("transform"), f"build#item({target_part}#{oid})", issues)
                if im is None:
                    continue
                local_tris = flatten_resource((target_part, oid))
                if local_tris is None:
                    continue
                world_tris: list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]] = []
                tx_ok = True
                ctx = f"build#item({target_part}#{oid})"
                for a, b, c in local_tris:
                    wa = _apply_12_checked(a, im, ctx, issues)
                    if wa is None:
                        tx_ok = False
                        break
                    wb = _apply_12_checked(b, im, ctx, issues)
                    if wb is None:
                        tx_ok = False
                        break
                    wc = _apply_12_checked(c, im, ctx, issues)
                    if wc is None:
                        tx_ok = False
                        break
                    world_tris.append((wa, wb, wc))
                if not tx_ok or not world_tris:
                    continue
                all_pts = [pt for tri in world_tris for pt in tri]
                world_box = (
                    (min(pt[0] for pt in all_pts), min(pt[1] for pt in all_pts), min(pt[2] for pt in all_pts)),
                    (max(pt[0] for pt in all_pts), max(pt[1] for pt in all_pts), max(pt[2] for pt in all_pts)),
                )
                if not all(math.isfinite(world_box[1][i] - world_box[0][i]) for i in range(3)):
                    issues.append(_issue(
                        "TRANSFORM_OVERFLOW_NON_FINITE", "error", "geometry",
                        f"{ctx}: world bounding box span overflowed to non-finite value",
                        "Reduce source vertex magnitudes or transform scales so bounds stay finite.",
                    ))
                    continue
                xy_tris = [
                    ((a[0], a[1]), (b[0], b[1]), (c[0], c[1]))
                    for a, b, c in world_tris
                    if g2d.triangle_area(((a[0], a[1]), (b[0], b[1]), (c[0], c[1]))) > 1e-10
                ]
                inst_idx = per_obj_idx[oid]
                per_obj_idx[oid] += 1
                build_items.append({
                    "object_id": oid,
                    "instance_id": inst_idx,
                    "name": resources[(target_part, oid)]["name"],
                    "label": f"{resources[(target_part, oid)]['name']}#{oid}:{inst_idx}",
                    "transform": im,
                    "printable": item_el.get("printable", "1") in ("1", "true"),
                    "world_box": world_box,
                    "xy_tris": xy_tris,
                })

        # 7. Profile settings check
        project_settings: dict[str, Any] = {}
        if "Metadata/project_settings.config" not in names:
            issues.append(_issue(
                "PROFILE_MISSING", "error", "native_dialect",
                "missing Metadata/project_settings.config",
                "Embed a donor or resolved Orca/Bambu project_settings.config JSON.",
            ))
        else:
            try:
                raw_ps = archive.read("Metadata/project_settings.config").decode("utf-8")
                loaded_ps = json.loads(raw_ps)
                if not isinstance(loaded_ps, dict):
                    raise ValueError("must be JSON object")
                project_settings = loaded_ps
                if project_settings.get("inherits"):
                    issues.append(_issue(
                        "PROFILE_UNRESOLVED_INHERITS", "error", "native_dialect",
                        f"project_settings.config has unresolved inherits: {project_settings['inherits']!r}",
                        "Flatten the inherits chain via orca_cli.resolve_profile_chain before embedding.",
                    ))
                    summary["profile_status"] = "unresolved_inherits"
                elif project_settings.get("structural_only_not_print_ready"):
                    summary["profile_status"] = "structural_only_not_print_ready"
                    issues.append(_issue(
                        "PROFILE_STRUCTURAL_ONLY",
                        "warning" if allow_structural_only else "error",
                        "native_dialect",
                        "embedded profile is a generic structural-only fallback, NOT print-ready",
                        "Replace with a resolved donor .3mf or real printer/process/filament JSON profiles before slicing.",
                    ))
                else:
                    summary["profile_status"] = "present"
            except (UnicodeError, ValueError, json.JSONDecodeError) as exc:
                issues.append(_issue(
                    "PROFILE_INVALID_JSON", "error", "native_dialect",
                    f"invalid Metadata/project_settings.config: {exc}",
                    "Embed a valid UTF-8 JSON object in Metadata/project_settings.config.",
                ))

        # 8. Model settings, <part matrix>, extruder slots, plate bijection & orphan IDs
        by_key = {(bi["object_id"], bi["instance_id"]): bi for bi in build_items}
        seen_instances: set[tuple[str, int]] = set()
        seen_plates: set[str] = set()
        plate_objects: list[dict[str, Any]] = []
        referenced_extruders: set[int] = set()

        if "Metadata/model_settings.config" not in names:
            issues.append(_issue(
                "MODEL_SETTINGS_MISSING", "error", "native_dialect",
                "missing Metadata/model_settings.config",
                "Include Metadata/model_settings.config with <object>, <part>, and <plate> metadata.",
            ))
        else:
            cfg = safe_parse_xml(archive, "Metadata/model_settings.config", budget)
            for obj_cfg in cfg.iterfind("object"):
                try:
                    oid = object_id(obj_cfg.get("id"))
                except ValueError:
                    issues.append(_issue("META_INVALID_OBJECT_ID", "error", "native_dialect", f"invalid metadata object id {obj_cfg.get('id')!r}", "Use valid positive integer object id."))
                    continue
                if oid not in per_obj_idx:
                    issues.append(_issue("META_ORPHAN_OBJECT_ID", "error", "native_dialect", f"model_settings object id {oid} has no build item", "Remove orphan <object> entries or add matching build items."))
                for meta in obj_cfg.iterfind("metadata"):
                    if meta.get("key") == "extruder":
                        ext = _parse_positive_extruder(meta.get("value"), f"model_settings obj#{oid}", issues)
                        if ext is not None:
                            referenced_extruders.add(ext)
                for part_cfg in obj_cfg.iterfind("part"):
                    for meta in part_cfg.iterfind("metadata"):
                        if meta.get("key") == "matrix" and meta.get("value") is not None:
                            _parse_matrix_16(meta.get("value") or "", f"model_settings obj#{oid}/part#{part_cfg.get('id')}", issues)
                        elif meta.get("key") == "extruder":
                            ext = _parse_positive_extruder(meta.get("value"), f"model_settings obj#{oid}/part#{part_cfg.get('id')}", issues)
                            if ext is not None:
                                referenced_extruders.add(ext)

            for plate_el in cfg.iterfind("plate"):
                budget.add("plate", MAX_PLATES)
                meta_map = {m.get("key"): m.get("value") for m in plate_el.iterfind("metadata") if m.get("key") is not None}
                raw_pid = meta_map.get("plater_id")
                try:
                    pid = object_id(raw_pid)
                except ValueError:
                    issues.append(_issue("PLATE_INVALID_ID", "error", "native_dialect", f"invalid plater_id: {raw_pid!r}", "Assign canonical positive integer plater_id values."))
                    continue
                if pid in seen_plates:
                    issues.append(_issue("PLATE_DUPLICATE_ID", "error", "native_dialect", f"duplicate plater_id: {pid}", "Ensure every <plate> has a unique plater_id."))
                    continue
                seen_plates.add(pid)
                inst_list: list[dict[str, Any]] = []
                for mi_el in plate_el.iterfind("model_instance"):
                    budget.add("plate instance", MAX_PLATE_INSTANCES)
                    mm = {m.get("key"): m.get("value") for m in mi_el.iterfind("metadata") if m.get("key") is not None}
                    try:
                        moid = object_id(mm.get("object_id"))
                        miid_raw = mm.get("instance_id")
                        if miid_raw is None or not miid_raw.isdigit():
                            raise ValueError("invalid instance_id")
                        miid = int(miid_raw)
                    except ValueError:
                        issues.append(_issue("PLATE_INVALID_INSTANCE_REF", "error", "native_dialect", f"plate {pid}: invalid model_instance object_id/instance_id", "Use valid object_id and zero-based integer instance_id."))
                        continue
                    if "extruder" in mm:
                        ext = _parse_positive_extruder(mm.get("extruder"), f"plate {pid} model_instance({moid}:{miid})", issues)
                        if ext is not None:
                            referenced_extruders.add(ext)
                    ikey = (moid, miid)
                    if ikey in seen_instances:
                        issues.append(_issue("PLATE_DUPLICATE_INSTANCE", "error", "native_dialect", f"plate {pid}: duplicate assignment of instance {ikey}", "Assign each build instance to exactly one plate."))
                        continue
                    if ikey not in by_key:
                        issues.append(_issue("PLATE_ORPHAN_INSTANCE", "error", "native_dialect", f"plate {pid}: model_instance {ikey} not found in <build>", "Ensure every plate instance references an existing build item."))
                        continue
                    seen_instances.add(ikey)
                    inst_list.append(by_key[ikey])

                if not inst_list and not allow_empty_plates:
                    issues.append(_issue("PLATE_EMPTY", "error", "native_dialect", f"plate {pid} ({meta_map.get('plater_name', '')}) has zero instances", "Remove empty plate or pass allow_empty_plates=True."))

                plate_objects.append({
                    "id": pid,
                    "name": meta_map.get("plater_name") or f"Plate {pid}",
                    "print_sequence": meta_map.get("print_sequence") or project_settings.get("print_sequence") or "by layer",
                    "instances": inst_list,
                })

            # Audit <assemble_item> presence/validity without double-applying transform
            for asm_el in cfg.iterfind("assemble/assemble_item"):
                raw_m = asm_el.get("transform")
                if raw_m:
                    _parse_matrix_12(raw_m, f"assemble_item({asm_el.get('object_id')}:{asm_el.get('instance_id')})", issues)

        # 8b. Material / filament slot audit against referenced extruders
        effective_extruders = set(referenced_extruders)
        if not effective_extruders and build_items:
            effective_extruders.add(1)
        summary["referenced_extruders"] = sorted(effective_extruders)

        ps_status = summary["profile_status"]
        if ps_status in ("missing", "unresolved_inherits"):
            summary["material_validation_status"] = "failed"
        elif ps_status == "structural_only_not_print_ready":
            summary["material_validation_status"] = "skipped_structural_only"
            raw_ec = project_settings.get("extruder_count")
            if isinstance(raw_ec, int) and not isinstance(raw_ec, bool) and raw_ec >= 1:
                summary["filament_slot_count"] = raw_ec
                for ext in sorted(effective_extruders):
                    if ext > raw_ec:
                        issues.append(_issue(
                            "MATERIAL_EXTRUDER_SLOT_MISSING", "error", "native_dialect",
                            f"object/part references extruder {ext}, but structural profile declares only {raw_ec} slot(s)",
                            "Align extruder indices with available filament/extruder slots.",
                        ))
        elif ps_status == "present":
            mat_errors_before = sum(1 for i in issues if i["severity"] == "error")
            raw_ft = project_settings.get("filament_type")
            if not isinstance(raw_ft, list) or not raw_ft:
                issues.append(_issue(
                    "MATERIAL_FILAMENT_MISSING", "error", "native_dialect",
                    "project_settings.config lacks a non-empty filament_type array",
                    "Embed resolved filament profile settings (filament_type and per-slot vectors) in Metadata/project_settings.config.",
                ))
            else:
                slot_count = len(raw_ft)
                summary["filament_slot_count"] = slot_count
                raw_ec = project_settings.get("extruder_count")
                if raw_ec is not None:
                    if isinstance(raw_ec, bool) or not isinstance(raw_ec, int) or raw_ec < 1 or slot_count < raw_ec:
                        issues.append(_issue(
                            "MATERIAL_SLOT_COUNT_MISMATCH", "error", "native_dialect",
                            f"extruder_count={raw_ec!r} does not match filament_type length {slot_count}",
                            "Ensure filament_type contains at least extruder_count valid slots.",
                        ))
                for vkey in _FILAMENT_VECTOR_KEYS:
                    if vkey in project_settings:
                        vec = project_settings[vkey]
                        if isinstance(vec, list) and vec and len(vec) != slot_count:
                            issues.append(_issue(
                                "MATERIAL_SLOT_LENGTH_MISMATCH", "error", "native_dialect",
                                f"{vkey} has {len(vec)} entries, expected {slot_count} matching filament_type",
                                "Align all per-slot filament arrays to the same slot count.",
                            ))
                for ext in sorted(effective_extruders):
                    if ext > slot_count:
                        issues.append(_issue(
                            "MATERIAL_EXTRUDER_SLOT_MISSING", "error", "native_dialect",
                            f"object/part references extruder {ext}, but project_settings.config provides only {slot_count} filament slot(s)",
                            "Add a filament profile for every referenced extruder slot or fix the part/object extruder index.",
                        ))
                    elif not isinstance(raw_ft[ext - 1], str) or not raw_ft[ext - 1].strip():
                        issues.append(_issue(
                            "MATERIAL_FILAMENT_EMPTY_SLOT", "error", "native_dialect",
                            f"filament_type slot {ext} is empty or non-string",
                            "Provide a valid filament type string for every referenced extruder slot.",
                        ))
            mat_errors_after = sum(1 for i in issues if i["severity"] == "error")
            if mat_errors_after == mat_errors_before:
                summary["material_validation_status"] = "verified"
                summary["profile_status"] = "verified"
            else:
                summary["material_validation_status"] = "failed"
                summary["profile_status"] = "invalid_materials"

        unassigned = set(by_key) - seen_instances
        for ukey in sorted(unassigned):
            issues.append(_issue(
                "BUILD_UNASSIGNED_INSTANCE", "error", "native_dialect",
                f"build instance {ukey} is not assigned to any plate",
                "Assign every build item instance to a <plate> in Metadata/model_settings.config.",
            ))

        # 9. Exact transformed geometry, Z seating, bed bounds, exclusions, brim/support/skirt/tower,
        #    broad-phase vs narrow-phase collisions, and sequential gantry clearance.
        all_beds_checked = bool(plate_objects)
        seq_statuses: list[str] = []
        for po in plate_objects:
            pid = po["id"]
            insts = po["instances"]
            p_layout = (expected_plates_layout or {}).get(pid)
            p_geom = printer_geometry

            # Check Z seating and build height
            max_height = None
            if p_layout and p_layout.get("height_mm") is not None:
                max_height = float(p_layout["height_mm"])
            elif p_geom and p_geom.get("height_mm") is not None:
                max_height = float(p_geom["height_mm"])
            elif project_settings.get("printable_height"):
                try:
                    raw_h = project_settings["printable_height"]
                    max_height = float(raw_h[0] if isinstance(raw_h, list) else raw_h)
                except (TypeError, ValueError):
                    pass

            for inst in insts:
                min_z = inst["world_box"][0][2]
                max_z = inst["world_box"][1][2]
                if min_z < -z_tolerance_mm:
                    issues.append(_issue(
                        "GEOM_BELOW_BED", "error", "geometry",
                        f"plate {pid} {inst['label']}: min Z={min_z:.3f} mm is below bed (Z=0)",
                        "Seat transformed geometry at Z=0 after rotation and scaling.",
                    ))
                elif min_z > z_tolerance_mm:
                    issues.append(_issue(
                        "GEOM_FLOATING", "error", "geometry",
                        f"plate {pid} {inst['label']}: min Z={min_z:.3f} mm floats above bed (Z=0)",
                        "Lower object so its lowest transformed vertex rests on Z=0.",
                    ))
                if max_height is not None and max_z > max_height + z_tolerance_mm:
                    issues.append(_issue(
                        "GEOM_EXCEEDS_HEIGHT", "error", "geometry",
                        f"plate {pid} {inst['label']}: max Z={max_z:.2f} mm exceeds printable height {max_height:.2f} mm",
                        "Scale down, re-orient, or use a printer with sufficient Z height.",
                    ))

            # Bed polygon & exclusion checks (from expected_plates_layout, or single-plate printer/settings)
            origin: tuple[float, float] = (0.0, 0.0)
            local_bed: list[tuple[float, float]] | None = None
            local_excl: list[list[tuple[float, float]]] = []
            bed_source = "unavailable"
            if p_layout is not None:
                origin = (float(p_layout["origin"][0]), float(p_layout["origin"][1]))
                raw_local = p_layout.get("bed_polygon")
                if raw_local is None:
                    w, d = float(p_layout["width_mm"]), float(p_layout["depth_mm"])
                    local_bed = [(0.0, 0.0), (w, 0.0), (w, d), (0.0, d)]
                else:
                    local_bed = [(float(x), float(y)) for x, y in raw_local]
                local_excl = [
                    [(float(x), float(y)) for x, y in poly]
                    for poly in p_layout.get("exclude_polygons", [])
                ]
                bed_source = "expected_plates_layout"
            elif len(plate_objects) == 1:
                pg_bed, pg_excl, pg_org = _derive_bed_from_printer_geometry(p_geom)
                if pg_bed is not None:
                    origin, local_bed, local_excl = pg_org, pg_bed, pg_excl
                    bed_source = "printer_geometry"
                else:
                    ps_bed, ps_excl = _derive_bed_from_settings(project_settings)
                    if ps_bed is not None:
                        origin, local_bed, local_excl = (0.0, 0.0), ps_bed, ps_excl
                        bed_source = "project_settings"

            bed_checked = local_bed is not None
            if not bed_checked:
                all_beds_checked = False
                reason = (
                    "multi-plate project requires independent expected_plates_layout origins"
                    if len(plate_objects) > 1
                    else "no bed polygon available in expected_plates_layout, printer_geometry, or project_settings.printable_area"
                )
                issues.append(_issue(
                    "GEOM_BED_BOUNDS_UNVALIDATED",
                    "error" if require_bed_bounds else "warning",
                    "geometry",
                    f"plate {pid}: bed bounds/exclusions could not be validated ({reason})",
                    "Supply --expected-layout-json / expected_plates_layout, --printer-geometry-json, or valid printable_area metadata.",
                ))
            else:
                ox, oy = origin
                world_bed = [(ox + x, oy + y) for x, y in local_bed]
                world_excl = [[(ox + x, oy + y) for x, y in poly] for poly in local_excl]
                world_tower = (
                    [(ox + x, oy + y) for x, y in prime_tower_polygon]
                    if prime_tower_polygon else None
                )
                tower_tris = g2d.polygon_to_triangles(world_tower) if world_tower else []

                for inst in insts:
                    extra_margin = global_skirt_margin_mm
                    if per_object_brim_mm:
                        extra_margin += float(per_object_brim_mm.get(inst["name"], 0.0))
                    if per_object_support_margin_mm:
                        extra_margin += float(per_object_support_margin_mm.get(inst["name"], 0.0))
                    if not g2d.polygon_contains_shape(world_bed, inst["xy_tris"], margin_mm=extra_margin):
                        issues.append(_issue(
                            "GEOM_OUTSIDE_BED", "error", "geometry",
                            f"plate {pid} {inst['label']}: transformed XY footprint (+margin {extra_margin:.2f} mm) exits bed boundary",
                            "Move or rotate the object inward to fit inside the printable bed polygon including brim/support/skirt.",
                        ))
                    for ex_idx, ex_poly in enumerate(world_excl):
                        ex_tris = g2d.polygon_to_triangles(ex_poly)
                        if g2d.shapes_intersect(inst["xy_tris"], ex_tris):
                            issues.append(_issue(
                                "GEOM_IN_EXCLUSION_ZONE", "error", "geometry",
                                f"plate {pid} {inst['label']}: overlaps bed exclusion zone #{ex_idx}",
                                "Relocate the object outside bed_exclude_area.",
                            ))
                    if tower_tris:
                        viol, dist = g2d.shapes_within_clearance(inst["xy_tris"], tower_tris, clearance_mm)
                        if viol:
                            issues.append(_issue(
                                "GEOM_COLLIDES_PRIME_TOWER", "error", "geometry",
                                f"plate {pid} {inst['label']}: distance {dist:.2f} mm to prime tower violates clearance {clearance_mm:.2f} mm",
                                "Move the object or prime tower to restore positive clearance.",
                            ))

            # Broad-phase AABB vs exact narrow-phase 2D triangle collision & clearance
            for i in range(len(insts)):
                for j in range(i + 1, len(insts)):
                    a, b = insts[i], insts[j]
                    box_a = g2d.shape_bbox(a["xy_tris"])
                    box_b = g2d.shape_bbox(b["xy_tris"])
                    margin_a = (per_object_brim_mm or {}).get(a["name"], 0.0) + (per_object_support_margin_mm or {}).get(a["name"], 0.0)
                    margin_b = (per_object_brim_mm or {}).get(b["name"], 0.0) + (per_object_support_margin_mm or {}).get(b["name"], 0.0)
                    req_clearance = clearance_mm + margin_a + margin_b

                    aabb_hit = g2d.bbox_overlaps(box_a, box_b, margin=req_clearance)
                    if aabb_hit:
                        broad_phase_overlaps.append({"plate_id": pid, "a": a["label"], "b": b["label"]})
                        viol, dist = g2d.shapes_within_clearance(a["xy_tris"], b["xy_tris"], req_clearance)
                        if viol:
                            proven_collisions.append({
                                "plate_id": pid, "a": a["label"], "b": b["label"],
                                "distance_mm": round(dist, 6), "required_clearance_mm": req_clearance,
                            })
                            issues.append(_issue(
                                "GEOM_COLLISION" if dist <= 1e-9 else "GEOM_INSUFFICIENT_CLEARANCE",
                                "error", "geometry",
                                f"plate {pid}: {a['label']} vs {b['label']} exact XY distance {dist:.3f} mm "
                                f"(required > {req_clearance:.3f} mm)",
                                "Separate objects so exact full XY footprints satisfy positive clearance including brim/support.",
                            ))
                        else:
                            aabb_false_positives.append({
                                "plate_id": pid, "a": a["label"], "b": b["label"],
                                "distance_mm": round(dist, 6), "required_clearance_mm": req_clearance,
                            })

            # Sequential 'by object' mode check
            seq_status = "not_applicable"
            if po["print_sequence"] == "by object":
                seq_status = _check_sequential_clearance(
                    pid, insts, p_geom or {}, issues,
                    allow_unverified_order=allow_unverified_sequential_order,
                )
                seq_statuses.append(seq_status)

            summary["plates"].append({
                "id": pid,
                "name": po["name"],
                "print_sequence": po["print_sequence"],
                "instance_count": len(insts),
                "bed_bounds_checked": bed_checked,
                "bed_bounds_source": bed_source,
                "sequential_validation_status": seq_status,
            })

        summary["bed_bounds_status"] = "validated" if all_beds_checked else "unvalidated"
        if seq_statuses:
            if any(s.startswith("failed_closed") for s in seq_statuses):
                summary["sequential_validation_status"] = "failed_closed_unsupported"
            elif any(s == "heuristic_only_unverified" for s in seq_statuses):
                summary["sequential_validation_status"] = "heuristic_only_unverified"
            else:
                summary["sequential_validation_status"] = "single_object_only"

    return _finalize(issues, broad_phase_overlaps, proven_collisions, aabb_false_positives, summary)


def _finalize(
    issues: list[dict[str, str]],
    broad_phase_overlaps: list[dict[str, Any]],
    proven_collisions: list[dict[str, Any]],
    aabb_false_positives: list[dict[str, Any]],
    summary: dict[str, Any],
) -> dict[str, Any]:
    errors = [i for i in issues if i["severity"] == "error"]
    warnings = [i for i in issues if i["severity"] == "warning"]
    return {
        "valid": len(errors) == 0,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "summary": summary,
        "broad_phase_aabb_overlaps": broad_phase_overlaps,
        "proven_collisions": proven_collisions,
        "aabb_false_positives": aabb_false_positives,
        "issues": issues,
        "disclaimers": [
            "Static OPC/XML and 2D XY checks do NOT prove native OrcaSlicer/Bambu Studio acceptance or physical print safety.",
            "CLI --info success alone does NOT establish plate preservation, material bindings, or sliceability.",
            "AABB overlap is broad-phase only; see proven_collisions vs aabb_false_positives for exact narrow-phase results.",
            "Sequential 'by object' validation requires slicer-verified print order and 3D swept toolhead volume; pairwise XY radius is heuristic only.",
            "Does not silently repair meshes or modify source files.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Path to .3mf file to validate")
    parser.add_argument("--expected-layout-json", type=Path, help="JSON mapping plater_id -> bed layout/origin")
    parser.add_argument("--printer-geometry-json", type=Path, help="JSON printer bed/gantry clearance geometry")
    parser.add_argument("--prime-tower-json", type=Path, help="JSON list of [x, y] prime tower polygon points")
    parser.add_argument("--clearance-mm", type=float, default=0.0)
    parser.add_argument("--skirt-margin-mm", type=float, default=0.0)
    parser.add_argument("--allow-empty-plates", action="store_true")
    parser.add_argument("--strict-profiles", action="store_true", help="Fail if structural-only fallback profile is used")
    parser.add_argument("--strict-native-dialect", action="store_true")
    parser.add_argument("--strict-opc", action="store_true")
    parser.add_argument("--allow-unvalidated-bed-bounds", action="store_true", help="Downgrade missing bed bounds to warning")
    parser.add_argument("--allow-unverified-sequential", action="store_true", help="Downgrade unverified sequential order/swept volume to warning")
    args = parser.parse_args(argv)
    try:
        expected_layout = (
            json.loads(args.expected_layout_json.read_text(encoding="utf-8"))
            if args.expected_layout_json else None
        )
        printer_geom = (
            json.loads(args.printer_geometry_json.read_text(encoding="utf-8"))
            if args.printer_geometry_json else None
        )
        prime_tower = (
            json.loads(args.prime_tower_json.read_text(encoding="utf-8"))
            if args.prime_tower_json else None
        )
        report = validate_3mf(
            args.project,
            expected_plates_layout=expected_layout,
            printer_geometry=printer_geom,
            prime_tower_polygon=prime_tower,
            clearance_mm=args.clearance_mm,
            global_skirt_margin_mm=args.skirt_margin_mm,
            allow_empty_plates=args.allow_empty_plates,
            allow_structural_only=not args.strict_profiles,
            strict_native_dialect=args.strict_native_dialect,
            strict_opc=args.strict_opc,
            require_bed_bounds=not args.allow_unvalidated_bed_bounds,
            allow_unverified_sequential_order=args.allow_unverified_sequential,
        )
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["valid"] else 1
    except (OSError, ValueError, zipfile.BadZipFile, ET.ParseError) as exc:
        print(f"Validation failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
