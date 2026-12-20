"""Aggregate independently validated plate records without rounding or double counting."""
import argparse
import json
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path

from print_cost import MAX_ENTRIES, MAX_UNITS, identifier, number as cost_number


def number(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, Decimal)):
        raise ValueError("expected decimal number")
    try:
        result = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("invalid decimal") from exc
    if not result.is_finite() or result < 0:
        raise ValueError("expected finite nonnegative number")
    if len(result.as_tuple().digits) > 64 or not -64 <= result.as_tuple().exponent <= 64 or result.adjusted() > 64:
        raise ValueError("decimal outside supported bounds")
    return result


def fingerprint(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def reconcile(rows):
    if not isinstance(rows, list) or len(rows) > 10000:
        raise ValueError("expected at most 10000 rows")
    with localcontext() as ctx:
        ctx.prec = 256
        return _reconcile(rows)


def _reconcile(rows):
    seen = set()
    accepted, excluded, cost_inputs, cost_incompatible = [], [], [], []
    seconds = Decimal(0)
    materials = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("checks"), dict):
            raise ValueError("invalid row or checks")
        key = row["id"]
        identifier(key, "plate ID")
        if key in seen:
            raise ValueError("invalid or duplicate plate ID")
        seen.add(key)
        if row["kind"] not in ("ordered", "alternative"):
            raise ValueError("invalid record kind")
        reasons = []
        if row["kind"] != "ordered":
            reasons.append("alternative")
        if not fingerprint(row.get("current_fingerprint")) or not fingerprint(row.get("slice_fingerprint")) or row.get("slice_fingerprint") != row["current_fingerprint"]:
            reasons.append("stale or missing fingerprint")
        for check in ("geometry", "layout", "slice", "preview", "artifact"):
            if row["checks"].get(check) != "pass":
                reasons.append(check + " not validated")
        if reasons:
            excluded.append({"id": key, "reasons": reasons})
            continue
        repeats = row["repetitions"]
        if type(repeats) is not int or not 1 <= repeats <= 1000000:
            raise ValueError("invalid repetitions")
        duration = number(row["seconds"])
        if duration <= 0:
            raise ValueError("duration must be positive")
        grams = row["material_grams"]
        if not isinstance(grams, dict) or not grams or len(grams) > 1000:
            raise ValueError("missing material totals")
        amounts = {k: number(v) for k, v in grams.items()}
        for k in amounts:
            identifier(k, "material identity")
        if sum(amounts.values(), Decimal(0)) != number(row["total_grams"]):
            raise ValueError("material totals do not reconcile: " + key)
        if sum(amounts.values(), Decimal(0)) <= 0:
            raise ValueError("total material must be positive")
        try:
            hours = (duration / 3600).quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP)
            cost_number(hours, "hours", positive=True)
            for amount in amounts.values():
                cost_number(amount, "grams")
            cost_inputs.append({"id": key, "runs": repeats, "hours": str(hours),
                                "material_grams": {k: str(v) for k, v in amounts.items()},
                                "raw_seconds": str(duration),
                                "duration_error_seconds": str((hours * 3600 - duration) * repeats)})
        except ValueError as exc:
            cost_incompatible.append({"id": key, "reason": str(exc)})
        seconds += duration * repeats
        for material, amount in amounts.items():
            materials[material] = materials.get(material, Decimal(0)) + amount * repeats
        accepted.append(key)
    order_limits = []
    if len(cost_inputs) > MAX_ENTRIES:
        order_limits.append("calculator plate limit exceeded")
    if sum(row["runs"] for row in cost_inputs) > MAX_UNITS:
        order_limits.append("calculator minimum output quantity limit exceeded")
    return {"accepted": accepted, "excluded": excluded,
            "cost_inputs": cost_inputs, "cost_incompatible": cost_incompatible,
            "cost_order_limits": order_limits,
            "cost_ready": bool(accepted) and not order_limits and not cost_incompatible and not any(
                any(reason != "alternative" for reason in row["reasons"])
                and "alternative" not in row["reasons"] for row in excluded),
            "seconds": str(seconds),
            "material_grams": {k: str(v) for k, v in sorted(materials.items())},
            "total_grams": str(sum(materials.values(), Decimal(0)))}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError("invalid JSON constant: " + value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input")
    args = parser.parse_args()
    try:
        with Path(args.input).open("rb") as stream:
            raw = stream.read(16 * 1024 * 1024 + 1)
        if len(raw) > 16 * 1024 * 1024:
            raise ValueError("input exceeds 16 MiB")
        rows = json.loads(raw.decode("utf-8"), parse_float=Decimal,
                          object_pairs_hook=unique_object, parse_constant=reject_constant)
        result = reconcile(rows)
    except (ValueError, KeyError, TypeError, OSError, RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
