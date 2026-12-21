# Native Multi-Plate 3MF, Headless OrcaSlicer CLI & Nesting — Source & License Audit

Date: 2026-12-20  
Tracking issue: [#97](https://github.com/mathbreder/agent-skills/issues/97) (parent epic [#96](https://github.com/mathbreder/agent-skills/issues/96))  
Repository baseline: `051abe7` (`main`) → branch `feat/96-native-multiplate-3mf`

This ledger records pinned upstream revisions, verified source locators, licenses, capability limits, and dependency decisions. It strictly distinguishes:
- **Universal Core/Production 3MF rules** (from the 3MF Consortium specifications),
- **Version-specific native OrcaSlicer/Bambu Studio contracts** (verified against pinned source commits),
- **Synthetic test expectations** (verified via automated unit/regression fixtures), and
- **Real acceptance** (actual native slicer round-trip/slicing; tracked separately in [#106](https://github.com/mathbreder/agent-skills/issues/106)).

> No AGPL/LGPL/GPL upstream source code is copied or vendored into this repository. All Python implementations under `plugins/specialized/3d-printing/scripts/` are written independently under Apache-2.0 using the Python 3.10+ standard library only.

---

## 1. Pinned Specifications & Native Slicer Sources

| Source | Pinned SHA / Ref | License (verified) | Role |
|---|---|---|---|
| [3MFConsortium/spec_core](https://github.com/3MFConsortium/spec_core/tree/997b385e06f3181cf9aae0c578e0b45ccd48ccb2) | `997b385e06f3181cf9aae0c578e0b45ccd48ccb2` (v1.4.0) | BSD-2-Clause (`LICENSE` blob `2559226f9767949431b434e5176fd36b53dd5c9b`) | Universal Core 3MF OPC/XML/mesh/transform contract |
| [3MFConsortium/spec_production](https://github.com/3MFConsortium/spec_production/tree/e7b7a5ab7051d1957789ff849233c1a731f1d38f) | `e7b7a5ab7051d1957789ff849233c1a731f1d38f` (v1.2.0) | BSD-2-Clause (`LICENSE` blob `2559226f9767949431b434e5176fd36b53dd5c9b`) | Universal Production Extension (`p:path`, UUID, sub-model references) |
| [OrcaSlicer/OrcaSlicer](https://github.com/OrcaSlicer/OrcaSlicer/tree/77e5424215e16acd2ddee605e65001cd0a8078bf) | `77e5424215e16acd2ddee605e65001cd0a8078bf` | AGPL-3.0 (`LICENSE.txt` blob `dba13ed2ddf783ee8118c6a581dbf75305f816a3`) | Reference-only contract audit & external binary invocation |
| [OrcaSlicer #14718 / PR #15438](https://github.com/OrcaSlicer/OrcaSlicer/issues/14718) | Closed 2026-09-08 by PR #15438 | AGPL-3.0 (reference only) | Confirms `--load-settings`/`--load-filaments` did NOT resolve `inherits` in 2.3.0/2.4.2; silently fell back to hardcoded defaults |
| [bambulab/BambuStudio](https://github.com/bambulab/BambuStudio/tree/e80c5de18619d4a242c687fe2684c53fe4501ed9) | `e80c5de18619d4a242c687fe2684c53fe4501ed9` | AGPL-3.0 (`LICENSE` blob `dba13ed2ddf783ee8118c6a581dbf75305f816a3`) | Reference-only contract audit for Bambu compatibility |

---

## 2. Verified Native Contract Locators (OrcaSlicer `77e54242...`)

### 2.1 Application Metadata, Version Tags & Minimal Published Mode
- **Locator:** `src/libslic3r/Format/bbs_3mf.cpp` L174–178, L202–204, L4192–4208, L7325–7375.
- On read (`_handle_end_metadata`):
  - `Application` starting with `"BambuStudio-"` sets `m_is_bbl_3mf = true` and parses `m_bambuslicer_generator_version`.
  - `Application` starting with `"OrcaSlicer-"` sets `m_is_bbl_3mf = true` and parses `m_bambuslicer_generator_version`.
  - `OrcaSlicer` tag (written from OrcaSlicer 2.3.2+) parses `m_orca_slicer_version` and sets `m_is_bbl_3mf = true`.
- On write: `VERSION_BBS_3MF = 1`, `BambuStudio:3mfVersion = 1`, `Application = "BambuStudio-<SLIC3R_VERSION>"`, plus `OrcaSlicer = <SoftFever_VERSION>` unless `m_minimal_published` is true.
- **Disposition:** Version-specific native dialect rule, **not** a universal 3MF Core rule. Validators must distinguish Core/Production validity from native `is_bbl_3mf` recognition.

### 2.2 PartPlate Grid Formula & Stride
- **Locators:**
  - `src/slic3r/GUI/PartPlate.hpp` L62 (`MAX_PLATE_COUNT = 36`), L64–76 (`compute_colum_count`).
  - `src/slic3r/GUI/PartPlate.cpp` L133 (`LOGICAL_PART_PLATE_GAP = 1. / 5.`), L6027–6076 (`compute_origin`, `compute_origin_using_new_size`, `compute_shape_position`), L7064–7078 (`plate_stride_x`, `plate_stride_y`).
- Exact formula:
  - `cols = ceil(sqrt(n))` (implemented via `round(sqrt(n))` + 1 when `sqrt(n) > round(sqrt(n))`):
    - `n=1 -> 1`, `n=2 -> 2`, `n=3 -> 2`, `n=4 -> 2`, `n=5 -> 3`, `n=6 -> 3`, `n=7 -> 3`, `n=8 -> 3`, `n=9 -> 3`.
  - `stride_x = plate_width * (1.0 + 0.2) = 1.2 * plate_width`
  - `stride_y = plate_depth * (1.0 + 0.2) = 1.2 * plate_depth`
  - For 0-based plate index `i`: `row = i // cols`, `col = i % cols`, `origin = (col * stride_x, -row * stride_y, 0)`.
- **Disposition:** Verified against pinned OrcaSlicer source. Still requires independent native fixture verification across 1/2/3/4/5+ plates and non-square beds (never assume a single shared formula between generator and validator proves native behavior).

### 2.3 12-Value vs 16-Value Transforms & `assemble_item` Semantics
- **Locators:**
  - 3MF 12-value row-vector affine matrix (`m00 m01 m02 m10 m11 m12 m20 m21 m22 tx ty tz`): `bbs_3mf.cpp` L650–675 (`bbs_get_transform_from_3mf_specs_string`). Empty string -> identity; invalid token count (!= 12) silently returns identity in OrcaSlicer, so **our independent validator must reject malformed/nonfinite/singular matrices instead of silently accepting identity**.
  - `<part><metadata key="matrix">` (16-value row-major 4×4): `bbs_3mf.cpp` L5283–5392 (stored into `volume->source.transform`), L5397–5398 (`volume->set_transformation(comp_transformation * volume->get_transformation())`), L8446–8455 (serialized as `volume->get_matrix() * volume->source.transform.get_matrix()`). **Crucial finding:** the 16-value `matrix` metadata is source-frame metadata, NOT applied geometrically on top of `<component transform>` during mesh placement! Validators MUST NOT double-apply it.
  - `<assemble><assemble_item>` (12-value `transform` + 3-value `offset`): `bbs_3mf.cpp` L5047–5076 (calls `set_assemble_from_transform` and `set_offset_to_assembly`). Restoration metadata only — **NOT** applied on top of `<item transform>` during build placement.
- **Disposition:** Verified source semantics. Documented explicitly to prevent the prototype double-transform bug.

### 2.4 CLI Flags, Exit Codes, `inherits`, `.opc` & `--info`
- **Locators:** `src/OrcaSlicer.cpp` L198–247 (CLI exit code table), L2267–2519 (`load_config_file` & `inherits`), L5148–5190 (`arrange`, rotations, grounding), L6426–6431 (`--info`), L6432–6455 (`--inspect-mesh`), L6532–6534 (`--slice`).
- Key findings:
  - `--info` loads models, calls `model.add_default_instances()`, and prints basic mesh info — **it does NOT prove plate preservation, material bindings, or sliceability**.
  - `--load-settings` / `--load-filaments` did NOT resolve multi-level `inherits` in OrcaSlicer 2.3.0 / 2.4.2 (#14718); fixed upstream in PR #15438 (2026-09-08) via vendor manifests. Because installed binaries vary (e.g., local Windows `2.0.0.0` vs newer releases), our tooling resolves `inherits` explicitly into flattened JSON before invoking the CLI.
  - `CLI_SUCCESS`, `CLI_INVALID_PARAMS`, `CLI_CONFIG_FILE_ERROR`, `CLI_NO_SUITABLE_OBJECTS`, `CLI_OBJECTS_PARTLY_INSIDE`, `CLI_FILAMENT_NOT_MATCH_BED_TYPE`, `CLI_FILAMENTS_DIFFERENT_TEMP`, `CLI_GCODE_PATH_CONFLICTS`, `CLI_GCODE_PATH_IN_UNPRINTABLE_AREA`, etc., are version-specific error semantics.
  - Local Windows executable observed at `C:\Program Files\OrcaSlicer\orca-slicer.exe` (PE FileVersion `2.0.0.0`). In restricted terminal invocation, `--help` exited with `0xC0000409` (`3221226505`); real acceptance must be run and recorded explicitly in [#106](https://github.com/mathbreder/agent-skills/issues/106).

### 2.5 Universal Rules vs Version-Specific Rules

| Aspect | Classification | Handling in this plugin |
|---|---|---|
| Valid ZIP/OPC, `[Content_Types].xml`, `_rels/.rels`, unique IDs, XML escaping | **Universal** (3MF Core / OPC) | Enforced unconditionally (fail closed) |
| Finite coordinates, valid triangle indices, finite 12-value affine transform syntax (12 finite floats) | **Universal** (`MUST`, 3MF Core v1.4.0 §3.3 / §4.1) | Enforced unconditionally (`scope="universal"`) |
| Non-singular / invertible 12-value transform (`\|det\| > 0`) | **Core recommendation (`SHOULD NOT`, 3MF Core v1.4.0 §3.3) + stricter plugin geometric/print-ready policy** | Rejected by `validate_3mf_multiplate.py` under `scope="geometry"` (`TRANSFORM_SINGULAR`); explicitly **not** a universal Core `MUST NOT` prohibition |
| `p:path` on Production sub-models (`3D/Objects/*.model`) | **Universal** (3MF Production Extension) | Enforced when Production extension is used |
| Specific namespace prefix string (e.g. `p:` vs `prod:`) | **Version-specific / XML convention** | Accept any valid prefix bound to the Production URI in Core/Production validation; warn/check `p:` only under strict native dialect mode |
| Extension case (`.model` vs `.MODEL`, `.3mf` vs `.3MF`) | **Version-specific** | Normalize case safely for collision checks; flag uppercase extensions as native-compatibility warnings rather than claiming universal invalidity |
| Empty plates (`<plate>` with zero `<model_instance>`) | **Version-specific** | Rejected by default for production generation; allowed only with explicit `allow_empty_plates=True` and tracked separately from printable plates |
| `Application` tag prefix (`BambuStudio-` / `OrcaSlicer-`) & `OrcaSlicer` tag | **Version-specific** (native `bbs_3mf.cpp`) | Checked under native dialect profile, NOT as universal 3MF Core rule |
| `inherits` resolution & `.opc` packaging | **Version-specific** (Orca/Bambu CLI) | Explicitly resolved in `orca_cli.py`; cycles/missing parents fail closed |

### 2.6 Requirement-to-Evidence Traceability Matrix (#97)

| Requirement | Pinned Source / Commit / Line | Evidence Type | Status & Explicit Unverified Gaps |
|---|---|---|---|
| `Application` prefix, `OrcaSlicer` tag, `BambuStudio:3mfVersion` | OrcaSlicer `77e54242` `src/libslic3r/Format/bbs_3mf.cpp` L174–178, L202–204, L4192–4208, L7325–7375 | `source` + `synthetic` | Verified in source; real GUI reopen across multiple Orca/Bambu versions **unverified** (#106). |
| Production namespace prefix (`p:path` vs generic prefix) | OrcaSlicer `77e54242` `bbs_3mf.cpp` L332, L7259, L7614 (hardcoded `p:path` string) | `source` + `synthetic` | Verified OrcaSlicer writes/reads `p:path`; real OrcaSlicer handling of a non-`p:` XML prefix bound to the Production URI is **unverified**. |
| Extension case (`.model`, `Metadata/*.config`, `.3mf`) | OrcaSlicer `77e54242` `bbs_3mf.cpp` L216 (`MODEL_EXTENSION = ".model"`); L1704–1722, L2033–2130 (`boost::algorithm::iequals` for metadata configs) | `source` + `synthetic` | Lowercase `.model` and case-insensitive metadata config matching verified in source; real OrcaSlicer handling of uppercase `.MODEL`/`.3MF` is **unverified**. |
| Empty plates (`<plate>` with zero instances) | OrcaSlicer `77e54242` `bbs_3mf.cpp` L8518–8520 (write loop); `OrcaSlicer.cpp` L224, L6655–6664, L7149–7150 (`CLI_NO_SUITABLE_OBJECTS`) | `source` + `synthetic` | Verified CLI rejects slicing empty plates with `CLI_NO_SUITABLE_OBJECTS`; real GUI reopen/preservation of empty plates is **unverified** (#106). |
| `PartPlate` grid `n=1,2,3,4,5+`, non-square beds & stride | OrcaSlicer `77e54242` `src/slic3r/GUI/PartPlate.hpp` L62, L64–76; `PartPlate.cpp` L133, L6027–6076, L7064–7078 | `source` + `synthetic` | Formula verified in source and tested in `test_part_plate_grid.py`; real native GUI reopen for `n=2..5+` and non-square beds is **unverified** (#106). |
| 12-value affine vs 16-value `<part matrix>` vs `<assemble_item>` | 3MF Core `997b385e` §3.3 L388–392 (`SHOULD NOT` be singular); OrcaSlicer `77e54242` `bbs_3mf.cpp` L650–675, L5047–5076, L5283–5398, L8446–8455 | `source` + `synthetic` | Semantics verified in source (neither `<part matrix>` nor `<assemble_item>` is re-applied geometrically on top of `<component>`/`<item>`); singular matrix rejection is plugin `geometry` policy, not Core `MUST NOT`. |
| CLI flags, `--arrange 0/1`, `--slice 0/N`, `--info`, exit codes | OrcaSlicer `77e54242` `src/OrcaSlicer.cpp` L198–247, L5148–5190, L6426–6431, L6532–6534 | `source` + `synthetic` + `real` (CLI 2.0.0.0) | Verified in source; local Windows `OrcaSlicer 2.0.0.0` round-trip (`--arrange 0`), slice (`--slice 0`), and `--arrange 1` collapse observed in `docs/native-3mf-real-acceptance.md`. Cross-version flag parity **unverified**. |
| `inherits` resolution | OrcaSlicer `#14718` / PR `#15438`; `OrcaSlicer.cpp` L2183–2519 | `source` + `synthetic` | Confirmed historical gap in 2.3.0/2.4.2; real installed build CLI `inherits` parity on vendor profiles is **unverified** (mitigated by explicit pre-flattening in `orca_cli.py`). |
| `.opc` packaging | Upstream `.opc` serializer/deserializer **not verified in source** | `real` (local header inspection) | Local Windows `OrcaSlicer 2.0.0.0` `Creality.opc` observed with binary `ZCRO\x02\x00\x00\x00` header (not ZIP); `orca_cli.extract_opc` fails closed on non-ZIP. |
| Interactive GUI reopen, calibrated vendor profiles, physical print | N/A | Pending | Explicitly **not verified** in #97; tracked separately in [#106](https://github.com/mathbreder/agent-skills/issues/106). |

---

## 3. Upstream 3MF & Nesting Ecosystem License Audit

| Repository / Package | Pinned SHA / Status | Verified License | Key Findings & Disposition |
|---|---|---|---|
| [JeroenGar/jagua-rs](https://github.com/JeroenGar/jagua-rs) | `95ed1800e67793b18fd37b40468cb9eeab8a7588` (active, 2026-12-15) | **MPL-2.0** (`LICENSE` blob `a612ad9813b006ce81d1ee438dd784da99a54007`) | Rust 2D irregular collision detection engine (CDE). Permissive weak copyleft; external binary/reference only for now — no Rust dependency added to stdlib plugin. |
| [JeroenGar/sparrow](https://github.com/JeroenGar/sparrow) | `6186a79ecc33ba74a4b559b74eb68910c830e073` (active, 2026-11-27) | **MIT** (`LICENSE` blob `f6237a5c2b86d2ee2824c6aa983cc6975e4a39a2`) | **Verified limitation in `README.md`:** 2D irregular **strip packing** only (NOT fixed multi-bin/multi-plate!). Explicitly documents: *"Legacy orientation fields and **item holes are rejected**"* (sparrow 0.3.0 / jagua-rs 1.0.0). Reference only. |
| [skulitom/Nestbolt](https://github.com/skulitom/Nestbolt) | `35539e2e661ca75fefe16c5f817ece301daa2d7e` (active, 2026-12-20) | **MIT** (`LICENSE` blob `f1d145992217fd38d0c494a9cb9b53058d35a6c2`) | Built on `sparrow` + `jagua-rs`; adds multi-sheet & part-in-part for 2D cutting (laser/CNC). Transitive MPL-2.0 via `jagua-rs`. Reference only; sheet-cutting benchmarks are NOT FDM evidence. |
| [iyulab/u-nesting](https://github.com/iyulab/u-nesting) | `7eba77a66a4835c2b3f5997c499ce42a96b2061d` (active, 2026-12-18) | **MIT** (`LICENSE` blob `686b1b8cd17ddbe45ab732a2c8e4c556c9fa4469`) | Active nesting library/CLI. Reference only; no dependency added. |
| [tamasmeszaros/libnest2d](https://github.com/tamasmeszaros/libnest2d) | `663daa69e1d7478669f714218e27681edbc96640` (stale since 2022-11-16) | **LGPL-3.0** (`LICENSE.txt` blob `07b1d92c0e9e07904bdf81c332b69a7df54bf127`) | C++ NFP library (also vendored in slicers). Transitives typically include Boost (BSL-1.0), Clipper (BSL-1.0), NLopt (LGPL-2.1/MIT). Reference only; not vendored. |
| [secnot/rectpack](https://github.com/secnot/rectpack) | `123d57e0ef22adb5ae5f09b435c69f0589f521d1` (unmaintained since 2021-11-24) | **Apache-2.0** (`LICENSE` blob `8dada3edaf50dbc082c9a125058f25def75e625a`) | Rectangular bin packing only (MaxRects/Skyline/Guillotine). Not required; our stdlib MaxRects baseline avoids the unmaintained dependency. |
| [p-ramcharan-dev/fastrectpack](https://github.com/p-ramcharan-dev/fastrectpack) | `f474cb04e7b2c1175f6be07e819c53fa0cdb6f9a` (active, 2026-11-10) | **Apache-2.0** (`LICENSE` blob `8dada3edaf50dbc082c9a125058f25def75e625a`) | Permissive; optional external C++ accelerator for rectangular packing only (not installed; stdlib MaxRects used in CI). |
| [AngusJohnson/Clipper2](https://github.com/AngusJohnson/Clipper2) | `4be4655694d7e15e76ac6bfe9024fa534eed3428` (active, 2026-10-28) | **BSL-1.0** (`LICENSE` blob `36b7cd93cdfbac762f5be4c6ce276df2ea6305c2`) | Robust polygon boolean/offsetting library. Permissive; optional future native backend if ever approved. |
| [mikedh/trimesh](https://github.com/mikedh/trimesh) | `b185452cfbb1059bb17349df0f5f41c30d44d582` (active, 2026-12-12) | **MIT** (`LICENSE.md` blob `d0571124dc68ee63553001f17f043d19250159cc`) | Mesh processing library (optional heavy deps). Not required for core stdlib pipeline. |
| [shapely/shapely](https://github.com/shapely/shapely) | `c4948b31c7d0d74e143685944aec96fb4ec3aa17` (active, 2026-12-18) | **BSD-3-Clause** (`LICENSE.txt` blob `c2da06d68d2beb4b807017c876d03230051bc630`) | Python GEOS wrapper. Not required for core stdlib pipeline. |
| [libgeos/geos](https://github.com/libgeos/geos) | `2c43533cc0b939e819b89ef52e5df601e743e937` (active, 2026-12-15) | **LGPL-2.1** (`COPYING` blob `4362b49151d7b34ef83b3067a8f9c9f877d72a0e`) | C++ computational geometry engine (transitive dep of Shapely). Dynamic/separate only if ever used. |
| [m-esm/bambu-3mf-export](https://github.com/m-esm/bambu-3mf-export) | `ce96cc7f5dd93b93b4d706f2304dbf056da667f7` (active, 2026-08-05) | **MIT** (`LICENSE` blob `27a30d8e3e395af65cff20e187497be7fbcd905b`) | Reference workflow noting headless slice gate pattern. Not copied or vendored. |
| [Neroued/neroued_3mf](https://github.com/Neroued/neroued_3mf) | `656f87c55caf742cef2e958a7fc5199cdba2c6f0` (active, 2026-10-28) | **AGPL-3.0** (`LICENSE` blob `be3f7b28e564e7dd05eaf59d64adba1a4065ac0e`) | **AGPL-3.0 — do NOT copy or incorporate code.** Reference only. |
| [vshashi01/threemf2](https://github.com/vshashi01/threemf2) | `bf5fba1c59ce0f851cab686545632cea3d8b896b` (active, 2026-12-16) | **MIT OR Apache-2.0** (`threemf2/Cargo.toml` blob `2482492ec2b498211a885d7386bc5b025666e236`) | Pure Rust 3MF library. Reference only. |
| [MOVIBALE/fatcat-metadata](https://github.com/MOVIBALE/fatcat-metadata) | `e00faee5d5813b5a50d5f905d5f27a11f56d66e8` (active, 2026-12-08) | **AGPL-3.0** (`LICENSE` blob `be3f7b28e564e7dd05eaf59d64adba1a4065ac0e`) | **AGPL-3.0 — do NOT copy or incorporate code.** Reference only. |
| [kainpl/platenest](https://github.com/kainpl/platenest) | `079cc5d92edf525280bccb9804a9a58317496147` (active, 2026-12-02) | **AGPL-3.0** (`LICENSE` blob `0ad25db4bd1d86c452db3f9602ccdbe172438f52`) | **AGPL-3.0 — do NOT copy or incorporate code.** Reference only. |
| `owebeeone/to-3mf` | GitHub API returned 404 (`commits`) | **Unverified / unavailable** | Excluded from dependencies; zero code incorporated. |

### 3.1 Per-Tool Nesting & Geometry Capability Matrix

Capabilities are recorded from pinned README/source inspection only. Sheet-cutting author benchmarks are **not** treated as independent FDM evidence.

| Tool (Pinned SHA / License) | Mode | Item Holes / Part-in-Part | Determinism / Seed | CLI / Interface | FDM Constraints (brim/skirt, exclusions, purge tower, sequential clearance, plate limits, rotation) | Verification Status |
|---|---|---|---|---|---|---|
| `JeroenGar/sparrow` (`6186a79e`, MIT) | Strip packing (Rust) | **No** — README explicitly states *"item holes are rejected"* (sparrow 0.3.0 / jagua-rs 1.0.0) | Yes (`--rng-seed` CLI flag; wall-clock limits vary across hardware) | CLI (`-i`, `-t`, `-e`, `-c`, `-x`, `-s`, `--workers`) | Discrete/stepped/continuous rotation via `orientation.rotation`; `min_item_separation`; **no** multi-bin plates, brim/skirt, purge tower, exclusions, or sequential gantry clearance | Verified from pinned `README.md` |
| `JeroenGar/jagua-rs` (`95ed1800`, MPL-2.0) | 2D CDE / library (Rust) | **Unverified** (not audited beyond `sparrow` 1.0.0 note rejecting item holes) | Deterministic engine (caller-managed) | Rust crate (no standalone FDM CLI) | Collision detection primitive only; **no** built-in FDM constraints | License verified; internal hole/FDM API **unverified** |
| `skulitom/Nestbolt` (`35539e2e`, MIT; uses `sparrow` + `jagua-rs` MPL-2.0) | Fixed multi-sheet (Rust/Python/WASM) | **Yes** (README documents part-in-part inside frame holes / letters) | Configurable (`--repeatable`, `--time-limit`, `--seconds`) | CLI (`nestbolt nest`), WASM, MCP server | 2D sheet rotations & spacing for laser/CNC/plasma/waterjet; **no** FDM brim/skirt, purge tower, thermal groups, or sequential gantry clearance | Verified from pinned `README.md` (sheet cutting only) |
| `iyulab/u-nesting` (`7eba77a6`, MIT) | 2D NFP + 3D box bin packing (Rust) | **Boundary holes** (README notes parts never placed over a boundary hole); part-in-part **unverified** | Yes (`.with_seed(42)`, `.with_time_limit`) | Rust crate, C FFI, JSON request | Rotations (`with_rotations_deg`), mirroring; **no** FDM brim/skirt, purge tower, thermal groups, or sequential gantry clearance | Verified from pinned `README.md` |
| `kainpl/platenest` (`079cc5d9`, AGPL-3.0) | Multi-plate bitmap packer + Bambu 3MF writer (Python) | **Yes** (bitmap path places parts in frame holes & concavities; optional `spyrrow` path treats holes as solid) | Yes for `pack()` (deterministic byte-identical 3MF); `optimize()` wall-clock limited | Python API (`pack`, `optimize`, `write_project`, `read_project`) | `Zone` with `excluded`, `max_height`, uniform `spacing`, Z `rotations`, `fill=True`; **no** per-object brim/support, purge tower, thermal partitioning, or sequential gantry clearance | Verified from pinned `README.md`; **AGPL-3.0 reference only** |
| `secnot/rectpack` (`123d57e0`, Apache-2.0) | Multi-bin rectangular (Python) | **No** (axis-aligned rectangles only) | Deterministic input ordering | Python API | 90° rotation only; **no** concave/holes or FDM constraints | Unmaintained since 2021-11-24; license verified |
| `p-ramcharan-dev/fastrectpack` (`f474cb04`, Apache-2.0) | Multi-bin rectangular C++ accelerator (Python) | **No** (drop-in for `rectpack`) | Same as `rectpack` | Python API | 90° rotation only; **no** concave/holes or FDM constraints | License verified; runtime **unverified** |
| `tamasmeszaros/libnest2d` (`663daa69`, LGPL-3.0) | 2D irregular library (C++) | **Unverified** (stale repo; `platenest` README notes documented default lacks full holes/concavities) | Library-dependent | C++ library | Used inside slicers; **no** standalone FDM CLI | Stale since 2022-11-16; license verified; transitives **unverified** |
| `AngusJohnson/Clipper2` (`4be46556`, BSL-1.0) | Geometry library (C++/C#) | Polygon offsetting & boolean ops (not a packer) | Deterministic integer math | Library | Primitive only (offsets/booleans); **no** packing or FDM logic | License verified |
| `mikedh/trimesh` (`b185452c`, MIT) | Mesh library (Python) | N/A (3D mesh I/O & analysis, not a packer) | Deterministic | Python API | Primitive only | License verified |
| `shapely/shapely` (`c4948b31`, BSD-3-Clause) | 2D geometry library (Python/GEOS) | N/A (polygon ops, not a packer) | Deterministic | Python API | Primitive only | License verified |
| `libgeos/geos` (`2c43533c`, LGPL-2.1) | 2D geometry engine (C++) | N/A (Shapely backend, not a packer) | Deterministic | C/C++ library | Primitive only | License verified |

---

## 4. Removed / Rejected Unsupported Claims

- **Fixed RAM ceilings** (e.g. "always under X MB"): removed. Actual memory depends on triangle count, raster resolution, and slicer process; `plate_nester.py` and `multiplate_pipeline.py` measure actual runtime and peak Python allocation (`tracemalloc`) instead of claiming fixed limits.
- **Sheet-cutting benchmark extrapolation:** Nestbolt/sparrow benchmarks measure 2D sheet cutting (no brim, skirt, support, prime tower, thermal partitioning, or sequential gantry clearance). Treated strictly as unverified hypotheses for FDM printing.
- **Prototype scripts (`gerar_3mf_multiplate.py`, `validar_3mf_multiplate.py`):** treated strictly as unverified requirements inputs, not production implementations. All prototype high/medium findings (shared grid assumption, unverifiable geometry passing, double-transform risk, AABB-only overlap, incomplete XML escaping, incomplete OPC relationships/content-types, `--info`-only acceptance, structural-only fallback profile, nonfinite/negative/invalid parameter checks) are resolved directly in the new independent modules.

## 5. Approved Dependencies Decision

- **Core implementation (required):** Python 3.10+ standard library only (`xml.etree.ElementTree`, `xml.parsers.expat`, `zipfile`, `math`, `json`, `hashlib`, `tracemalloc`, `subprocess`, `tempfile`, `pathlib`).
- **Existing optional CI dependencies (unchanged):** `PyYAML==6.0.2` (MIT) and `lib3mf==2.5.0` (BSD-2-Clause).
- **No new mandatory third-party packages.** No AGPL code incorporated anywhere in the plugin.
