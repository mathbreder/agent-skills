# Third-party provenance inventory

Baseline [b6a2a36](https://github.com/mathbreder/agent-skills/tree/b6a2a36b8f7f1a0ca02335b72e762ba7f8b6de4a), 2026-12-08. Scope: repository tree, declared dependency files, workflows, plugin READMEs/changelogs and selected source/reference documents. This is an initial source and dependency inventory, **not** an exhaustive similarity scan, transitive SBOM, legal ownership audit or redistribution clearance.

## Repository-owned material: authority not yet confirmed

| Area | Documented origin | Open verification |
|---|---|---|
| github-workflow, legacy root skills and SQL integration | Internal workflow/persistent queue development; review methodology references external sources | Confirm historical author/contributor rights, origin of examples and SQL, reuse permissions |
| project-quality-devops | Extracted from legacy plugin, project-specific quality practices and external tool references | Confirm ownership of adapted examples, internal project data and referenced materials |
| delivery-workflow | Marketplace-specific orchestration and acceptance design | Confirm contributor rights and independently authored/adapted content |
| 3d-printing | Documented independent implementations, user-supplied helper requirements, external specifications and tool contracts | Confirm rights in user-supplied scripts and all derived content; review independently authored claims |
| Marketplace tooling, site, tests, templates and docs | Repository development; Han credited as structural inspiration | Confirm authorship and review generated assets/fixtures and any borrowed templates |

Git commits and PR metadata help trace changes but do not establish copyright ownership, employment assignments or permission to relicense. Obtain the maintainer's confirmation and any needed contributor permissions before applying a general license. Do not publish personal order/model data or secrets while gathering evidence.

## External sources consulted (not declared as vendored dependencies)

| Source and evidence | Role | Handling |
|---|---|---|
| [Han LICENSE](https://github.com/TheBushidoCollective/han/blob/main/LICENSE), observed FSL-1.1-ALv2 | Marketplace architecture inspiration in README | Current FSL text restricts competing use and provides future Apache terms under its conditions. Verify the exact historical version if any actual material was reused; do not assume current or former MIT terms or copy templates/code under a blanket permission. |
| [OrcaSlicer MCP skills, pinned LICENSE](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/caa149fee8c7acae7396ba8fe1dcd52c50341ec6/LICENSE), AGPL v3 | Public interface/task references; see [source map](../plugins/specialized/3d-printing/skills/orca-mcp/references/source-map.md) | Existing source map states independent task workflows and linking instead of redistributing upstream skill text or code. Preserve reference and independently review any proposed import/adaptation for AGPL obligations. |
| [OrcaSlicer pinned LICENSE.txt](https://github.com/OrcaSlicer/OrcaSlicer/blob/77e5424215e16acd2ddee605e65001cd0a8078bf/LICENSE.txt), AGPL v3 | MCP, CLI, native export format and layout contracts | Use separately installed binary; source references are not permission to copy implementation. Review license and combined-distribution implications if bundling/modifying upstream. |
| [tkoenig/agent-skills bambu-3mf](https://github.com/tkoenig/agent-skills/tree/main/skills/bambu-3mf) | Conceptual Bambu workflow reference | Root and bambu-3mf subtree inspected; no applicable license file found there. License files in unrelated extensions do not establish permission for the skill. No upstream code/template import is authorized by this inventory. |
| [3MF specifications](https://3mf.io/spec/), [MCP specification](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports), [Bambu Studio CLI docs](https://github.com/bambulab/BambuStudio/wiki/Command-Line-Usage) | Format/protocol and executable interface references | Reference interoperability contracts; check the exact specification/document terms and any patent policy before copying text, schemas, examples or code. |
| [Native multi-plate 3MF & nesting source audit](native-3mf-source-audit.md) | Pinned 3MF specs (BSD-2-Clause), OrcaSlicer/BambuStudio (AGPL-3.0), `jagua-rs` (MPL-2.0), `sparrow` (MIT), `Nestbolt` (MIT), `u-nesting` (MIT), `libnest2d` (LGPL-3.0), `rectpack` (Apache-2.0), `fastrectpack` (Apache-2.0), `Clipper2` (BSL-1.0), `trimesh` (MIT), `shapely` (BSD-3-Clause), `geos` (LGPL-2.1), `bambu-3mf-export` (MIT), `neroued_3mf` (AGPL-3.0), `fatcat-metadata` (AGPL-3.0), `platenest` (AGPL-3.0), `threemf2` (MIT/Apache-2.0) | Reference-only ecosystem audit for epic #96. Zero new dependencies added; zero AGPL/LGPL/GPL code copied or vendored. Core implementation remains Python 3.10+ stdlib only. |
| [Review sources and calibration](../plugins/tools/github-workflow/skills/github-pr-review/references/sources-and-calibration.md) | Codex, VS Code, Coder, Google, Rogerio Chaves, GitHub and historical examples | Existing document states original synthesis; each source has separate terms. No general permission to reproduce source text or private review data is assumed. |
| [mathbreder/eslint-config](https://github.com/mathbreder/eslint-config) | Recommended external configuration for target projects | Not installed by the marketplace validation requirements; check exact version/license in target project; shared ownership is not assumed. |

The [3D printing design references](../plugins/specialized/3d-printing/skills/generate-3mf/references/sources.md) identify user-supplied bbox.py, build_plates.py, compare_3mf.py, regen_novo.py, gerar_stl.ps1 and orca_mcp_bridge.py as requirements input. They describe rewritten portable helpers, not a license transfer. Confirm original source provenance and permission before licensing any derived material.

## Installed dependencies and build/test tools

The committed requirements files list direct Python dependencies. The upstream license files below were inspected at the declared version, or the installed distribution license at the noted test version for optional mesh tools. This does not verify every wheel, native library or bundled/transitive component.

| Component | Version / use | Upstream license evidence |
|---|---|---|
| PyYAML | 6.0.2, marketplace validation | [MIT](https://github.com/yaml/pyyaml/blob/6.0.2/LICENSE) |
| playwright (Python) | 1.56.0, browser smoke | [Apache-2.0](https://github.com/microsoft/playwright-python/blob/v1.56.0/LICENSE) |
| lib3mf | 2.5.0, optional Core writer and CI integration | [BSD-2-Clause terms](https://github.com/3MFConsortium/lib3mf/blob/v2.5.0/LICENSE) |
| NumPy | >=1.26,<3, optional mesh repair; tested 2.3.5 | BSD-3-Clause core terms, observed in installed distribution LICENSE.txt; [upstream license](https://github.com/numpy/numpy/blob/v2.3.5/LICENSE.txt) |
| SciPy | >=1.11,<2, optional mesh repair; tested 1.17.0 | BSD-3-Clause core terms, observed in installed distribution LICENSE.txt; [upstream license](https://github.com/scipy/scipy/blob/v1.17.0/LICENSE.txt) |
| actionlint | v1.7.7, workflow lint, installed through Go | [MIT](https://github.com/rhysd/actionlint/blob/v1.7.7/LICENSE.txt) |

For MIT and BSD-2-Clause redistributed material, preserve copyright, conditions and disclaimer as applicable; for Apache-2.0 also comply with its change-notice, license and applicable NOTICE requirements. Do not claim these packages are relicensed by the marketplace.

Additional separately installed tools: Python, Git, GitHub CLI, Node/npm, Go, Chromium/browser payloads, Ubuntu OpenSCAD and DejaVu fonts, optional OrcaSlicer/Bambu Studio/Blender binaries, and operator-selected Codex/Claude Code npm builds in the manual smoke workflow. Their exact binaries, package terms, components and transitives require version-specific review if bundled or redistributed. In particular the browser payload, native wheels and client packages can contain additional notices/terms. They are not covered by the direct Python licenses. The new mesh-repair helpers are AI-assisted original implementations based on local geometry experiments, with no user mesh, proprietary coordinates, third-party code or dependency binaries committed. NumPy/SciPy and Blender are separately installed; their bundled/transitive native components are not cleared for redistribution by this inventory.

The CI uses pinned checkout, setup-python, upload-pages-artifact and deploy-pages actions. Inspect licenses at the exact pinned SHAs and nested action dependencies if redistributed. GitHub-hosted runner images, npm/go/pip dependencies and apt/browser payloads are external build/test inputs, not automatically marketplace source. The repository currently publishes generated static HTML/CSS/JS via its Pages allowlist, not a complete executable dependency bundle. Review generated pages, assets and source distributions independently.

## Import and attribution workflow

For any new copied, translated, adapted, vendored or bundled material, record: exact local paths, upstream URL, immutable revision/package version, license identifier and text, copyright holder and notices, modification description, reason and distribution boundary. For reference-only material, record source URL/revision, what was consulted and the independent implementation boundary. For generated/AI-assisted changes, record relevant provenance and known copied material; do not treat generation as proof of rights. For a dependency, record direct and transitive/bundled scope before distributing it.

If permission is absent or unclear, do not import or relicense the material; obtain permission or create an independently documented alternative. Preserve original notices; do not relabel AGPL, FSL or third-party terms as the eventual root license. Where a license requires a copy of its text, notice, source offer or attribution in a redistributed artifact, include it in that artifact as applicable. Keep this inventory updated in the same PR as any dependency/import change. A source URL alone is not a substitute for a required notice.

The maintainer selected Apache-2.0; see the [licensing decision](licensing.md) and [scope record](../LICENSE-SCOPE.md). Before stable distribution, audit actual tracked files and commit history, confirm rights/permissions, inventory exact build artifacts and transitives, collect required notices and verify packaging. The license selection does not itself establish copyright assignment, a complete SBOM or legal clearance.
