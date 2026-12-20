# Material reference matrix

Scope: stock Ender-3 V3 KE with 0.4 mm nozzle, verified plate and compatible firmware. Creality lists PLA, PETG, TPU95A, ABS and ASA; listing does not guarantee successful printing of every formulation. Nominal nozzle/bed ceilings are 300/100°C, not recommended setpoints. Check the actual hardware and filament datasheet.

| Material | Starting strategy | Qualification focus |
|---|---|---|
| PLA | Compatible PLA preset; manufacturer temperature range; adequate part cooling | Small features, bridging, sheen, flow ceiling and first layer |
| PETG | Compatible PETG preset; dry as directed; verify plate release guidance | Stringing, adhesion, cooling vs bonding, flow and support release |
| TPU95A | Compatible flexible preset; conservative feed and acceleration; avoid aggressive retraction | Feed buckling, spool drag, low-flow consistency and dimensions |
| ABS | Compatible ABS preset only if thermal environment and ventilation are suitable | Warping, layer bonding, emissions and dimensional shrinkage |
| ASA | Compatible ASA preset only if thermal environment and ventilation are suitable | Warping, layer bonding, emissions and dimensional shrinkage |

ABS/ASA: the stock KE is open-frame. Do not infer enclosure suitability or safe electronics temperatures; verify manufacturer guidance, enclosure compatibility and ventilation/extraction. Avoid occupied poorly ventilated spaces; an enclosure alone is not emissions control. If requirements cannot be met, recommend a suitable alternative material or equipment. Never exceed hardware ratings.

No universal numerical temperature, fan, retraction, acceleration or volumetric targets are asserted. Record actual filament-specific ranges from technical data and installed presets; use measured flow with margin. PETG may adhere excessively to some surfaces; verify plate manufacturer's release guidance. TPU hardness alone does not establish feed capability.

Source: https://wiki.creality.com/en/ender-series/ender-3-v3-ke and [stock specifications](../../ke-hardware/references/specifications.md). Material-specific strategies are engineering hypotheses requiring physical qualification, not manufacturer-certified KE profiles.

## Primary evidence consulted 2026-12-20

- [Prusa PLA](https://help.prusa3d.com/article/pla_2062) and [cooling](https://help.prusa3d.com/article/cooling_127569): detail/bridges need solidification; excessive cooling can reduce bonding. Their settings are not KE presets.
- [Prusa PETG](https://help.prusa3d.com/article/petg_2059), [drying](https://help.prusa3d.com/article/drying-filament_332086) and [surface preparation](https://help.prusa3d.com/article/print-surface-preparation_686951): cooling trades detail against bonding, moisture affects extrusion, smooth PEI can be damaged by excessive adhesion. Drying table applies to Prusament and compatible spools only; actual KE plate instructions take precedence.
- [eSUN eTPU-95A TDS v4.0, Nov 2021, p2](https://au.esun3d.com/media/esun/catalog/certification/product/TPU-95A/eSUN_TPU-95A_Filament_TDS_V4.0.pdf#page=2): product-specific 220–250°C nozzle, 45–60°C bed and 20–50 mm/s on 0.4 mm nozzle with Simplify3D 4.1.2; short direct feed recommended. These are supplier examples, not KE targets. [Prusa flexible guide](https://help.prusa3d.com/article/flexible-materials_2057) supports conservative feed and surface compatibility checks. Retraction must be tested on the actual feed path, not inferred from hardness.
- [Prusa ABS](https://help.prusa3d.com/article/abs_2058) and [ASA](https://help.prusa3d.com/article/asa_1809): warping and potentially harmful emissions require suitable thermal conditions and ventilation. ASA example bed 105–110°C exceeds stock KE ceiling; reject that recipe rather than clamp and claim compatibility. Enclosure compatibility remains unverified.

For every actual product record TDS/SDS revision or access date, nozzle/bed ranges, cooling, drying/spool limits, plate/release guidance and source. Intersect supplier and verified machine limits; if no overlap or missing critical safety information, stop and request compatible alternatives. Do not transfer Prusa or eSUN example values to another formulation. Flow and retraction remain measured, not supplier-certified KE values.
