"""Offline regression tests for explicit print costing and sale prices."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import print_cost as pc


def fixture():
    return {"currency": "BRL", "currency_decimals": 2,
            "electricity_per_kwh": "1", "labor_per_hour": "60",
            "machines": {"m": {"purchase_cost": 1000, "residual_value": 100,
                               "lifetime_hours": 900, "maintenance_per_hour": "0.5",
                               "overhead_per_hour": "0.5"}},
            "products": {"a": {"finishing_minutes": 1, "packaging": "0.5", "accessories": "0.5"}},
            "plates": [{"id": "p", "machine": "m", "runs": 1, "hours": 2,
                        "energy": {"average_watts": 100},
                        "filaments": [{"slot": "PLA", "grams": 100, "price_per_kg": 80}],
                        "outputs": [{"sku": "a", "quantity": 2, "allocation_weight": 1}],
                        "labor_minutes": 5, "consumables": "0.8",
                        "success_probability": 1, "failed_attempt_cost_fraction": 1}],
            "order": {"setup_minutes": 2, "other_cost": 1}}


class CostTests(unittest.TestCase):
    def test_exact_cost_breakdown(self):
        r = pc.calculate(fixture())
        self.assertEqual(r["plates"][0]["successful_attempt_cost"], "18.00")
        self.assertEqual(r["costs"]["filament"], "8.00")
        self.assertEqual(r["costs"]["electricity"], "0.20")
        self.assertEqual(r["costs"]["depreciation"], "2.00")
        self.assertEqual(r["costs"]["maintenance"], "1.00")
        self.assertEqual(r["costs"]["machine_overhead"], "1.00")
        self.assertEqual(r["costs"]["attempt_labor"], "5.00")
        self.assertEqual(r["costs"]["finishing_labor"], "2.00")
        self.assertEqual(r["total_cost"], "25.00")
        self.assertEqual(r["average_unit_cost"], "12.50")
        self.assertNotIn("pricing", r)

    def test_maintenance_schedule_equivalent_to_hourly_rate(self):
        d = fixture()
        machine = d["machines"]["m"]
        del machine["maintenance_per_hour"]
        machine["maintenance_schedule"] = [
            {"name": "Nozzle", "cost": 30, "interval_hours": 100},
            {"name": "Service", "cost": 40, "interval_hours": 200},
        ]
        r = pc.calculate(d)
        self.assertEqual(r["machine_rates_per_hour"]["m"]["maintenance"], "0.500000")
        self.assertEqual(r["total_cost"], "25.00")
        machine["maintenance_per_hour"] = "0.5"
        with self.assertRaisesRegex(ValueError, "exactly one"):
            pc.calculate(d)
        del machine["maintenance_per_hour"]
        machine["maintenance_schedule"][0]["interval_hours"] = 0
        with self.assertRaisesRegex(ValueError, "positive"):
            pc.calculate(d)

    def test_multiple_filaments_and_measured_energy(self):
        d = fixture()
        p = d["plates"][0]
        p["energy"] = {"kwh": "0.5"}
        p["filaments"].append({"slot": "Purge material", "grams": 20, "price_per_kg": 100})
        r = pc.calculate(d)
        self.assertEqual(r["costs"]["filament"], "10.00")
        self.assertEqual(r["costs"]["electricity"], "0.50")
        self.assertEqual(r["total_cost"], "27.30")

    def test_failed_attempts_only_repeatable_costs(self):
        d = fixture()
        p = d["plates"][0]
        p.update(runs=2, success_probability="0.8", failed_attempt_cost_fraction="0.5")
        r = pc.calculate(d)
        self.assertEqual(r["expected_attempts"], "2.500000")
        self.assertEqual(r["costs"]["failure_reserve"], "4.50")
        self.assertEqual(r["saleable_units"], 4)
        self.assertEqual(r["costs"]["order_setup_labor"], "2.00")
        self.assertEqual(r["total_cost"], "51.50")

    def test_mixed_sku_and_multiple_plates(self):
        d = fixture()
        d["products"]["b"] = {"finishing_minutes": 0, "packaging": 0, "accessories": 0}
        d["plates"][0]["outputs"].append({"sku": "b", "quantity": 1, "allocation_weight": 3})
        r = pc.calculate(d)
        self.assertEqual(r["saleable_units"], 3)
        self.assertEqual(r["products"][0]["total_cost"], "10.50")
        self.assertEqual(r["products"][1]["total_cost"], "14.50")
        second = copy.deepcopy(d["plates"][0])
        second["id"] = "p2"
        d["plates"].append(second)
        r = pc.calculate(d)
        self.assertEqual(r["saleable_units"], 6)
        self.assertEqual(r["total_cost"], "47.00")

    def test_margin_and_fixed_fee_ceiling(self):
        d = fixture()
        d["pricing"] = {"fee_rate": "0.1", "tax_rate": "0.05",
                        "fixed_sales_fee": 2, "target_margin": "0.3"}
        r = pc.calculate(d)
        self.assertEqual(r["products"][0]["break_even_unit_price"], "15.89")
        self.assertEqual(r["products"][0]["target_unit_price"], "24.55")
        self.assertEqual(r["pricing"]["order_revenue_at_target_unit_prices"], "49.10")
        self.assertGreaterEqual(pc.D(r["pricing"]["expected_margin"]), pc.D("0.3"))

    def test_zero_cost_and_currency_precision(self):
        d = fixture()
        d["currency_decimals"] = 0
        d["electricity_per_kwh"] = d["labor_per_hour"] = 0
        d["machines"]["m"].update(purchase_cost=0, residual_value=0,
                                  maintenance_per_hour=0, overhead_per_hour=0)
        d["products"]["a"].update(packaging=0, accessories=0)
        d["plates"][0]["filaments"][0]["price_per_kg"] = 0
        d["plates"][0]["consumables"] = d["order"]["other_cost"] = 0
        d["pricing"] = {"fee_rate": 0, "tax_rate": 0, "fixed_sales_fee": 0, "target_margin": 0}
        r = pc.calculate(d)
        self.assertEqual(r["total_cost"], "0")
        self.assertIsNone(r["pricing"]["expected_margin"])

    def test_invalid_plate_fields(self):
        for changes in ({"hours": 0}, {"success_probability": 0}, {"success_probability": "1.1"},
                        {"failed_attempt_cost_fraction": "-1"}, {"machine": "unknown"},
                        {"energy": {"kwh": 1, "average_watts": 2}},
                        {"runs": True}, {"consumables": "NaN"}, {"unknown": 1}):
            with self.subTest(changes=changes):
                d = fixture()
                d["plates"][0].update(changes)
                with self.assertRaises(ValueError):
                    pc.calculate(d)

    def test_missing_fields_and_invalid_rates(self):
        d = fixture()
        del d["machines"]["m"]["maintenance_per_hour"]
        with self.assertRaisesRegex(ValueError, "exactly one"):
            pc.calculate(d)
        d = fixture()
        d["machines"]["m"]["residual_value"] = 1001
        with self.assertRaisesRegex(ValueError, "residual"):
            pc.calculate(d)
        d = fixture()
        d["pricing"] = {"fee_rate": "0.5", "tax_rate": "0.2",
                        "fixed_sales_fee": 1, "target_margin": "0.3"}
        with self.assertRaisesRegex(ValueError, "below one"):
            pc.calculate(d)

    def test_duplicate_slots_and_outputs(self):
        for key in ("filaments", "outputs"):
            d = fixture()
            d["plates"][0][key] *= 2
            with self.assertRaisesRegex(ValueError, "duplicate"):
                pc.calculate(d)

    def test_input_json_and_cli(self):
        example = SCRIPTS.parent / "skills/print-cost-estimation/examples/order.json"
        r = subprocess.run([sys.executable, "-B", str(SCRIPTS / "print_cost.py"), str(example)],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["saleable_units"], 20)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text('{"currency":"BRL","currency":"USD"}', encoding="utf-8")
            r = subprocess.run([sys.executable, "-B", str(SCRIPTS / "print_cost.py"), str(path)],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 1)
            self.assertIn("duplicate JSON key", r.stderr)
            self.assertEqual(r.stdout, "")


if __name__ == "__main__":
    unittest.main()
