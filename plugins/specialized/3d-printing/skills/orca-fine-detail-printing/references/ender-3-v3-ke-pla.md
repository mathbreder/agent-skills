# Experimental example: Ender-3 V3 KE, 0.4 mm nozzle, fine PLA lettering

This recipe is a starting point for a 42 mm keychain with 1.74 mm white base, 0.80 mm green embossing, approximately 3 mm Montserrat ExtraBold lettering and 0.4 mm openings. It is not measured or a native preset. User-reported spool labels: Bambu PLA Lite white 190–240 C, eSUN ePLA Pine Green 210–230 C. Verify labels and actual material before reuse.

## Process starting points

UI labels are search hints; discover live stored keys, scopes, enums and units before writing. Ranges are experimental screening ranges for this setup, not manufacturer guarantees.

| UI setting | Start | Screening range / diagnostic |
|---|---|---|
| Layer height / first layer height | 0.10 / 0.14 mm | 0.08–0.16 / 0.14–0.22 mm; align actual boundaries, inspect adhesion |
| Default / first layer width | 0.40 / 0.44 mm | 0.36–0.42 / 0.40–0.48; gaps or squish |
| Outer wall / top surface width | 0.35 / 0.35 mm | 0.32–0.40; missing or thick strokes |
| Inner wall / solid infill width | 0.40 / 0.40 mm | 0.36–0.42; voids or ridges |
| Sparse infill width | 0.42 mm | 0.40–0.45 |
| Wall generator | Arachne | Compare Classic if necessary |
| Minimum wall width | 85% of nozzle (0.34 mm) | 75–95%; check extrusion stability |
| Minimum feature size | 50% of nozzle (0.20 mm) | 25–65%; omitted or widened features |
| Wall transitioning angle / filter margin / length / distribution count | 10 degrees / 25% / 100% / 1 | Preserve defaults if unsupported; inspect transitions |
| First layer minimum wall width | 100% | 90–100%; first-layer continuity |
| Wall loops / order | 3 / Outer-Inner | 2–4; compare Inner-Outer if poor support or finish |
| Top / bottom shell layers | 5 / 5 | 4–6; check actual shell thickness |
| Sparse infill / top pattern | 100% / Monotonic line | Solid small part; inspect overlap |
| Resolution | 0.005 mm | 0.005–0.012; input mesh can already be faceted |
| XY contour / hole compensation | 0 / 0 mm | Only after diagnosis: -0.02–0 / 0–+0.04; verify sign and affected geometry |
| Elephant foot compensation | 0.10 mm, one layer | 0.05–0.20; correct Z-offset first |
| Seam position / gap | Aligned / 5% | Compare rear or painted seam if available; inspect blobs/gaps |
| Arc fitting / fuzzy skin / ironing / scarf seam | Off initially | Verify effective settings |
| Outer / inner wall speed | 25 / 45 mm/s | 20–35 / 30–60; ringing or inconsistent extrusion |
| Small perimeters | 60% (15 mm/s if relative to 25) | 40–80%; verify preview |
| Small perimeters threshold | 5 mm | 3–6; verify whether live build interprets as radius or another measure |
| First layer / first infill | 20 / 30 mm/s | 15–30 / 20–40 |
| Top / gap infill / bridge | 20 / 20 / 25 mm/s | 15–30 / 15–30 / 20–35 |
| Sparse / solid infill / travel | 80 / 60 / 180 mm/s | 50–120 / 40–80 / 150–250 |
| Normal / outer / inner acceleration | 1000 / 500 / 1000 mm/s² | 800–1800 / 300–800 / 700–1500 |
| First layer / top acceleration | 400 / 500 mm/s² | 300–600 / 300–800 |
| Sparse / solid / travel acceleration | 1500 / 1000 / 2500 mm/s² | 1000–2500 / 700–1500 / 1500–3500 |
| SCV | Preserve verified firmware setting; 3 mm/s experimental | 2–5 only if supported by current slicer/firmware; avoid conflicting jerk controls |
| Support / raft / brim | Off for fully supported flat relief | Outer brim 3–5 mm only for adhesion problems |
| Skirt | 2 loops, 3 mm distance, 1 layer | Check footprint and primer behavior |

## Filament and retraction

- Both materials: nozzle 215 C first layer and 210 C later; green starts at its actual relief layer, not build-plate first layer. Use effective per-slot temperature at transition. White screening 195–215 C; green 210–230 C within its label. If weak green-to-white bonding or underextrusion, test 215 C green.
- Textured PEI: 60 C first layer, 55 C later, screen 50–60 C; use actual bed type. Clean, check leveling and Z-offset manually.
- Preserve calibrated flow ratio and PA. If unavailable use existing compatible defaults or 1.00 flow and 0.040 PA only as explicitly experimental starting values if supported. Screen flow with actual coupons and PA with patterns; never assert calibration from preview.
- Max volumetric speed 8 mm³/s only if within known material/hotend limits; preserve a lower verified limit.
- Cooling: no fan first layer, full fan at layer 3, min/max fan 80/100%, max fan threshold 10 s, slowdown enabled including outer walls, min speed 10 mm/s; verify both time thresholds and actual preview.
- Direct drive: retraction 0.5 mm at 30 mm/s, restart 30 mm/s, extra restart 0, travel threshold 0.8 mm, retract on layer change, wipe enabled 0.8 mm with 70% before wipe, Z-hop 0 initially. Screen 0.3–0.8 mm and 25–40 mm/s; check filament overrides, drying and temperature before increasing.
- White base: 1 + 16 layers (0.14 + 16×0.10 = 1.74 mm); green relief: 8 layers (first green ends at 1.84 mm; final 2.54 mm), total 25. Layer numbering may be zero-based in API. Confirm actual geometry and events in slice, do not force a change if parts have other material boundaries.
- Example baseline reported by user: 16 layers, 2.60 mm, 13m42s, model 6.18 g, tower 1.16 g, total 7.34 g, one transition. Re-measure rather than treating these as live results.

## Physical validation (user-operated)

1. Temperature coupon/tower for each material within label range.
2. Flow coupons, then refine selected ratio; inspect gaps and ridges.
3. Pressure advance pattern with representative acceleration; inspect corner swelling and thinning.
4. Embossed text coupon: 2, 2.5, 3, 3.5 mm capitals, 0.8 mm relief; openings 0.3–0.6 mm; inspect A/R/O/6/0/+ and adhesion.
5. Combined holes 1.5–3 mm, slots 0.3–0.8 mm and short travel gaps; measure and inspect stringing. Run dedicated retraction test if needed.

Repeat calibration per material where relevant. If 0.4 mm openings remain unreliable, consider compatible physical 0.2 mm nozzle and a matching profile only after authorization and recalibration.
