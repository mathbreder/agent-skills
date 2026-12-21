"""Unit tests for orca_cli.py and multiplate_pipeline.py."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import batch_manifest
import multiplate_pipeline as pipeline
import native_3mf_generator as gen
import orca_cli


def _cube_mesh(size=15.0):
    verts = [
        (0, 0, 0), (size, 0, 0), (size, size, 0), (0, size, 0),
        (0, 0, size), (size, 0, size), (size, size, size), (0, size, size),
    ]
    faces = [
        (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7),
        (0, 1, 5), (0, 5, 4), (2, 3, 7), (2, 7, 6),
        (0, 4, 7), (0, 7, 3), (1, 2, 6), (1, 6, 5),
    ]
    return verts, faces


class OrcaCLIAndPipelineTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory(prefix="cli-pipe-")
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)

    def test_resolve_inherits_chain_and_cycle_and_missing_parent(self):
        (self.root / "base.json").write_text(json.dumps({"name": "base", "speed": 100, "temp": 200}))
        (self.root / "mid.json").write_text(json.dumps({"name": "mid", "inherits": "base", "speed": 200}))
        leaf = self.root / "leaf.json"
        leaf.write_text(json.dumps({"name": "leaf", "inherits": "mid", "layer_height": "0.2"}))

        resolved = orca_cli.resolve_profile_chain(leaf)
        self.assertEqual(resolved["chain"], ["base", "mid", "leaf"])
        self.assertEqual(resolved["effective"]["speed"], 200)
        self.assertEqual(resolved["effective"]["temp"], 200)
        self.assertNotIn("inherits", resolved["effective"])
        self.assertIn("inherits", resolved["bookkeeping_stripped"])

        # Cycle detection
        (self.root / "c1.json").write_text(json.dumps({"inherits": "c2"}))
        (self.root / "c2.json").write_text(json.dumps({"inherits": "c1"}))
        with self.assertRaisesRegex(ValueError, "cyclic profile inheritance"):
            orca_cli.resolve_profile_chain(self.root / "c1.json")

        # Missing parent
        (self.root / "orphan.json").write_text(json.dumps({"inherits": "nonexistent"}))
        with self.assertRaisesRegex(ValueError, "missing inherits parent"):
            orca_cli.resolve_profile_chain(self.root / "orphan.json")

    def test_opc_extract_safe_and_zipslip_rejected(self):
        good = self.root / "good.opc"
        with zipfile.ZipFile(good, "w") as zf:
            zf.writestr("profiles/test.json", '{"ok": true}')
        dest = self.root / "out_good"
        extracted = orca_cli.extract_opc(good, dest)
        self.assertEqual(len(extracted), 1)
        self.assertTrue((dest / "profiles" / "test.json").is_file())

        bad = self.root / "evil.opc"
        with zipfile.ZipFile(bad, "w") as zf:
            zf.writestr("../escape.txt", "boom")
        with self.assertRaises(ValueError):
            orca_cli.extract_opc(bad, self.root / "out_bad")

    def test_cli_info_never_accepted_and_preserve_layout_guard(self):
        dummy = self.root / "dummy.3mf"
        dummy.write_bytes(b"zip")
        fake_help = subprocess.CompletedProcess(["orca"], 0, "--info --arrange --slice --export-3mf --datadir", "")
        fake_run = subprocess.CompletedProcess(["orca"], 0, "mesh info", "")
        with patch.object(orca_cli, "run", side_effect=[fake_help, fake_run]):
            rep = orca_cli.run_cli_operation("orca", dummy, mode="info")
            self.assertFalse(rep["acceptance_sufficient"])
            self.assertIn("--info", rep["notice"])

        with self.assertRaisesRegex(ValueError, "cannot combine"):
            orca_cli.run_cli_operation("orca", dummy, preserve_layout=True, arrange=True)

        no_arrange_help = subprocess.CompletedProcess(["orca"], 0, "--datadir --slice --export-3mf", "")
        with patch.object(orca_cli, "run", return_value=no_arrange_help):
            with self.assertRaisesRegex(ValueError, "--arrange"):
                orca_cli.run_cli_operation("orca", dummy, mode="export", preserve_layout=True)

        no_datadir_help = subprocess.CompletedProcess(["orca"], 0, "--arrange --slice --export-3mf", "")
        with patch.object(orca_cli, "run", return_value=no_datadir_help):
            with self.assertRaisesRegex(ValueError, "--datadir"):
                orca_cli.run_cli_operation("orca", dummy, mode="export", preserve_layout=True)

    def test_extract_opc_no_clobber_and_atomic_preflight(self):
        good = self.root / "good_atomic.opc"
        with zipfile.ZipFile(good, "w") as zf:
            zf.writestr("profiles/test.json", '{"ok": true}')
        existing = self.root / "existing_dir"
        existing.mkdir()
        sentinel = existing / "profiles" / "test.json"
        sentinel.parent.mkdir()
        sentinel.write_text("KEEP_ME", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            orca_cli.extract_opc(good, existing)
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "KEEP_ME")

        mixed = self.root / "mixed_evil.opc"
        with zipfile.ZipFile(mixed, "w") as zf:
            zf.writestr("ok.txt", "legit")
            zf.writestr("../escape.txt", "boom")
        dest_mixed = self.root / "out_mixed"
        with self.assertRaises(ValueError):
            orca_cli.extract_opc(mixed, dest_mixed)
        self.assertFalse(dest_mixed.exists())
        self.assertEqual(list(self.root.glob(".opc-extract-*")), [])

        sym = self.root / "sym.opc"
        with zipfile.ZipFile(sym, "w") as zf:
            zi = zipfile.ZipInfo("link.txt")
            zi.external_attr = 0o120777 << 16
            zf.writestr(zi, "/etc/passwd")
        dest_sym = self.root / "out_sym"
        with self.assertRaisesRegex(ValueError, "symlink"):
            orca_cli.extract_opc(sym, dest_sym)
        self.assertFalse(dest_sym.exists())

    def test_cli_flattens_inherits_profiles_before_invocation(self):
        (self.root / "base_p.json").write_text(json.dumps({"name": "base_p", "layer_height": "0.2", "speed": 100}), encoding="utf-8")
        leaf_p = self.root / "leaf_p.json"
        leaf_p.write_text(json.dumps({"name": "leaf_p", "inherits": "base_p", "speed": 220}), encoding="utf-8")
        (self.root / "base_f.json").write_text(json.dumps({"name": "base_f", "filament_type": ["PLA"], "nozzle_temperature": ["205"]}), encoding="utf-8")
        leaf_f = self.root / "leaf_f.json"
        leaf_f.write_text(json.dumps({"name": "leaf_f", "inherits": "base_f", "nozzle_temperature": ["215"]}), encoding="utf-8")

        dummy = self.root / "input.3mf"
        dummy.write_bytes(b"zip")
        captured: dict = {}

        def fake_run(cmd, timeout, **kwargs):
            if "--help" in cmd:
                return subprocess.CompletedProcess(
                    cmd, 0, "--datadir --info --load-settings --load-filaments --arrange --slice --export-3mf", ""
                )
            captured["cmd"] = list(cmd)
            idx_s = cmd.index("--load-settings") + 1
            idx_f = cmd.index("--load-filaments") + 1
            captured["settings_path"] = cmd[idx_s]
            captured["filament_path"] = cmd[idx_f]
            captured["settings_data"] = json.loads(Path(cmd[idx_s]).read_text(encoding="utf-8"))
            captured["filament_data"] = json.loads(Path(cmd[idx_f]).read_text(encoding="utf-8"))
            return subprocess.CompletedProcess(cmd, 0, "ok", "")

        with patch.object(orca_cli, "run", side_effect=fake_run):
            rep = orca_cli.run_cli_operation(
                "orca", dummy, mode="info",
                settings_files=[leaf_p], filament_files=[leaf_f],
            )
        self.assertNotEqual(captured["settings_path"], str(leaf_p.resolve()))
        self.assertNotEqual(captured["filament_path"], str(leaf_f.resolve()))
        self.assertNotIn("inherits", captured["settings_data"])
        self.assertEqual(captured["settings_data"]["speed"], 220)
        self.assertEqual(captured["settings_data"]["layer_height"], "0.2")
        self.assertNotIn("inherits", captured["filament_data"])
        self.assertEqual(captured["filament_data"]["nozzle_temperature"], ["215"])
        self.assertEqual(rep["resolved_settings_chains"], [["base_p", "leaf_p"]])
        self.assertEqual(rep["resolved_filament_chains"], [["base_f", "leaf_f"]])

    def test_cli_empty_help_contract_and_plate_index_validation(self):
        src = self.root / "one_plate.3mf"
        verts, faces = _cube_mesh(10.0)
        gen.generate_multiplate_3mf(
            {"bed_size": [220, 220, 250], "plates": [{"name": "P1", "objects": [{"name": "A", "x": 10, "y": 10, "parts": [{"name": "p", "vertices": verts, "faces": faces}]}]}]},
            src, structural_only=True,
        )
        # Empty --help refused without contract
        empty_help = subprocess.CompletedProcess(["orca"], 0, "", "")
        with patch.object(orca_cli, "run", return_value=empty_help):
            with self.assertRaisesRegex(ValueError, "no verifiable flags"):
                orca_cli.run_cli_operation("orca", src, mode="info")

        # Empty --help accepted with explicit verified_flag_contract containing --datadir + --info
        with patch.object(orca_cli, "run", side_effect=[empty_help, subprocess.CompletedProcess(["orca"], 0, "ok", "")]):
            rep = orca_cli.run_cli_operation(
                "orca", src, mode="info",
                verified_flag_contract={"version": "2.0.0.0", "verified_flags": ["--datadir", "--info"]},
            )
            self.assertEqual(rep["flag_source"], "verified_contract:2.0.0.0")

        # Missing required flag (--slice, --load-settings)
        partial_help = subprocess.CompletedProcess(["orca"], 0, "--datadir --arrange --export-3mf", "")
        with patch.object(orca_cli, "run", return_value=partial_help):
            with self.assertRaisesRegex(ValueError, "--slice"):
                orca_cli.run_cli_operation("orca", src, mode="slice")

        # Invalid plate_index
        for bad_idx in (-1, True, 3):
            with self.assertRaises(ValueError):
                orca_cli.run_cli_operation("orca", src, mode="slice", plate_index=bad_idx)  # type: ignore[arg-type]

    def test_roundtrip_rejects_rotation_that_preserves_aabb(self):
        verts, faces = _cube_mesh(10.0)

        def build(name, rot):
            obj = {"name": "A", "x": 10, "y": 10, "parts": [{"name": "p", "vertices": verts, "faces": faces}]}
            if rot is not None:
                obj["rotation_deg"] = rot
            path = self.root / name
            gen.generate_multiplate_3mf(
                {"bed_size": [220, 220, 250], "plates": [{"name": "P1", "objects": [obj]}]},
                path, structural_only=True,
            )
            return path

        base = build("rot_base.3mf", None)
        rotated = build("rot_90.3mf", [0, 0, 90])
        same = orca_cli.compare_layout_and_materials(base, build("rot_same.3mf", None))
        self.assertTrue(same["preserved"], same["diffs"])
        rep = orca_cli.compare_layout_and_materials(base, rotated)
        self.assertFalse(rep["preserved"])
        self.assertTrue(any("orientation/scale matrix changed" in d for d in rep["diffs"]), rep["diffs"])

    def test_cli_export_and_slice_verification_before_publish(self):
        src = self.root / "src_plate.3mf"
        verts, faces = _cube_mesh(10.0)
        gen.generate_multiplate_3mf(
            {"bed_size": [220, 220, 250], "plates": [{"name": "P1", "objects": [{"name": "A", "x": 10, "y": 10, "parts": [{"name": "p", "vertices": verts, "faces": faces}]}]}]},
            src, structural_only=True,
        )
        help_ok = "--datadir --info --arrange --slice --export-3mf"

        # 1) Valid export round-trip publishes output
        def fake_export_ok(cmd, timeout, **kwargs):
            if "--help" in cmd:
                return subprocess.CompletedProcess(cmd, 0, help_ok, "")
            out_arg = Path(cmd[cmd.index("--export-3mf") + 1])
            out_arg.write_bytes(src.read_bytes())
            return subprocess.CompletedProcess(cmd, 0, "ok", "")

        dest_ok = self.root / "export_ok.3mf"
        with patch.object(orca_cli, "run", side_effect=fake_export_ok):
            rep_ok = orca_cli.run_cli_operation("orca", src, dest_ok, mode="export", preserve_layout=True)
        self.assertFalse(rep_ok["verification_failed"])
        self.assertTrue(rep_ok["layout_comparison"]["preserved"])
        self.assertTrue(dest_ok.is_file())

        # 2) Drifted export refuses to publish
        shifted = self.root / "shifted.3mf"
        gen.generate_multiplate_3mf(
            {"bed_size": [220, 220, 250], "plates": [{"name": "P1", "objects": [{"name": "A", "x": 50, "y": 10, "parts": [{"name": "p", "vertices": verts, "faces": faces}]}]}]},
            shifted, structural_only=True,
        )

        def fake_export_shifted(cmd, timeout, **kwargs):
            if "--help" in cmd:
                return subprocess.CompletedProcess(cmd, 0, help_ok, "")
            out_arg = Path(cmd[cmd.index("--export-3mf") + 1])
            out_arg.write_bytes(shifted.read_bytes())
            return subprocess.CompletedProcess(cmd, 0, "ok", "")

        dest_bad = self.root / "export_bad.3mf"
        with patch.object(orca_cli, "run", side_effect=fake_export_shifted):
            rep_bad = orca_cli.run_cli_operation("orca", src, dest_bad, mode="export", preserve_layout=True)
        self.assertTrue(rep_bad["verification_failed"])
        self.assertFalse(rep_bad["layout_comparison"]["preserved"])
        self.assertFalse(dest_bad.exists())

        # 3) Slice with wrong plate G-code refuses to publish
        def fake_slice_wrong(cmd, timeout, **kwargs):
            if "--help" in cmd:
                return subprocess.CompletedProcess(cmd, 0, help_ok, "")
            out_arg = Path(cmd[cmd.index("--export-3mf") + 1])
            out_arg.write_bytes(src.read_bytes())
            return subprocess.CompletedProcess(cmd, 0, "ok", "")

        dest_slice_bad = self.root / "slice_bad.3mf"
        with patch.object(orca_cli, "run", side_effect=fake_slice_wrong):
            rep_sbad = orca_cli.run_cli_operation("orca", src, dest_slice_bad, mode="slice", plate_index=1)
        self.assertTrue(rep_sbad["verification_failed"])
        self.assertFalse(dest_slice_bad.exists())

        # 4) Slice returning CLI_NO_SUITABLE_OBJECTS (-50 wrapped POSIX 206) reports exact exit_name
        def fake_slice_fail(cmd, timeout, **kwargs):
            if "--help" in cmd:
                return subprocess.CompletedProcess(cmd, 0, help_ok, "")
            return subprocess.CompletedProcess(cmd, -50, "", "empty plate")

        dest_fail = self.root / "slice_fail.3mf"
        with patch.object(orca_cli, "run", side_effect=fake_slice_fail):
            rep_fail = orca_cli.run_cli_operation("orca", src, dest_fail, mode="slice", plate_index=0)
        self.assertTrue(rep_fail["verification_failed"])
        self.assertEqual(rep_fail["exit_name"], "CLI_NO_SUITABLE_OBJECTS")
        self.assertFalse(dest_fail.exists())

    def test_exit_code_decoding_pinned_utils_hpp(self):
        cases = [
            (0, 0, "CLI_SUCCESS"),
            (-1, -1, "CLI_ENVIRONMENT_ERROR"),
            (-13, -13, "CLI_EXPORT_3MF_ERROR"),
            (-50, -50, "CLI_NO_SUITABLE_OBJECTS"),
            (-52, -52, "CLI_OBJECTS_PARTLY_INSIDE"),
            (-61, -61, "CLI_FILAMENT_NOT_MATCH_BED_TYPE"),
            (-62, -62, "CLI_FILAMENTS_DIFFERENT_TEMP"),
            (-63, -63, "CLI_OBJECT_COLLISION_IN_SEQ_PRINT"),
            (-100, -100, "CLI_SLICING_ERROR"),
            (-101, -101, "CLI_GCODE_PATH_CONFLICTS"),
            (-102, -102, "CLI_GCODE_PATH_IN_UNPRINTABLE_AREA"),
            (206, -50, "CLI_NO_SUITABLE_OBJECTS"),
            (195, -61, "CLI_FILAMENT_NOT_MATCH_BED_TYPE"),
            (156, -100, "CLI_SLICING_ERROR"),
            (155, -101, "CLI_GCODE_PATH_CONFLICTS"),
            (154, -102, "CLI_GCODE_PATH_IN_UNPRINTABLE_AREA"),
            (4294967246, -50, "CLI_NO_SUITABLE_OBJECTS"),
            (42, None, "UNKNOWN_EXIT_CODE"),
        ]
        for raw, canon, name in cases:
            with self.subTest(raw=raw):
                dec = orca_cli.decode_exit_code(raw)
                self.assertEqual(dec["canonical_code"], canon)
                self.assertEqual(dec["exit_name"], name)

    def test_cli_slice_missing_artifact_swapped_plate_and_valid_slice(self):
        src = self.root / "src_slice_cases.3mf"
        verts, faces = _cube_mesh(10.0)
        gen.generate_multiplate_3mf(
            {"bed_size": [220, 220, 250], "plates": [{"name": "P1", "objects": [{"name": "A", "x": 10, "y": 10, "parts": [{"name": "p", "vertices": verts, "faces": faces}]}]}]},
            src, structural_only=True,
        )
        help_ok = "--datadir --info --arrange --slice --export-3mf"

        def _make_sliced(dst: Path, gcode_pid: int, info_pid: int) -> None:
            gcode = "; HEADER_BLOCK_START\n; HEADER_BLOCK_END\n; EXECUTABLE_BLOCK_START\nG1 X1 Y1\n; EXECUTABLE_BLOCK_END\n"
            with zipfile.ZipFile(src, "r") as zin, zipfile.ZipFile(dst, "w") as zout:
                for info in zin.infolist():
                    if info.filename == "Metadata/model_settings.config":
                        from xml.etree import ElementTree as ET
                        root_cfg = ET.fromstring(zin.read(info.filename))
                        plate_el = root_cfg.find("plate")
                        assert plate_el is not None
                        ET.SubElement(plate_el, "metadata", {"key": "gcode_file", "value": f"Metadata/plate_{gcode_pid}.gcode"})
                        zout.writestr(info.filename, ET.tostring(root_cfg, encoding="utf-8", xml_declaration=True))
                    else:
                        zout.writestr(info, zin.read(info.filename))
                zout.writestr(f"Metadata/plate_{gcode_pid}.gcode", gcode)
                zout.writestr(
                    "Metadata/_rels/model_settings.config.rels",
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    f'<Relationship Id="r1" Type="http://schemas.bambulab.com/package/2021/gcode" Target="/Metadata/plate_{gcode_pid}.gcode"/>'
                    '</Relationships>',
                )
                zout.writestr("Metadata/slice_info.config", f'<config><plate><metadata key="index" value="{info_pid}"/></plate></config>')

        # 1) exit 0 but missing output archive
        def fake_missing(cmd, timeout, **kwargs):
            return subprocess.CompletedProcess(cmd, 0, help_ok if "--help" in cmd else "ok", "")

        out_missing = self.root / "slice_missing.3mf"
        with patch.object(orca_cli, "run", side_effect=fake_missing):
            rep_m = orca_cli.run_cli_operation("orca", src, out_missing, mode="slice", plate_index=1)
        self.assertTrue(rep_m["verification_failed"])
        self.assertFalse(out_missing.exists())

        # 2) valid slice publishes output
        def fake_valid(cmd, timeout, **kwargs):
            if "--help" in cmd:
                return subprocess.CompletedProcess(cmd, 0, help_ok, "")
            _make_sliced(Path(cmd[cmd.index("--export-3mf") + 1]), 1, 1)
            return subprocess.CompletedProcess(cmd, 0, "ok", "")

        out_valid = self.root / "slice_valid.3mf"
        with patch.object(orca_cli, "run", side_effect=fake_valid):
            rep_v = orca_cli.run_cli_operation("orca", src, out_valid, mode="slice", plate_index=1)
        self.assertFalse(rep_v["verification_failed"], rep_v)
        self.assertEqual(rep_v["gcode_verification"]["mode"], "single_plate")
        self.assertTrue(out_valid.is_file())

        # 3) swapped plate G-code (plate_2.gcode when plate 1 requested) refused
        def fake_swapped(cmd, timeout, **kwargs):
            if "--help" in cmd:
                return subprocess.CompletedProcess(cmd, 0, help_ok, "")
            _make_sliced(Path(cmd[cmd.index("--export-3mf") + 1]), 2, 2)
            return subprocess.CompletedProcess(cmd, 0, "ok", "")

        out_swapped = self.root / "slice_swapped.3mf"
        with patch.object(orca_cli, "run", side_effect=fake_swapped):
            rep_s = orca_cli.run_cli_operation("orca", src, out_swapped, mode="slice", plate_index=1)
        self.assertTrue(rep_s["verification_failed"])
        self.assertFalse(out_swapped.exists())

        # 4) wrong slice_info index refused
        def fake_bad_info(cmd, timeout, **kwargs):
            if "--help" in cmd:
                return subprocess.CompletedProcess(cmd, 0, help_ok, "")
            _make_sliced(Path(cmd[cmd.index("--export-3mf") + 1]), 1, 2)
            return subprocess.CompletedProcess(cmd, 0, "ok", "")

        out_bad_info = self.root / "slice_bad_info.3mf"
        with patch.object(orca_cli, "run", side_effect=fake_bad_info):
            rep_i = orca_cli.run_cli_operation("orca", src, out_bad_info, mode="slice", plate_index=1)
        self.assertTrue(rep_i["verification_failed"])
        self.assertFalse(out_bad_info.exists())

    def test_hybrid_pipeline_end_to_end_with_manifest_and_immutability(self):
        verts, faces = _cube_mesh(20.0)
        items = [
            {"name": "PLA_A", "vertices": verts, "faces": faces, "height_mm": 20.0, "material_thermal_group": "PLA"},
            {"name": "PLA_B", "vertices": verts, "faces": faces, "height_mm": 20.0, "material_thermal_group": "PLA"},
            {"name": "PETG_C", "vertices": verts, "faces": faces, "height_mm": 20.0, "material_thermal_group": "PETG"},
        ]
        out = self.root / "hybrid.3mf"
        manifest = self.root / "manifest.json"
        res = pipeline.run_hybrid_pipeline(
            items,
            (120.0, 120.0, 200.0),
            out,
            structural_only=True,
            clearance_mm=2.0,
            manifest_path=manifest,
        )
        self.assertTrue(res["valid"], res["validation"]["issues"])
        self.assertTrue(res["artifact_valid"])
        self.assertTrue(res["order_complete"])
        self.assertTrue(res["published"])
        self.assertTrue(res["sources_intact"])
        self.assertEqual(res["metrics"]["plate_count"], 2)  # PLA and PETG separated
        self.assertTrue(out.is_file())
        self.assertTrue(manifest.is_file())
        mdoc = batch_manifest.load(manifest)
        self.assertEqual(sorted(mdoc["items"].keys()), ["plate_1", "plate_2"])
        self.assertEqual(res["unplaced_items"], [])
        self.assertTrue(len(res["compatibility_warnings"]) > 0)

    def test_pipeline_stl_path_input_and_offset_immutability(self):
        import geometry_2d as g2d
        # Write concave L-shape STL with non-zero local XY offset
        l_poly = [(15, 25), (55, 25), (55, 37), (27, 37), (27, 65), (15, 65)]
        tris = g2d.polygon_to_triangles(l_poly)
        lines = ["solid lshape"]
        def emit(a, b, c):
            lines.append("  facet normal 0 0 0")
            lines.append("    outer loop")
            for x, y, z in (a, b, c):
                lines.append(f"      vertex {x} {y} {z}")
            lines.append("    endloop")
            lines.append("  endfacet")
        for a, b, c in tris:
            emit((a[0], a[1], 12.0), (b[0], b[1], 12.0), (c[0], c[1], 12.0))
            emit((a[0], a[1], 0.0), (c[0], c[1], 0.0), (b[0], b[1], 0.0))
        for i in range(len(l_poly)):
            a, b = l_poly[i], l_poly[(i + 1) % len(l_poly)]
            emit((a[0], a[1], 0.0), (b[0], b[1], 0.0), (b[0], b[1], 12.0))
            emit((a[0], a[1], 0.0), (b[0], b[1], 12.0), (a[0], a[1], 12.0))
        lines.append("endsolid lshape")
        stl_path = self.root / "offset_l.stl"
        stl_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        pre_hash = hashlib.sha256(stl_path.read_bytes()).hexdigest()

        items = [
            {
                "name": f"L_{i}",
                "path": str(stl_path),
                "is_concave": True,
                "machine": "M1",
                "bed_type": "textured",
                "material_thermal_group": "PLA",
                "process_profile": "0.20mm",
                "print_sequence": "by layer",
                "allowed_rotations_deg": [0, 90, 180, 270],
            }
            for i in range(2)
        ]
        out = self.root / "stl_path.3mf"
        res = pipeline.run_hybrid_pipeline(
            items, (140.0, 140.0, 200.0), out, structural_only=True, clearance_mm=2.0
        )
        self.assertTrue(res["valid"], res["validation"]["issues"])
        self.assertTrue(res["sources_intact"])
        self.assertEqual(hashlib.sha256(stl_path.read_bytes()).hexdigest(), pre_hash)
        self.assertEqual(res["routing"][0]["compatibility_status"], "explicit_metadata")

    def test_pipeline_sequential_precondition_and_propagation(self):
        verts, faces = _cube_mesh(15.0)
        seq_items = [
            {
                "name": f"Seq_{i}",
                "vertices": verts,
                "faces": faces,
                "height_mm": 15.0,
                "machine": "M1",
                "bed_type": "smooth",
                "material_thermal_group": "PLA",
                "process_profile": "0.20mm",
                "print_sequence": "by object",
            }
            for i in range(2)
        ]
        # Missing gantry params must fail fast upfront
        with self.assertRaisesRegex(ValueError, "sequential 'by object' pipeline requires"):
            pipeline.run_hybrid_pipeline(
                seq_items, (220.0, 220.0, 240.0), self.root / "seq_fail.3mf", structural_only=True
            )

        # Valid gantry params via machine_profile JSON succeed end-to-end
        m_path = self.root / "machine.json"
        p_path = self.root / "process.json"
        f_path = self.root / "filament.json"
        m_path.write_text(json.dumps({
            "type": "machine",
            "printable_area": ["0x0", "220x0", "220x220", "0x220"],
            "printable_height": "240",
            "extruder_clearance_radius": "45",
            "extruder_clearance_height_to_rod": "25",
            "extruder_clearance_height_to_lid": "120",
        }), encoding="utf-8")
        p_path.write_text(json.dumps({"type": "process", "layer_height": "0.2"}), encoding="utf-8")
        f_path.write_text(json.dumps({"type": "filament", "filament_type": ["PLA"]}), encoding="utf-8")
        out_ok = self.root / "seq_ok.3mf"
        res = pipeline.run_hybrid_pipeline(
            seq_items, (220.0, 220.0, 240.0), out_ok,
            machine_profile=m_path, process_profile=p_path, filament_profiles=[f_path],
            clearance_mm=2.0,
        )
        codes = {i["code"] for i in res["validation"]["issues"]}
        self.assertNotIn("SEQUENTIAL_CONSTRAINTS_MISSING", codes)
        self.assertNotIn("SEQUENTIAL_GANTRY_COLLISION", codes)
        self.assertFalse(res["valid"])
        self.assertFalse(res["published"])
        self.assertFalse(out_ok.exists())
        self.assertIn("SEQUENTIAL_ORDER_AND_SWEPT_VOLUME_UNVERIFIED", codes)
        self.assertEqual(res["metrics"]["plate_count"], 1)

    def test_pipeline_production_mode_rejects_missing_metadata(self):
        verts, faces = _cube_mesh(15.0)
        items = [{"name": "NoMeta", "vertices": verts, "faces": faces, "height_mm": 15.0}]
        with self.assertRaisesRegex(ValueError, "missing required explicit FDM metadata"):
            pipeline.run_hybrid_pipeline(
                items, (220.0, 220.0, 240.0), self.root / "prod_nometa.3mf", structural_only=False
            )

    def test_pipeline_rejects_invalid_candidate_and_falls_back_to_baseline(self):
        verts, faces = _cube_mesh(20.0)
        items = [
            {"name": "A", "vertices": verts, "faces": faces, "is_concave": True, "material_thermal_group": "PLA"},
            {"name": "B", "vertices": verts, "faces": faces, "is_concave": True, "material_thermal_group": "PLA"},
        ]
        base_res = pipeline.nester.nest_items(items, (120.0, 120.0, 200.0), strategy="maxrects")
        fake_alt = {**base_res, "strategy": "nfp_polygon", "bbox_utilization": 0.99}
        real_validate = pipeline.validator.validate_3mf
        call_count = {"n": 0}

        def fake_validate(path, **kwargs):
            call_count["n"] += 1
            # Fail the second validation call (the nfp_polygon candidate)
            if call_count["n"] == 2:
                return {"valid": False, "error_count": 1, "issues": [{"code": "GEOM_COLLISION", "severity": "error"}]}
            return real_validate(path, **kwargs)

        out = self.root / "fallback.3mf"
        with patch.object(pipeline.nester, "nest_items", side_effect=[base_res, fake_alt]), \
             patch.object(pipeline.validator, "validate_3mf", side_effect=fake_validate):
            res = pipeline.run_hybrid_pipeline(items, (120.0, 120.0, 200.0), out, structural_only=True)
        self.assertTrue(res["valid"], res["validation"]["issues"])
        self.assertTrue(res["published"])
        self.assertEqual(res["routing"][0]["selected_strategy"], "maxrects")
        self.assertEqual(res["routing"][0]["fallback_reason"], "candidate_failed_independent_validation")
        self.assertEqual(res["routing"][0]["candidates_tried"][1]["rejection_reason"], "failed_independent_validation")

    def test_pipeline_stages_output_and_refuses_unplaced_partial_order(self):
        v_ok, f_ok = _cube_mesh(20.0)
        v_huge, f_huge = _cube_mesh(300.0)
        items = [
            {"name": "Fit", "vertices": v_ok, "faces": f_ok, "material_thermal_group": "PLA"},
            {"name": "TooBig", "vertices": v_huge, "faces": f_huge, "material_thermal_group": "PLA"},
        ]
        out_refused = self.root / "partial_refused.3mf"
        res_refused = pipeline.run_hybrid_pipeline(items, (120.0, 120.0, 200.0), out_refused, structural_only=True)
        self.assertTrue(res_refused["artifact_valid"])
        self.assertFalse(res_refused["order_complete"])
        self.assertFalse(res_refused["valid"])
        self.assertFalse(res_refused["published"])
        self.assertFalse(out_refused.exists())
        self.assertEqual(res_refused["unplaced_items"], ["TooBig"])

        out_allowed = self.root / "partial_allowed.3mf"
        res_allowed = pipeline.run_hybrid_pipeline(
            items, (120.0, 120.0, 200.0), out_allowed,
            structural_only=True, allow_partial_order=True,
        )
        self.assertTrue(res_allowed["artifact_valid"])
        self.assertFalse(res_allowed["order_complete"])
        self.assertTrue(res_allowed["valid"])
        self.assertTrue(res_allowed["published"])
        self.assertTrue(out_allowed.is_file())

    def test_pipeline_preserves_3d_input_rotation_xy_in_generated_3mf(self):
        import inspect_3mf
        # Tall 10x10x60 box laid flat via rotation_deg=[0, 90, 0] -> height must be 10.0 on bed_h=30.0
        verts = [
            (0, 0, 0), (10, 0, 0), (10, 10, 0), (0, 10, 0),
            (0, 0, 60), (10, 0, 60), (10, 10, 60), (0, 10, 60),
        ]
        faces = [
            (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7),
            (0, 1, 5), (0, 5, 4), (2, 3, 7), (2, 7, 6),
            (0, 4, 7), (0, 7, 3), (1, 2, 6), (1, 6, 5),
        ]
        out = self.root / "rot3d.3mf"
        res = pipeline.run_hybrid_pipeline(
            [{"name": "FlatRod", "vertices": verts, "faces": faces, "rotation_deg": [0, 90, 0], "material_thermal_group": "PLA"}],
            (120.0, 120.0, 30.0),
            out,
            structural_only=True,
        )
        self.assertTrue(res["valid"], res["validation"]["issues"])
        report = inspect_3mf.inspect(out, detailed=True)
        wb = report["items"][0]["world_bounds"]
        self.assertAlmostEqual(wb[1][2] - wb[0][2], 10.0, places=4)

    def test_pipeline_nester_chosen_3d_rotation_end_to_end(self):
        import inspect_3mf
        verts = [
            (0, 0, 0), (10, 0, 0), (10, 10, 0), (0, 10, 0),
            (0, 0, 60), (10, 0, 60), (10, 10, 60), (0, 10, 60),
        ]
        faces = [
            (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7),
            (0, 1, 5), (0, 5, 4), (2, 3, 7), (2, 7, 6),
            (0, 4, 7), (0, 7, 3), (1, 2, 6), (1, 6, 5),
        ]
        # 60 mm tall rod on a 30 mm tall bed fits only after the solver picks the Y 90 candidate.
        for base_rot in (None, [0, 0, 90]):
            item = {
                "name": "Rod", "vertices": verts, "faces": faces, "material_thermal_group": "PLA",
                "allowed_rotations_deg": [[0, 0, 0], [0, 90, 0]],
            }
            if base_rot is not None:
                item["rotation_deg"] = base_rot
            out = self.root / f"nest_rot_{'base' if base_rot else 'none'}.3mf"
            res = pipeline.run_hybrid_pipeline([item], (120.0, 120.0, 30.0), out, structural_only=True)
            self.assertTrue(res["valid"], res["validation"]["issues"])
            report = inspect_3mf.inspect(out, detailed=True)
            lo, hi = report["items"][0]["world_bounds"]
            self.assertAlmostEqual(hi[2] - lo[2], 10.0, places=3)
            self.assertAlmostEqual(lo[2], 0.0, places=3)
            self.assertAlmostEqual(max(hi[0] - lo[0], hi[1] - lo[1]), 60.0, places=3)
            self.assertLessEqual(hi[0], 120.0 + 1e-6)
            self.assertLessEqual(hi[1], 120.0 + 1e-6)
            self.assertGreaterEqual(min(lo[0], lo[1]), -1e-6)

    def test_pipeline_per_plate_slicing_failure_gate_and_resumable_checkpoint(self):
        def _write_fake_sliced_3mf(path: Path, pid: int) -> None:
            gcode = (
                "; HEADER_BLOCK_START\n; HEADER_BLOCK_END\n"
                "; EXECUTABLE_BLOCK_START\nG1 X1 Y1\n; EXECUTABLE_BLOCK_END\n"
            )
            cfg = (
                f'<config><plate><metadata key="plater_id" value="{pid}"/>'
                f'<metadata key="gcode_file" value="Metadata/plate_{pid}.gcode"/></plate></config>'
            )
            rels = (
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                f'<Relationship Id="r1" Type="http://schemas.bambulab.com/package/2021/gcode" Target="/Metadata/plate_{pid}.gcode"/>'
                '</Relationships>'
            )
            si = f'<config><plate><metadata key="index" value="{pid}"/></plate></config>'
            with zipfile.ZipFile(path, "w") as zf:
                zf.writestr(f"Metadata/plate_{pid}.gcode", gcode)
                zf.writestr("Metadata/model_settings.config", cfg)
                zf.writestr("Metadata/_rels/model_settings.config.rels", rels)
                zf.writestr("Metadata/slice_info.config", si)

        verts, faces = _cube_mesh(20.0)
        items = [
            {"name": "PLA_1", "vertices": verts, "faces": faces, "material_thermal_group": "PLA"},
            {"name": "PETG_1", "vertices": verts, "faces": faces, "material_thermal_group": "PETG"},
        ]
        manifest = self.root / "resumable_manifest.json"
        slice_dir = self.root / "slices"
        out1 = self.root / "batch_run1.3mf"
        out2 = self.root / "batch_run2.3mf"
        called_plates_run1: list[int] = []
        called_plates_run2: list[int] = []

        def worker_run1(binary, inp, outp, **kwargs):
            pid = kwargs["plate_index"]
            called_plates_run1.append(pid)
            if pid == 1:
                _write_fake_sliced_3mf(Path(outp), 1)
                return {"returncode": 0, "exit_name": "CLI_SUCCESS", "verification_failed": False}
            return {"returncode": -50, "exit_name": "CLI_NO_SUITABLE_OBJECTS", "verification_failed": True, "error": "plate 2 failed"}

        with patch.object(orca_cli, "run_cli_operation", side_effect=worker_run1):
            res1 = pipeline.run_hybrid_pipeline(
                items, (120.0, 120.0, 200.0), out1,
                structural_only=True, slice_binary="orca",
                slice_output_dir=slice_dir, manifest_path=manifest,
            )
        self.assertEqual(called_plates_run1, [1, 2])
        self.assertFalse(res1["valid"])
        self.assertFalse(res1["slicing_valid"])
        self.assertTrue(res1["slicing"][0]["ok"])
        self.assertFalse(res1["slicing"][1]["ok"])
        mdoc1 = batch_manifest.load(manifest)
        self.assertEqual(mdoc1["items"]["plate_1"]["checks"]["slice"]["state"], "pass")
        self.assertEqual(mdoc1["items"]["plate_2"]["checks"]["slice"]["state"], "fail")
        self.assertTrue(Path(mdoc1["items"]["plate_1"]["outputs"]["sliced_3mf"]).is_file())

        def worker_run2(binary, inp, outp, **kwargs):
            pid = kwargs["plate_index"]
            called_plates_run2.append(pid)
            _write_fake_sliced_3mf(Path(outp), pid)
            return {"returncode": 0, "exit_name": "CLI_SUCCESS", "verification_failed": False}

        with patch.object(orca_cli, "run_cli_operation", side_effect=worker_run2):
            res2 = pipeline.run_hybrid_pipeline(
                items, (120.0, 120.0, 200.0), out2,
                structural_only=True, slice_binary="orca",
                slice_output_dir=slice_dir, manifest_path=manifest,
            )
        # Plate 1 resumed from checkpoint; ONLY plate 2 invoked worker!
        self.assertEqual(called_plates_run2, [2])
        self.assertTrue(res2["valid"])
        self.assertTrue(res2["slicing_valid"])
        self.assertTrue(res2["slicing"][0]["resumed_from_checkpoint"])
        self.assertFalse(res2["slicing"][1]["resumed_from_checkpoint"])
        mdoc2 = batch_manifest.load(manifest)
        self.assertEqual(mdoc2["items"]["plate_1"]["checks"]["slice"]["state"], "pass")
        self.assertEqual(mdoc2["items"]["plate_2"]["checks"]["slice"]["state"], "pass")

        # Changing the slicing tool/config invalidates the plate checkpoint even with identical items.
        called_run3: list[int] = []

        def worker_run3(binary, inp, outp, **kwargs):
            pid = kwargs["plate_index"]
            called_run3.append(pid)
            _write_fake_sliced_3mf(Path(outp), pid)
            return {"returncode": 0, "exit_name": "CLI_SUCCESS", "verification_failed": False}

        out3 = self.root / "batch_run3.3mf"
        with patch.object(orca_cli, "run_cli_operation", side_effect=worker_run3):
            res3 = pipeline.run_hybrid_pipeline(
                items, (120.0, 120.0, 200.0), out3,
                structural_only=True, slice_binary="orca-other-version",
                slice_output_dir=slice_dir, manifest_path=manifest,
            )
        self.assertEqual(called_run3, [1, 2])
        self.assertTrue(res3["valid"])
        self.assertFalse(any(r["resumed_from_checkpoint"] for r in res3["slicing"]))

    def test_archive_content_hash_ignores_timestamps_but_detects_changes(self):
        def make(path, payload, ts):
            with zipfile.ZipFile(path, "w") as zf:
                zi = zipfile.ZipInfo("Metadata/project_settings.config", date_time=ts)
                zf.writestr(zi, payload)

        a, b, c = self.root / "a.3mf", self.root / "b.3mf", self.root / "c.3mf"
        make(a, b'{"nozzle": 0.4}', (2020, 1, 1, 0, 0, 0))
        make(b, b'{"nozzle": 0.4}', (2024, 6, 6, 6, 6, 6))
        make(c, b'{"nozzle": 0.6}', (2020, 1, 1, 0, 0, 0))
        self.assertEqual(pipeline._archive_content_sha256(a), pipeline._archive_content_sha256(b))
        self.assertNotEqual(pipeline._archive_content_sha256(a), pipeline._archive_content_sha256(c))

    def test_pipeline_never_promotes_invalid_candidate_with_fewer_errors(self):
        verts, faces = _cube_mesh(20.0)
        items = [{"name": "A", "vertices": verts, "faces": faces, "material_thermal_group": "PLA"}]
        calls = []

        def fake_validate(nest_result, *a, **k):
            calls.append(nest_result["strategy"])
            if nest_result["strategy"] == "maxrects":
                return {"valid": False, "error_count": 2}
            return {"valid": False, "error_count": 1}

        def fake_objective(res):
            return (0, 0, 0.0) if res["strategy"] != "maxrects" else (1, 0, 0.0)

        out = self.root / "no_promote.3mf"
        with patch.object(pipeline, "_validate_nesting_candidate", side_effect=fake_validate), \
                patch.object(pipeline, "_objective_tuple", side_effect=fake_objective):
            res = pipeline.run_hybrid_pipeline(
                items, (120.0, 120.0, 200.0), out, structural_only=True, allow_irregular_routing=True,
            )
        self.assertGreater(len(calls), 1, "an alternative candidate must have been evaluated")
        route = res["routing"][0]
        self.assertEqual(route["selected_strategy"], "maxrects")
        alts = [c for c in route["candidates_tried"] if c["strategy"] != "maxrects"]
        self.assertTrue(alts)
        self.assertTrue(all(c["accepted"] is False for c in alts))
        self.assertTrue(any(c.get("rejection_reason") == "failed_independent_validation" for c in alts))

    def test_pipeline_budget_exhausted_is_fail_closed_before_new_baselines(self):
        verts, faces = _cube_mesh(20.0)
        items = [
            {"name": "PLA_1", "vertices": verts, "faces": faces, "material_thermal_group": "PLA"},
            {"name": "PETG_1", "vertices": verts, "faces": faces, "material_thermal_group": "PETG"},
        ]
        real_nest = pipeline.nester.nest_items
        nest_calls = []

        def slow_nest(*args, **kwargs):
            nest_calls.append(kwargs.get("strategy"))
            import time as _t
            _t.sleep(0.12)
            return real_nest(*args, **kwargs)

        out = self.root / "budget.3mf"
        with patch.object(pipeline.nester, "nest_items", side_effect=slow_nest):
            res = pipeline.run_hybrid_pipeline(
                items, (120.0, 120.0, 200.0), out, structural_only=True, time_budget_s=0.05,
            )
        self.assertEqual(len(nest_calls), 1)
        self.assertTrue(res["metrics"]["nesting_budget_exceeded"])
        self.assertEqual(len(res["unplaced_items"]), 1)
        self.assertFalse(res["order_complete"])
        self.assertFalse(res["valid"])
        self.assertFalse(res["published"])
        reasons = [r["fallback_reason"] for r in res["routing"]]
        self.assertIn("global_time_budget_exhausted_before_baseline", reasons)


if __name__ == "__main__":
    unittest.main()
