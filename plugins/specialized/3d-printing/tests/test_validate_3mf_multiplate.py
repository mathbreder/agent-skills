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
    ps = project_settings if project_settings is not None else {
        "printable_area": ["0x0", "220x0", "220x220", "0x220"],
        "printable_height": "250",
        "print_sequence": "by layer",
        "filament_type": ["PLA"],
    }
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


def _severity_of(report: dict, code: str) -> set[str]:
    return {i["severity"] for i in report["issues"] if i["code"] == code}


class Validate3MFMultiplateTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory(prefix="val3mf-")
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)

    def _assert_error(self, report: dict, code: str) -> None:
        self.assertFalse(report["valid"], f"expected valid=False for {code}, got issues={report['issues']}")
        self.assertGreater(report["error_count"], 0, f"expected error_count>0 for {code}")
        self.assertIn("error", _severity_of(report, code), f"expected severity=error for {code}, got {report['issues']}")

    def test_valid_two_plates_and_aabb_false_positive_concave_l_shapes(self):
        # Plate 1: Two L-shapes whose AABBs overlap, but true concave footprints do NOT touch!
        # Plate 2: A 3rd prism at independent origin [264, 0].
        l1 = [(0, 0), (30, 0), (30, 10), (10, 10), (10, 30), (0, 30)]
        l2 = [(15, 15), (45, 15), (45, 45), (35, 45), (35, 25), (15, 25)]
        sq = [(0, 0), (20, 0), (20, 20), (0, 20)]
        objs = _prism_obj_xml(1, l1, name="L1") + _prism_obj_xml(2, l2, name="L2") + _prism_obj_xml(3, sq, name="P2Obj")
        items = (
            f'<item objectid="1" transform="{IDENTITY}"/>'
            f'<item objectid="2" transform="{IDENTITY}"/>'
            '<item objectid="3" transform="1 0 0 0 1 0 0 0 1 284 20 0"/>'
        )
        cfg = (
            '<config>'
            '<object id="1"><metadata key="name" value="L1"/></object>'
            '<object id="2"><metadata key="name" value="L2"/></object>'
            '<object id="3"><metadata key="name" value="P2Obj"/></object>'
            '<plate><metadata key="plater_id" value="1"/><metadata key="plater_name" value="P1"/>'
            '<model_instance><metadata key="object_id" value="1"/><metadata key="instance_id" value="0"/></model_instance>'
            '<model_instance><metadata key="object_id" value="2"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate>'
            '<plate><metadata key="plater_id" value="2"/><metadata key="plater_name" value="P2"/>'
            '<model_instance><metadata key="object_id" value="3"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate></config>'
        )
        p = self.root / "two_plates_concave.3mf"
        _write_raw_3mf(p, objs, items, cfg)
        rep = validator.validate_3mf(
            p,
            clearance_mm=1.0,
            expected_plates_layout={
                "1": {"origin": [0, 0], "width_mm": 220, "depth_mm": 220, "height_mm": 250},
                "2": {"origin": [264, 0], "width_mm": 220, "depth_mm": 220, "height_mm": 250},
            },
        )
        self.assertTrue(rep["valid"], rep["issues"])
        self.assertEqual(rep["error_count"], 0)
        self.assertEqual(len(rep["summary"]["plates"]), 2)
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
        self._assert_error(rep, "OPC_DANGLING_REL_TARGET")
        self._assert_error(rep, "OPC_UNDECLARED_CONTENT_TYPE")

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

        # Isolated <item transform> wrong arity
        p_arity = self.root / "bad_arity.3mf"
        _write_raw_3mf(p_arity, _prism_obj_xml(1, sq), '<item objectid="1" transform="1 0 0"/>', cfg_ok)
        rep_arity = validator.validate_3mf(p_arity)
        self._assert_error(rep_arity, "TRANSFORM_INVALID_ARITY")
        self.assertNotIn("PART_MATRIX_NON_FINITE", _codes(rep_arity))

        # Isolated <part matrix> non-finite
        cfg_nan = cfg_ok.replace("500", "NaN")
        p_nan = self.root / "bad_part_nan.3mf"
        _write_raw_3mf(p_nan, _prism_obj_xml(1, sq), f'<item objectid="1" transform="{IDENTITY}"/>', cfg_nan)
        rep_nan = validator.validate_3mf(p_nan)
        self._assert_error(rep_nan, "PART_MATRIX_NON_FINITE")
        self.assertNotIn("TRANSFORM_INVALID_ARITY", _codes(rep_nan))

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
        self._assert_error(validator.validate_3mf(p_float), "GEOM_FLOATING")

        p_below = self.root / "below.3mf"
        _write_raw_3mf(p_below, _prism_obj_xml(1, sq, z0=-2.0, z1=8.0), f'<item objectid="1" transform="{IDENTITY}"/>', cfg)
        self._assert_error(validator.validate_3mf(p_below), "GEOM_BELOW_BED")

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
        self._assert_error(rep_excl, "GEOM_IN_EXCLUSION_ZONE")
        self._assert_error(rep_excl, "GEOM_COLLIDES_PRIME_TOWER")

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
        self._assert_error(rep_missing, "SEQUENTIAL_CONSTRAINTS_MISSING")

        rep_collision = validator.validate_3mf(
            p,
            printer_geometry={
                "extruder_clearance_radius_mm": 40.0,
                "extruder_clearance_height_to_rod_mm": 25.0,
                "extruder_clearance_height_to_lid_mm": 120.0,
            },
        )
        self._assert_error(rep_collision, "SEQUENTIAL_GANTRY_COLLISION")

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
        self._assert_error(rep, "META_ORPHAN_OBJECT_ID")
        self._assert_error(rep, "PLATE_DUPLICATE_ID")
        self._assert_error(rep, "PLATE_EMPTY")
        self._assert_error(rep, "PROFILE_UNRESOLVED_INHERITS")
        self.assertIn("warning", _severity_of(rep, "EXT_CASE_NON_LOWERCASE"))
        self.assertIn("warning", _severity_of(rep, "DIALECT_APPLICATION_TAG"))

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
        self._assert_error(rep_strict, "OPC_UNDECLARED_CONTENT_TYPE")

    def test_isolated_mutation_matrix(self):
        sq = [(0, 0), (10, 0), (10, 10), (0, 10)]
        base_cfg = (
            '<config><object id="1"/>'
            '<plate><metadata key="plater_id" value="1"/>'
            '<model_instance><metadata key="object_id" value="1"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate></config>'
        )
        # Positive control
        p_ctrl = self.root / "mut_ctrl.3mf"
        _write_raw_3mf(p_ctrl, _prism_obj_xml(1, sq), f'<item objectid="1" transform="{IDENTITY}"/>', base_cfg)
        rep_ctrl = validator.validate_3mf(p_ctrl)
        self.assertTrue(rep_ctrl["valid"], rep_ctrl["issues"])
        self.assertEqual(rep_ctrl["error_count"], 0)

        # 1) Swapped column-major translation indices (det == 0 -> TRANSFORM_SINGULAR)
        p_sing = self.root / "mut_sing.3mf"
        _write_raw_3mf(p_sing, _prism_obj_xml(1, sq), '<item objectid="1" transform="1 0 0 500 0 1 0 0 0 0 1 0"/>', base_cfg)
        self._assert_error(validator.validate_3mf(p_sing), "TRANSFORM_SINGULAR")

        # 2) Duplicate (object_id, instance_id) across two plates
        cfg_dup = (
            '<config><object id="1"/>'
            '<plate><metadata key="plater_id" value="1"/>'
            '<model_instance><metadata key="object_id" value="1"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate>'
            '<plate><metadata key="plater_id" value="2"/>'
            '<model_instance><metadata key="object_id" value="1"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate></config>'
        )
        p_dup = self.root / "mut_dup_inst.3mf"
        _write_raw_3mf(p_dup, _prism_obj_xml(1, sq), f'<item objectid="1" transform="{IDENTITY}"/>', cfg_dup)
        self._assert_error(validator.validate_3mf(p_dup), "PLATE_DUPLICATE_INSTANCE")

        # 3) Empty <mesh>
        empty_obj = '<object id="1" name="empty" type="model"><mesh><vertices/><triangles/></mesh></object>'
        p_empty = self.root / "mut_empty_mesh.3mf"
        _write_raw_3mf(p_empty, empty_obj, f'<item objectid="1" transform="{IDENTITY}"/>', base_cfg)
        self._assert_error(validator.validate_3mf(p_empty), "MESH_EMPTY")

        # 4) Missing component ref
        dangling_comp = (
            '<object id="1" name="assy" type="model"><components>'
            '<component objectid="99" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>'
            '</components></object>'
        )
        p_dangling = self.root / "mut_dangling_comp.3mf"
        _write_raw_3mf(p_dangling, dangling_comp, f'<item objectid="1" transform="{IDENTITY}"/>', base_cfg)
        self._assert_error(validator.validate_3mf(p_dangling), "COMPONENT_MISSING_REF")

        # 5) Singular component matrix in root<->component composition
        sing_comp = (
            _prism_obj_xml(1, sq)
            + '<object id="2" name="assy" type="model"><components>'
            '<component objectid="1" transform="1 0 0 0 0 0 0 0 1 0 0 0"/>'
            '</components></object>'
        )
        cfg_2 = base_cfg.replace('id="1"', 'id="2"').replace('value="1"/><metadata key="instance_id"', 'value="2"/><metadata key="instance_id"')
        p_comp_sing = self.root / "mut_comp_sing.3mf"
        _write_raw_3mf(p_comp_sing, sing_comp, f'<item objectid="2" transform="{IDENTITY}"/>', cfg_2)
        self._assert_error(validator.validate_3mf(p_comp_sing), "TRANSFORM_SINGULAR")

        # 6) Alternative XML namespace prefix bound to Production URI (valid!)
        ct = (
            f'<Types xmlns="{CT_NS}">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
            '<Default Extension="config" ContentType="application/xml"/>'
            '</Types>'
        )
        rr = (
            f'<Relationships xmlns="{REL_NS}">'
            f'<Relationship Id="r0" Type="{MODEL_REL}" Target="/3D/3dmodel.model"/>'
            '</Relationships>'
        )
        mrels = (
            f'<Relationships xmlns="{REL_NS}">'
            f'<Relationship Id="r1" Type="{MODEL_REL}" Target="/3D/Objects/part_1.model"/>'
            '</Relationships>'
        )
        sub_xml = f'<model xmlns="{CORE_NS}" unit="millimeter"><resources>{_prism_obj_xml(1, sq)}</resources><build/></model>'
        root_alt = (
            f'<model xmlns="{CORE_NS}" xmlns:prod="{PROD_NS}" unit="millimeter">'
            '<resources><object id="2" name="assy" type="model"><components>'
            f'<component prod:path="/3D/Objects/part_1.model" objectid="1" transform="{IDENTITY}"/>'
            '</components></object></resources>'
            f'<build><item objectid="2" transform="{IDENTITY}"/></build></model>'
        )
        p_alt_ns = self.root / "mut_alt_prod_prefix.3mf"
        with zipfile.ZipFile(p_alt_ns, "w") as zf:
            zf.writestr("[Content_Types].xml", ct)
            zf.writestr("_rels/.rels", rr)
            zf.writestr("3D/_rels/3dmodel.model.rels", mrels)
            zf.writestr("3D/3dmodel.model", root_alt)
            zf.writestr("3D/Objects/part_1.model", sub_xml)
            zf.writestr("Metadata/model_settings.config", cfg_2)
            zf.writestr("Metadata/project_settings.config", json.dumps({
                "printable_area": ["0x0", "220x0", "220x220", "0x220"],
                "printable_height": "250",
                "filament_type": ["PLA"],
            }))
        rep_alt = validator.validate_3mf(p_alt_ns)
        self.assertTrue(rep_alt["valid"], rep_alt["issues"])
        self.assertEqual(rep_alt["error_count"], 0)

    def test_independent_raw_3mf_multiplate_1_to_5_and_shifted_nonsquare(self):
        sq = [(0, 0), (15, 0), (15, 15), (0, 15)]
        scenarios = [
            ("n1", (220.0, 220.0, 250.0), [(0.0, 0.0)]),
            ("n2", (220.0, 220.0, 250.0), [(0.0, 0.0), (264.0, 0.0)]),
            ("n3", (220.0, 220.0, 250.0), [(0.0, 0.0), (264.0, 0.0), (0.0, -264.0)]),
            ("n4", (220.0, 220.0, 250.0), [(0.0, 0.0), (264.0, 0.0), (0.0, -264.0), (264.0, -264.0)]),
            ("n5", (220.0, 220.0, 250.0), [(0.0, 0.0), (264.0, 0.0), (528.0, 0.0), (0.0, -264.0), (264.0, -264.0)]),
            ("rect_shifted_3", (300.0, 200.0, 250.0), [(-150.0, -100.0), (210.0, -100.0), (-150.0, -340.0)]),
        ]
        for label, (w, d, h), origins in scenarios:
            with self.subTest(scenario=label):
                objs = "".join(_prism_obj_xml(i + 1, sq, name=f"O{i+1}") for i in range(len(origins)))
                items = "".join(
                    f'<item objectid="{i+1}" transform="1 0 0 0 1 0 0 0 1 {ox + 20.0} {oy + 20.0} 0"/>'
                    for i, (ox, oy) in enumerate(origins)
                )
                obj_cfgs = "".join(
                    f'<object id="{i+1}"><metadata key="name" value="O{i+1}"/><metadata key="extruder" value="{(i % 2) + 1}"/></object>'
                    for i in range(len(origins))
                )
                plate_cfgs = "".join(
                    f'<plate><metadata key="plater_id" value="{i+1}"/><metadata key="plater_name" value="Plate {i+1}"/>'
                    f'<model_instance><metadata key="object_id" value="{i+1}"/><metadata key="instance_id" value="0"/></model_instance>'
                    '</plate>'
                    for i in range(len(origins))
                )
                p = self.root / f"raw_{label}.3mf"
                _write_raw_3mf(
                    p, objs, items, f"<config>{obj_cfgs}{plate_cfgs}</config>",
                    project_settings={
                        "printable_area": ["0x0", f"{w}x0", f"{w}x{d}", f"0x{d}"],
                        "printable_height": str(h),
                        "filament_type": ["PLA", "PETG"],
                    },
                )
                layout = {
                    str(i + 1): {"origin": [ox, oy], "width_mm": w, "depth_mm": d, "height_mm": h}
                    for i, (ox, oy) in enumerate(origins)
                }
                rep = validator.validate_3mf(p, expected_plates_layout=layout)
                self.assertTrue(rep["valid"], rep["issues"])
                self.assertEqual(rep["error_count"], 0)
                self.assertEqual(rep["summary"]["bed_bounds_status"], "validated")
                self.assertEqual(rep["summary"]["material_validation_status"], "verified")
                self.assertEqual(len(rep["summary"]["plates"]), len(origins))

    def test_analytical_geometric_negatives_containment_touch_margins_and_seq_order(self):
        cfg_2 = (
            '<config><object id="1"/><object id="2"/>'
            '<plate><metadata key="plater_id" value="1"/>'
            '<model_instance><metadata key="object_id" value="1"/><metadata key="instance_id" value="0"/></model_instance>'
            '<model_instance><metadata key="object_id" value="2"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate></config>'
        )
        # Containment without edge crossing
        p_cont = self.root / "containment.3mf"
        _write_raw_3mf(
            p_cont,
            _prism_obj_xml(1, [(0, 0), (40, 0), (40, 40), (0, 40)], name="outer")
            + _prism_obj_xml(2, [(10, 10), (20, 10), (20, 20), (10, 20)], name="inner"),
            f'<item objectid="1" transform="{IDENTITY}"/><item objectid="2" transform="{IDENTITY}"/>',
            cfg_2,
        )
        self._assert_error(validator.validate_3mf(p_cont), "GEOM_COLLISION")

        # Exact touching vs 2mm gap
        p_touch = self.root / "touching.3mf"
        _write_raw_3mf(
            p_touch,
            _prism_obj_xml(1, [(0, 0), (20, 0), (20, 20), (0, 20)], name="L")
            + _prism_obj_xml(2, [(20, 0), (40, 0), (40, 20), (20, 20)], name="R"),
            f'<item objectid="1" transform="{IDENTITY}"/><item objectid="2" transform="{IDENTITY}"/>',
            cfg_2,
        )
        self._assert_error(validator.validate_3mf(p_touch, clearance_mm=1.0), "GEOM_COLLISION")

        p_gap = self.root / "gap2.3mf"
        _write_raw_3mf(
            p_gap,
            _prism_obj_xml(1, [(0, 0), (20, 0), (20, 20), (0, 20)], name="L")
            + _prism_obj_xml(2, [(22, 0), (42, 0), (42, 20), (22, 20)], name="R"),
            f'<item objectid="1" transform="{IDENTITY}"/><item objectid="2" transform="{IDENTITY}"/>',
            cfg_2,
        )
        self.assertTrue(validator.validate_3mf(p_gap, clearance_mm=1.0)["valid"])

        # Brim/support/skirt near bed boundary
        cfg_1 = (
            '<config><object id="1"/>'
            '<plate><metadata key="plater_id" value="1"/>'
            '<model_instance><metadata key="object_id" value="1"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate></config>'
        )
        p_edge = self.root / "near_edge.3mf"
        _write_raw_3mf(
            p_edge,
            _prism_obj_xml(1, [(2, 2), (12, 2), (12, 12), (2, 12)], name="edge_part"),
            f'<item objectid="1" transform="{IDENTITY}"/>',
            cfg_1,
        )
        self.assertTrue(validator.validate_3mf(p_edge)["valid"])
        self._assert_error(validator.validate_3mf(p_edge, per_object_brim_mm={"edge_part": 5.0}), "GEOM_OUTSIDE_BED")
        self._assert_error(validator.validate_3mf(p_edge, per_object_support_margin_mm={"edge_part": 5.0}), "GEOM_OUTSIDE_BED")
        self._assert_error(validator.validate_3mf(p_edge, global_skirt_margin_mm=5.0), "GEOM_OUTSIDE_BED")

        # Inverted sequential order (tall h=40 before short h=10 with h_rod=25)
        cfg_seq = cfg_2.replace(
            '<plate><metadata key="plater_id" value="1"/>',
            '<plate><metadata key="plater_id" value="1"/><metadata key="print_sequence" value="by object"/>',
        )
        p_seq_inv = self.root / "seq_inv.3mf"
        _write_raw_3mf(
            p_seq_inv,
            _prism_obj_xml(1, [(10, 10), (20, 10), (20, 20), (10, 20)], z0=0.0, z1=40.0, name="tall")
            + _prism_obj_xml(2, [(120, 10), (130, 10), (130, 20), (120, 20)], z0=0.0, z1=10.0, name="short"),
            f'<item objectid="1" transform="{IDENTITY}"/><item objectid="2" transform="{IDENTITY}"/>',
            cfg_seq,
        )
        rep_inv = validator.validate_3mf(
            p_seq_inv,
            printer_geometry={
                "extruder_clearance_radius_mm": 40.0,
                "extruder_clearance_height_to_rod_mm": 25.0,
                "extruder_clearance_height_to_lid_mm": 120.0,
            },
        )
        self._assert_error(rep_inv, "SEQUENTIAL_HEIGHT_EXCEEDS_ROD")

    def test_bed_bounds_without_expected_layout_and_cli_flags(self):
        sq = [(0, 0), (10, 0), (10, 10), (0, 10)]
        cfg = (
            '<config><object id="1"/>'
            '<plate><metadata key="plater_id" value="1"/>'
            '<model_instance><metadata key="object_id" value="1"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate></config>'
        )
        # 1) Outside embedded printable_area without expected_plates_layout -> error
        p_out = self.root / "outside_embedded.3mf"
        _write_raw_3mf(p_out, _prism_obj_xml(1, sq), '<item objectid="1" transform="1 0 0 0 1 0 0 0 1 250 10 0"/>', cfg)
        rep_out = validator.validate_3mf(p_out)
        self.assertFalse(rep_out["valid"])
        self.assertIn("error", _severity_of(rep_out, "GEOM_OUTSIDE_BED"))
        self.assertEqual(rep_out["summary"]["bed_bounds_status"], "validated")

        # 2) Inside embedded bed_exclude_area without expected_plates_layout -> error
        p_ex = self.root / "exclude_embedded.3mf"
        _write_raw_3mf(
            p_ex, _prism_obj_xml(1, sq), f'<item objectid="1" transform="{IDENTITY}"/>', cfg,
            project_settings={
                "printable_area": ["0x0", "220x0", "220x220", "0x220"],
                "bed_exclude_area": ["0x0", "20x0", "20x20", "0x20"],
                "printable_height": "250",
                "filament_type": ["PLA"],
            },
        )
        rep_ex = validator.validate_3mf(p_ex)
        self.assertFalse(rep_ex["valid"])
        self.assertIn("error", _severity_of(rep_ex, "GEOM_IN_EXCLUSION_ZONE"))

        # 3) Missing printable_area fails closed unless explicitly waived
        p_nobed = self.root / "nobed.3mf"
        _write_raw_3mf(
            p_nobed, _prism_obj_xml(1, sq), f'<item objectid="1" transform="{IDENTITY}"/>', cfg,
            project_settings={"printable_height": "250", "filament_type": ["PLA"]},
        )
        rep_closed = validator.validate_3mf(p_nobed)
        self.assertFalse(rep_closed["valid"])
        self.assertIn("error", _severity_of(rep_closed, "GEOM_BED_BOUNDS_UNVALIDATED"))
        self.assertEqual(rep_closed["summary"]["bed_bounds_status"], "unvalidated")

        rep_waived = validator.validate_3mf(p_nobed, require_bed_bounds=False)
        self.assertTrue(rep_waived["valid"], rep_waived["issues"])
        self.assertIn("warning", _severity_of(rep_waived, "GEOM_BED_BOUNDS_UNVALIDATED"))
        self.assertEqual(rep_waived["summary"]["bed_bounds_status"], "unvalidated")

        # 4) Multi-plate without expected_plates_layout fails closed
        cfg_2p = (
            '<config><object id="1"/><object id="2"/>'
            '<plate><metadata key="plater_id" value="1"/>'
            '<model_instance><metadata key="object_id" value="1"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate>'
            '<plate><metadata key="plater_id" value="2"/>'
            '<model_instance><metadata key="object_id" value="2"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate></config>'
        )
        p_2p = self.root / "two_plates_no_layout.3mf"
        _write_raw_3mf(
            p_2p,
            _prism_obj_xml(1, sq) + _prism_obj_xml(2, sq),
            f'<item objectid="1" transform="{IDENTITY}"/><item objectid="2" transform="1 0 0 0 1 0 0 0 1 300 0 0"/>',
            cfg_2p,
        )
        rep_2p = validator.validate_3mf(p_2p)
        self.assertFalse(rep_2p["valid"])
        self.assertIn("error", _severity_of(rep_2p, "GEOM_BED_BOUNDS_UNVALIDATED"))

        # 5) CLI exposes --expected-layout-json / --printer-geometry-json
        layout_ok = self.root / "layout_ok.json"
        layout_ok.write_text(json.dumps({
            "1": {"origin": [0, 0], "width_mm": 220, "depth_mm": 220, "height_mm": 250},
            "2": {"origin": [264, 0], "width_mm": 220, "depth_mm": 220, "height_mm": 250},
        }), encoding="utf-8")
        self.assertEqual(validator.main([str(p_2p), "--expected-layout-json", str(layout_ok)]), 0)
        self.assertEqual(validator.main([str(p_out)]), 1)

    def test_material_and_extruder_slot_audit(self):
        sq = [(0, 0), (10, 0), (10, 10), (0, 10)]
        cfg_ext2 = (
            '<config><object id="1"><metadata key="extruder" value="2"/></object>'
            '<plate><metadata key="plater_id" value="1"/>'
            '<model_instance><metadata key="object_id" value="1"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate></config>'
        )
        # Missing filament_type in non-structural profile
        p_nofil = self.root / "nofil.3mf"
        _write_raw_3mf(
            p_nofil, _prism_obj_xml(1, sq), f'<item objectid="1" transform="{IDENTITY}"/>',
            cfg_ext2.replace('value="2"', 'value="1"'),
            project_settings={"printable_area": ["0x0", "220x0", "220x220", "0x220"], "printable_height": "250"},
        )
        rep_nofil = validator.validate_3mf(p_nofil)
        self.assertFalse(rep_nofil["valid"])
        self.assertIn("error", _severity_of(rep_nofil, "MATERIAL_FILAMENT_MISSING"))
        self.assertEqual(rep_nofil["summary"]["material_validation_status"], "failed")

        # Extruder 2 referenced with only 1 filament slot
        p_slot = self.root / "slot_missing.3mf"
        _write_raw_3mf(p_slot, _prism_obj_xml(1, sq), f'<item objectid="1" transform="{IDENTITY}"/>', cfg_ext2)
        rep_slot = validator.validate_3mf(p_slot)
        self.assertFalse(rep_slot["valid"])
        self.assertIn("error", _severity_of(rep_slot, "MATERIAL_EXTRUDER_SLOT_MISSING"))

        # Invalid extruder 0
        p_ext0 = self.root / "ext0.3mf"
        _write_raw_3mf(
            p_ext0, _prism_obj_xml(1, sq), f'<item objectid="1" transform="{IDENTITY}"/>',
            cfg_ext2.replace('value="2"', 'value="0"'),
        )
        rep_ext0 = validator.validate_3mf(p_ext0)
        self.assertFalse(rep_ext0["valid"])
        self.assertIn("error", _severity_of(rep_ext0, "MATERIAL_INVALID_EXTRUDER"))

        # Mismatched filament vector length
        p_mismatch = self.root / "vec_mismatch.3mf"
        _write_raw_3mf(
            p_mismatch, _prism_obj_xml(1, sq), f'<item objectid="1" transform="{IDENTITY}"/>',
            cfg_ext2.replace('value="2"', 'value="1"'),
            project_settings={
                "printable_area": ["0x0", "220x0", "220x220", "0x220"],
                "printable_height": "250",
                "filament_type": ["PLA", "PETG"],
                "nozzle_temperature": ["200"],
            },
        )
        rep_mismatch = validator.validate_3mf(p_mismatch)
        self.assertFalse(rep_mismatch["valid"])
        self.assertIn("error", _severity_of(rep_mismatch, "MATERIAL_SLOT_LENGTH_MISMATCH"))

        # Structural-only profile distinguished cleanly
        p_struct = self.root / "struct_only.3mf"
        _write_raw_3mf(
            p_struct, _prism_obj_xml(1, sq), f'<item objectid="1" transform="{IDENTITY}"/>',
            cfg_ext2.replace('value="2"', 'value="1"'),
            project_settings={
                "structural_only_not_print_ready": True,
                "printable_area": ["0x0", "220x0", "220x220", "0x220"],
                "printable_height": "250",
                "extruder_count": 1,
            },
        )
        rep_struct_warn = validator.validate_3mf(p_struct, allow_structural_only=True)
        self.assertTrue(rep_struct_warn["valid"], rep_struct_warn["issues"])
        self.assertEqual(rep_struct_warn["summary"]["material_validation_status"], "skipped_structural_only")
        self.assertIn("warning", _severity_of(rep_struct_warn, "PROFILE_STRUCTURAL_ONLY"))

        rep_struct_err = validator.validate_3mf(p_struct, allow_structural_only=False)
        self.assertFalse(rep_struct_err["valid"])
        self.assertIn("error", _severity_of(rep_struct_err, "PROFILE_STRUCTURAL_ONLY"))

    def test_post_transform_overflow_and_span_rejected(self):
        cfg = (
            '<config><object id="1"/>'
            '<plate><metadata key="plater_id" value="1"/>'
            '<model_instance><metadata key="object_id" value="1"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate></config>'
        )
        # Finite vertex + finite transform scale overflowing to inf
        big_obj = (
            '<object id="1" name="huge" type="model"><mesh>'
            '<vertices>'
            '<vertex x="0" y="0" z="0"/>'
            '<vertex x="1e200" y="0" z="0"/>'
            '<vertex x="0" y="1e200" z="0"/>'
            '</vertices>'
            '<triangles><triangle v1="0" v2="1" v3="2"/></triangles>'
            '</mesh></object>'
        )
        p_inf = self.root / "overflow_inf.3mf"
        _write_raw_3mf(p_inf, big_obj, '<item objectid="1" transform="1e200 0 0 0 1 0 0 0 1 0 0 0"/>', cfg)
        rep_inf = validator.validate_3mf(p_inf)
        self.assertFalse(rep_inf["valid"])
        self.assertIn("error", _severity_of(rep_inf, "TRANSFORM_OVERFLOW_NON_FINITE"))

        # Finite transformed coordinate exceeding MAX_WORLD_COORD_MM (1e6)
        span_obj = (
            '<object id="1" name="span" type="model"><mesh>'
            '<vertices>'
            '<vertex x="0" y="0" z="0"/>'
            '<vertex x="10000" y="0" z="0"/>'
            '<vertex x="0" y="10000" z="0"/>'
            '</vertices>'
            '<triangles><triangle v1="0" v2="1" v3="2"/></triangles>'
            '</mesh></object>'
        )
        p_span = self.root / "span_exceeded.3mf"
        _write_raw_3mf(p_span, span_obj, '<item objectid="1" transform="1000 0 0 0 1 0 0 0 1 0 0 0"/>', cfg)
        rep_span = validator.validate_3mf(p_span)
        self.assertFalse(rep_span["valid"])
        self.assertIn("error", _severity_of(rep_span, "GEOM_COORD_SPAN_EXCEEDED"))

    def test_production_component_rels_checked_per_owner(self):
        sq = [(0, 0), (10, 0), (10, 10), (0, 10)]
        submodel = (
            f'<model xmlns="{CORE_NS}" xmlns:p="{PROD_NS}" unit="millimeter">'
            f'<resources>{_prism_obj_xml(1, sq, name="sub")}</resources>'
            '<build/></model>'
        ).encode("utf-8")
        root_comp = (
            '<object id="2" name="assy" type="model"><components>'
            '<component p:path="/3D/Objects/part_1.model" objectid="1" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>'
            '</components></object>'
        )
        cfg = (
            '<config><object id="2"/>'
            '<plate><metadata key="plater_id" value="1"/>'
            '<model_instance><metadata key="object_id" value="2"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate></config>'
        )
        valid_rels = (
            f'<Relationships xmlns="{REL_NS}">'
            f'<Relationship Id="rel-1" Type="{MODEL_REL}" Target="/3D/Objects/part_1.model"/>'
            '</Relationships>'
        ).encode("utf-8")

        # Valid: declared on owning 3D/3dmodel.model
        p_ok = self.root / "prod_ok.3mf"
        _write_raw_3mf(
            p_ok, root_comp, f'<item objectid="2" transform="{IDENTITY}"/>', cfg,
            extra_files={
                "3D/Objects/part_1.model": submodel,
                "3D/_rels/3dmodel.model.rels": valid_rels,
            },
        )
        rep_ok = validator.validate_3mf(p_ok)
        self.assertTrue(rep_ok["valid"], rep_ok["issues"])

        # Missing relationship -> error
        p_missing = self.root / "prod_missing_rel.3mf"
        _write_raw_3mf(
            p_missing, root_comp, f'<item objectid="2" transform="{IDENTITY}"/>', cfg,
            extra_files={"3D/Objects/part_1.model": submodel},
        )
        rep_missing = validator.validate_3mf(p_missing)
        self.assertFalse(rep_missing["valid"])
        self.assertIn("error", _severity_of(rep_missing, "PROD_UNDECLARED_COMPONENT_REL"))

        # Relationship under WRONG owner -> error
        p_wrong_owner = self.root / "prod_wrong_owner.3mf"
        _write_raw_3mf(
            p_wrong_owner, root_comp, f'<item objectid="2" transform="{IDENTITY}"/>', cfg,
            extra_files={
                "3D/Objects/part_1.model": submodel,
                "Metadata/_rels/model_settings.config.rels": valid_rels,
            },
        )
        rep_wrong = validator.validate_3mf(p_wrong_owner)
        self.assertFalse(rep_wrong["valid"])
        self.assertIn("error", _severity_of(rep_wrong, "PROD_UNDECLARED_COMPONENT_REL"))

    def test_sequential_fails_closed_without_verified_order_and_swept_volume(self):
        sq = [(0, 0), (10, 0), (10, 10), (0, 10)]
        cfg = (
            '<config><object id="1"/><object id="2"/>'
            '<plate><metadata key="plater_id" value="1"/><metadata key="print_sequence" value="by object"/>'
            '<model_instance><metadata key="object_id" value="1"/><metadata key="instance_id" value="0"/></model_instance>'
            '<model_instance><metadata key="object_id" value="2"/><metadata key="instance_id" value="0"/></model_instance>'
            '</plate></config>'
        )
        items = (
            '<item objectid="1" transform="1 0 0 0 1 0 0 0 1 10 10 0"/>'
            '<item objectid="2" transform="1 0 0 0 1 0 0 0 1 120 10 0"/>'
        )
        p = self.root / "seq_spaced.3mf"
        _write_raw_3mf(p, _prism_obj_xml(1, sq) + _prism_obj_xml(2, sq), items, cfg)
        pg = {
            "extruder_clearance_radius_mm": 40.0,
            "extruder_clearance_height_to_rod_mm": 25.0,
            "extruder_clearance_height_to_lid_mm": 120.0,
        }
        rep_closed = validator.validate_3mf(p, printer_geometry=pg)
        self.assertFalse(rep_closed["valid"])
        self.assertNotIn("SEQUENTIAL_GANTRY_COLLISION", _codes(rep_closed))
        self.assertIn("error", _severity_of(rep_closed, "SEQUENTIAL_ORDER_AND_SWEPT_VOLUME_UNVERIFIED"))
        self.assertEqual(rep_closed["summary"]["sequential_validation_status"], "failed_closed_unsupported")

        rep_heuristic = validator.validate_3mf(p, printer_geometry=pg, allow_unverified_sequential_order=True)
        self.assertTrue(rep_heuristic["valid"], rep_heuristic["issues"])
        self.assertIn("warning", _severity_of(rep_heuristic, "SEQUENTIAL_ORDER_AND_SWEPT_VOLUME_UNVERIFIED"))
        self.assertEqual(rep_heuristic["summary"]["sequential_validation_status"], "heuristic_only_unverified")


if __name__ == "__main__":
    unittest.main()
