# Changelog — 3D Printing

## Unreleased

- No changes recorded.

## [0.3.0] - candidate

- Add mesh-thin-feature-repair: controlled thin-section diagnosis, isolated rounded-tip reconstruction, localized radial reinforcement, mesh/BVH validation, hash-bound collision backoff and before/after Orca MCP preview gates. Add eight synthetic regressions and optional NumPy/SciPy dependencies; local geometry and Blender 4.3.2 BVH checks passed. No live Orca MCP or physical acceptance claimed. Existing entrypoints and profiles are unchanged.

## [0.2.0] - candidate

- Updated public candidate; remaining acceptance gates unchanged.
- Add printer-neutral PLA/PETG material knowledge, provisional supplier catalog, qualification and seventeen synthetic regressions (#92); broaden supplier evidence, distinguish PETG/PETG+, preserve Hyper PETG source discrepancies, record a two-agent consultative pilot, and prepare physical acceptance and scoped deferral/resumption. Full independent source, formal observed and physical acceptance pending.

- Add integrated offline routing and structural regressions, client acceptance matrix and inherited source audit ledger (#82); independent source/PDF, client and physical acceptance pending.

- Add generic FDM troubleshooting, safety escalation, preset provenance, dependency invalidation and ten synthetic behavioral regressions; physical acceptance pending.

- Add geometry-based support and adhesion decisions, per-plate preview quality gates, pinned source evidence and twelve synthetic behavioral regressions.

- Add generic FDM process engineering, controlled comparisons, pinned feature evidence and ten synthetic behavioral regressions; live and physical acceptance pending.

- Add dependency-aware measured calibration, method-specific flow arithmetic and ten synthetic behavioral regressions; physical acceptance pending.

- Require source-derived per-plate G-code associations, slice-info indices, internal relationships and bounded text/CRC checks for sliced native exports (#52). Reconcile an independent expected printable inventory before publication; reject silently disabled plates, missing, duplicate and orphaned payloads. Live slicer acceptance remains pending.

- Added orca-fine-detail-printing: MCP-driven fine text and narrow-feature tuning, comparative slicing, layer-aligned two-color relief, experimental KE/PLA reference and behavioral acceptance scenarios. Live and physical acceptance pending.

- Made the development candidate available in the marketplace for installation and evaluation. Version and candidate release status unchanged; no verified release or live slicer/Blender acceptance claimed.

- Added opt-in strict native layout plans with exact plate/instance mapping, ordered mesh fingerprints, raw part/material metadata, transform checks and conservative world-space bounds (#29). Real slicer reopen acceptance remains pending.

- Hardened STL/3MF inspection with encoding-aware DTD/entity rejection, portable package path checks, bounded parsing and mesh budgets, memoized component expansion, depth and build limits, and synthetic adversarial regression tests (#28).

- Added mesh-segmentation: semantic/color splitting of fused meshes, reconstruction of hidden solids, adjustable FDM glue-fit joints, collision/assembly verification and export workflow. Instruction-only; live Blender and physical fit acceptance pending.

- Added print-cost-estimation: Decimal-based production and pricing calculator, material and machine costs, maintenance/depreciation, failed-attempt reserve, labor, mixed-SKU allocation, sales fees and explicit margin targets, with documentation and offline regression tests (#37).

- Consolidated the two English-language skills from PR #23 into this plugin: orcaslicer-print-planning for end-to-end production layouts and openscad-hole-wall-check for directional wall diagnosis and local repair. Preserved operation recipes, measurement references and behavioral acceptance scenarios; no live validation of these new workflows yet.

- Suite de integração OpenSCAD real com fixtures sintéticas, parâmetros, texto Unicode, include relativo, falhas em lote e conversão para ambos os backends 3MF; job dedicado Ubuntu 24.04.

- Backend Core opcional lib3mf 2.5.0, leitura estrita nativa e verificação independente de identidade e posicionamento. Testes reais da biblioteca na matriz; não equivale a validar um fatiador instalado.

## [0.1.0-dev] - candidate

- Dez skills OrcaSlicer por domínio, com descoberta MCP, cena, perfis, suportes/modificadores, multicolorido, fatiamento, calibração, CAD, automação e desenvolvimento de plugins. Referências oficiais fixadas por revisão; sem importar conteúdo AGPL. Testes reais MCP pendentes.

- Nova skill bambu-3mf independente: presets de processo, perfis locais explícitos, overrides verificados antes da publicação e exportação nativa sem fallback silencioso.

- Skills openscad-stl e generate-3mf, ferramentas Python e ponte opcional para OrcaSlicer nightly.
- Implementação independente baseada nos auxiliares fornecidos pelo usuário e especificações públicas; não importa código de bambu-3mf upstream.
- Abertura, fatiamento e integração MCP real dependem de testes com os executáveis e clientes instalados; não declarado como release verificada.
