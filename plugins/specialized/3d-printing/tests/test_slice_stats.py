import copy
import json
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import slice_stats
import print_cost


def row(**changes):
    result = dict(id="p1", kind="ordered", repetitions=3,
                  current_fingerprint="a"*64, slice_fingerprint="a"*64,
                  checks=dict.fromkeys(("geometry", "layout", "slice", "preview", "artifact"), "pass"),
                  seconds="60", material_grams={"PLA": "12.5", "PETG": "2.5"}, total_grams="15")
    result.update(changes)
    return result


class SliceStatsTests(unittest.TestCase):
    def test_handoff(self):
        result = slice_stats.reconcile([row()])
        self.assertTrue(result["cost_ready"])
        self.assertEqual(Decimal(result["total_grams"]), 45)
        self.assertEqual(Decimal(result["seconds"]), 180)
        handoff = result["cost_inputs"][0]
        plate = dict(id=handoff["id"], runs=handoff["runs"], hours=handoff["hours"],
                     machine="m", energy={"kwh": "0"}, filaments=[
                         dict(slot=k, grams=v, price_per_kg="100")
                         for k,v in handoff["material_grams"].items()],
                     outputs=[dict(sku="s", quantity=1, allocation_weight=1)],
                     labor_minutes=0, consumables=0, success_probability=1,
                     failed_attempt_cost_fraction=0)
        data = dict(currency="BRL", currency_decimals=2, electricity_per_kwh=0,
                    labor_per_hour=0, machines={"m": dict(purchase_cost=0,
                    residual_value=0, lifetime_hours=1, overhead_per_hour=0,
                    maintenance_per_hour=0)}, products={"s": dict(finishing_minutes=0,
                    packaging=0, accessories=0)}, plates=[plate],
                    order=dict(setup_minutes=0, other_cost=0))
        cost = print_cost.calculate(data)
        self.assertEqual(Decimal(cost["planned_filament_grams"]), 45)
        self.assertEqual(Decimal(cost["total_cost"]), Decimal("4.50"))

    def test_exclusions(self):
        for value in (True, "x", "a"*63, None, "b"*64):
            with self.subTest(value=value):
                result = slice_stats.reconcile([row(slice_fingerprint=value)])
                self.assertFalse(result["accepted"])
                self.assertFalse(result["cost_ready"])
        self.assertFalse(slice_stats.reconcile([row(checks={})])["cost_ready"])
        self.assertTrue(slice_stats.reconcile([row(), row(id="alt", kind="alternative")])["cost_ready"])

    def test_invalid(self):
        for changes in (dict(id=" p"), dict(repetitions=True), dict(seconds="0"),
                        dict(seconds="1e1000000"), dict(material_grams={"PLA":"0"}, total_grams="0"),
                        dict(material_grams={"PLA":"1000000000","PETG":"0.0000000000000000001"}, total_grams="1000000000")):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                slice_stats.reconcile([row(**changes)])
        with self.assertRaises(ValueError):
            slice_stats.reconcile([row(), row()])

    def test_incompatible(self):
        result = slice_stats.reconcile([row(), row(id="p2", seconds="0.000000001")])
        self.assertFalse(result["cost_ready"])
        self.assertEqual(result["cost_incompatible"][0]["id"], "p2")

    def test_duplicate_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            path.write_text('[{"id":"a","id":"b"}]', encoding="utf-8")
            run = subprocess.run([sys.executable, str(SCRIPTS / "slice_stats.py"), str(path)],
                                 capture_output=True, text=True)
            self.assertNotEqual(run.returncode, 0)
            self.assertFalse(run.stdout)
            self.assertIn("duplicate JSON key", run.stderr)

    def test_order_limits(self):
        rows = [row(id=f"p{i}", repetitions=1) for i in range(print_cost.MAX_ENTRIES)]
        self.assertTrue(slice_stats.reconcile(rows)["cost_ready"])
        result = slice_stats.reconcile(rows + [row(id="extra")])
        self.assertFalse(result["cost_ready"])
        self.assertIn("calculator plate limit exceeded", result["cost_order_limits"])
        result = slice_stats.reconcile([row(repetitions=print_cost.MAX_UNITS), row(id="extra")])
        self.assertFalse(result["cost_ready"])
        self.assertIn("calculator minimum output quantity limit exceeded", result["cost_order_limits"])
