# References and design decisions

- [3MF Consortium specifications](https://3mf.io/spec/) and [Core specification source](https://github.com/3MFConsortium/spec_core/blob/master/3MF%20Core%20Specification.md): OPC package, model resources, build items, transforms; use Core geometry for portability and Production components for inspection.
- [OrcaSlicer CLI mode](https://github.com/OrcaSlicer/OrcaSlicer/wiki/cli_mode) and [CLI misc options](https://github.com/OrcaSlicer/OrcaSlicer/wiki/cli_misc): native profiles, arrangement, assemble lists, export.
- [Bambu Studio CLI examples](https://github.com/bambulab/BambuStudio/wiki/Command-Line-Usage): explicit machine/process/filament profiles and slicing.
- [Orca multi-plate loss report](https://github.com/OrcaSlicer/OrcaSlicer/issues/17741): native CLI output still needs object-count and GUI verification.
- [Bambu malformed XML report](https://github.com/bambulab/BambuStudio/issues/9699): parse package metadata instead of silently repairing arbitrary XML.
- [MCP transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports): prefer official transport when compatible; the bridge is a limited workaround.
- User-supplied bbox.py, build_plates.py, compare_3mf.py, regen_novo.py, gerar_stl.ps1 and orca_mcp_bridge.py informed requirements. Rewritten independently into portable helpers; project-specific names, paths, orders, dimensions, fonts and credentials are not committed.
- Upstream [bambu-3mf](https://github.com/tkoenig/agent-skills/tree/main/skills/bambu-3mf) is a conceptual reference only; no code copied because reuse permission has not been established.

No claims of real slicer interoperability, full schema conformance, geometric equivalence, physical print readiness or live MCP compatibility are made by structural validation alone. An optional independent [lib3mf 2.5.0 writer and strict read-back](https://pypi.org/project/lib3mf/2.5.0/) is available for Core geometry. Native multi-plate fixture verification remains future work.

## Parser resource limits and trust boundary

The local inspector never extracts ZIP members or executes project data. It rejects DTD/entity declarations through encoding-aware Expat preflight (including UTF-16), rejects unsafe/ambiguous member paths and unsupported ZIP entry types, and validates bounded component graphs with memoized counts. The same triangle multiplicity is counted for each repeated component/build instance. The preflight and XML tree parse use the standard library; no new dependencies are required. Limits intentionally reject some otherwise valid large or unusual projects:

| Limit | Default |
|---|---:|
| STL input / ASCII line / triangles | 256 MiB / 4096 characters / 500,000 |
| Core builder input triangles (all copies) | 1,000,000 |
| 3MF compressed file / declared total uncompressed bytes | 512 MiB / 512 MiB |
| ZIP members / individual member | 4096 / 256 MiB |
| Parsed XML member / total XML elements / nesting / attributes per element | 64 MiB / 2,000,000 / 64 / 64 |
| Model members / object resources | 256 / 50,000 |
| Stored vertices / triangles / component edges (all models) | 1,500,000 / 1,000,000 / 100,000 |
| Component nesting / expanded triangles per resource and across build | 64 / 10,000,000 |
| Build items / native plates / native plate instances | 10,000 / 1024 / 50,000 |

ZIP directory entries and exact safe relative or package-absolute Production paths are supported. Ambiguous case/Unicode/percent aliases, traversal, encoded separators, encryption, special files and non-stored/non-deflated members are rejected. Percent-encoded names are compared literally after safety checks, not resolved via aliases. The inspector validates parsed model resources and selected plate metadata only; other members are not decompressed or certified. ZIP central-directory parsing happens inside the standard library before the entry-count check. Limits reduce amplification but do not guarantee a fixed memory/time ceiling, full 3MF schema compliance, watertight geometry, malware detection or safe native slicer execution. Use current patched Python and isolated disposable environments for untrusted files; do not feed rejected files into a native slicer as a workaround. Split large trusted inputs into smaller validated batches rather than silently bypass limits. Exact native plate membership remains a separate task.
