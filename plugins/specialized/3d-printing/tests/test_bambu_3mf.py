import json
import sys
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bambu_3mf as bambu
import build_3mf
import slicer_export
from test_printing import stl_bytes


class BambuTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="bambu perfil ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.machine = self.write("machine.json", {"type": "machine"})
        self.filament = self.write("filament.json", {"type": "filament"})
        self.process = self.write("process.json", {
            "type": "process", "layer_height": "0.20", "wall_loops": "3",
            "sparse_infill_density": "15%", "sparse_infill_pattern": "gyroid",
            "ironing_type": "no ironing", "custom_gcode": "unchanged",
        })

    def write(self, filename, data):
        path = self.root / filename
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_preset_and_override(self):
        original = self.process.read_bytes()
        profile, changes = bambu.prepare(self.process, "fine", {"wall_loops": 4})
        self.assertEqual(profile["layer_height"], "0.12")
        self.assertEqual(changes["wall_loops"], "4")
        self.assertEqual(profile["custom_gcode"], "unchanged")
        self.assertEqual(self.process.read_bytes(), original)

    def test_no_implicit_preset(self):
        profile, changes = bambu.prepare(self.process)
        self.assertEqual(changes, {})
        self.assertEqual(profile["sparse_infill_density"], "15%")

    def test_reject_unsafe_unknown_and_invalid(self):
        for override in ({"custom_gcode": "changed"}, {"wall_loops": 0},
                         {"layer_height": "nan"}, {"sparse_infill_density": "101%"},
                         {"sparse_infill_density": "100%"}, {"ironing_speed": "20"}):
            with self.subTest(override=override), self.assertRaises(ValueError):
                bambu.prepare(self.process, overrides=override)

    def test_reject_inherited(self):
        profile = self.write("inherited.json", {"type": "process", "inherits": "Parent"})
        with self.assertRaisesRegex(ValueError, "fully resolved"):
            bambu.prepare(profile)

    def test_duplicate_override(self):
        with self.assertRaises(ValueError):
            bambu.parse_overrides(["wall_loops=2", "wall_loops=3"])

    def test_output_verification(self):
        target = self.root / "test.3mf"
        with zipfile.ZipFile(target, "w") as z:
            z.writestr("Metadata/project_settings.config", json.dumps({"layer_height": "0.2", "print_sequence": "by layer"}))
        report = {"plates_metadata": [{"name": "Front", "print_sequence": "by layer"}]}
        bambu.verify_project(target, report, {"layer_height": "0.20"}, ["Front"], "by layer")
        with self.assertRaisesRegex(ValueError, "preserve"):
            bambu.verify_project(target, report, {"layer_height": "0.12"})
        with self.assertRaisesRegex(ValueError, "names"):
            bambu.verify_project(target, report, {}, ["Back"])
        with self.assertRaisesRegex(ValueError, "sequence"):
            bambu.verify_project(target, report, {}, sequence="by object")

    def test_native_adapter_receives_prepared_settings(self):
        def fake(binary, inputs, output, **kwargs):
            self.assertTrue(kwargs["ensure_on_bed"])
            self.assertTrue(kwargs["orient"])
            self.assertEqual(bambu.read_json(kwargs["settings"][1])["wall_loops"], "4")
            self.assertTrue(callable(kwargs["verify"]))
            return {"ok": True}
        with patch.object(bambu, "export", side_effect=fake):
            result = bambu.make_project(["mesh.stl"], self.root/"out.3mf",
                                        binary="fake", machine=self.machine, process=self.process,
                                        filaments=[self.filament], expected_plates=1, expected_objects=1,
                                        preset="solid", orient=True)
        self.assertEqual(result, {"ok": True})

    def test_sliced_expectation_forwarded_to_shared_adapter(self):
        with patch.object(bambu, "detect", return_value="fake"), patch.object(
                bambu, "export", return_value={}) as export:
            self.assertEqual(bambu.main(["export", "mesh.stl", "--output", str(self.root/"out.3mf"),
                                        "--machine", str(self.machine), "--process", str(self.process),
                                        "--filament", str(self.filament), "--slice",
                                        "--expected-plates", "2", "--expected-objects", "2",
                                        "--expected-printable-plate", "1:1",
                                        "--expected-printable-plate", "2:1"]), 0)
        self.assertEqual(export.call_args.kwargs["expected_printable_plates"], {"1": 1, "2": 1})
        self.assertTrue(export.call_args.kwargs["slice_all"])

    def test_explicit_sequential_slice_rejected(self):
        with self.assertRaisesRegex(ValueError, "clearance"):
            bambu.make_project(["mesh.stl"], self.root/"out.3mf",
                               binary="fake", machine=self.machine, process=self.process,
                               filaments=[self.filament], expected_plates=1, expected_objects=1,
                               sequence="by object", slice_all=True)

    def test_native_verification_before_publish(self):
        mesh = self.root / "mesh.stl"
        mesh.write_bytes(stl_bytes())
        core = self.root / "core.3mf"
        build_3mf.build([mesh], core, [20,20,20])
        destination = self.root / "native.3mf"

        def fake(command, timeout, **kwargs):
            if "--help" in command:
                return subprocess.CompletedProcess(command, 0, "--load-settings --load-filaments --ensure-on-bed --export-3mf", "")
            target = Path(command[command.index("--export-3mf")+1])
            with zipfile.ZipFile(core) as source, zipfile.ZipFile(target, "w") as dest:
                for member in source.namelist():
                    dest.writestr(member, source.read(member))
                dest.writestr("Metadata/project_settings.config", json.dumps({"layer_height": "0.20"}))
                dest.writestr("Metadata/model_settings.config", '<config><plate><metadata key="plater_id" value="1"/><model_instance><metadata key="object_id" value="1"/><metadata key="instance_id" value="0"/></model_instance></plate></config>')
            return subprocess.CompletedProcess(command, 0, "", "")

        with patch.object(slicer_export, "run", side_effect=fake):
            with self.assertRaisesRegex(ValueError, "preserve"):
                bambu.make_project([mesh], destination, binary="fake", machine=self.machine,
                                   process=self.process, filaments=[self.filament],
                                   expected_plates=1, expected_objects=1,
                                   overrides={"layer_height": "0.12"})
        self.assertFalse(destination.exists())

    def test_sliced_output_must_have_by_layer_sequence(self):
        def fake(binary, inputs, output, **kwargs):
            self.assertTrue(kwargs["slice_all"])
            target = self.root / "synthetic.gcode.3mf"
            with zipfile.ZipFile(target, "w") as z:
                z.writestr("Metadata/project_settings.config", json.dumps({"print_sequence": "by object"}))
            kwargs["verify"](target, {"plates_metadata": [{"name": "Front", "print_sequence": None}]})
        with patch.object(bambu, "export", side_effect=fake):
            with self.assertRaisesRegex(ValueError, "sequence"):
                bambu.make_project(["mesh.stl"], self.root/"out.gcode.3mf",
                                   binary="fake", machine=self.machine, process=self.process,
                                   filaments=[self.filament], expected_plates=1,
                                   expected_objects=1, slice_all=True)


if __name__ == "__main__":
    unittest.main()
