# Usage

Run from the installed plugin root (or use absolute script paths). Python 3.10+; OpenSCAD is installed separately. The Python helpers use only the standard library.

Single export:
```bash
python scripts/scad_to_stl.py model.scad --params params.json --output model.stl
```
Example params.json (parameter names must exist in the user's model):
```json
{"text_string":"Exemplo","width":35,"enabled":true,"offset":[1,2,3]}
```

Batch, using an existing destination directory:
```bash
python scripts/scad_to_stl.py model.scad --batch jobs.json --output-dir output
```
```json
[
  {"output":"variant-a.stl","params":{"width":35}},
  {"output":"variant-b.stl","params":{"width":42}}
]
```

Optional --openscad /path/to/openscad, OPENSCAD environment variable, --font-dir, --timeout, --strict-mesh. The font directory is passed via OPENSCAD_FONT_PATH as in the provided workflow; verify the actual font in the installed version (some builds require OS font installation/configuration). No fonts are shipped. Batch jobs are preflighted for filename collisions; successful outputs are kept if later jobs fail.

The uploaded regen_novo.py and gerar_stl.ps1 motivated typed -D parameters, preservation of Unicode and no clobbering. Their paths, customer names, fixed groups and size rules are intentionally not distributed. The provided bbox.py motivated the shared mesh reader.

Reference: [OpenSCAD command-line manual](https://en.wikibooks.org/wiki/OpenSCAD_User_Manual/Using_OpenSCAD_in_a_command_line_environment).

## Real executable acceptance

The dedicated CI job runs OpenSCAD from Ubuntu 24.04 with DejaVu Sans installed and the optional pinned lib3mf wheel. It tests synthetic fixtures, relative includes, Unicode strings and text geometry, dimensions, mesh edge checks, partial batch failures, no overwrite and SCAD-to-STL-to-Core/lib3mf conversion. It logs the actual OpenSCAD version. This is not a live slicer or printer test.

On Windows/macOS/Linux, install a trusted OpenSCAD build and DejaVu Sans, put the CLI on PATH or configure OPENSCAD with its absolute executable path, then run from the plugin root:

```text
python -m pip install --only-binary=:all: -r requirements-lib3mf.txt
python -B -m unittest discover -s tests -p "test_openscad_integration.py" -v
```

Set REQUIRE_OPENSCAD=1 and REQUIRE_LIB3MF=1 in the test process environment to make missing dependencies fail instead of skipping. The CI job sets both. On Windows prefer the console executable openscad.com if supplied by the installation. Record actual version, OS and font; the text test checks visible geometry differences, not font identity. Only the dedicated Linux job is required to install OpenSCAD; Windows/macOS native rendering is not established by the normal matrix.
