"""Programmatic native OrcaSlicer/Bambu multi-plate 3MF generator (stdlib only).

Contract references (docs/native-3mf-source-audit.md):
  - 3MF Core 1.4.0 + Production Extension 1.2.0 (BSD-2-Clause)
  - OrcaSlicer commit 77e54242 src/libslic3r/Format/bbs_3mf.cpp:
      * 12-value affine row-vector transform on <component> and <item>
      * 16-value row-major 4x4 <part><metadata key="matrix"> (source metadata; NOT re-applied)
      * <assemble><assemble_item> restoration metadata (NOT re-applied)
      * Metadata/model_settings.config object_id + zero-based per-object instance_id
      * Application = "BambuStudio-<version>" / OrcaSlicer tag / BambuStudio:3mfVersion = "1"

Features:
  - Safe XML serialization via xml.etree.ElementTree (full escaping of all names & values)
  - Rotation/scale applied BEFORE seating at Z=0, then translated to plate world origin + local XY
  - Profile modes: donor .3mf, resolved JSON profiles, or explicit opt-in structural_only=True
  - Strict validation: rejects nonfinite/negative parameters, singular transforms, invalid indices,
    empty plates (unless allow_empty_plates=True), and existing output/symlinks (atomic no-clobber)
  - Compatible with inspect_3mf.inspect(..., detailed=True) and native_layout.describe/verify
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
import tempfile
import uuid
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from common import publish
from mesh import MAX_BATCH_TRIANGLES, bounds, indexed, read_stl, statistics
from part_plate_grid import DEFAULT_GAP_RATIO, MAX_PLATE_COUNT, plate_origin

CORE_NS = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
PROD_NS = "http://schemas.microsoft.com/3dmanufacturing/production/2015/06"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
MODEL_REL_TYPE = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"

ET.register_namespace("", CORE_NS)
ET.register_namespace("p", PROD_NS)

DEFAULT_APP_TAG = "OrcaSlicer-2.3.2"
DEFAULT_ORCA_VERSION = "2.3.2"
DEFAULT_BBS_3MF_VERSION = "1"

IDENTITY_12 = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0)


def _core(tag: str) -> str:
    return f"{{{CORE_NS}}}{tag}"


def _prod(attr: str) -> str:
    return f"{{{PROD_NS}}}{attr}"


def _xml_bytes(element: ET.Element) -> bytes:
    return ET.tostring(element, encoding="utf-8", xml_declaration=True)


def _fmt(val: float) -> str:
    if not math.isfinite(val):
        raise ValueError(f"non-finite numeric value: {val!r}")
    # Normalize -0.0 to 0.0
    if val == 0.0:
        return "0"
    return f"{val:.10g}"


def _finite(val: Any, name: str) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    out = float(val)
    if not math.isfinite(out):
        raise ValueError(f"{name} must be finite")
    return out


def _positive(val: Any, name: str) -> float:
    out = _finite(val, name)
    if out <= 0.0:
        raise ValueError(f"{name} must be positive")
    return out


def _nonnegative(val: Any, name: str) -> float:
    out = _finite(val, name)
    if out < 0.0:
        raise ValueError(f"{name} must be non-negative")
    return out


def _positive_int(val: Any, name: str) -> int:
    if isinstance(val, bool) or not isinstance(val, int) or val < 1:
        raise ValueError(f"{name} must be a positive integer")
    return val


def _det3(m: list[list[float]]) -> float:
    return (
        m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
        - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
        + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
    )


def _euler_xyz_matrix(rx_deg: float, ry_deg: float, rz_deg: float) -> list[list[float]]:
    """Return 3x3 rotation matrix R = Rz @ Ry @ Rx (column-vector convention)."""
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


def _apply_linear_col(lin: list[list[float]], v: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        lin[0][0] * v[0] + lin[0][1] * v[1] + lin[0][2] * v[2],
        lin[1][0] * v[0] + lin[1][1] * v[1] + lin[1][2] * v[2],
        lin[2][0] * v[0] + lin[2][1] * v[1] + lin[2][2] * v[2],
    )


def _linear_to_3mf_12(lin: list[list[float]], tx: float, ty: float, tz: float) -> tuple[float, ...]:
    """Convert column-vector 3x3 linear matrix + translation into 3MF row-vector 12-value string order.

    3MF Core spec row-vector multiplication: [x' y' z' 1] = [x y z 1] * M
    where row 0 is (m00, m01, m02) = col 0 of lin^T, i.e., (lin[0][0], lin[1][0], lin[2][0]).
    """
    values = (
        lin[0][0], lin[1][0], lin[2][0],
        lin[0][1], lin[1][1], lin[2][1],
        lin[0][2], lin[1][2], lin[2][2],
        tx, ty, tz,
    )
    if not all(math.isfinite(v) for v in values):
        raise ValueError("non-finite transform coefficient")
    if abs(_det3(lin)) < 1e-12:
        raise ValueError("singular or degenerate linear transform")
    return values


def _matrix_12_to_rowmajor_16(m12: tuple[float, ...]) -> tuple[float, ...]:
    """Convert 3MF 12-value row-vector transform to 4x4 row-major matrix (column-vector convention)."""
    # Column-vector form is transpose of 3MF's 3x3 block + translation in last column
    return (
        m12[0], m12[3], m12[6], m12[9],
        m12[1], m12[4], m12[7], m12[10],
        m12[2], m12[5], m12[8], m12[11],
        0.0, 0.0, 0.0, 1.0,
    )


def _format_transform_12(m12: tuple[float, ...]) -> str:
    return " ".join(_fmt(v) for v in m12)


def _format_matrix_16(m16: tuple[float, ...]) -> str:
    return " ".join(_fmt(v) for v in m16)


def _build_transform_before_seating(
    local_bounds: tuple[tuple[float, float, float], tuple[float, float, float]],
    local_xy: tuple[float, float],
    plate_org: tuple[float, float, float],
    *,
    rotation_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
    z_offset: float = 0.0,
) -> tuple[tuple[float, ...], tuple[tuple[float, float, float], tuple[float, float, float]]]:
    """Apply scale -> rotation -> seat Z=0 -> translate to plate origin + local XY.

    Returns (m12, world_aabb).
    """
    sx, sy, sz = (_positive(s, "scale") for s in scale)
    rx, ry, rz = (_finite(a, "rotation_deg") for a in rotation_deg)
    lx, ly = _finite(local_xy[0], "x"), _finite(local_xy[1], "y")
    zo = _nonnegative(z_offset, "z_offset")
    rot = _euler_xyz_matrix(rx, ry, rz)
    scale_mat = [[sx, 0.0, 0.0], [0.0, sy, 0.0], [0.0, 0.0, sz]]
    lin = _mat3_mul(rot, scale_mat)

    lo, hi = local_bounds
    corners = [
        _apply_linear_col(lin, (cx, cy, cz))
        for cx in (lo[0], hi[0])
        for cy in (lo[1], hi[1])
        for cz in (lo[2], hi[2])
    ]
    min_z = min(c[2] for c in corners)
    tx = plate_org[0] + lx
    ty = plate_org[1] + ly
    tz = plate_org[2] - min_z + zo
    m12 = _linear_to_3mf_12(lin, tx, ty, tz)
    shifted = [(c[0] + tx, c[1] + ty, c[2] + tz) for c in corners]
    wlo = (min(c[0] for c in shifted), min(c[1] for c in shifted), min(c[2] for c in shifted))
    whi = (max(c[0] for c in shifted), max(c[1] for c in shifted), max(c[2] for c in shifted))
    return m12, (wlo, whi)


def _deterministic_uuid(namespace_key: str) -> str:
    digest = hashlib.sha256(namespace_key.encode("utf-8")).digest()
    return str(uuid.UUID(bytes=digest[:16], version=4))


def _structural_fallback_settings(width: float, depth: float, height: float, extruders: int) -> dict[str, Any]:
    """Explicitly non-print-ready minimal JSON used ONLY when structural_only=True."""
    return {
        "from": "project_settings",
        "structural_only_not_print_ready": True,
        "printer_model": "GENERIC-STRUCTURAL-ONLY",
        "printable_area": ["0x0", f"{_fmt(width)}x0", f"{_fmt(width)}x{_fmt(depth)}", f"0x{_fmt(depth)}"],
        "printable_height": _fmt(height),
        "extruder_count": extruders,
        "print_sequence": "by layer",
        "layer_height": "0.2",
    }


_FILAMENT_META_KEYS = frozenset({
    "type",
    "from",
    "inherits",
    "instantiation",
    "name",
    "version",
    "compatible_printers",
    "compatible_prints",
})


def _extract_filament_slot_value(key: str, raw: Any, idx: int) -> Any:
    if isinstance(raw, list):
        if len(raw) == 1:
            return raw[0]
        if len(raw) == 0:
            return ""
        raise ValueError(
            f"filament profile #{idx} key {key!r} has {len(raw)} elements; expected a single-slot value"
        )
    return raw


def _object_resource_signature(obj_name: str, obj_extruder: int, parts: list[dict[str, Any]]) -> str:
    h = hashlib.sha256()

    def _feed_str(val: str) -> None:
        encoded = val.encode("utf-8")
        h.update(struct.pack("<I", len(encoded)))
        h.update(encoded)

    _feed_str(obj_name)
    h.update(struct.pack("<II", obj_extruder, len(parts)))
    for part in parts:
        _feed_str(part["name"])
        _feed_str(part["source_file"])
        h.update(struct.pack("<I", part["extruder"]))
        _feed_str(part["subtype"])
        verts = part["vertices"]
        h.update(struct.pack("<I", len(verts)))
        for v in verts:
            h.update(struct.pack("<3d", *(0.0 if c == 0.0 else c for c in v)))
        faces = part["faces"]
        h.update(struct.pack("<I", len(faces)))
        for f in faces:
            h.update(struct.pack("<3I", *f))
    return h.hexdigest()


def _load_project_settings(
    *,
    donor_3mf: str | Path | None = None,
    machine_profile: str | Path | None = None,
    process_profile: str | Path | None = None,
    filament_profiles: list[str | Path] | None = None,
    structural_only: bool = False,
    bed_size: tuple[float, float, float],
    extruder_count: int,
) -> tuple[dict[str, Any], str]:
    """Load Metadata/project_settings.config from donor, resolved JSONs, or explicit structural fallback."""
    sources = sum([
        donor_3mf is not None,
        (machine_profile is not None or process_profile is not None or bool(filament_profiles)),
        bool(structural_only),
    ])
    if sources != 1:
        raise ValueError(
            "choose exactly one profile source: donor_3mf, resolved JSON profiles, or structural_only=True"
        )
    if donor_3mf is not None:
        donor_path = Path(donor_3mf)
        if not donor_path.is_file():
            raise ValueError(f"donor 3MF not found: {donor_path}")
        with zipfile.ZipFile(donor_path) as archive:
            if "Metadata/project_settings.config" not in archive.namelist():
                raise ValueError("donor 3MF lacks Metadata/project_settings.config")
            data = json.loads(archive.read("Metadata/project_settings.config").decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("donor project_settings.config must be a JSON object")
        return data, "donor_3mf"

    if structural_only:
        return (
            _structural_fallback_settings(bed_size[0], bed_size[1], bed_size[2], extruder_count),
            "structural_only_not_print_ready",
        )

    if not machine_profile or not process_profile or not filament_profiles:
        raise ValueError("machine_profile, process_profile, and at least one filament_profile are required")
    if len(filament_profiles) < extruder_count:
        raise ValueError(
            f"project references extruder {extruder_count}, but only {len(filament_profiles)} filament profile(s) provided"
        )
    merged: dict[str, Any] = {}
    for label, pth in [("machine", machine_profile), ("process", process_profile)]:
        data = json.loads(Path(pth).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"{label} profile must be a JSON object")
        if data.get("inherits"):
            raise ValueError(
                f"{label} profile has unresolved 'inherits': {data['inherits']!r}; resolve via orca_cli first"
            )
        if "type" in data and data["type"] != label:
            raise ValueError(f"{label} profile has unexpected type {data['type']!r}; expected {label!r}")
        merged.update(data)
        if "name" in data:
            if label == "machine":
                merged["printer_settings_id"] = str(data["name"])
            else:
                merged["print_settings_id"] = str(data["name"])

    loaded_filaments: list[tuple[Path, dict[str, Any]]] = []
    for idx, fp in enumerate(filament_profiles, 1):
        fp_path = Path(fp)
        fdata = json.loads(fp_path.read_text(encoding="utf-8"))
        if not isinstance(fdata, dict):
            raise ValueError(f"filament profile #{idx} must be a JSON object")
        if fdata.get("inherits"):
            raise ValueError(
                f"filament profile #{idx} has unresolved 'inherits': {fdata['inherits']!r}; resolve via orca_cli first"
            )
        if "type" in fdata and fdata["type"] != "filament":
            raise ValueError(
                f"filament profile #{idx} has unexpected type {fdata['type']!r}; expected 'filament'"
            )
        loaded_filaments.append((fp_path, fdata))

    filament_keys: list[str] = []
    seen_keys: set[str] = set()
    for _, fdata in loaded_filaments:
        for key in fdata:
            if key not in _FILAMENT_META_KEYS and key not in seen_keys:
                seen_keys.add(key)
                filament_keys.append(key)

    for key in filament_keys:
        slot_values: list[Any] = []
        for slot_idx, (_, fdata) in enumerate(loaded_filaments, 1):
            if key in fdata:
                slot_values.append(_extract_filament_slot_value(key, fdata[key], slot_idx))
            elif key in merged:
                base_val = merged[key]
                if isinstance(base_val, list):
                    slot_values.append(base_val[0] if len(base_val) == 1 else "")
                else:
                    slot_values.append(base_val)
            else:
                slot_values.append("")
        merged[key] = slot_values

    merged["filament_settings_id"] = [str(fdata.get("name") or fp.stem) for fp, fdata in loaded_filaments]
    merged["extruder_count"] = len(loaded_filaments)
    merged["from"] = "project_settings"
    return merged, "resolved_json"


def _load_mesh_entry(spec: dict[str, Any], *, strict_mesh: bool) -> dict[str, Any]:
    if "path" in spec:
        path = Path(spec["path"])
        if not path.is_file():
            raise ValueError(f"part STL not found: {path}")
        tris = read_stl(path)
        stats = statistics(tris)
        if strict_mesh and any(stats[k] for k in ("boundary_edges", "nonmanifold_edges", "orientation_conflicts")):
            raise ValueError(f"strict mesh check failed: {path.name}")
        verts, faces = indexed(tris)
        source_file = path.name
        name = str(spec.get("name") or path.stem)
    elif "vertices" in spec and "faces" in spec:
        verts = [tuple(_finite(c, "vertex") for c in v) for v in spec["vertices"]]
        if not verts or any(len(v) != 3 for v in verts):
            raise ValueError("inline vertices must be non-empty 3-tuples")
        faces = []
        for f in spec["faces"]:
            if len(f) != 3 or any(isinstance(i, bool) or not isinstance(i, int) or not (0 <= i < len(verts)) for i in f):
                raise ValueError("invalid inline triangle indices")
            if len(set(f)) != 3:
                raise ValueError("degenerate inline triangle")
            faces.append(tuple(f))
        if not faces:
            raise ValueError("inline faces must be non-empty")
        source_file = str(spec.get("source_file") or f"{spec.get('name', 'part')}.stl")
        name = str(spec.get("name") or "part")
    else:
        raise ValueError("part spec requires 'path' or inline 'vertices'+'faces'")

    extruder = _positive_int(spec.get("extruder", 1), "part.extruder")
    subtype = str(spec.get("subtype") or "normal_part")
    if subtype not in ("normal_part", "negative_part", "modifier_part", "support_enforcer", "support_blocker"):
        raise ValueError(f"unsupported part subtype: {subtype!r}")
    return {
        "name": name,
        "source_file": source_file,
        "vertices": verts,
        "faces": faces,
        "bounds": bounds(verts),
        "extruder": extruder,
        "subtype": subtype,
    }


def _build_submodel_xml(object_id: int, part: dict[str, Any]) -> bytes:
    """Emit 3D/Objects/object_<id>.model containing a single mesh object."""
    model = ET.Element(_core("model"), {
        "unit": "millimeter",
        "{http://www.w3.org/XML/1998/namespace}lang": "en-US",
        "requiredextensions": "p",
    })
    resources = ET.SubElement(model, _core("resources"))
    obj = ET.SubElement(resources, _core("object"), {
        "id": str(object_id),
        _prod("UUID"): _deterministic_uuid(f"submesh:{object_id}:{part['name']}"),
        "type": "model",
    })
    mesh_el = ET.SubElement(obj, _core("mesh"))
    verts_el = ET.SubElement(mesh_el, _core("vertices"))
    for x, y, z in part["vertices"]:
        ET.SubElement(verts_el, _core("vertex"), x=_fmt(x), y=_fmt(y), z=_fmt(z))
    tris_el = ET.SubElement(mesh_el, _core("triangles"))
    for v1, v2, v3 in part["faces"]:
        ET.SubElement(tris_el, _core("triangle"), v1=str(v1), v2=str(v2), v3=str(v3))
    ET.SubElement(model, _core("build"))
    return _xml_bytes(model)


def _add_meta(parent: ET.Element, key: str, value: str) -> None:
    ET.SubElement(parent, "metadata", {"key": str(key), "value": str(value)})


def generate_multiplate_3mf(
    spec: dict[str, Any],
    output: str | Path,
    *,
    donor_3mf: str | Path | None = None,
    machine_profile: str | Path | None = None,
    process_profile: str | Path | None = None,
    filament_profiles: list[str | Path] | None = None,
    structural_only: bool = False,
    strict_mesh: bool = False,
    allow_empty_plates: bool = False,
    gap_ratio: float = DEFAULT_GAP_RATIO,
    base_origin: tuple[float, float] = (0.0, 0.0),
    application_tag: str = DEFAULT_APP_TAG,
    orca_version: str = DEFAULT_ORCA_VERSION,
) -> dict[str, Any]:
    """Generate a native multi-plate 3MF project package atomically (no clobber).

    Expected `spec` schema:
      {
        "bed_size": [X, Y, Z],
        "plates": [
          {
            "name": "Plate 1",
            "print_sequence": "by layer",   # optional
            "objects": [
              {
                "name": "Widget",
                "x": 100.0, "y": 100.0,      # plate-local XY (mm)
                "rotation_deg": [0, 0, 0],   # optional XYZ Euler deg
                "scale": [1, 1, 1],          # optional positive scale
                "z_offset": 0.0,             # optional extra Z offset
                "extruder": 1,               # optional 1-based extruder
                "printable": true,           # optional bool
                "parts": [
                  {"path": "foo.stl", "name": "body", "extruder": 1, "subtype": "normal_part"}
                ]
              }
            ]
          }
        ]
      }
    """
    output = Path(output)
    if output.suffix.lower() != ".3mf" or output.exists() or output.is_symlink():
        raise ValueError("output must be a new .3mf file (existing files/symlinks refused)")
    if not isinstance(spec, dict):
        raise ValueError("project spec must be a dict")
    bed_raw = spec.get("bed_size")
    if not isinstance(bed_raw, (list, tuple)) or len(bed_raw) != 3:
        raise ValueError("bed_size must be [X, Y, Z]")
    bed_size = (_positive(bed_raw[0], "bed_size[0]"), _positive(bed_raw[1], "bed_size[1]"), _positive(bed_raw[2], "bed_size[2]"))
    plates_spec = spec.get("plates")
    if not isinstance(plates_spec, list) or not plates_spec:
        raise ValueError("spec.plates must be a non-empty list")
    if len(plates_spec) > MAX_PLATE_COUNT:
        raise ValueError(f"plate count {len(plates_spec)} exceeds MAX_PLATE_COUNT ({MAX_PLATE_COUNT})")

    # Build unique resource objects and preserve exact per-object instance indices.
    # For multi-part assemblies, each distinct object entry gets its own root resource ID.
    next_id = 1
    total_triangles = 0
    submodels: dict[str, bytes] = {}
    root_objects: list[dict[str, Any]] = []
    build_items: list[dict[str, Any]] = []
    plate_records: list[dict[str, Any]] = []
    max_extruder = 1
    per_object_instance_counter: dict[int, int] = {}
    next_identify_id = 100

    plate_count = len(plates_spec)
    for p_idx, plate_spec in enumerate(plates_spec):
        if not isinstance(plate_spec, dict):
            raise ValueError(f"plate[{p_idx}] must be a dict")
        plater_id = p_idx + 1
        plate_name = str(plate_spec.get("name") or f"Plate {plater_id}")
        print_sequence = plate_spec.get("print_sequence")
        if print_sequence is not None and print_sequence not in ("by layer", "by object"):
            raise ValueError(f"plate {plater_id}: invalid print_sequence {print_sequence!r}")
        objs_spec = plate_spec.get("objects")
        if not isinstance(objs_spec, list):
            raise ValueError(f"plate {plater_id}: objects must be a list")
        if not objs_spec and not allow_empty_plates:
            raise ValueError(f"plate {plater_id} is empty (pass allow_empty_plates=True to permit)")

        origin = plate_origin(
            p_idx, plate_count, bed_size[0], bed_size[1], gap_ratio, base_origin=base_origin
        )
        instances_meta: list[dict[str, Any]] = []

        for o_idx, obj_spec in enumerate(objs_spec):
            if not isinstance(obj_spec, dict):
                raise ValueError(f"plate {plater_id} object[{o_idx}] must be a dict")
            parts_spec = obj_spec.get("parts")
            if not isinstance(parts_spec, list) or not parts_spec:
                raise ValueError(f"plate {plater_id} object[{o_idx}]: parts must be a non-empty list")

            parts: list[dict[str, Any]] = []
            combined_lo = [math.inf, math.inf, math.inf]
            combined_hi = [-math.inf, -math.inf, -math.inf]
            for part_spec in parts_spec:
                part = _load_mesh_entry(part_spec, strict_mesh=strict_mesh)
                total_triangles += len(part["faces"])
                if total_triangles > MAX_BATCH_TRIANGLES:
                    raise ValueError("3MF input triangle budget exceeded")
                max_extruder = max(max_extruder, part["extruder"])
                plo, phi = part["bounds"]
                for axis in range(3):
                    combined_lo[axis] = min(combined_lo[axis], plo[axis])
                    combined_hi[axis] = max(combined_hi[axis], phi[axis])
                parts.append(part)

            obj_name = str(obj_spec.get("name") or parts[0]["name"])
            obj_extruder = _positive_int(obj_spec.get("extruder", parts[0]["extruder"]), "object.extruder")
            max_extruder = max(max_extruder, obj_extruder)
            printable = obj_spec.get("printable", True)
            if not isinstance(printable, bool):
                raise ValueError(f"object {obj_name!r}: printable must be a bool")

            rot_raw = obj_spec.get("rotation_deg", (0.0, 0.0, 0.0))
            if not isinstance(rot_raw, (list, tuple)) or len(rot_raw) != 3:
                raise ValueError(f"object {obj_name!r}: rotation_deg must be 3 numbers")
            scale_raw = obj_spec.get("scale", (1.0, 1.0, 1.0))
            if not isinstance(scale_raw, (list, tuple)) or len(scale_raw) != 3:
                raise ValueError(f"object {obj_name!r}: scale must be 3 positive numbers")
            local_xy = (_finite(obj_spec["x"], "object.x"), _finite(obj_spec["y"], "object.y"))
            z_offset = _nonnegative(obj_spec.get("z_offset", 0.0), "object.z_offset")

            # Check if an explicit reusable group_key matches a previously created object resource
            group_key = obj_spec.get("group_key")
            candidate_sig = _object_resource_signature(obj_name, obj_extruder, parts)
            existing = next((ro for ro in root_objects if group_key is not None and ro.get("group_key") == group_key), None)
            if existing is None:
                part_entries = []
                for part in parts:
                    part_id = next_id
                    next_id += 1
                    sub_path = f"3D/Objects/object_{part_id}.model"
                    submodels[sub_path] = _build_submodel_xml(part_id, part)
                    part_entries.append({
                        "id": part_id,
                        "sub_path": sub_path,
                        "name": part["name"],
                        "source_file": part["source_file"],
                        "extruder": part["extruder"],
                        "subtype": part["subtype"],
                        "bounds": part["bounds"],
                        "triangles": len(part["faces"]),
                    })
                root_id = next_id
                next_id += 1
                root_obj = {
                    "id": root_id,
                    "group_key": group_key,
                    "signature": candidate_sig,
                    "name": obj_name,
                    "extruder": obj_extruder,
                    "parts": part_entries,
                    "local_bounds": (tuple(combined_lo), tuple(combined_hi)),
                }
                root_objects.append(root_obj)
            else:
                if existing["signature"] != candidate_sig:
                    raise ValueError(
                        f"conflicting group_key {group_key!r}: geometry, parts, name, or extruder metadata differs from existing resource"
                    )
                root_obj = existing
                root_id = root_obj["id"]

            instance_id = per_object_instance_counter.get(root_id, 0)
            per_object_instance_counter[root_id] = instance_id + 1
            identify_id = next_identify_id
            next_identify_id += 1

            m12, world_box = _build_transform_before_seating(
                root_obj["local_bounds"],
                local_xy,
                origin,
                rotation_deg=tuple(rot_raw),  # type: ignore[arg-type]
                scale=tuple(scale_raw),  # type: ignore[arg-type]
                z_offset=z_offset,
            )
            build_items.append({
                "object_id": root_id,
                "instance_id": instance_id,
                "identify_id": identify_id,
                "transform": m12,
                "printable": printable,
                "plate_id": plater_id,
                "world_bounds": world_box,
            })
            instances_meta.append({
                "object_id": root_id,
                "instance_id": instance_id,
                "identify_id": identify_id,
                "name": obj_name,
                "world_bounds": world_box,
                "transform": m12,
            })

        plate_records.append({
            "plater_id": plater_id,
            "name": plate_name,
            "origin": origin,
            "print_sequence": print_sequence,
            "instances": instances_meta,
        })

    if not build_items:
        raise ValueError("project contains zero build items")

    project_settings, profile_mode = _load_project_settings(
        donor_3mf=donor_3mf,
        machine_profile=machine_profile,
        process_profile=process_profile,
        filament_profiles=filament_profiles,
        structural_only=structural_only,
        bed_size=bed_size,
        extruder_count=max_extruder,
    )

    # Assemble root 3D/3dmodel.model
    model_el = ET.Element(_core("model"), {
        "unit": "millimeter",
        "{http://www.w3.org/XML/1998/namespace}lang": "en-US",
        "requiredextensions": "p",
    })
    for mname, mval in (
        ("Application", application_tag),
        ("OrcaSlicer", orca_version),
        ("BambuStudio:3mfVersion", DEFAULT_BBS_3MF_VERSION),
    ):
        el = ET.SubElement(model_el, _core("metadata"), {"name": mname})
        el.text = mval

    resources_el = ET.SubElement(model_el, _core("resources"))
    for ro in root_objects:
        obj_el = ET.SubElement(resources_el, _core("object"), {
            "id": str(ro["id"]),
            _prod("UUID"): _deterministic_uuid(f"root:{ro['id']}:{ro['name']}"),
            "type": "model",
            "name": ro["name"],
        })
        comps_el = ET.SubElement(obj_el, _core("components"))
        for part in ro["parts"]:
            ET.SubElement(comps_el, _core("component"), {
                _prod("path"): "/" + part["sub_path"],
                "objectid": str(part["id"]),
                _prod("UUID"): _deterministic_uuid(f"comp:{ro['id']}:{part['id']}"),
                "transform": _format_transform_12(IDENTITY_12),
            })

    build_el = ET.SubElement(model_el, _core("build"), {
        _prod("UUID"): _deterministic_uuid("build:root"),
    })
    for bi in build_items:
        ET.SubElement(build_el, _core("item"), {
            "objectid": str(bi["object_id"]),
            _prod("UUID"): _deterministic_uuid(f"item:{bi['object_id']}:{bi['instance_id']}"),
            "transform": _format_transform_12(bi["transform"]),
            "printable": "1" if bi["printable"] else "0",
        })

    # Assemble Metadata/model_settings.config
    config_el = ET.Element("config")
    for ro in root_objects:
        obj_cfg = ET.SubElement(config_el, "object", {"id": str(ro["id"])})
        _add_meta(obj_cfg, "name", ro["name"])
        _add_meta(obj_cfg, "extruder", str(ro["extruder"]))
        for part in ro["parts"]:
            part_cfg = ET.SubElement(obj_cfg, "part", {"id": str(part["id"]), "subtype": part["subtype"]})
            _add_meta(part_cfg, "name", part["name"])
            _add_meta(part_cfg, "matrix", _format_matrix_16(_matrix_12_to_rowmajor_16(IDENTITY_12)))
            _add_meta(part_cfg, "source_file", part["source_file"])
            _add_meta(part_cfg, "extruder", str(part["extruder"]))

    for pr in plate_records:
        plate_el = ET.SubElement(config_el, "plate")
        _add_meta(plate_el, "plater_id", str(pr["plater_id"]))
        _add_meta(plate_el, "plater_name", pr["name"])
        _add_meta(plate_el, "locked", "false")
        if pr["print_sequence"] is not None:
            _add_meta(plate_el, "print_sequence", pr["print_sequence"])
        for inst in pr["instances"]:
            mi_el = ET.SubElement(plate_el, "model_instance")
            _add_meta(mi_el, "object_id", str(inst["object_id"]))
            _add_meta(mi_el, "instance_id", str(inst["instance_id"]))
            _add_meta(mi_el, "identify_id", str(inst["identify_id"]))

    assemble_el = ET.SubElement(config_el, "assemble")
    for bi in build_items:
        ET.SubElement(assemble_el, "assemble_item", {
            "object_id": str(bi["object_id"]),
            "instance_id": str(bi["instance_id"]),
            "transform": _format_transform_12(bi["transform"]),
            "offset": "0 0 0",
        })

    # OPC Content Types & Relationships
    types_el = ET.Element("Types", {"xmlns": CT_NS})
    ET.SubElement(types_el, "Default", {
        "Extension": "rels",
        "ContentType": "application/vnd.openxmlformats-package.relationships+xml",
    })
    ET.SubElement(types_el, "Default", {
        "Extension": "model",
        "ContentType": "application/vnd.ms-package.3dmanufacturing-3dmodel+xml",
    })
    ET.SubElement(types_el, "Default", {
        "Extension": "config",
        "ContentType": "application/xml",
    })

    root_rels_el = ET.Element("Relationships", {"xmlns": REL_NS})
    ET.SubElement(root_rels_el, "Relationship", {
        "Target": "/3D/3dmodel.model",
        "Id": "rel-1",
        "Type": MODEL_REL_TYPE,
    })

    model_rels_el = ET.Element("Relationships", {"xmlns": REL_NS})
    for idx, sub_path in enumerate(sorted(submodels), 1):
        ET.SubElement(model_rels_el, "Relationship", {
            "Target": "/" + sub_path,
            "Id": f"rel-{idx}",
            "Type": MODEL_REL_TYPE,
        })

    with tempfile.TemporaryDirectory(prefix="native-3mf-gen-") as tmp:
        tmp_path = Path(tmp) / "project.3mf"
        with zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", _xml_bytes(types_el))
            archive.writestr("_rels/.rels", _xml_bytes(root_rels_el))
            archive.writestr("3D/_rels/3dmodel.model.rels", _xml_bytes(model_rels_el))
            archive.writestr("3D/3dmodel.model", _xml_bytes(model_el))
            for sub_path, data in sorted(submodels.items()):
                archive.writestr(sub_path, data)
            archive.writestr("Metadata/model_settings.config", _xml_bytes(config_el))
            archive.writestr(
                "Metadata/project_settings.config",
                json.dumps(project_settings, ensure_ascii=False, indent=2).encode("utf-8"),
            )
        publish(tmp_path, output)

    return {
        "output": str(output),
        "profile_mode": profile_mode,
        "structural_only_not_print_ready": profile_mode == "structural_only_not_print_ready",
        "bed_size_mm": list(bed_size),
        "plate_count": len(plate_records),
        "object_count": len(build_items),
        "unique_resource_count": len(root_objects),
        "plates": [
            {
                "plater_id": pr["plater_id"],
                "name": pr["name"],
                "origin": list(pr["origin"]),
                "instance_count": len(pr["instances"]),
            }
            for pr in plate_records
        ],
        "notice": (
            "Synthetic/structural native 3MF generated; independent validation and live OrcaSlicer "
            "round-trip acceptance remain separate gates."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec_json", type=Path, help="Project JSON specification")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--donor-3mf", type=Path)
    parser.add_argument("--machine-profile", type=Path)
    parser.add_argument("--process-profile", type=Path)
    parser.add_argument("--filament-profile", action="append", type=Path)
    parser.add_argument("--structural-only", action="store_true")
    parser.add_argument("--strict-mesh", action="store_true")
    parser.add_argument("--allow-empty-plates", action="store_true")
    args = parser.parse_args(argv)
    try:
        spec = json.loads(args.spec_json.read_text(encoding="utf-8"))
        result = generate_multiplate_3mf(
            spec,
            args.output,
            donor_3mf=args.donor_3mf,
            machine_profile=args.machine_profile,
            process_profile=args.process_profile,
            filament_profiles=args.filament_profile,
            structural_only=args.structural_only,
            strict_mesh=args.strict_mesh,
            allow_empty_plates=args.allow_empty_plates,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile, ET.ParseError) as exc:
        print(f"Native 3MF generation failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
