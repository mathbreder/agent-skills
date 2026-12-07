"""Synthetic native-layout fixtures; no slicer or printer needed."""
import copy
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
import inspect_3mf as inspector
import native_layout as layout
import slicer_export

MODEL = "3D/3dmodel.model"
IDENTITY = "1 0 0 0 1 0 0 0 1"


def mesh(oid, x=1):
    return (f'<object id="{oid}"><mesh><vertices><vertex x="0" y="0" z="0"/>'
            f'<vertex x="{x}" y="0" z="0"/><vertex x="0" y="1" z="1"/></vertices>'
            '<triangles><triangle v1="0" v2="1" v3="2"/></triangles></mesh></object>')


def objmeta(oid, name, part, extruder):
    return (f'<object id="{oid}"><metadata key="name" value="{name}"/>'
            f'<metadata key="extruder" value="{extruder}"/><part id="{part}" subtype="normal_part">'
            f'<metadata key="name" value="{name} part"/><metadata key="extruder" value="{extruder}"/>'
            '</part></object>')


def plate(pid, name, members):
    return (f'<plate><metadata key="plater_id" value="{pid}"/><metadata key="plater_name" value="{name}"/>'
            + "".join(f'<model_instance><metadata key="object_id" value="{o}"/>'
                      f'<metadata key="instance_id" value="{i}"/></model_instance>' for o, i in members)
            + '</plate>')


class NativeLayoutTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="native layout ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.ref = self.root / "reference.3mf"
        self.candidate = self.root / "candidate.3mf"
        self.make(self.ref)
        observed = layout.describe(inspector.inspect(self.ref, detailed=True))
        self.plan = {"schema": 1, "dialect": layout.DIALECT, "tolerance_mm": 0.001,
                     "plates": observed["plates"]}
        for p in self.plan["plates"]:
            p["world_box"] = [[0,0,0],[20,20,20]] if p["id"] == "1" else [[30,0,0],[50,20,20]]
            for i in p["instances"]:
                del i["world_bounds"]

    def make(self, path, *, members1=((2,0),(2,1)), members2=((4,0),),
             x=1, component_x=2, last_x=32, extruder=2, printable="1", duplicate_metadata=False):
        objects = (mesh(1, x) + '<object id="2"><components>'
                   f'<component objectid="1" transform="{IDENTITY} {component_x} 0 0"/>'
                   '</components></object>' + mesh(3)
                   + '<object id="4"><components><component objectid="3"/></components></object>')
        items = (f'<item objectid="2" transform="{IDENTITY} 1 1 0"/>'
                 f'<item objectid="4" transform="{IDENTITY} {last_x} 1 0" printable="{printable}"/>'
                 f'<item objectid="2" transform="{IDENTITY} 8 1 0"/>')
        doc = f'<model xmlns="{inspector.CORE[1:-1]}" unit="millimeter"><resources>{objects}</resources><build>{items}</build></model>'
        rel = (f'<Relationships xmlns="{inspector.REL[1:-1]}"><Relationship Id="r0" '
               f'Type="{inspector.MODEL_REL}" Target="/{MODEL}"/></Relationships>')
        config = ("<config>" + objmeta(2, "A", 1, 1) + objmeta(4, "B", 3, extruder)
                  + plate(1, "Blue", members1) + plate(2, "White", members2) + "</config>")
        if duplicate_metadata:
            config = config.replace('<metadata key="plater_id" value="1"/>',
                                    '<metadata key="plater_id" value="1"/><metadata key="plater_id" value="2"/>')
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", "<Types/>")
            archive.writestr("_rels/.rels", rel)
            archive.writestr(MODEL, doc)
            archive.writestr("Metadata/model_settings.config", config)
            archive.writestr("Metadata/project_settings.config", "{}")

    def reject(self, message, **kwargs):
        self.make(self.candidate, **kwargs)
        with self.assertRaisesRegex(ValueError, message):
            layout.verify_file(self.candidate, self.plan)

    def test_exact_mapping_and_component_envelope(self):
        result = layout.verify_file(self.ref, self.plan)
        self.assertEqual(result["instances"], 3)
        observed = layout.describe(inspector.inspect(self.ref, detailed=True))
        self.assertEqual(observed["plates"][0]["instances"][1]["instance_id"], 1)
        self.assertEqual(observed["plates"][0]["instances"][0]["world_bounds"], ((3,1,0),(4,2,1)))

    def test_same_counts_swapped_members(self):
        self.reject("membership differs", members1=((2,0),(4,0)), members2=((2,1),))

    def test_duplicate_or_missing_native_instances(self):
        self.reject("duplicate native instance", members1=((2,0),(2,0)))
        self.reject("unassigned build instance", members1=((2,0),))
        self.reject("unmapped native instance", members1=((2,0),(2,9)))

    def test_geometry_and_component_transform(self):
        self.reject("geometry_sha256 differs", x=2)
        self.reject("geometry_sha256 differs", component_x=3)

    def test_material_and_printable(self):
        self.reject("extruder differs", extruder=3)
        self.reject("printable differs", printable="0")

    def test_changed_transform(self):
        self.reject("transform differs", last_x=33)

    def test_out_of_box_even_if_transform_expected(self):
        self.make(self.candidate, last_x=60)
        self.plan["plates"][1]["instances"][0]["transform"][9] = 60
        with self.assertRaisesRegex(ValueError, "outside world_box"):
            layout.verify_file(self.candidate, self.plan)

    def test_duplicate_metadata_and_plan_ids(self):
        self.reject("duplicate native metadata", duplicate_metadata=True)
        self.plan["plates"].append(copy.deepcopy(self.plan["plates"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            layout.verify_file(self.ref, self.plan)

    def test_export_refuses_wrong_layout_before_publish(self):
        self.make(self.candidate, members1=((2,0),(4,0)), members2=((2,1),))
        output = self.root / "result.3mf"

        def fake(command, timeout, **kwargs):
            if "--help" in command:
                return subprocess.CompletedProcess(command, 0, "--export-3mf", "")
            Path(command[command.index("--export-3mf")+1]).write_bytes(self.candidate.read_bytes())
            return subprocess.CompletedProcess(command, 0, "", "")

        with patch.object(slicer_export, "run", side_effect=fake):
            with self.assertRaisesRegex(ValueError, "membership differs"):
                slicer_export.export("fake", [self.ref], output, expected_plates=2,
                                     expected_objects=3, expected_layout=self.plan)
            self.assertFalse(output.exists())
            self.make(self.candidate)
            result = slicer_export.export("fake", [self.ref], output, expected_plates=2,
                                          expected_objects=3, expected_layout=self.plan)
            self.assertEqual(result["layout_verification"]["instances"], 3)
            self.assertTrue(output.exists())

    def test_plan_cli_and_invalid_json(self):
        plan = self.root / "plan.json"
        plan.write_text(json.dumps(self.plan), encoding="utf-8")
        cmd = [sys.executable, "-B", str(SCRIPTS / "native_layout.py"), "verify", str(self.ref), str(plan)]
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["instances"], 3)
        plan.write_text('{"schema":1,"schema":2}', encoding="utf-8")
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("duplicate plan key", result.stderr)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
