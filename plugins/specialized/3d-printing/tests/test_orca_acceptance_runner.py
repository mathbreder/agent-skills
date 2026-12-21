"""Unit tests for orca_acceptance_runner.py."""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import orca_acceptance_runner as runner


def _make_sliced_from_input(src: Path, dst: Path, *, include_weight: bool = True, plate_ids=(1, 2)) -> None:
    gcode = "; HEADER_BLOCK_START\n; HEADER_BLOCK_END\n; EXECUTABLE_BLOCK_START\nG1 X1 Y1\n; EXECUTABLE_BLOCK_END\n"
    with zipfile.ZipFile(src, "r") as zin, zipfile.ZipFile(dst, "w") as zout:
        for info in zin.infolist():
            if info.filename == "Metadata/model_settings.config":
                root = ET.fromstring(zin.read(info.filename))
                for p_el in root.findall("plate"):
                    pid = None
                    for m in p_el.findall("metadata"):
                        if m.get("key") == "plater_id":
                            pid = m.get("value")
                    if pid:
                        ET.SubElement(p_el, "metadata", {"key": "gcode_file", "value": f"Metadata/plate_{pid}.gcode"})
                zout.writestr(info.filename, ET.tostring(root, encoding="utf-8", xml_declaration=True))
            else:
                zout.writestr(info, zin.read(info.filename))
        rels_lines = ['<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">']
        si_lines = ["<config>"]
        for pid in plate_ids:
            zout.writestr(f"Metadata/plate_{pid}.gcode", gcode)
            rels_lines.append(
                f'<Relationship Id="r{pid}" Type="http://schemas.bambulab.com/package/2021/gcode" Target="/Metadata/plate_{pid}.gcode"/>'
            )
            w_tag = '<metadata key="weight" value="12.5"/>' if include_weight else ""
            si_lines.append(
                f'<plate><metadata key="index" value="{pid}"/><metadata key="prediction" value="600"/>{w_tag}</plate>'
            )
        rels_lines.append("</Relationships>")
        si_lines.append("</config>")
        zout.writestr("Metadata/_rels/model_settings.config.rels", "".join(rels_lines))
        zout.writestr("Metadata/slice_info.config", "".join(si_lines))


class OrcaAcceptanceRunnerTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory(prefix="accept-test-")
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)

    def test_run_measured_captures_real_child_peak_rss(self):
        rc, out, err, wall, rss = runner.run_measured(
            [sys.executable, "-B", "-c", "x = bytearray(1024*1024); print(len(x))"],
            timeout=15,
        )
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.strip(), str(1024 * 1024))
        self.assertGreaterEqual(wall, 0.0)
        self.assertIsNotNone(rss)
        self.assertGreater(rss, 0)

    def test_acceptance_gate_requires_gui_and_calibrated_profiles_for_full_106(self):
        def fake_run_ok(cmd, timeout, **kwargs):
            in_path = Path(cmd[-1])
            out_path = Path(cmd[cmd.index("--export-3mf") + 1])
            if "--slice" in cmd:
                _make_sliced_from_input(in_path, out_path, include_weight=True, plate_ids=(1, 2))
            else:
                shutil.copy2(in_path, out_path)
            return 0, "ok", "", 0.12, 42_000_000

        with patch.object(runner, "run_measured", side_effect=fake_run_ok):
            rep = runner.run_acceptance_gate(
                "orca-fake",
                use_synthetic_with_density=True,
                verified_contract_version="2.0.0.0",
            )
        self.assertTrue(rep["headless_acceptance_passed"])
        self.assertFalse(rep["full_issue_106_accepted"])
        self.assertEqual(rep["gui_reopen_gate"]["status"], "pending_manual_interactive_gui")
        self.assertEqual(rep["headless_slice"]["peak_rss_bytes"], 42_000_000)
        self.assertIn("input.3mf", rep["artifacts"])
        self.assertIn("roundtrip.3mf", rep["artifacts"])
        self.assertIn("sliced.gcode.3mf", rep["artifacts"])

        # Fail headless gate when slice_info lacks weight
        def fake_run_no_weight(cmd, timeout, **kwargs):
            in_path = Path(cmd[-1])
            out_path = Path(cmd[cmd.index("--export-3mf") + 1])
            if "--slice" in cmd:
                _make_sliced_from_input(in_path, out_path, include_weight=False, plate_ids=(1, 2))
            else:
                shutil.copy2(in_path, out_path)
            return 0, "ok", "", 0.1, 30_000_000

        with patch.object(runner, "run_measured", side_effect=fake_run_no_weight):
            rep_nw = runner.run_acceptance_gate("orca-fake", use_synthetic_with_density=True)
        self.assertFalse(rep_nw["headless_acceptance_passed"])
        self.assertFalse(rep_nw["full_issue_106_accepted"])

    def test_paired_benchmark_runs_all_four_strategies_on_identical_batch(self):
        def fake_bench_run(cmd, timeout, **kwargs):
            in_path = Path(cmd[-1])
            out_path = Path(cmd[cmd.index("--export-3mf") + 1])
            _make_sliced_from_input(in_path, out_path, include_weight=True, plate_ids=(1,))
            return 0, "ok", "", 0.25, 64_000_000

        with patch.object(runner, "run_measured", side_effect=fake_bench_run):
            rep = runner.run_paired_benchmark(
                "orca-fake", use_synthetic_with_density=True, time_budget_s=2.0
            )
        self.assertEqual([r["strategy"] for r in rep["results"]], [
            "maxrects", "nfp_polygon", "cavity_raster_vector", "native_arrange"
        ])
        for row in rep["results"]:
            self.assertEqual(row["slicer_returncode"], 0)
            self.assertEqual(row["slicer_peak_rss_bytes"], 64_000_000)
            self.assertTrue(row["gcode_verified"])
            self.assertEqual(row["total_prediction_seconds"], 600.0)
            self.assertEqual(row["total_weight_grams"], 12.5)


if __name__ == "__main__":
    unittest.main()
