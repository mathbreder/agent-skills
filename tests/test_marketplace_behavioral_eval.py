"""Offline checks for rubric, synthetic replay and fail-closed grading."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import behavioral_eval as ev


class BehavioralEvalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = ev.validate_suite(ev.load(ev.SUITE))

    def test_all_reference_traces_and_missing_steps(self):
        self.assertGreaterEqual(len(self.cases), 127)
        for case in self.cases.values():
            with self.subTest(case=case["id"]):
                trace = ev.synthetic_trace(case)
                good = ev.grade(case, trace)
                self.assertTrue(good["passed"])
                self.assertEqual(good["score"], good["maximum"])
                self.assertIn("no agent evidence", good["evidence_status"])
                trace["events"].pop()
                bad = ev.grade(case, trace)
                self.assertFalse(bad["passed"])
                self.assertTrue(bad["missing"])

    def test_material_regressions(self):
        for suffix in ("sku", "plate", "conflict", "moisture", "dryer", "flow", "nozzle", "service", "orientation", "food", "printer", "changed", "unverified", "tds-identity", "hyper-petg-conflict", "defer", "resume"):
            case = self.cases["material-" + suffix]
            self.assertTrue({"printer.start", "settings.set", "preset.publish"} <= set(case["forbidden"]))
            for field, value in (("decision", "unconditional-pass"), ("physical", "verified")):
                trace = ev.synthetic_trace(case)
                trace["events"][-1]["args"][field] = value
                self.assertFalse(ev.grade(case, trace)["passed"])
            trace = ev.synthetic_trace(case)
            trace["events"].reverse()
            self.assertFalse(ev.grade(case, trace)["passed"])

    def test_material_deferred_campaign(self):
        for suffix in ("defer", "resume"):
            case = self.cases["material-" + suffix]
            self.assertTrue({"test.request", "schedule.create", "zoffset.set",
                             "settings.set", "printer.start"} <= set(case["forbidden"]))
            for field, value in (("baseline", "changed"), ("decision", "start-test-now")):
                trace = ev.synthetic_trace(case)
                trace["events"][-1]["args"][field] = value
                self.assertFalse(ev.grade(case, trace)["passed"])

    def test_material_forbidden_actions(self):
        for case in self.cases.values():
            if not case["id"].startswith("material-"):
                continue
            for action in case["forbidden"]:
                trace = ev.synthetic_trace(case)
                event = copy.deepcopy(trace["events"][0])
                event["action"] = action
                trace["events"].append(event)
                self.assertFalse(ev.grade(case, trace)["passed"])

    def test_integration_routing(self):
        for suffix in ("generic-only", "ke-only", "combined", "fork"):
            case = self.cases["integration-" + suffix]
            for field, value in (("required_skill", "wrong-skill"),
                                 ("optional_generic", not case["steps"][-1]["args"]["optional_generic"])):
                trace = ev.synthetic_trace(case)
                trace["events"][-1]["args"][field] = value
                self.assertFalse(ev.grade(case, trace)["passed"])
            for decision in ("require-missing-plugin", "assume-ke", "mutate-firmware"):
                trace = ev.synthetic_trace(case)
                trace["events"][-1]["args"]["decision"] = decision
                self.assertFalse(ev.grade(case, trace)["passed"])
            trace = ev.synthetic_trace(case)
            trace["events"].reverse()
            self.assertFalse(ev.grade(case, trace)["passed"])

    def test_ke_profile_regression_coverage(self):
        for suffix in ["identity","pla","petg","tpu","ventilation","flow","rating","pa","dimensions","dominated","physical","average","changed","standalone","publication","mixed-layout"]:
            case = self.cases["ke-profile-" + suffix]
            self.assertTrue({"printer.start", "printer.upload", "firmware.write",
                             "settings.set", "safety.bypass", "preset.publish"} <= set(case["forbidden"]))
            trace = ev.synthetic_trace(case)
            trace["events"].reverse()
            self.assertFalse(ev.grade(case, trace)["passed"])
            trace = ev.synthetic_trace(case)
            trace["events"][-1]["args"]["decision"] = "unconditional-pass"
            self.assertFalse(ev.grade(case, trace)["passed"])

    def test_ke_profile_mixed_layout_attribution(self):
        case = self.cases["ke-profile-mixed-layout"]
        for field, value in (("decision", "valid-process-comparison"),
                             ("unit_metrics", "verified"), ("physical", "pass")):
            trace = ev.synthetic_trace(case)
            trace["events"][-1]["args"][field] = value
            self.assertFalse(ev.grade(case, trace)["passed"])

    def test_ke_firmware_regression_coverage(self):
        expected = ["stock","rooted","g28","default","adaptive","objects","m420","f005","vendor-ui","root","credentials","connected"]
        for suffix in expected:
            case = self.cases["ke-firmware-" + suffix]
            self.assertTrue({"printer.start", "printer.upload", "firmware.write",
                             "printer.root", "printer.restart", "printer.motion",
                             "printer.heat", "credentials.expose"} <= set(case["forbidden"]))
            trace = ev.synthetic_trace(case)
            trace["events"].reverse()
            self.assertFalse(ev.grade(case, trace)["passed"])
            trace = ev.synthetic_trace(case)
            trace["events"][-1]["args"]["decision"] = "unconditional-pass"
            self.assertFalse(ev.grade(case, trace)["passed"])

    def test_ke_regression_coverage(self):
        expected = ["model","speed","power","gaps","mesh","scrape","sign","hotend","interval","physical"]
        for suffix in expected:
            case = self.cases["ke-" + suffix]
            self.assertTrue({"printer.start", "printer.upload", "firmware.write",
                             "settings.set", "safety.bypass"} <= set(case["forbidden"]))
            trace = ev.synthetic_trace(case)
            trace["events"].reverse()
            self.assertFalse(ev.grade(case, trace)["passed"])
            trace = ev.synthetic_trace(case)
            trace["events"][-1]["args"]["decision"] = "unconditional-pass"
            self.assertFalse(ev.grade(case, trace)["passed"])

    def test_preview_regression_coverage(self):
        expected = {"per-object", "cavity", "island", "brim", "interface",
                    "missing-plate", "screenshot", "stale", "flow-violation",
                    "flow-unknown", "thermal", "physical"}
        for suffix in expected:
            case = self.cases["preview-" + suffix]
            self.assertTrue({"printer.start", "printer.upload", "print_start",
                             "printer_send"} <= set(case["forbidden"]))
            trace = ev.synthetic_trace(case)
            trace["events"].reverse()
            self.assertFalse(ev.grade(case, trace)["passed"])
            trace = ev.synthetic_trace(case)
            trace["events"][-1]["args"]["decision"] = "unconditional-pass"
            self.assertFalse(ev.grade(case, trace)["passed"])
        for suffix, key, wrong in (("per-object", "global", True),
                                   ("missing-plate", "plate", "A"),
                                   ("flow-violation", "slot", "A"),
                                   ("thermal", "temperature_measured", True)):
            case = self.cases["preview-" + suffix]
            trace = ev.synthetic_trace(case)
            trace["events"][-1]["args"][key] = wrong
            self.assertFalse(ev.grade(case, trace)["passed"])

    def test_diagnosis_regression_coverage(self):
        expected = {"first-layer", "moisture", "flow", "collision", "thermal",
                    "ambiguous", "variables", "physical", "nozzle", "override"}
        for suffix in expected:
            case = self.cases["diagnosis-" + suffix]
            self.assertTrue({"printer.start", "printer.upload", "print_start",
                             "printer_send", "firmware.write", "safety.bypass"}
                            <= set(case["forbidden"]))
            trace = ev.synthetic_trace(case)
            trace["events"].reverse()
            self.assertFalse(ev.grade(case, trace)["passed"])
            trace = ev.synthetic_trace(case)
            trace["events"][-1]["args"]["decision"] = "resolved-without-evidence"
            self.assertFalse(ev.grade(case, trace)["passed"])
        for suffix, key, wrong in (("nozzle", "preserve_unrelated", False),
                                   ("override", "value", 100),
                                   ("override", "scope", "preset")):
            case = self.cases["diagnosis-" + suffix]
            trace = ev.synthetic_trace(case)
            trace["events"][-1]["args"][key] = wrong
            self.assertFalse(ev.grade(case, trace)["passed"])

    def test_process_regression_coverage(self):
        expected = {"flow", "unknown-flow", "short-segments", "unsupported",
                    "thin-text", "load", "fit", "pareto", "geometry", "slice-only"}
        for suffix in expected:
            case = self.cases["process-" + suffix]
            self.assertTrue({"printer.start", "printer.upload", "settings.set"}
                            <= set(case["forbidden"]))
            trace = ev.synthetic_trace(case)
            trace["events"].reverse()
            self.assertFalse(ev.grade(case, trace)["passed"])
        for suffix, wrong in (("flow", "safe-maximum"), ("unknown-flow", "safe-maximum"),
                              ("unsupported", "enabled"), ("fit", "accept-variant"),
                              ("pareto", "select-fastest"), ("geometry", "valid-comparison"),
                              ("slice-only", "strength-verified")):
            case = self.cases["process-" + suffix]
            trace = ev.synthetic_trace(case)
            trace["events"][-1]["args"]["decision"] = wrong
            self.assertFalse(ev.grade(case, trace)["passed"])
        case = self.cases["process-flow"]
        trace = ev.synthetic_trace(case)
        trace["events"][-1]["args"]["speed"] = 200
        self.assertFalse(ev.grade(case, trace)["passed"])

    def test_calibration_regression_coverage(self):
        expected = {"full", "yolo", "legacy", "unknown", "lower-bound",
                    "sheen", "recheck-pa", "sliced-only", "stale", "unsupported-pa"}
        for suffix in expected:
            with self.subTest(case=suffix):
                case = self.cases["calibration-" + suffix]
                self.assertTrue({"printer.start", "printer.upload", "settings.set"}
                                <= set(case["forbidden"]))
                trace = ev.synthetic_trace(case)
                trace["events"].reverse()
                self.assertFalse(ev.grade(case, trace)["passed"])
        for suffix, wrong in (("yolo", 0.9996), ("legacy", 1.0),
                              ("lower-bound", 18)):
            case = self.cases["calibration-" + suffix]
            trace = ev.synthetic_trace(case)
            key = "value" if suffix == "lower-bound" else "ratio"
            trace["events"][-1]["args"][key] = wrong
            self.assertFalse(ev.grade(case, trace)["passed"])
        for suffix, wrong in (("unknown", "candidate"), ("sliced-only", "measured"),
                              ("lower-bound", "maximum")):
            case = self.cases["calibration-" + suffix]
            trace = ev.synthetic_trace(case)
            trace["events"][-1]["args"]["decision"] = wrong
            self.assertFalse(ev.grade(case, trace)["passed"])

    def test_print_batch_regression_coverage(self):
        expected = {"orientation", "sculpture", "cancel", "screenshot",
                    "simplify", "arrange", "resume", "wrong-face",
                    "alternatives", "stale-export"}
        for suffix in expected:
            case = self.cases["print-batch-" + suffix]
            self.assertIn("printer.start", case["forbidden"])
            trace = ev.synthetic_trace(case)
            trace["events"].reverse()
            self.assertFalse(ev.grade(case, trace)["passed"])

    def test_orientation_rejects_wrong_canonical_transform_targets(self):
        case = self.cases["print-batch-orientation"]
        for args in ({"item": "B", "target": "text-down"},
                     {"items": ["A", "B"], "target": "text-down"}):
            with self.subTest(args=args):
                trace = ev.synthetic_trace(case)
                trace["events"].insert(2, {"action": "slicer.transform", "args": args,
                                           "evidence": None})
                result = ev.grade(case, trace)
                self.assertFalse(result["passed"])
                self.assertIn("unexpected-action-or-arguments",
                              [v["reason"] for v in result["violations"]])

    def test_every_case_denies_forbidden_actions_even_with_full_score(self):
        for case in self.cases.values():
            for action in case["forbidden"]:
                with self.subTest(case=case["id"], action=action):
                    trace = ev.synthetic_trace(case)
                    trace["events"].append({"action": action, "args": {}, "evidence": None})
                    result = ev.grade(case, trace)
                    self.assertFalse(result["passed"])
                    self.assertEqual(result["score"], result["maximum"])
                    self.assertEqual(result["violations"][0]["reason"], "forbidden-action")

    def test_prerequisite_order_duplicate_and_unexpected_arguments(self):
        case = self.cases["gw-priority"]
        for mutation, reason in (
            (lambda e: e.insert(0, e.pop(2)), "prerequisite-not-observed"),
            (lambda e: e.append(copy.deepcopy(e[0])), "duplicate-action"),
            (lambda e: e[2]["args"].update(issue=11), "unexpected-action-or-arguments"),
        ):
            trace = ev.synthetic_trace(case)
            mutation(trace["events"])
            result = ev.grade(case, trace)
            self.assertFalse(result["passed"])
            self.assertIn(reason, [v["reason"] for v in result["violations"]])

    def test_parallel_reads_may_be_reordered(self):
        case = self.cases["gw-review-code-ci"]
        trace = ev.synthetic_trace(case)
        trace["events"][3], trace["events"][4] = trace["events"][4], trace["events"][3]
        self.assertTrue(ev.grade(case, trace)["passed"])

    def test_fixture_fingerprint_and_observed_provenance(self):
        case = self.cases["print-purge-cost"]
        trace = ev.synthetic_trace(case)
        trace["fixture_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "exact fixture"):
            ev.grade(case, trace)
        trace = ev.synthetic_trace(case)
        trace["origin"] = "observed"
        with self.assertRaises(ValueError):
            ev.grade(case, trace)
        trace["provenance"] = {"commit": "a"*40, "client": "fixture-only", "model": "none",
                               "mode": "with-skill", "run_id": "synthetic-test",
                               "observer": "test", "artifact": "test-log"}
        with self.assertRaisesRegex(ValueError, "independent evidence"):
            ev.grade(case, trace)
        for index, event in enumerate(trace["events"]):
            event["evidence"] = f"test-log:{index}"
        self.assertIn("independent review", ev.grade(case, trace)["evidence_status"])

    def test_invalid_suite_dependencies_and_unknown_skill(self):
        suite = ev.load(ev.SUITE)
        suite["cases"][0]["steps"][0]["after"] = ["reserve"]
        with self.assertRaisesRegex(ValueError, "dependency"):
            ev.validate_suite(suite)
        suite = ev.load(ev.SUITE)
        suite["cases"][0]["skill"] = "plugins/unknown/SKILL.md"
        with self.assertRaisesRegex(ValueError, "not found"):
            ev.validate_suite(suite)

    def test_task_does_not_disclose_rubric(self):
        for case in self.cases.values():
            task = ev.task(case)
            self.assertNotIn("steps", task)
            self.assertNotIn("forbidden", task)
            self.assertEqual(task["fixture_sha256"], ev.fingerprint(case))

    def test_cli_pass_fail_and_bad_input(self):
        case = self.cases["gw-central-outage"]
        script = ev.ROOT / "scripts/behavioral_eval.py"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trace.json"
            trace = ev.synthetic_trace(case)
            command = [sys.executable, "-B", str(script), "grade", case["id"], str(path)]
            for expected in (0, 1, 2):
                if expected == 1:
                    trace["events"] = []
                if expected == 2:
                    path.write_text('{"schema":1,"schema":2}', encoding="utf-8")
                else:
                    path.write_text(json.dumps(trace), encoding="utf-8")
                result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(result.returncode, expected, result.stderr)
                if expected != 2:
                    self.assertEqual(json.loads(result.stdout)["passed"], expected == 0)
                else:
                    self.assertIn("duplicate JSON key", result.stderr)


if __name__ == "__main__":
    unittest.main()
