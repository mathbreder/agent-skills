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
