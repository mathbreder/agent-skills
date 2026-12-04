"""Use real native lib3mf when installed; require it in the CI matrix."""
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_printing import stl_bytes
import build_3mf
import inspect_3mf
import lib3mf_backend


class Lib3mfTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="3mf ação teste ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.stl = self.root / "peça.stl"
        self.stl.write_bytes(stl_bytes())

    def require_library(self):
        if importlib.util.find_spec("lib3mf") is None and os.environ.get("REQUIRE_LIB3MF") != "1":
            self.skipTest("optional lib3mf not installed")
        return lib3mf_backend.load()

    def test_native_roundtrip_and_placement(self):
        self.require_library()
        first = self.root / "core.3mf"
        second = self.root / "biblioteca.3mf"
        inputs = [self.stl, self.stl]
        build_3mf.build(inputs, first, [20,20,10], gap=2, strict=True)
        report = build_3mf.build(inputs, second, [20,20,10], gap=2, strict=True, backend="lib3mf")
        self.assertEqual(report["backend"], "lib3mf")
        self.assertEqual(report["lib3mf_version"], "2.5.0")
        a, b = inspect_3mf.inspect(first), inspect_3mf.inspect(second)
        self.assertEqual(b["unit"], "millimeter")
        for expected, actual in zip(a["items"], b["items"]):
            for key in ("name", "triangles", "local_bounds", "transform"):
                self.assertEqual(expected[key], actual[key])
        self.assertEqual(len(b["items"]), 2)
        self.assertFalse(b["has_project_settings"])
        self.assertFalse(b["plates_metadata"])
        self.assertFalse(b["gcode_entries"])

    def test_missing_dependency_never_falls_back(self):
        output = self.root / "out.3mf"
        with patch.object(lib3mf_backend.importlib, "import_module", side_effect=ImportError("fixture")):
            with self.assertRaisesRegex(ValueError, "lib3mf unavailable"):
                build_3mf.build([self.stl], output, [20,20,10], backend="lib3mf")
        self.assertFalse(output.exists())

    def test_overflow_and_collision_fail_without_library(self):
        output = self.root / "out.3mf"
        with self.assertRaisesRegex(ValueError, "exceeds bed"):
            build_3mf.build([self.stl], output, [1,1,1], backend="lib3mf")
        self.assertFalse(output.exists())
        output.write_bytes(b"preserve")
        with self.assertRaisesRegex(ValueError, "new .3mf"):
            build_3mf.build([self.stl], output, [20,20,10], backend="lib3mf")
        self.assertEqual(output.read_bytes(), b"preserve")

    def test_cli_real_backend(self):
        self.require_library()
        output = self.root / "cli.3mf"
        script = Path(build_3mf.__file__)
        result = subprocess.run([sys.executable, "-B", str(script), str(self.stl),
                                 "--bed", "20", "20", "10", "--backend", "lib3mf",
                                 "--output", str(output)], capture_output=True,
                                text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(output.is_file())

    def test_wrong_writer_output_is_rejected(self):
        target = self.root / "out.3mf"
        def incorrect(placed, path):
            # Writer reports success but silently moves the object.
            item, _ = placed[0]
            build_3mf.write_core([(item, (100, 100, 4))], path)
            return "2.5.0"
        with patch.object(lib3mf_backend, "write", side_effect=incorrect):
            with self.assertRaisesRegex(ValueError, "transform differs"):
                build_3mf.build([self.stl], target, [20,20,10], backend="lib3mf")
        self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
