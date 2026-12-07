"""Deterministic FDM/FFF order costing. JSON in, JSON out; no external dependencies."""
import argparse
import json
import re
import sys
from collections import defaultdict
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_HALF_UP, localcontext
from pathlib import Path

D = Decimal
ZERO = D(0)
ONE = D(1)
MAX_INPUT_BYTES = 1024 * 1024
MAX_NUMBER = D("1000000000")
MAX_UNITS = 1_000_000
MAX_ENTRIES = 1000
COMPONENTS = ("filament", "electricity", "depreciation", "maintenance",
              "machine_overhead", "attempt_labor", "attempt_consumables",
              "failure_reserve", "finishing_labor", "packaging", "accessories",
              "order_setup_labor", "order_other")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(obj, required, label, optional=()):
    require(isinstance(obj, dict), f"{label}: expected object")
    missing = set(required) - obj.keys()
    extra = obj.keys() - set(required) - set(optional)
    require(not missing and not extra,
            f"{label}: missing {sorted(missing)}, unknown {sorted(extra)}")
    return obj


def number(value, label, *, positive=False, maximum=MAX_NUMBER):
    require(not isinstance(value, bool) and isinstance(value, (str, int, Decimal)),
            f"{label}: expected decimal number or decimal string")
    try:
        n = D(value)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{label}: invalid decimal") from exc
    require(n.is_finite(), f"{label}: non-finite number")
    require(ZERO <= n <= maximum, f"{label}: out of range")
    require(n.as_tuple().exponent >= -8, f"{label}: at most eight decimal places")
    require(not positive or n > ZERO, f"{label}: must be positive")
    return n


def integer(value, label, minimum=1, maximum=MAX_UNITS):
    require(type(value) is int and minimum <= value <= maximum,
            f"{label}: expected integer from {minimum} to {maximum}")
    return value


def identifier(value, label):
    require(isinstance(value, str) and value.strip() == value and 0 < len(value) <= 128
            and not any(ord(c) < 32 or ord(c) == 127 for c in value),
            f"{label}: invalid identifier")
    return value


def entries(value, label):
    require(isinstance(value, list) and 0 < len(value) <= MAX_ENTRIES,
            f"{label}: expected 1 to {MAX_ENTRIES} entries")
    return value


def registry(value, label):
    require(isinstance(value, dict) and 0 < len(value) <= MAX_ENTRIES,
            f"{label}: expected nonempty registry")
    for key in value:
        identifier(key, label)
    return value


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


def load(path):
    with Path(path).open("rb") as stream:
        data = stream.read(MAX_INPUT_BYTES + 1)
    require(len(data) <= MAX_INPUT_BYTES, "input size limit exceeded")
    return json.loads(data.decode("utf-8-sig"), parse_float=D,
                      object_pairs_hook=unique_pairs, parse_constant=reject_constant)


def machine_rates(machine):
    fields(machine, ("purchase_cost", "residual_value", "lifetime_hours", "overhead_per_hour"),
           "machine", ("maintenance_per_hour", "maintenance_schedule"))
    require(("maintenance_per_hour" in machine) != ("maintenance_schedule" in machine),
            "machine: choose exactly one of maintenance_per_hour or maintenance_schedule")
    purchase = number(machine["purchase_cost"], "purchase_cost")
    residual = number(machine["residual_value"], "residual_value")
    require(residual <= purchase, "residual_value exceeds purchase_cost")
    life = number(machine["lifetime_hours"], "lifetime_hours", positive=True)
    maintenance = ZERO
    if "maintenance_per_hour" in machine:
        maintenance = number(machine["maintenance_per_hour"], "maintenance_per_hour")
    else:
        seen = set()
        for service in entries(machine["maintenance_schedule"], "maintenance_schedule"):
            fields(service, ("name", "cost", "interval_hours"), "maintenance item")
            name = identifier(service["name"], "maintenance name")
            require(name not in seen, "duplicate maintenance item")
            seen.add(name)
            maintenance += number(service["cost"], "maintenance cost") / number(
                service["interval_hours"], "maintenance interval_hours", positive=True)
    return {"depreciation": (purchase - residual) / life,
            "maintenance": maintenance,
            "machine_overhead": number(machine["overhead_per_hour"], "overhead_per_hour")}


def unit_costs(product, labor_rate):
    fields(product, ("finishing_minutes", "packaging", "accessories"), "product")
    return {"finishing_labor": number(product["finishing_minutes"], "finishing_minutes") * labor_rate / 60,
            "packaging": number(product["packaging"], "packaging"),
            "accessories": number(product["accessories"], "accessories")}


def plate_cost(plate, machines, products, labor_rate, tariff):
    fields(plate, ("id", "machine", "runs", "hours", "energy", "filaments", "outputs",
                   "labor_minutes", "consumables", "success_probability",
                   "failed_attempt_cost_fraction"), "plate")
    name = identifier(plate["id"], "plate id")
    machine = identifier(plate["machine"], "machine id")
    require(machine in machines, f"{name}: unknown machine")
    runs = integer(plate["runs"], "runs")
    hours = number(plate["hours"], "hours", positive=True)
    energy = plate["energy"]
    fields(energy, (), "energy", ("kwh", "average_watts"))
    require(len(energy) == 1, "energy: choose exactly one of kwh or average_watts")
    kwh = (number(energy["kwh"], "kwh") if "kwh" in energy
           else number(energy["average_watts"], "average_watts") * hours / 1000)
    grams, material_cost, slots = ZERO, ZERO, set()
    materials = []
    for material in entries(plate["filaments"], "filaments"):
        fields(material, ("slot", "grams", "price_per_kg"), "filament")
        slot = identifier(material["slot"], "slot")
        require(slot not in slots, f"{name}: duplicate filament slot")
        slots.add(slot)
        mass = number(material["grams"], "grams")
        price = number(material["price_per_kg"], "price_per_kg")
        cost = mass * price / 1000
        grams += mass
        material_cost += cost
        materials.append((slot, mass, cost))
    require(grams > ZERO, f"{name}: total filament grams must be positive")
    attempt = {"filament": material_cost, "electricity": kwh * tariff,
               "attempt_labor": number(plate["labor_minutes"], "labor_minutes") * labor_rate / 60,
               "attempt_consumables": number(plate["consumables"], "consumables")}
    attempt.update({key: rate * hours for key, rate in machines[machine].items()})
    success = number(plate["success_probability"], "success_probability", positive=True, maximum=ONE)
    failed_fraction = number(plate["failed_attempt_cost_fraction"], "failed_attempt_cost_fraction", maximum=ONE)
    expected_failures = D(runs) * (ONE - success) / success
    reserve = sum(attempt.values(), ZERO) * expected_failures * failed_fraction
    allocated = {key: amount * runs for key, amount in attempt.items()}
    allocated["failure_reserve"] = reserve
    outputs = {}
    for output in entries(plate["outputs"], "outputs"):
        fields(output, ("sku", "quantity", "allocation_weight"), "output")
        sku = identifier(output["sku"], "sku")
        require(sku in products and sku not in outputs, f"{name}: unknown or duplicate SKU")
        qty = integer(output["quantity"], "quantity") * runs
        require(qty <= MAX_UNITS, "output quantity limit exceeded")
        outputs[sku] = (qty, number(output["allocation_weight"], "allocation_weight", positive=True))
    weight = sum((v[1] for v in outputs.values()), ZERO)
    return {"id": name, "runs": runs, "hours": hours * runs,
            "expected_attempts": D(runs) / success, "kwh": kwh * runs,
            "grams": grams * runs, "materials": materials, "attempt": attempt,
            "allocated": allocated, "outputs": outputs, "weight": weight,
            "reserve": reserve}


def calculate(data):
    with localcontext() as ctx:
        ctx.prec = 50
        return _calculate(data)


def _calculate(data):
    fields(data, ("currency", "currency_decimals", "electricity_per_kwh", "labor_per_hour",
                  "machines", "products", "plates", "order"), "order input", ("pricing",))
    currency = data["currency"]
    require(isinstance(currency, str) and re.fullmatch(r"[A-Z]{3}", currency),
            "currency: expected three uppercase letters")
    digits = integer(data["currency_decimals"], "currency_decimals", 0, 4)
    quantum = ONE.scaleb(-digits)

    def money(value, rounding=ROUND_HALF_UP):
        return format(value.quantize(quantum, rounding=rounding), "f")

    def metric(value):
        return format(value.quantize(D("0.000001"), rounding=ROUND_HALF_UP), "f")

    def breakdown(values):
        return {key: money(values.get(key, ZERO)) for key in COMPONENTS}

    tariff = number(data["electricity_per_kwh"], "electricity_per_kwh")
    labor_rate = number(data["labor_per_hour"], "labor_per_hour")
    machines = {k: machine_rates(v) for k, v in registry(data["machines"], "machines").items()}
    products = {k: unit_costs(v, labor_rate) for k, v in registry(data["products"], "products").items()}
    order = fields(data["order"], ("setup_minutes", "other_cost"), "order")
    order_cost = {"order_setup_labor": number(order["setup_minutes"], "setup_minutes") * labor_rate / 60,
                  "order_other": number(order["other_cost"], "other_cost")}
    totals = defaultdict(lambda: ZERO)
    costs = defaultdict(lambda: defaultdict(lambda: ZERO))
    quantities = defaultdict(int)
    plates = []
    ids = set()
    for raw in entries(data["plates"], "plates"):
        plate = plate_cost(raw, machines, products, labor_rate, tariff)
        name = plate["id"]
        require(name not in ids, "duplicate plate id")
        ids.add(name)
        for sku, (qty, weight) in plate["outputs"].items():
            quantities[sku] += qty
            require(sum(quantities.values()) <= MAX_UNITS, "order quantity limit exceeded")
            for key, amount in plate["allocated"].items():
                costs[sku][key] += amount * weight / plate["weight"]
            for key, amount in products[sku].items():
                costs[sku][key] += amount * qty
        for key in ("hours", "kwh", "grams", "expected_attempts"):
            totals[key] += plate[key]
        plates.append({"id": name, "successful_runs": plate["runs"],
                       "planned_machine_hours": metric(plate["hours"]),
                       "planned_kwh": metric(plate["kwh"]),
                       "planned_filament_grams": metric(plate["grams"]),
                       "expected_attempts": metric(plate["expected_attempts"]),
                       "filaments_per_attempt": [{"slot": slot, "grams": metric(mass), "cost": money(cost)}
                                                 for slot, mass, cost in plate["materials"]],
                       "successful_attempt_cost": money(sum(plate["attempt"].values(), ZERO)),
                       "failure_reserve": money(plate["reserve"]),
                       "expected_repeatable_cost": money(sum(plate["allocated"].values(), ZERO)),
                       "allocation": {sku: {"saleable_units": qty,
                                           "share": metric(weight / plate["weight"])}
                                      for sku, (qty, weight) in sorted(plate["outputs"].items())}})
    qty = sum(quantities.values())
    for sku, count in quantities.items():
        for key, amount in order_cost.items():
            costs[sku][key] += amount * count / qty
    total_components = {key: sum((v[key] for v in costs.values()), ZERO) for key in COMPONENTS}
    total = sum(total_components.values(), ZERO)
    pricing = data.get("pricing")
    if "pricing" in data:
        fields(pricing, ("fee_rate", "tax_rate", "fixed_sales_fee", "target_margin"), "pricing")
        fee = number(pricing["fee_rate"], "fee_rate", maximum=ONE)
        tax = number(pricing["tax_rate"], "tax_rate", maximum=ONE)
        margin = number(pricing["target_margin"], "target_margin", maximum=ONE)
        fixed = number(pricing["fixed_sales_fee"], "fixed_sales_fee")
        require(fee + tax + margin < ONE, "fee + tax + margin must be below one")
    rows = []
    quoted_revenue = ZERO
    for sku, count in sorted(quantities.items()):
        sku_total = sum(costs[sku].values(), ZERO)
        unit = sku_total / count
        row = {"sku": sku, "saleable_units": count, "costs": breakdown(costs[sku]),
               "total_cost": money(sku_total), "unit_cost": money(unit)}
        if pricing is not None:
            basis = unit + fixed / qty
            floor = D(money(basis / (ONE - fee - tax), ROUND_CEILING))
            quote = D(money(basis / (ONE - fee - tax - margin), ROUND_CEILING))
            row["break_even_unit_price"] = money(floor)
            row["target_unit_price"] = money(quote)
            quoted_revenue += quote * count
        rows.append(row)
    result = {"currency": currency, "saleable_units": qty, "plates": plates,
              "planned_machine_hours": metric(totals["hours"]),
              "planned_kwh": metric(totals["kwh"]),
              "planned_filament_grams": metric(totals["grams"]),
              "expected_attempts": metric(totals["expected_attempts"]),
              "machine_rates_per_hour": {name: {key: metric(value) for key, value in rates.items()}
                                         for name, rates in sorted(machines.items())},
              "costs": breakdown(total_components), "total_cost": money(total),
              "average_unit_cost": money(total / qty), "products": rows,
              "allocation_policy": "plate weights; shared order costs and fixed sales fee by saleable unit",
              "notes": ["Planned physical metrics exclude failed attempts; failure reserve estimates their cost.",
                        "Displayed monetary components are independently rounded; totals use unrounded amounts.",
                        "Estimate assumes whole-plate failures with no saleable salvage."]}
    if pricing is not None:
        profit = quoted_revenue * (ONE - fee - tax) - fixed - total
        result["pricing"] = {"order_revenue_at_target_unit_prices": money(quoted_revenue),
                             "expected_profit": money(profit),
                             "expected_margin": metric(profit / quoted_revenue) if quoted_revenue else None,
                             "target_margin": metric(margin),
                             "fixed_sales_fee": money(fixed),
                             "revenue_fees_and_taxes": money(quoted_revenue * (fee + tax))}
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="UTF-8 order JSON; all amounts in one currency")
    args = parser.parse_args(argv)
    try:
        result = calculate(load(args.input))
        print(json.dumps(result, ensure_ascii=True, indent=2, allow_nan=False))
    except (OSError, ValueError, TypeError, InvalidOperation, RecursionError) as exc:
        print(f"Print costing failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
