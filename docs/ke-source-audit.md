# KE source audit ledger

Inherited evidence from merged PRs; not a fresh independent source inspection. Original user PDF title/revision/pages and bytes unavailable here; PDF claim reconciliation blocked until supplied. Do not redistribute it.

| Claim | Primary reference and locator | Evidence / disposition |
|---|---|---|
| 220×220×240, 300/100°C, 350W nominal | Creality SM-001 printed p20, [hardware specifications](../plugins/specialized/ender-3-v3-ke/skills/ke-hardware/references/specifications.md) | Manufacturer nominal, not measured; retain revision caveat |
| First layer self-check | SM-001 pp12–13 | Manufacturer procedure, physical pending |
| Periodic lubrication | SM-001 §6.2 p22 | Manufacturer procedure; fixed hours excluded |
| Adaptive mesh fresh per job and profile loading | Klipper 9ef7a5b018ce7e5c35ea1a5f25ffe332d9bf9247 docs/Bed_Mesh.md L345–395, L464–502, L525–549 | Upstream only; vendor fork pending |
| G28/M420 universal behavior, vendor z_compensate/tri_expand_mm | Same Klipper revision docs/G-Codes.md; actual vendor config missing | Unsupported universal claims excluded |
| Read-only Moonraker endpoints | Moonraker 73e8d797660c157ba5740820bef4238c5537e731 moonraker/server.py L119–122 and components/klippy_connection.py L385–400 | Upstream implementation; live KE pending |
| Frontend ports/vendor UI | Helper Script 5313e1a2d3c29a82d463d367b97c8fd4a009c602 docs/configurations/access-to-web-interface.md L13–41 | Maintainer documentation; configurable |
| F005 fixed releases | Exact release evidence missing | Excluded |
| Orca feature semantics | OrcaSlicer 77e5424215e16acd2ddee605e65001cd0a8078bf src/libslic3r/PrintConfig.cpp; generic process/preview references | Source semantics only, runtime pending |
| Material recommendations | [Supplier reference matrix](../plugins/specialized/ender-3-v3-ke/skills/ke-material-profiles/references/materials.md), eSUN TDS v4.0 p2 and Prusa guides | Product-specific evidence, no universal KE recipe |
| Fixed Z offset and production speeds | No machine-specific measurement | Excluded |

## Licensing
Repository original instruction text follows repository license; references link externally rather than bundle source code or PDF. Upstream Klipper, Moonraker, OrcaSlicer and Helper Script retain their respective licenses; do not imply repository license covers upstream materials. Supplier manuals/TDS remain third-party works. No upstream code or PDF added by this PR. Exact upstream license revisions and original PDF redistribution rights not independently audited; release gate pending. Record attribution, source revision and permission for any future copied asset before inclusion.

### Source-specific license verification targets

| Source | Revision / license locator | Status |
|---|---|---|
| Klipper | [COPYING](https://github.com/Klipper3d/klipper/blob/9ef7a5b018ce7e5c35ea1a5f25ffe332d9bf9247/COPYING) | GPL-3.0 upstream project; pinned text not independently fetched |
| Moonraker | [repository at audited revision](https://github.com/Arksine/moonraker/tree/73e8d797660c157ba5740820bef4238c5537e731) | GPL-3.0 upstream project; pinned license pending |
| OrcaSlicer | [repository at audited revision](https://github.com/OrcaSlicer/OrcaSlicer/tree/77e5424215e16acd2ddee605e65001cd0a8078bf) | AGPL-3.0 upstream project; pinned license pending |
| Helper Script | [repository at audited revision](https://github.com/Guilouz/Creality-Helper-Script/tree/5313e1a2d3c29a82d463d367b97c8fd4a009c602) | Exact license unverified |
| Creality / Prusa / eSUN | Manufacturer manual and supplier references in ledger | No redistribution permission established |

Original PDF blocker: no filename, attachment identifier or bytes in current PR or available conversation context; cannot establish page-level completeness. Request original artifact before closing #82. No claim of completed independent license audit.
