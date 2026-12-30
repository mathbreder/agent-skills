"""Synthetic regressions; no user mesh or external applications required."""
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

try:
    import numpy as np
    import scipy  # noqa: F401
except ImportError as exc:
    raise unittest.SkipTest("install the skill's optional NumPy/SciPy dependencies") from exc

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from mesh_geometry import Mesh, load_stl, records, topology, valid, write_stl
from rebuild_tip import rebuild
from thin_features import backoff, read_plan, scan, verify_pair, warp


def cone(offset=(0, 0), top=4, radii=(1.0, .7, .4, .18), n=40):
    angles = np.arange(n)*2*math.pi/n
    pts = np.column_stack((np.cos(angles), np.sin(angles)))
    rings = [np.column_stack((np.array(offset)+r*pts, np.full(n, h)))
             for h, r in zip(np.linspace(0, top-.2, len(radii)), radii)]
    tris = []
    for i in range(n):
        j = (i+1)%n
        tris.append([rings[0][j], rings[0][i], [*offset, 0]])
        for a, b in zip(rings[:-1], rings[1:]):
            tris.extend([[a[i], a[j], b[j]], [a[i], b[j], b[i]]])
        tris.append([rings[-1][i], rings[-1][j], [*offset, top]])
    return records(tris)


class GeometryTests(unittest.TestCase):
    def setUp(self):
        self.a = cone()

    def test_closed_signed_volume(self):
        result = topology(self.a)
        self.assertTrue(valid(result))
        self.assertEqual(result["components"], 1)

    def test_sections_measure_width(self):
        m = Mesh(self.a)
        q = m.sections(2.5)
        self.assertEqual(len(q), 1)
        self.assertGreater(q[0]["width"], .7)
        self.assertLess(q[0]["width"], 1)
        self.assertGreater(len(scan(m, 0, 4, .12, .06, .8)), 0)

    def test_local_warp_and_protected_component(self):
        a = np.concatenate([self.a, cone(offset=(5, 0))])
        m = Mesh(a)
        plan = {"step_mm": .06, "regions": [{"name": "tip",
                "bounds_xyh_mm": [[-1.4, -1.4, 2.2], [1.4, 1.4, 4.1]],
                "target_width_mm": .8, "max_shift_mm": .3}]}
        b, tracks = warp(m, plan)
        self.assertGreater(tracks, 0)
        r = verify_pair(a, b, True)
        self.assertTrue(r["z_unchanged"])
        self.assertGreater(r["changed_triangles"], 0)
        self.assertLessEqual(r["maximum_shift_mm"], .300001)
        self.assertTrue(np.array_equal(a["v"][len(self.a):], b["v"][len(self.a):]))
        self.assertGreater(Mesh(b).sections(3.5)[0]["width"], m.sections(3.5)[0]["width"])
        changed = np.flatnonzero(np.any(a["v"] != b["v"], axis=(1, 2)))
        c = backoff(a, b, {"candidate_face_indices": changed.tolist()}, .2, .6)
        verify_pair(a, c, True)
        self.assertTrue(np.array_equal(c["v"], a["v"]))

    def test_rebuild_closed_tip_preserves_height(self):
        out, r = rebuild(self.a, [0, 0, 1.6], [0, 0, 1],
                         [[-1.1, -1.1, .9], [1.1, 1.1, 4.1]], 2.4, .8, .3, True)
        self.assertTrue(valid(topology(out)))
        self.assertAlmostEqual(r["candidate"]["bounds_mm"][1][2], 4, places=5)
        self.assertGreater(r["candidate"]["signed_volume_mm3"], r["source"]["signed_volume_mm3"])
        self.assertGreater(r["untouched_triangles"], 0)

    def test_rebuild_refuses_multiple_patches(self):
        both = np.concatenate([self.a, cone(offset=(3, 0))])
        with self.assertRaisesRegex(ValueError, "multiple"):
            rebuild(both, [0,0,1.6], [0,0,1], [[-1.1,-1.1,.9],[4.1,1.1,4.1]], 2.4,.8,.3)

    def test_binary_roundtrip_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"source.stl"
            write_stl(p, self.a)
            self.assertTrue(np.array_equal(load_stl(p), self.a))
            with self.assertRaises(FileExistsError):
                write_stl(p, self.a)
            p.write_bytes(p.read_bytes()[:-1])
            with self.assertRaises(ValueError):
                load_stl(p)

    def test_plan_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"plan.json"
            p.write_text(json.dumps({"step_mm": 0, "regions": [{"name": "x"}]}))
            with self.assertRaises(ValueError):
                read_plan(p)

    def test_open_mesh_rejected(self):
        with self.assertRaisesRegex(ValueError, "gate failed"):
            verify_pair(self.a[:-1], self.a[:-1], True)


if __name__ == "__main__":
    unittest.main()
