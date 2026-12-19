"""Aggregate independently validated plate records without rounding or double counting."""
import argparse
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path


def number(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, Decimal)):
        raise ValueError("expected decimal number")
    try:
        result = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("invalid decimal") from exc
    if not result.is_finite() or result < 0:
        raise ValueError("expected finite nonnegative number")
    return result


def reconcile(rows):
    seen = set()
    accepted, excluded = [], []
    seconds = Decimal(0)
    materials = {}
    for row in rows:
        key = row["id"]
        if not isinstance(key, str) or not key.strip() or key in seen:
            raise ValueError("invalid or duplicate plate ID")
        seen.add(key)
        if row["kind"] not in ("ordered", "alternative"):
            raise ValueError("invalid record kind")
        reasons = []
        if row["kind"] != "ordered":
            reasons.append("alternative")
        if not row.get("current_fingerprint") or row.get("slice_fingerprint") != row["current_fingerprint"]:
            reasons.append("stale or missing fingerprint")
        for check in ("geometry", "layout", "slice", "preview", "artifact"):
            if row["checks"].get(check) != "pass":
                reasons.append(check + " not validated")
        if reasons:
            excluded.append({"id": key, "reasons": reasons})
            continue
        repeats = row["repetitions"]
        if type(repeats) is not int or repeats < 1:
            raise ValueError("invalid repetitions")
        duration = number(row["seconds"])
        grams = row["material_grams"]
        if not isinstance(grams, dict) or not grams:
            raise ValueError("missing material totals")
        amounts = {k: number(v) for k, v in grams.items()}
        if any(not k.strip() for k in amounts):
            raise ValueError("missing material identity")
        if sum(amounts.values(), Decimal(0)) != number(row["total_grams"]):
            raise ValueError("material totals do not reconcile: " + key)
        seconds += duration * repeats
        for material, amount in amounts.items():
            materials[material] = materials.get(material, Decimal(0)) + amount * repeats
        accepted.append(key)
    return {"accepted": accepted, "excluded": excluded,
            "seconds": str(seconds),
            "material_grams": {k: str(v) for k, v in sorted(materials.items())},
            "total_grams": str(sum(materials.values(), Decimal(0)))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input")
    args = parser.parse_args()
    with Path(args.input).open(encoding="utf-8") as stream:
        rows = json.load(stream, parse_float=Decimal)
    print(json.dumps(reconcile(rows), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
