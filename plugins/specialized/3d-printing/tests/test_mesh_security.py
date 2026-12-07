"""Small synthetic adversarial fixtures; limits are patched to avoid resource exhaustion."""
import struct
import sys
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest.mock import patch

from test_printing import stl_bytes

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import build_3mf
import inspect_3mf as inspector
import mesh

MODEL = "3D/3dmodel.model"
CORE = inspector.CORE[1:-1]
PROD = inspector.PROD[1:-1]
REL = inspector.REL[1:-1]


def package_model(objects, items='<item objectid="1"/>'):
    return (f'<model xmlns="{CORE}" xmlns:p="{PROD}"><resources>{objects}'
            f'</resources><build>{items}</build></model>')


def triangle(identifier=1):
    return (f'<object id="{identifier}"><mesh><vertices>'
            '<vertex x="0" y="0" z="0"/><vertex x="1" y="0" z="0"/>'
            '<vertex x="0" y="1" z="0"/></vertices><triangles>'
            '<triangle v1="0" v2="1" v3="2"/></triangles></mesh></object>')


def component(identifier, children):
    return (f'<object id="{identifier}"><components>'
            + "".join(f'<component objectid="{child}"/>' for child in children)
            + '</components></object>')


class SecurityTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="3mf security ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.target = self.root / "test.3mf"

    def archive(self, model=None, extras=(), target="/3D/3dmodel.model", metadata=None):
        if model is None:
            model = package_model(triangle())
        rel = (f'<Relationships xmlns="{REL}"><Relationship Id="r0" '
               f'Type="{inspector.MODEL_REL}" Target="{target}"/></Relationships>')
        with zipfile.ZipFile(self.target, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", "<Types/>")
            archive.writestr("_rels/.rels", rel)
            archive.writestr(MODEL, model)
            if metadata is not None:
                archive.writestr("Metadata/model_settings.config", metadata)
            for name, content in extras:
                archive.writestr(name, content)
        return self.target

    def reject(self, message):
        with self.assertRaisesRegex(ValueError, message):
            inspector.inspect(self.target)

    def test_dtd_rejected_in_utf8_and_utf16(self):
        text = '<!DOCTYPE model [<!ENTITY harmless "ignored">]>' + package_model(triangle())
        for encoding in ("utf-8", "utf-16", "utf-16-le", "utf-16-be"):
            with self.subTest(encoding=encoding):
                self.archive(text.encode(encoding))
                self.reject("DTD/entity")

    def test_plain_utf16_and_entities_in_text_still_supported(self):
        source = package_model(triangle().replace('id="1"', 'id="1" name="A &amp; B"'))
        self.archive(source.encode("utf-16"))
        self.assertEqual(inspector.inspect(self.target)["items"][0]["name"], "A & B")

    def test_metadata_dtd_rejected(self):
        self.archive(metadata='<!DOCTYPE config SYSTEM "file:///nonexistent"><config/>'.encode("utf-16"))
        self.reject("DTD/entity")

    def test_xml_depth_and_element_budget(self):
        self.archive(metadata="<config>" + "<x>"*12 + "</x>"*12 + "</config>")
        with patch.object(inspector, "MAX_XML_DEPTH", 8):
            self.reject("XML depth")
        with patch.object(inspector, "MAX_XML_ELEMENTS", 5):
            self.reject("XML element")

    def test_member_and_archive_budgets(self):
        self.archive(extras=[("Metadata/large.bin", b"x"*2048)])
        with patch.object(inspector, "MAX_MEMBER", 1024):
            self.reject("member size")
        with patch.object(inspector, "MAX_MEMBERS", 3):
            self.reject("member count")
        with patch.object(inspector, "MAX_TOTAL", 2048):
            self.reject("archive size")
        with patch.object(inspector, "MAX_ARCHIVE", 1):
            self.reject("compressed size")
        with patch.object(inspector, "MAX_XML", 10):
            self.reject("XML member size")

    def test_unsafe_paths_and_duplicate_aliases(self):
        for name in ("/absolute", "../outside", "3D/../outside", "3D//x",
                     "3D/./x", "3D/%2e%2e/x", "3D/x%2fy", "3D/x%5cy",
                     "C:/outside", "3D/x%252fy", "3D/x%00y"):
            with self.subTest(name=name):
                self.archive(extras=[(name, b"x")])
                self.reject("unsafe package")
        for name in ("3d/3DMODEL.MODEL", "3D/3dmodel%2emodel", MODEL):
            with self.subTest(name=name), warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                self.archive(extras=[(name, b"x")])
                self.reject("duplicate or ambiguous")

    def test_regular_directory_and_production_paths(self):
        obj = '<object id="2"><components><component p:path="/3D/Objects/part.model" objectid="1"/></components></object>'
        self.archive(package_model(obj, '<item objectid="2"/>'),
                     extras=[("3D/Objects/", b""), ("3D/Objects/part.model", package_model(triangle(), ""))])
        report = inspector.inspect(self.target)
        self.assertEqual(report["items"][0]["triangles"], 1)
        self.assertIsNone(report["items"][0]["local_bounds"])

    def test_bad_root_and_component_references(self):
        for target in ("//3D/3dmodel.model", "/3D/%2e%2e/file.model", "/missing.model"):
            with self.subTest(target=target):
                self.archive(target=target)
                self.reject("unsafe package|missing root")
        for child in ("9", "0", "-1", "999999999999999999999", "١"):
            with self.subTest(child=child):
                self.archive(package_model(component(1, [child])))
                self.reject("missing object|invalid object")
        self.archive(package_model(triangle(1) + triangle("01")))
        self.reject("duplicate object")

    def test_cycles_depth_and_cache_depth(self):
        self.archive(package_model(component(1, [2]) + component(2, [1])))
        self.reject("cyclic")
        # A shallow-first ordering caches the child before resolving a long chain.
        objects = triangle() + "".join(component(i, [i-1]) for i in range(2, 12))
        self.archive(package_model(objects, '<item objectid="11"/>'))
        with patch.object(inspector, "MAX_COMPONENT_DEPTH", 8):
            self.reject("component depth")

    def test_shared_dag_counts_and_expansion_limits(self):
        objects = triangle() + "".join(component(i, [i-1, i-1]) for i in range(2, 17))
        self.archive(package_model(objects, '<item objectid="16"/>'))
        self.assertEqual(inspector.inspect(self.target)["items"][0]["triangles"], 2**15)
        with patch.object(inspector, "MAX_EXPANDED_TRIANGLES", 1000):
            self.reject("expanded triangle")
        # Each resource passes the cap, but repeated build instances exceed it.
        self.archive(package_model(triangle(), '<item objectid="1"/>'*4))
        with patch.object(inspector, "MAX_EXPANDED_TRIANGLES", 3):
            self.reject("expanded build triangle")
        with patch.object(inspector, "MAX_BUILD_ITEMS", 3):
            self.reject("build item")

    def test_mesh_and_component_budgets(self):
        self.archive(package_model(triangle() + component(2, [1, 1])))
        for limit, value, message in (("MAX_OBJECTS", 1, "object limit"),
                                      ("MAX_VERTICES", 2, "vertex limit"),
                                      ("MAX_TRIANGLES", 0, "triangle limit"),
                                      ("MAX_COMPONENTS", 1, "component limit")):
            with self.subTest(limit=limit), patch.object(inspector, limit, value):
                self.reject(message)

    def test_stl_limits_binary_ascii_and_batch(self):
        stl = self.root / "shape.stl"
        stl.write_bytes(stl_bytes())
        with patch.object(mesh, "MAX_TRIANGLES", 3):
            with self.assertRaisesRegex(ValueError, "triangle limit"):
                mesh.read_stl(stl)
        with patch.object(mesh, "MAX_BYTES", 10):
            with self.assertRaisesRegex(ValueError, "size limit"):
                mesh.read_stl(stl)
        with patch.object(build_3mf, "MAX_BATCH_TRIANGLES", 7):
            with self.assertRaisesRegex(ValueError, "input triangle budget"):
                build_3mf.build([stl, stl], self.target, [30,30,30])
            self.assertFalse(self.target.exists())
        facet = ("facet normal 0 0 1\nouter loop\nvertex 0 0 0\nvertex 1 0 0\n"
                 "vertex 0 1 0\nendloop\nendfacet\n")
        stl.write_text("solid a\n" + facet*2 + "endsolid a\n", encoding="utf-8")
        with patch.object(mesh, "MAX_TRIANGLES", 1):
            with self.assertRaisesRegex(ValueError, "triangle limit"):
                mesh.read_stl(stl)
        stl.write_text("solid " + "x"*5000 + "\nendsolid a\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "line limit"):
            mesh.read_stl(stl)
        stl.write_text("solid a\n" + facet, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "missing endsolid"):
            mesh.read_stl(stl)

    def test_finite_coordinate_span(self):
        with self.assertRaisesRegex(ValueError, "bounds overflow"):
            mesh.bounds([(-1e308, 0, 0), (1e308, 0, 0)])


if __name__ == "__main__":
    unittest.main()
