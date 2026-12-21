"""Unit tests for native_3mf_generator.py."""
import json
import math
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import common
import inspect_3mf
import native_3mf_generator as gen
import native_layout


def _cube_part(size_x=10.0, size_y=10.0, size_z=10.0, name="cube", extruder=1, z0=0.0):
    verts = [
        (0.0, 0.0, z0), (size_x, 0.0, z0), (size_x, size_y, z0), (0.0, size_y, z0),
        (0.0, 0.0, z0 + size_z), (size_x, 0.0, z0 + size_z), (size_x, size_y, z0 + size_z), (0.0, size_y, z0 + size_z),
    ]
    faces = [
        (0, 2, 1), (0, 3, 2),
        (4, 5, 6), (4, 6, 7),
        (0, 1, 5), (0, 5, 4),
        (2, 3, 7), (2, 7, 6),
        (0, 4, 7), (0, 7, 3),
        (1, 2, 6), (1, 6, 5),
    ]
    return {"name": name, "vertices": verts, "faces": faces, "extruder": extruder}


class Native3MFGeneratorTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory(prefix="native-gen-")
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)

    def test_multiplate_1_2_4_5_and_inspect_roundtrip(self):
        for n in (1, 2, 4, 5):
            with self.subTest(plates=n):
                out = self.root / f"p{n}.3mf"
                spec = {
                    "bed_size": [220, 220, 250],
                    "plates": [
                        {
                            "name": f"Plate {i+1}",
                            "objects": [
                                {"name": f"Obj-{i+1}", "x": 20.0, "y": 20.0, "parts": [_cube_part(name=f"Part-{i+1}", extruder=(i % 2) + 1)]}
                            ],
                        }
                        for i in range(n)
                    ],
                }
                result = gen.generate_multiplate_3mf(spec, out, structural_only=True)
                self.assertTrue(result["structural_only_not_print_ready"])
                self.assertEqual(result["plate_count"], n)
                self.assertEqual(result["object_count"], n)

                report = inspect_3mf.inspect(out, detailed=True)
                self.assertEqual(len(report["plates_metadata"]), n)
                self.assertEqual(len(report["items"]), n)
                desc = native_layout.describe(report)
                self.assertEqual(len(desc["plates"]), n)

    def test_rotation_and_scale_applied_before_seating(self):
        out = self.root / "rot_scale.3mf"
        # Tall thin box starting at z0=5.0 -> after 90 deg Y rotation and 2x scale, min Z must be 0.0
        spec = {
            "bed_size": [220, 200, 250],
            "plates": [{
                "name": "Rotated",
                "objects": [{
                    "name": "TallBox",
                    "x": 50.0, "y": 50.0,
                    "rotation_deg": [0, 90, 0],
                    "scale": [2.0, 1.0, 1.0],
                    "parts": [_cube_part(10.0, 20.0, 30.0, z0=5.0)],
                }],
            }],
        }
        gen.generate_multiplate_3mf(spec, out, structural_only=True)
        report = inspect_3mf.inspect(out, detailed=True)
        wb = report["items"][0]["world_bounds"]
        self.assertAlmostEqual(wb[0][2], 0.0, places=5)
        self.assertAlmostEqual(wb[1][2], 20.0, places=5)  # 10 * scale_x(2) rotated onto Z

    def test_xml_special_chars_and_multipart_multimaterial(self):
        out = self.root / "special.3mf"
        spec = {
            "bed_size": [256, 256, 256],
            "plates": [{
                "name": 'Plate <A> & "B"',
                "objects": [{
                    "name": "Widget & <Cap>",
                    "x": 30.0, "y": 40.0,
                    "extruder": 1,
                    "parts": [
                        _cube_part(10, 10, 5, name="Base <1>", extruder=1),
                        _cube_part(5, 5, 5, name='Top "2" & \'3\'', extruder=2, z0=5.0),
                    ],
                }],
            }],
        }
        gen.generate_multiplate_3mf(spec, out, structural_only=True)
        report = inspect_3mf.inspect(out, detailed=True)
        self.assertEqual(report["plates_metadata"][0]["name"], 'Plate <A> & "B"')
        desc = native_layout.describe(report)
        obj = desc["plates"][0]["instances"][0]
        self.assertEqual(obj["name"], "Widget & <Cap>")
        self.assertEqual([p["extruder"] for p in obj["parts"]], ["1", "2"])

    def test_resolved_json_and_inherits_rejection(self):
        m = self.root / "machine.json"
        p = self.root / "process.json"
        f = self.root / "filament.json"
        m.write_text(json.dumps({"type": "machine", "printable_area": ["0x0", "220x0", "220x220", "0x220"], "printable_height": "250"}))
        p.write_text(json.dumps({"type": "process", "layer_height": "0.2"}))
        f.write_text(json.dumps({"type": "filament", "filament_type": ["PLA"]}))
        out = self.root / "resolved.3mf"
        spec = {"bed_size": [220, 220, 250], "plates": [{"name": "P1", "objects": [{"name": "A", "x": 10, "y": 10, "parts": [_cube_part()]}]}]}
        res = gen.generate_multiplate_3mf(spec, out, machine_profile=m, process_profile=p, filament_profiles=[f])
        self.assertEqual(res["profile_mode"], "resolved_json")
        self.assertFalse(res["structural_only_not_print_ready"])
        with zipfile.ZipFile(out) as archive:
            cfg = json.loads(archive.read("Metadata/project_settings.config").decode("utf-8"))
        self.assertEqual(cfg["filament_type"], ["PLA"])
        self.assertEqual(cfg["extruder_count"], 1)

        # Reject unresolved inherits
        p.write_text(json.dumps({"type": "process", "inherits": "parent_preset"}))
        with self.assertRaisesRegex(ValueError, "unresolved 'inherits'"):
            gen.generate_multiplate_3mf(spec, self.root / "bad.3mf", machine_profile=m, process_profile=p, filament_profiles=[f])

    def test_donor_3mf_profile_and_no_clobber(self):
        donor = self.root / "donor.3mf"
        spec = {"bed_size": [220, 220, 250], "plates": [{"name": "P1", "objects": [{"name": "A", "x": 10, "y": 10, "parts": [_cube_part()]}]}]}
        gen.generate_multiplate_3mf(spec, donor, structural_only=True)
        with self.assertRaises(ValueError):
            gen.generate_multiplate_3mf(spec, donor, structural_only=True)
        out = self.root / "from_donor.3mf"
        res = gen.generate_multiplate_3mf(spec, out, donor_3mf=donor)
        self.assertEqual(res["profile_mode"], "donor_3mf")

    def test_rejects_invalid_params_empty_plates_and_singular_scale(self):
        base_spec = {"bed_size": [220, 220, 250], "plates": [{"name": "P1", "objects": [{"name": "A", "x": 10, "y": 10, "parts": [_cube_part()]}]}]}
        # No profile source selected
        with self.assertRaises(ValueError):
            gen.generate_multiplate_3mf(base_spec, self.root / "np.3mf")
        # Empty plate rejected by default
        with self.assertRaisesRegex(ValueError, "empty"):
            gen.generate_multiplate_3mf(
                {"bed_size": [220, 220, 250], "plates": [{"name": "Empty", "objects": []}]},
                self.root / "e.3mf", structural_only=True,
            )
        # Nonfinite / zero scale
        bad_scale = json.loads(json.dumps(base_spec))
        bad_scale["plates"][0]["objects"][0]["scale"] = [1.0, 0.0, 1.0]
        with self.assertRaises(ValueError):
            gen.generate_multiplate_3mf(bad_scale, self.root / "s.3mf", structural_only=True)
        # Negative extruder
        bad_ext = json.loads(json.dumps(base_spec))
        bad_ext["plates"][0]["objects"][0]["parts"][0]["extruder"] = 0
        with self.assertRaises(ValueError):
            gen.generate_multiplate_3mf(bad_ext, self.root / "ext.3mf", structural_only=True)

    def test_multifilament_settings_persisted_and_validated(self):
        m = self.root / "machine.json"
        p = self.root / "process.json"
        f1 = self.root / "pla.json"
        f2 = self.root / "petg.json"
        m.write_text(json.dumps({
            "type": "machine",
            "name": "Test Printer",
            "printable_area": ["0x0", "220x0", "220x220", "0x220"],
            "printable_height": "250",
        }), encoding="utf-8")
        p.write_text(json.dumps({
            "type": "process",
            "name": "0.20mm Standard",
            "layer_height": "0.2",
        }), encoding="utf-8")
        f1.write_text(json.dumps({
            "type": "filament",
            "name": "PLA Slot 1",
            "filament_type": ["PLA"],
            "nozzle_temperature": ["200"],
            "filament_colour": ["#FF0000"],
            "slot1_only_flag": "1",
        }), encoding="utf-8")
        f2.write_text(json.dumps({
            "type": "filament",
            "name": "PETG Slot 2",
            "filament_type": ["PETG"],
            "nozzle_temperature": ["240"],
            "filament_colour": ["#00FF00"],
        }), encoding="utf-8")

        out = self.root / "multi_fil.3mf"
        spec = {
            "bed_size": [220, 220, 250],
            "plates": [{
                "name": "P1",
                "objects": [{
                    "name": "Dual",
                    "x": 20.0, "y": 20.0,
                    "extruder": 1,
                    "parts": [
                        _cube_part(10, 10, 5, name="Base", extruder=1),
                        _cube_part(5, 5, 5, name="Top", extruder=2, z0=5.0),
                    ],
                }],
            }],
        }
        res = gen.generate_multiplate_3mf(
            spec, out, machine_profile=m, process_profile=p, filament_profiles=[f1, f2]
        )
        self.assertEqual(res["profile_mode"], "resolved_json")
        with zipfile.ZipFile(out) as archive:
            cfg = json.loads(archive.read("Metadata/project_settings.config").decode("utf-8"))
        self.assertEqual(cfg["filament_type"], ["PLA", "PETG"])
        self.assertEqual(cfg["nozzle_temperature"], ["200", "240"])
        self.assertEqual(cfg["filament_colour"], ["#FF0000", "#00FF00"])
        self.assertEqual(cfg["filament_settings_id"], ["PLA Slot 1", "PETG Slot 2"])
        self.assertEqual(cfg["extruder_count"], 2)
        self.assertEqual(cfg["slot1_only_flag"], ["1", ""])

        # Extruder 3 referenced with only 2 filament profiles must fail
        spec_ext3 = json.loads(json.dumps(spec))
        spec_ext3["plates"][0]["objects"][0]["parts"][1]["extruder"] = 3
        with self.assertRaisesRegex(ValueError, "extruder 3.*2 filament"):
            gen.generate_multiplate_3mf(
                spec_ext3, self.root / "bad_ext3.3mf",
                machine_profile=m, process_profile=p, filament_profiles=[f1, f2],
            )

        # Wrong profile type must fail
        bad_fil = self.root / "bad_fil.json"
        bad_fil.write_text(json.dumps({"type": "process", "filament_type": ["PLA"]}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "unexpected type"):
            gen.generate_multiplate_3mf(
                spec, self.root / "bad_type.3mf",
                machine_profile=m, process_profile=p, filament_profiles=[f1, bad_fil],
            )

    def test_group_key_reuse_and_collision_rejection(self):
        out = self.root / "grouped.3mf"
        spec = {
            "bed_size": [220, 220, 250],
            "plates": [
                {
                    "name": "P1",
                    "objects": [{
                        "name": "SharedCube",
                        "group_key": "k1",
                        "x": 20.0, "y": 20.0,
                        "parts": [_cube_part(10, 10, 10, name="cube", extruder=1)],
                    }],
                },
                {
                    "name": "P2",
                    "objects": [{
                        "name": "SharedCube",
                        "group_key": "k1",
                        "x": 50.0, "y": 50.0,
                        "parts": [_cube_part(10, 10, 10, name="cube", extruder=1)],
                    }],
                },
            ],
        }
        res = gen.generate_multiplate_3mf(spec, out, structural_only=True)
        self.assertEqual(res["unique_resource_count"], 1)
        self.assertEqual(res["object_count"], 2)
        with zipfile.ZipFile(out) as archive:
            cfg = ET.fromstring(archive.read("Metadata/model_settings.config"))
        inst_ids = [
            meta.attrib["value"]
            for mi in cfg.findall(".//model_instance")
            for meta in mi.findall("metadata")
            if meta.attrib.get("key") == "instance_id"
        ]
        self.assertEqual(inst_ids, ["0", "1"])

        cases = [
            ("mesh", lambda o: o["parts"].__setitem__(0, _cube_part(12, 10, 10, name="cube", extruder=1))),
            ("extruder", lambda o: o["parts"][0].__setitem__("extruder", 2)),
            ("subtype", lambda o: o["parts"][0].__setitem__("subtype", "modifier_part")),
            ("name", lambda o: o.__setitem__("name", "DifferentName")),
        ]
        for label, mutate in cases:
            with self.subTest(conflict=label):
                bad = json.loads(json.dumps(spec))
                mutate(bad["plates"][1]["objects"][0])
                with self.assertRaisesRegex(ValueError, "conflicting group_key"):
                    gen.generate_multiplate_3mf(bad, self.root / f"conflict_{label}.3mf", structural_only=True)

    def test_negative_z_offset_rejected_and_positive_accepted(self):
        base_spec = {
            "bed_size": [220, 220, 250],
            "plates": [{
                "name": "P1",
                "objects": [{
                    "name": "A", "x": 10.0, "y": 10.0,
                    "z_offset": -0.5,
                    "parts": [_cube_part()],
                }],
            }],
        }
        with self.assertRaisesRegex(ValueError, "non-negative"):
            gen.generate_multiplate_3mf(base_spec, self.root / "neg_z.3mf", structural_only=True)
        with self.assertRaisesRegex(ValueError, "non-negative"):
            gen._build_transform_before_seating(((0.0, 0.0, 0.0), (10.0, 10.0, 10.0)), (0.0, 0.0), (0.0, 0.0, 0.0), z_offset=-1.0)

        pos_spec = json.loads(json.dumps(base_spec))
        pos_spec["plates"][0]["objects"][0]["z_offset"] = 2.5
        out = self.root / "pos_z.3mf"
        gen.generate_multiplate_3mf(pos_spec, out, structural_only=True)
        report = inspect_3mf.inspect(out, detailed=True)
        self.assertAlmostEqual(report["items"][0]["world_bounds"][0][2], 2.5, places=5)

    def test_atomic_publish_concurrent_no_clobber(self):
        dest = self.root / "race.bin"
        n_threads = 6
        sources = []
        payloads = set()
        for i in range(n_threads):
            src = self.root / f"src_{i}.bin"
            data = (f"PAYLOAD-{i}-" * 2048).encode("utf-8")
            src.write_bytes(data)
            sources.append(src)
            payloads.add(data)

        barrier = threading.Barrier(n_threads)
        results = []
        lock = threading.Lock()

        def worker(src):
            barrier.wait()
            try:
                common.publish(src, dest)
                outcome = "ok"
            except FileExistsError:
                outcome = "exists"
            with lock:
                results.append(outcome)

        threads = [threading.Thread(target=worker, args=(s,)) for s in sources]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(results.count("ok"), 1)
        self.assertEqual(results.count("exists"), n_threads - 1)
        self.assertIn(dest.read_bytes(), payloads)
        self.assertEqual(list(self.root.glob(".publish-*.tmp")), [])

    def test_generate_multiplate_concurrent_race_no_clobber(self):
        dest = self.root / "race.3mf"
        spec = {
            "bed_size": [220, 220, 250],
            "plates": [{
                "name": "P1",
                "objects": [{"name": "A", "x": 10.0, "y": 10.0, "parts": [_cube_part()]}],
            }],
        }
        n_threads = 4
        barrier = threading.Barrier(n_threads)
        outcomes = []
        lock = threading.Lock()

        def worker():
            barrier.wait()
            try:
                gen.generate_multiplate_3mf(spec, dest, structural_only=True)
                outcome = "ok"
            except (FileExistsError, ValueError):
                outcome = "refused"
            with lock:
                outcomes.append(outcome)

        threads = [threading.Thread(target=worker) for _ in range(n_threads)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(outcomes.count("ok"), 1)
        self.assertEqual(outcomes.count("refused"), n_threads - 1)
        report = inspect_3mf.inspect(dest, detailed=True)
        self.assertEqual(len(report["items"]), 1)
        self.assertEqual(list(self.root.glob(".publish-*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
