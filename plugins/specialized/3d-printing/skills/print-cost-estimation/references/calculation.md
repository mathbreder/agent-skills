# Input contract and calculation model

From the plugin root (Python 3.10+, standard library only):

```bash
python scripts/print_cost.py skills/print-cost-estimation/examples/order.json
```

The example is synthetic BRL pricing, not a regional price survey. Input is UTF-8 JSON, at most 1 MiB. All money is in one user-selected currency. Decimal strings or JSON numbers are accepted for measured quantities and costs (up to eight fractional digits; nonnegative, bounded); counts must be integers. Unknown fields and duplicate JSON keys fail. Specify zero explicitly if a known cost is excluded; do not substitute zero for unknown values. Currency decimals (0–4) are user-selected, not inferred. Keep private quotes and cost data outside version control. Output is JSON, written only to stdout; failure exits nonzero.

## Required fields

| Field | Meaning |
|---|---|
| currency, currency_decimals | Currency label, e.g. BRL and 2 |
| electricity_per_kwh, labor_per_hour | Effective energy tariff and hands-on labor rate |
| machines | Map machine ID to purchase_cost, residual_value, lifetime_hours (productive lifetime, positive), overhead_per_hour and exactly one of maintenance_per_hour or maintenance_schedule |
| products | Map SKU to finishing_minutes per good unit, packaging and accessories cost per good unit |
| plates | List of distinct plate IDs and attempt profiles, described below |
| order | setup_minutes (one-time labor) and other_cost (e.g. design license, shipping or overhead not elsewhere counted) |
| pricing (optional) | fee_rate, tax_rate, fixed_sales_fee for this order, target_margin; all rates are fractions of gross revenue |

Plate fields: id, machine (registry ID), runs (required successful plate repetitions), hours (occupancy per attempt, positive), energy (exactly one of kwh per attempt or average_watts), filaments (list of distinct physical slot IDs, grams consumed per attempt, price_per_kg), outputs (list of distinct sku, quantity of saleable units per successful run, allocation_weight for the whole SKU contribution to the plate), labor_minutes per attempt, consumables per attempt, success_probability (0 < p <= 1), failed_attempt_cost_fraction (0 <= f <= 1, applied uniformly to repeatable attempt costs). Slot IDs are labels, not implicit slicer indices. Each plate may have a different machine, occupancy, yield and physical material mix. Single-SKU weight can be 1. Mixed plates require explicit weights based on a justified allocation method; weights are normalized and are not multiplied by quantity again. Quantities are exact planned saleable units, not a yield discount. The model does not handle cross-plate kits, partially salvageable runs, different failure-cost fractions by component, or stochastic confidence intervals; adapt the input/model rather than asserting exactness.

## Equations

- Material per attempt = sum(grams consumed for each material × its price/kg / 1000). Convert a spool costing P with net mass M grams to P × 1000 / M; include freight in P only once. The model does not add purge/support/prime-tower waste automatically: supply inclusive grams from a current slice or measurements.
- Energy per attempt = measured kWh × tariff, or average watts × occupancy hours / 1000 × tariff. Tariff may include applicable electricity charges; do not count them again in overhead.
- Depreciation/hour = (purchase cost − residual value) / productive lifetime hours. This is a straight-line economic allocation, not a statutory accounting schedule. Maintenance/hour = planned or historical repair and replacement expenditure / productive hours over the same period. E.g. annual maintenance budget 300 / 1200 productive hours = 0.25/hour. Alternatively, provide maintenance_schedule as a nonempty list of distinct items with name, cost (per service or replacement) and interval_hours (positive productive hours between services). Sum cost / interval_hours for each item, e.g. nozzles, build plates, belts, lubricant or servicing labor. Use actual machine-specific service intervals; there is no universal schedule. Do not specify both maintenance approaches or charge the same service elsewhere. Overhead/hour may cover attributable premises, software, idle capacity or insurance, provided the same cost is not also in depreciation, maintenance or other costs.
- Repeatable attempt cost A = material + electricity + hours × (depreciation/hour + maintenance/hour + overhead/hour) + hands-on minutes × labor rate / 60 + consumables.
- For R successful runs with independent probability p and average failed cost fraction f: expected attempts = R/p, expected failed attempts = R(1−p)/p, expected failure reserve = A × R(1−p)/p × f. Expected repeatable production cost = A × R + reserve. A failure reserve is not a profit margin. Do not also divide the final unit count by p. For actual job costing, enter consumed costs only once, set p=1 and use observed good-unit output; if failures cannot be attributed to successful plates, model their costs separately in order.other_cost.
- Allocate each plate's repeatable cost and reserve across its SKUs in proportion to their weights. Add finishing labor, packaging and accessories per saleable unit. Allocate one-time setup labor and other order costs by each SKU's share of total saleable units. Divide SKU total by its quantity. This is a transparent shared-cost convention, not exact marginal costing; choose weights with the user. Aggregate machine hours, kWh and grams describe planned successful runs only; expected attempts and failure reserve are shown separately because a failed attempt's physical consumption is not necessarily proportional across resources.
- Let C = unit cost + fixed sales fee / total saleable units; r = fee_rate + tax_rate; m = target_margin. Break-even unit price = C/(1−r). Target price = C/(1−r−m). Require r+m < 1. Round both prices upward to currency precision; calculate expected order profit from the resulting quoted revenue less proportional fees/taxes, fixed sales fee and full production cost. Margin = profit/revenue, not profit/cost. If no pricing object, do not calculate sale prices. The fixed sales fee is charged once per order, not per plate. Enter an effective revenue-based tax rate only if appropriate to the seller's actual regime; other tax structures require separate treatment. Do not confuse tax on revenue with tax already included in procurement costs.

Example: before fees, production cost 10 with a target margin of 30% yields 10 / 0.70 = 14.2857..., rounded upward to 14.29 at two decimals. A 30% markup gives 13.00 instead. If fees and taxes consume another 15% of revenue, the denominator is 0.55 and the same unit costs 18.19 at target margin.

## Data gathering and limitations

Record actual slicer build, plate IDs, active settings and material units; use the current slice. Total may include support, brim, flushing and tower already. Use per-slot grams and reconcile with the displayed total. The existing Orca slicing skill documents discovery and slice validity. No native G-code parsing or price lookup is performed by this calculator. It supports manually normalized inputs from any slicer, including Bambu Studio. Never scrape customer quotes or use estimated power as a measured reading. Report data provenance, rounding and uncertainty. Compare low/base/high scenarios by changing explicit inputs in separate copies; do not claim probability bounds. The script does not verify tax compliance or physical print readiness, and does not operate hardware.

Monetary output uses Decimal with 50-digit working precision. Each displayed cost is rounded independently, so small discrepancies between displayed components and displayed totals are possible. Prices are rounded upward before computing expected revenue/profit. Extreme inputs may fail rather than produce unrepresentable output. A zero-cost order is allowed only if the explicit inputs lead to zero; zero revenue has no defined margin.
