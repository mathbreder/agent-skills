"""Unit tests for native_3mf_generator.py."""
import json
import math
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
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


if __name__ == "__main__":
    unittest.main()
