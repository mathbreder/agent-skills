"""Independent positive & negative regression fixtures for validate_3mf_multiplate.py.

IMPORTANT: Builds 3MF archives directly from raw XML strings (NEVER uses native_3mf_generator.py)
to prevent circular generator-validator validation!
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import geometry_2d as g2d
import validate_3mf_multiplate as validator

CORE_NS = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
PROD_NS = "http://schemas.microsoft.com/3dmanufacturing/production/2015/06"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
MODEL_REL = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"
IDENTITY = "1 0 0 0 1 0 0 0 1 0 0 0"


def _prism_obj_xml(oid: int, poly_xy: list[tuple[float, float]], z0: float = 0.0, z1: float = 10.0, name: str = "p") -> str:
    """Emit a watertight triangulated prism mesh object from a simple polygon (convex or concave)."""
    tris = g2d.polygon_to_triangles(poly_xy)
    verts: list[tuple[float, float, float]] = []
    vmap: dict[tuple[float, float, float], int] = {}

    def vid(x: float, y: float, z: float) -> int:
        k = (x, y, z)
        if k not in vmap:
            vmap[k] = len(verts)
            verts.append(k)
        return vmap[k]

    faces: list[tuple[int, int, int]] = []
    for a, b, c in tris:
        faces.append((vid(a[0], a[1], z1), vid(b[0], b[1], z1), vid(c[0], c[1], z1)))
        faces.append((vid(a[0], a[1], z0), vid(c[0], c[1], z0), vid(b[0], b[1], z0)))
    # side walls along polygon perimeter
    n = len(poly_xy)
    for i in range(n):
        a = poly_xy[i]
        b = poly_xy[(i + 1) % n]
        a0, b0, b1, a1 = vid(a[0], a[1], z0), vid(b[0], b[1], z0), vid(b[0], b[1], z1), vid(a[0], a[1], z1)
        faces.append((a0, b0, b1))
        faces.append((a0, b1, a1))

    v_xml = "".join(f'<vertex x="{x}" y="{y}" z="{z}"/>' for x, y, z in verts)
    f_xml = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in faces)
    return f'<object id="{oid}" name="{name}" type="model"><mesh><vertices>{v_xml}</vertices><triangles>{f_xml}</triangles></mesh></object>'


def _ring_obj_xml(oid: int, outer_r: float = 40.0, inner_r: float = 25.0, z0: float = 0.0, z1: float = 10.0, covered: bool = False, name: str = "ring") -> str:
    """Emit a square hollow frame (true through-hole) or covered cavity (solid cap at z1)."""
    # 4 rectangular bars forming a square frame centered at (outer_r, outer_r)
    t = outer_r - inner_r
    bars = [
        [(0, 0), (2 * outer_r, 0), (2 * outer_r, t), (0, t)],
        [(0, 2 * outer_r - t), (2 * outer_r, 2 * outer_r - t), (2 * outer_r, 2 * outer_r), (0, 2 * outer_r)],
        [(0, t), (t, t), (t, 2 * outer_r - t), (0, 2 * outer_r - t)],
        [(2 * outer_r - t, t), (2 * outer_r, t), (2 * outer_r, 2 * outer_r - t), (2 * outer_r - t, 2 * outer_r - t)],
    ]
    if covered:
        # Roof spanning the entire frame at z = [z1-1, z1] -> covered cavity is solid in full XY projection!
        bars.append([(0, 0), (2 * outer_r, 0), (2 * outer_r, 2 * outer_r), (0, 2 * outer_r)])

    verts: list[tuple[float, float, float]] = []
    faces: list[tuple[int, int, int]] = []
    for idx, bar in enumerate(bars):
        bz0 = (z1 - 1.0) if (covered and idx == 4) else z0
        bz1 = z1
        base = len(verts)
        for x, y in bar:
            verts.append((x, y, bz0))
        for x, y in bar:
            verts.append((x, y, bz1))
        faces.extend([
            (base + 0, base + 2, base + 1), (base + 0, base + 3, base + 2),
            (base + 4, base + 5, base + 6), (base + 4, base + 6, base + 7),
            (base + 0, base + 1, base + 5), (base + 0, base + 5, base + 4),
            (base + 2, base + 3, base + 7), (base + 2, base + 7, base + 6),
        ])
    v_xml = "".join(f'<vertex x="{x}" y="{y}" z="{z}"/>' for x, y, z in verts)
    f_xml = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in faces)
    return f'<object id="{oid}" name="{name}" type="model"><mesh><vertices>{v_xml}</vertices><triangles>{f_xml}</triangles></mesh></object>'


def _write_raw_3mf(
    path: Path,
    objects_xml: str,
    build_items_xml: str,
    model_settings_xml: str,
    *,
    project_settings: dict | None = None,
    content_types_xml: str | None = None,
    root_rels_xml: str | None = None,
    extra_files: dict[str, bytes] | None = None,
    model_path: str = "3D/3dmodel.model",
    app_tag: str = "OrcaSlicer-2.3.2",
) -> None:
    ct = content_types_xml or (
        f'<Types xmlns="{CT_NS}">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
        '<Default Extension="config" ContentType="application/xml"/>'
        '</Types>'
    )
    rr = root_rels_xml or (
        f'<Relationships xmlns="{REL_NS}">'
        f'<Relationship Id="r0" Type="{MODEL_REL}" Target="/{model_path}"/>'
        '</Relationships>'
    )
    model = (
        f'<model xmlns="{CORE_NS}" xmlns:p="{PROD_NS}" unit="millimeter">'
        f'<metadata name="Application">{app_tag}</metadata>'
        f'<resources>{objects_xml}</resources>'
        f'<build>{build_items_xml}</build></model>'
    )
    ps = project_settings if project_settings is not None else {"printable_height": "250", "print_sequence": "by layer"}
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", ct)
        zf.writestr("_rels/.rels", rr)
        zf.writestr(model_path, model)
        zf.writestr("Metadata/model_settings.config", model_settings_xml)
        zf.writestr("Metadata/project_settings.config", json.dumps(ps))
        for k, v in (extra_files or {}).items():
            zf.writestr(k, v)


def _codes(report: dict) -> set[str]:
    return {i["code"] for i in report["issues"]}


class Validate3MFMultiplateTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory(prefix="val3mf-")
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)

    def test_valid_two_plates_and_aabb_false_positive_concave_l_shapes(self):
        # Two L-shapes whose AABBs overlap, but true concave footprints do NOT touch!
        l1 = [(0, 0), (30, 0), (30, 10), (10, 10), (10, 30), (0, 30)]
        l2 = [(15, 15), (45, 15), (45, 45), (35, 45), (35, 25), (15, 25)]
        objs = _prism_obj_xml(1, l1, name="L1") + _prism_obj_xml(2, l2, name="L2")
        items = (
            f'<item objectid="1" transform="{IDENTITY}"/>'
            f'<item objectid="2" transform="{IDENTITY}"/>'
        )
        cfg = (
            '<config>'
            '<object id="1"><metadata key="name" value="L1"/></object>'
            '<object id="2"><metadata key="name" value="L2"/></object>'
            '<plate><metadata key="plater_id" value="1"/><metadata key="plater_name" value="P1"/>'
            '<model_instance><metadata key="object_id" value="1"/><metadata key="instance_id" value="0"/></model_instance>'
            '<model_instance><metadata key="object_id" value="2"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate></config>'
        )
        p = self.root / "concave.3mf"
        _write_raw_3mf(p, objs, items, cfg)
        rep = validator.validate_3mf(p, clearance_mm=1.0)
        self.assertTrue(rep["valid"], rep["issues"])
        self.assertEqual(len(rep["broad_phase_aabb_overlaps"]), 1)
        self.assertEqual(len(rep["aabb_false_positives"]), 1)
        self.assertEqual(len(rep["proven_collisions"]), 0)

    def test_true_through_hole_passes_and_covered_cavity_fails(self):
        inner = [(30, 30), (50, 30), (50, 50), (30, 50)]
        cfg = (
            '<config>'
            '<object id="1"><metadata key="name" value="frame"/></object>'
            '<object id="2"><metadata key="name" value="inner"/></object>'
            '<plate><metadata key="plater_id" value="1"/>'
            '<model_instance><metadata key="object_id" value="1"/><metadata key="instance_id" value="0"/></model_instance>'
            '<model_instance><metadata key="object_id" value="2"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate></config>'
        )
        items = f'<item objectid="1" transform="{IDENTITY}"/><item objectid="2" transform="{IDENTITY}"/>'

        # True through-hole (ring) -> valid!
        p_ok = self.root / "through_hole.3mf"
        _write_raw_3mf(p_ok, _ring_obj_xml(1, covered=False) + _prism_obj_xml(2, inner, name="inner"), items, cfg)
        rep_ok = validator.validate_3mf(p_ok, clearance_mm=1.0)
        self.assertTrue(rep_ok["valid"], rep_ok["issues"])
        self.assertEqual(len(rep_ok["aabb_false_positives"]), 1)

        # Covered cavity (roof at z=9..10) -> PROVEN COLLISION in full XY projection!
        p_bad = self.root / "covered_cavity.3mf"
        _write_raw_3mf(p_bad, _ring_obj_xml(1, covered=True) + _prism_obj_xml(2, inner, name="inner"), items, cfg)
        rep_bad = validator.validate_3mf(p_bad, clearance_mm=1.0)
        self.assertFalse(rep_bad["valid"])
        self.assertIn("GEOM_COLLISION", _codes(rep_bad))

    def test_missing_content_type_and_dangling_metadata_rels(self):
        sq = [(0, 0), (10, 0), (10, 10), (0, 10)]
        cfg = (
            '<config><object id="1"/>'
            '<plate><metadata key="plater_id" value="1"/>'
            '<model_instance><metadata key="object_id" value="1"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate></config>'
        )
        bad_rels = (
            f'<Relationships xmlns="{REL_NS}">'
            f'<Relationship Id="r1" Type="http://schemas.bambulab.com/package/2021/gcode" Target="/Metadata/missing.gcode"/>'
            '</Relationships>'
        ).encode("utf-8")
        p = self.root / "bad_opc.3mf"
        _write_raw_3mf(
            p,
            _prism_obj_xml(1, sq),
            f'<item objectid="1" transform="{IDENTITY}"/>',
            cfg,
            extra_files={
                "Metadata/_rels/model_settings.config.rels": bad_rels,
                "Metadata/undeclared.foo": b"abc",
            },
        )
        rep = validator.validate_3mf(p)
        self.assertFalse(rep["valid"])
        self.assertIn("OPC_DANGLING_REL_TARGET", _codes(rep))
        self.assertIn("OPC_UNDECLARED_CONTENT_TYPE", _codes(rep))

    def test_malformed_transforms_and_part_matrix_not_double_applied(self):
        sq = [(0, 0), (10, 0), (10, 10), (0, 10)]
        # Non-identity 16-value <part matrix> translating +500 in X must NOT shift geometry off the bed!
        cfg_ok = (
            '<config><object id="1">'
            '<part id="1" subtype="normal_part">'
            '<metadata key="matrix" value="1 0 0 500 0 1 0 0 0 0 1 0 0 0 0 1"/>'
            '</part></object>'
            '<plate><metadata key="plater_id" value="1"/>'
            '<model_instance><metadata key="object_id" value="1"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate></config>'
        )
        p_ok = self.root / "no_double_tx.3mf"
        _write_raw_3mf(p_ok, _prism_obj_xml(1, sq), f'<item objectid="1" transform="{IDENTITY}"/>', cfg_ok)
        rep_ok = validator.validate_3mf(
            p_ok,
            expected_plates_layout={"1": {"origin": [0, 0], "width_mm": 100, "depth_mm": 100, "height_mm": 100}},
        )
        self.assertTrue(rep_ok["valid"], rep_ok["issues"])

        # Malformed <item transform> (wrong arity) & nonfinite <part matrix>
        cfg_bad = cfg_ok.replace("500", "NaN")
        p_bad = self.root / "bad_mat.3mf"
        _write_raw_3mf(p_bad, _prism_obj_xml(1, sq), '<item objectid="1" transform="1 0 0"/>', cfg_bad)
        rep_bad = validator.validate_3mf(p_bad)
        self.assertFalse(rep_bad["valid"])
        self.assertIn("TRANSFORM_INVALID_ARITY", _codes(rep_bad))
        self.assertIn("PART_MATRIX_NON_FINITE", _codes(rep_bad))

    def test_floating_below_bed_outside_exclusion_and_prime_tower(self):
        sq = [(0, 0), (10, 0), (10, 10), (0, 10)]
        cfg = (
            '<config><object id="1"/>'
            '<plate><metadata key="plater_id" value="1"/>'
            '<model_instance><metadata key="object_id" value="1"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate></config>'
        )
        p_float = self.root / "floating.3mf"
        _write_raw_3mf(p_float, _prism_obj_xml(1, sq, z0=2.0, z1=12.0), f'<item objectid="1" transform="{IDENTITY}"/>', cfg)
        self.assertIn("GEOM_FLOATING", _codes(validator.validate_3mf(p_float)))

        p_below = self.root / "below.3mf"
        _write_raw_3mf(p_below, _prism_obj_xml(1, sq, z0=-2.0, z1=8.0), f'<item objectid="1" transform="{IDENTITY}"/>', cfg)
        self.assertIn("GEOM_BELOW_BED", _codes(validator.validate_3mf(p_below)))

        p_excl = self.root / "excl.3mf"
        _write_raw_3mf(p_excl, _prism_obj_xml(1, sq), f'<item objectid="1" transform="{IDENTITY}"/>', cfg)
        rep_excl = validator.validate_3mf(
            p_excl,
            expected_plates_layout={
                "1": {
                    "origin": [0, 0], "width_mm": 100, "depth_mm": 100, "height_mm": 100,
                    "exclude_polygons": [[(0, 0), (20, 0), (20, 20), (0, 20)]],
                }
            },
            prime_tower_polygon=[(5, 5), (25, 5), (25, 25), (5, 25)],
        )
        self.assertIn("GEOM_IN_EXCLUSION_ZONE", _codes(rep_excl))
        self.assertIn("GEOM_COLLIDES_PRIME_TOWER", _codes(rep_excl))

    def test_sequential_mode_fails_closed_without_gantry_params(self):
        sq = [(0, 0), (10, 0), (10, 10), (0, 10)]
        cfg = (
            '<config><object id="1"/><object id="2"/>'
            '<plate><metadata key="plater_id" value="1"/><metadata key="print_sequence" value="by object"/>'
            '<model_instance><metadata key="object_id" value="1"/><metadata key="instance_id" value="0"/></model_instance>'
            '<model_instance><metadata key="object_id" value="2"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate></config>'
        )
        items = (
            f'<item objectid="1" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>'
            f'<item objectid="2" transform="1 0 0 0 1 0 0 0 1 20 0 0"/>'
        )
        p = self.root / "seq.3mf"
        _write_raw_3mf(p, _prism_obj_xml(1, sq) + _prism_obj_xml(2, sq), items, cfg)
        rep_missing = validator.validate_3mf(p)
        self.assertIn("SEQUENTIAL_CONSTRAINTS_MISSING", _codes(rep_missing))

        rep_collision = validator.validate_3mf(
            p,
            printer_geometry={
                "extruder_clearance_radius_mm": 40.0,
                "extruder_clearance_height_to_rod_mm": 25.0,
                "extruder_clearance_height_to_lid_mm": 120.0,
            },
        )
        self.assertIn("SEQUENTIAL_GANTRY_COLLISION", _codes(rep_collision))

    def test_dialect_checks_empty_duplicate_orphan_and_extension_case(self):
        sq = [(0, 0), (10, 0), (10, 10), (0, 10)]
        cfg = (
            '<config><object id="1"/><object id="99"/>'
            '<plate><metadata key="plater_id" value="1"/>'
            '<model_instance><metadata key="object_id" value="1"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate>'
            '<plate><metadata key="plater_id" value="1"/></plate>'
            '<plate><metadata key="plater_id" value="2"/></plate>'
            '</config>'
        )
        p = self.root / "dialect.3mf"
        _write_raw_3mf(
            p,
            _prism_obj_xml(1, sq),
            f'<item objectid="1" transform="{IDENTITY}"/>',
            cfg,
            project_settings={"inherits": "parent_x"},
            model_path="3D/3dmodel.MODEL",
            app_tag="CustomTool-1.0",
        )
        rep = validator.validate_3mf(p, strict_native_dialect=True)
        codes = _codes(rep)
        self.assertIn("META_ORPHAN_OBJECT_ID", codes)
        self.assertIn("PLATE_DUPLICATE_ID", codes)
        self.assertIn("PLATE_EMPTY", codes)
        self.assertIn("PROFILE_UNRESOLVED_INHERITS", codes)
        self.assertIn("EXT_CASE_NON_LOWERCASE", codes)
        self.assertIn("DIALECT_APPLICATION_TAG", codes)

    def test_strict_opc_vs_native_metadata_config_content_type(self):
        sq = [(0, 0), (10, 0), (10, 10), (0, 10)]
        cfg = (
            '<config><object id="1"/>'
            '<plate><metadata key="plater_id" value="1"/>'
            '<model_instance><metadata key="object_id" value="1"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate></config>'
        )
        ct_no_config = (
            f'<Types xmlns="{CT_NS}">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
            '</Types>'
        )
        p = self.root / "native_ct.3mf"
        _write_raw_3mf(p, _prism_obj_xml(1, sq), f'<item objectid="1" transform="{IDENTITY}"/>', cfg, content_types_xml=ct_no_config)
        rep_default = validator.validate_3mf(p, strict_opc=False)
        self.assertTrue(rep_default["valid"], rep_default["issues"])
        self.assertIn("OPC_UNDECLARED_NATIVE_CONFIG_CONTENT_TYPE", _codes(rep_default))

        rep_strict = validator.validate_3mf(p, strict_opc=True)
        self.assertFalse(rep_strict["valid"])
        self.assertIn("OPC_UNDECLARED_CONTENT_TYPE", _codes(rep_strict))


if __name__ == "__main__":
    unittest.main()
