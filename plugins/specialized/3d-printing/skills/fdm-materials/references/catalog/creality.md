# Creality
## Hyper PETG (non-CF)
Rechecked 2026-12-20. The [Creality-branded TDS v1.0](https://3d.nice-cdn.com/upload/file/23_TDS_HYPER_PETG_EN_.pdf) is on a third-party CDN; manufacturer-hosted copy and exact lot applicability remain unconfirmed. The [manufacturer VIP catalog](https://mvip.creality.com/en/goods/goodsDetail/2234) identifies black PN 3301030043, white 3301030040, gray 3301030068, transparent 3301030042 and red 3301030072. The [official store](https://store.creality.com/products/hyper-series-petg-3d-printing-filament-1kg) confirms the named product.

| Property | TDS v1.0 reported value | Locator/context |
|---|---|---|
| Nozzle / bed | 220–260 / 70–80 °C | pp1–2, printing conditions |
| Part cooling | 0–50% | p2 |
| Linear speed | 40–300 mm/s | pp1–2, not measured volumetric flow |
| Density | 1.27 g/cm³ at 21.5 °C | p1 ASTM D792 |
| Vicat | 83 °C | p1 ASTM D1525 |
| HDT | 74.5 °C | p1 ASTM D648; load missing |
| Melt index | 12 g/10 min | p1, 190 °C / 2.16 kg |
| Tensile XY / elongation XY | 48 MPa / 10% | p1 ASTM D638, 100% infill noted; Z unknown |
| Young's modulus XY / flexural modulus | 3500 / 2200 MPa | p1 ASTM D638 / D790 |
| Notched impact | 6 kJ/m² | p1 ASTM D256; specimen conditioning unclear |

The unnotched impact entry has an inconsistent MPa unit; exclude it from quantitative comparison pending clarification. HDT and Vicat are not service-temperature limits. No physical calibration or design allowables.

Sources conflict: the [UK commercial product listing](https://www.crealityofficial.co.uk/products/creality-hyper-petg-3d-printer-filaments-on-sale) lists 190–260 °C nozzle, 45 °C bed, up to 600 mm/s, drying at 50 °C for more than 8 h. The [Brazil listing for white PN 3301030040](https://crealitybrasil.com.br/products/filamento-petg-para-impressora-3d-creality-hyper-petg-1-kg-rolo-1-75-mm-branco) gives 190–260 °C, bed 45 °C, 50–300 mm/s. The [manufacturer family guide](https://uatstore.creality.com/blogs/basics/petg-filament-guide-settings-strength-stringing-best-uses) lists PETG drying 60 °C / 8–12 h and Hyper PETG advertised up to 300 mm/s. The TDS specifies dry storage, not drying temperature/time. These are separate source contexts, not interchangeable values. Do not average, choose the fastest, or treat the mirrored TDS as confirmed for the current spool. Request label/PN/lot, resolve conflicting recommendations with supplier, check dryer/spool and plate limits. Retraction, flow, release guidance and exact drying for the current spool remain unqualified.

## Hyper PETG-CF (distinct reinforced product)
[Official product specifications](https://store.creality.com/products/hyper-petg-cf-3d-printing-filament-1kg?variant=52208032940397), retrieved 2026-12-20: nozzle 240–260 °C, bed 70–90 °C, fan 80%, advertised 30–300 mm/s, density 1.24 g/cm³; tensile XY 44.9 MPa (method/conditioning unspecified). Manufacturer calls for wear-resistant nozzle and carbon-silicon crystal or PEI plate; confirm actual plate release instructions. Drying and physical limits pending. Do not transfer to non-CF.
## Hyper PLA
[Official K1 series parameter guide](https://store.creality.com/blogs/all/k1-k1-max-printing-parameter-settings), section 4, Hyper PLA row, verified 2026-12-20: K1-specific nozzle 220 °C, bed 45 °C, speed 300 mm/s at 0.2 mm layer, flow 23 mm³/s, model fan 100%, auxiliary fan 80%. Not transferable to other printers or measured user limits. Exact SKU TDS, drying, density and mechanical data pending.
Other PLA/PETG variants: exact sources pending.

Package-label evidence from a white 1.75 mm, 1 kg Hyper-PETG sample reports nozzle 220–260 °C, corroborating only that TDS field. PN, lot, revision and other operating parameters remain unconfirmed. This is label evidence, not independent manufacturer verification or a calibrated profile.
