"""Real executable integration tests; optional locally, mandatory in the dedicated CI job."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import build_3mf
import inspect_3mf
import scad_to_stl
import lib3mf_backend

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "openscad"


class OpenSCADIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.binary = scad_to_stl.detect()
        except ValueError:
            if os.environ.get("REQUIRE_OPENSCAD") == "1" or os.environ.get("OPENSCAD"):
                raise
            raise unittest.SkipTest("OpenSCAD is not installed")
        result = subprocess.run([cls.binary, "--version"], capture_output=True,
                                text=True, encoding="utf-8", errors="replace", timeout=30)
        if result.returncode:
            raise RuntimeError("OpenSCAD version probe failed")
        print("Real executable:", cls.binary, (result.stdout + result.stderr).strip(), flush=True)

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="OpenSCAD ação ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source_dir = self.root / "modelos ação"
        shutil.copytree(FIXTURES, self.source_dir)
        self.source = self.source_dir / "parametric.scad"

    def render(self, name, params, source=None):
        output = self.root / name
        result = scad_to_stl.render(source or self.source, output, params,
                                    self.binary, timeout=60, strict=True)
        self.assertTrue(output.is_file())
        self.assertEqual(result["boundary_edges"], 0)
        self.assertEqual(result["nonmanifold_edges"], 0)
        self.assertEqual(result["orientation_conflicts"], 0)
        return output, result

    def test_parameters_relative_include_unicode_and_bounds(self):
        # Compare against an independently written SCAD string literal, not another -D value.
        label = 'Ação "teste"'
        self.source.write_text(self.source.read_text(encoding="utf-8").replace(
            'expected_label = "default";', 'expected_label = "Ação \\"teste\\"";'), encoding="utf-8")
        out, result = self.render("peça número 1.stl",
                                  {"size": [7, 9, 11], "shift": [-3, 2, -5],
                                   "enabled": True, "label": label})
        self.assertEqual(tuple(result["size"]), (7, 9, 11))
        self.assertEqual(tuple(result["min"]), (-3, 2, -5))
        self.assertEqual(result["triangles"], 12)
        before = out.read_bytes()
        with self.assertRaises(FileExistsError):
            scad_to_stl.render(self.source, out, {}, self.binary)
        self.assertEqual(out.read_bytes(), before)

    def test_real_batch_partial_failure(self):
        jobs = [{"output": "um.stl", "params": {"size": [3, 4, 5]}},
                {"output": "inválido.stl", "params": {"size": [-1, 4, 5]}},
                {"output": "dois.stl", "params": {"size": [6, 7, 8]}}]
        job_file = self.root / "jobs.json"
        job_file.write_text(json.dumps(jobs, ensure_ascii=False), encoding="utf-8")
        cmd = [sys.executable, "-B", str(SCRIPTS / "scad_to_stl.py"),
               str(self.source), "--batch", str(job_file), "--output-dir", str(self.root),
               "--openscad", self.binary, "--strict-mesh", "--timeout", "60"]
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                                timeout=210)
        self.assertEqual(result.returncode, 1, result.stderr)
        reports = json.loads(result.stdout)
        self.assertEqual(reports[0]["size"], [3, 4, 5])
        self.assertIn("error", reports[1])
        self.assertEqual(reports[2]["size"], [6, 7, 8])
        self.assertFalse((self.root / "inválido.stl").exists())
        self.assertTrue((self.root / "um.stl").is_file())
        self.assertTrue((self.root / "dois.stl").is_file())

    def test_invalid_and_empty_geometry_no_publication(self):
        for source, params in ((self.source_dir / "invalid.scad", {}),
                               (self.source, {"enabled": False})):
            with self.subTest(source=source, params=params):
                out = self.root / "must-not-exist.stl"
                with self.assertRaises(ValueError):
                    scad_to_stl.render(source, out, params, self.binary, timeout=60)
                self.assertFalse(out.exists())

    def test_unicode_text_real_geometry(self):
        # CI installs DejaVu Sans explicitly; local font fallback must not be
        # interpreted as proof of the requested font's identity.
        source = self.source_dir / "text.scad"
        _, plain = self.render("plain.stl", {"label": "A"}, source)
        _, accented = self.render("acentuado.stl", {"label": "Á"}, source)
        self.assertAlmostEqual(plain["size"][2], 2, places=4)
        self.assertAlmostEqual(accented["size"][2], 2, places=4)
        self.assertGreater(accented["size"][1], plain["size"][1])
        self.assertGreater(accented["triangles"], plain["triangles"])

    def test_real_scad_stl_core_3mf(self):
        first, _ = self.render("primeira.stl", {"size": [4, 5, 6]})
        second, _ = self.render("segunda.stl", {"size": [7, 8, 9]})
        inputs = [first, second, first]
        target = self.root / "core.3mf"
        report = build_3mf.build(inputs, target, [40, 30, 20], gap=2, strict=True)
        inspected = inspect_3mf.inspect(target)
        self.assertEqual([i["name"] for i in inspected["items"]],
                         ["primeira", "segunda", "primeira"])
        self.assertEqual(len(report["objects"]), 3)
        self.assertFalse(inspected["has_project_settings"])

    def test_real_scad_stl_lib3mf(self):
        try:
            lib3mf_backend.load()
        except ValueError:
            if os.environ.get("REQUIRE_LIB3MF") == "1":
                raise
            self.skipTest("optional lib3mf unavailable")
        first, _ = self.render("primeira.stl", {"size": [4, 5, 6]})
        second, _ = self.render("segunda.stl", {"size": [7, 8, 9]})
        inputs = [first, second, first]
        core, native = self.root / "core.3mf", self.root / "native.3mf"
        build_3mf.build(inputs, core, [40, 30, 20], gap=2, strict=True)
        report = build_3mf.build(inputs, native, [40, 30, 20], gap=2,
                                 strict=True, backend="lib3mf")
        self.assertEqual(report["lib3mf_version"], "2.5.0")
        a, b = inspect_3mf.inspect(core), inspect_3mf.inspect(native)
        self.assertEqual(len(b["items"]), 3)
        for expected, actual in zip(a["items"], b["items"]):
            for key in ("name", "triangles", "local_bounds", "transform"):
                self.assertEqual(expected[key], actual[key])


if __name__ == "__main__":
    unittest.main()
