import json
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import build_3mf
import inspect_3mf
import mesh
import scad_to_stl
import slicer_export
import orca_mcp_bridge as bridge

# Outward-oriented tetrahedron with a nonzero origin and negative Z.
V = [(2, 3, -4), (3, 3, -4), (2, 4, -4), (2, 3, -3)]
F = [(0,2,1),(0,1,3),(0,3,2),(1,2,3)]


def stl_bytes():
    return b"solid binary".ljust(80, b" ") + struct.pack("<I", len(F)) + b"".join(
        struct.pack("<12fH", 0,0,0, *(n for i in f for n in V[i]), 0) for f in F)


class PrintingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="impressão teste ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.stl = self.root / "peça.stl"
        self.stl.write_bytes(stl_bytes())
        self.scad = self.root / "model.scad"
        self.scad.write_text("cube(1);", encoding="utf-8")

    def test_binary_solid_header(self):
        stats = mesh.statistics(mesh.read_stl(self.stl))
        self.assertEqual(stats["size"], (1,1,1))
        self.assertEqual(stats["boundary_edges"], 0)
        self.assertEqual(stats["orientation_conflicts"], 0)

    def test_ascii(self):
        self.stl.write_text("solid a\nfacet normal 0 0 1\nouter loop\nvertex 0 0 0\nvertex 1 0 0\nvertex 0 1 0\nendloop\nendfacet\nendsolid a\n")
        self.assertEqual(mesh.statistics(mesh.read_stl(self.stl))["boundary_edges"], 3)

    def test_truncated_stl(self):
        self.stl.write_bytes(stl_bytes()[:-1])
        with self.assertRaises((ValueError, UnicodeError)):
            mesh.read_stl(self.stl)

    def test_core_duplicate_and_z(self):
        target = self.root / "batch.3mf"
        result = build_3mf.build([self.stl, self.stl], target, [20,20,10], gap=2, strict=True)
        report = inspect_3mf.inspect(target)
        self.assertEqual(len(report["items"]), 2)
        self.assertEqual(report["plates_metadata"], [])
        self.assertEqual(result["objects"][0]["translation"], (0,-1,4))
        self.assertTrue(inspect_3mf.compare(target, target)["same_name_triangle_counts"])

    def test_oversized_and_no_overwrite(self):
        target = self.root / "batch.3mf"
        with self.assertRaises(ValueError):
            build_3mf.build([self.stl], target, [1,1,1], gap=2)
        self.assertFalse(target.exists())
        target.write_bytes(b"preserve")
        with self.assertRaises(ValueError):
            build_3mf.build([self.stl], target, [20,20,20])
        self.assertEqual(target.read_bytes(), b"preserve")

    def test_bad_reference_in_package(self):
        target = self.root / "valid.3mf"
        build_3mf.build([self.stl], target, [20,20,20])
        broken = self.root / "bad.3mf"
        with zipfile.ZipFile(target) as source, zipfile.ZipFile(broken, "w") as dest:
            for name in source.namelist():
                data = source.read(name)
                if name.endswith(".model"):
                    data = data.replace(b'objectid="1"', b'objectid="999"')
                dest.writestr(name, data)
        with self.assertRaisesRegex(ValueError, "missing object"):
            inspect_3mf.inspect(broken)

    def test_typed_parameters(self):
        args = scad_to_stl.definitions({"text": 'Olá "x"; cube(5);', "flag": True, "v": [1,2]})
        self.assertIn('text="Olá \\"x\\"; cube(5);"', args)
        self.assertIn("flag=true", args)
        with self.assertRaises(ValueError):
            scad_to_stl.definitions({"x;": 1})
        with self.assertRaises(ValueError):
            scad_to_stl.definitions({"x": float("nan")})

    def test_scad_mock_export(self):
        def fake(command, timeout, **kwargs):
            Path(command[command.index("-o")+1]).write_bytes(stl_bytes())
            return subprocess.CompletedProcess(command, 0, "", "")
        out = self.root / "render.stl"
        with patch.object(scad_to_stl, "run", side_effect=fake):
            stats = scad_to_stl.render(self.scad, out, {"x": 1}, "fake", strict=True)
        self.assertEqual(stats["triangles"], 4)
        self.assertEqual(out.read_bytes(), stl_bytes())
        with self.assertRaises(FileExistsError):
            scad_to_stl.render(self.scad, out, {}, "fake")

    def test_scad_missing_and_error(self):
        out = self.root / "render.stl"
        with patch.object(scad_to_stl, "run", return_value=subprocess.CompletedProcess([], 0, "", "")):
            with self.assertRaises(ValueError):
                scad_to_stl.render(self.scad, out, {}, "fake")
        self.assertFalse(out.exists())

    def test_batch_rejects_collision(self):
        for names in (["../bad.stl"], ["a.stl","A.stl"], ["C:\\bad.stl"]):
            with self.assertRaises(ValueError):
                scad_to_stl.batch(self.scad, self.root,
                                  [{"output": n, "params": {}} for n in names], "fake")

    def test_bridge_raw_and_chunked(self):
        payload = b'{"jsonrpc":"2.0","id":1,"result":{}}'
        head = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n"
        for body in (payload, ("%x\r\n" % len(payload)).encode()+payload+b"\r\n0\r\n\r\n"):
            self.assertEqual(bridge.decode_response(head+body)[1]["id"], 1)
        with self.assertRaises(ValueError):
            bridge.decode_response(head+b"ff\r\nbad")

    def test_bridge_rejects_invalid_status_and_sse(self):
        with self.assertRaises(ValueError):
            bridge.decode_response(b"HTTP/1.1 401 Unauthorized\r\n\r\n")
        with self.assertRaises(ValueError):
            bridge.decode_response(b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n\r\n")
        with self.assertRaises(ValueError):
            bridge.header_value("token\r\nX: injected")

    def test_slicer_rejects_missing_flags(self):
        native = self.root / "input.3mf"
        build_3mf.build([self.stl], native, [20,20,20])
        with patch.object(slicer_export, "run", return_value=subprocess.CompletedProcess([], 0, "help", "")):
            with self.assertRaisesRegex(ValueError, "does not advertise"):
                slicer_export.export("fake", [native], self.root / "out.3mf",
                                     expected_plates=1, expected_objects=1)

    def test_slicer_checks_native_metadata(self):
        native = self.root / "input.3mf"
        build_3mf.build([self.stl], native, [20,20,20])
        def fake(command, timeout, **kwargs):
            if "--help" in command:
                return subprocess.CompletedProcess(command, 0, "--export-3mf", "")
            target = Path(command[command.index("--export-3mf")+1])
            target.write_bytes(native.read_bytes())
            return subprocess.CompletedProcess(command, 0, "", "")
        with patch.object(slicer_export, "run", side_effect=fake):
            with self.assertRaisesRegex(ValueError, "project settings not found"):
                slicer_export.export("fake", [native], self.root / "out.3mf",
                                     expected_plates=1, expected_objects=1)


if __name__ == "__main__":
    unittest.main()
