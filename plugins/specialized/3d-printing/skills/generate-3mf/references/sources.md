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
