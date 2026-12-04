"""Render a trusted SCAD model with typed JSON parameters, once or in a batch."""
import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path, PureWindowsPath

from common import candidates, executable, publish, run
from mesh import read_stl, statistics

PARAM = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]*\Z")


def literal(value):
    if value is None:
        return "undef"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError("non-finite parameter")
        return str(value)
    if isinstance(value, str):
        if any(ord(c) < 32 for c in value):
            raise ValueError("control characters in string parameter")
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        return "[" + ",".join(map(literal, value)) + "]"
    raise ValueError("parameter must be JSON scalar or vector, not executable expression")


def definitions(params):
    if not isinstance(params, dict):
        raise ValueError("parameters must be a JSON object")
    args = []
    for key, val in sorted(params.items()):
        if not PARAM.fullmatch(key):
            raise ValueError(f"invalid OpenSCAD parameter: {key}")
        args += ["-D", key + "=" + literal(val)]
    return args


def detect(explicit=None):
    return executable(explicit, "OPENSCAD", ("openscad", "openscad.exe", "openscad.com"),
                      candidates("OpenSCAD", ("openscad.com", "openscad.exe"), "OpenSCAD"))


def render(source, destination, params, binary, timeout=300, font_dir=None, strict=False):
    source, destination = Path(source).resolve(strict=True), Path(destination).absolute()
    if source.suffix.lower() != ".scad" or not source.is_file() or destination.suffix.lower() != ".stl":
        raise ValueError("expected SCAD input and STL output")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"output already exists: {destination}")
    env = dict(os.environ)
    if font_dir:
        font_dir = Path(font_dir).resolve(strict=True)
        if not font_dir.is_dir():
            raise ValueError("font path must be a directory")
        env["OPENSCAD_FONT_PATH"] = str(font_dir)
    args = definitions(params)
    with tempfile.TemporaryDirectory(prefix="scad-render-") as tmp:
        output = Path(tmp) / "render.stl"
        result = run([binary, "-o", str(output), *args, str(source)], timeout,
                     env=env, cwd=source.parent)
        if result.returncode or not output.is_file():
            raise ValueError(f"OpenSCAD failed (exit {result.returncode}); output not published")
        if re.search(r"(?im)^\s*ERROR:", result.stderr + "\n" + result.stdout):
            raise ValueError("OpenSCAD reported an error; output not published")
        stats = statistics(read_stl(output))
        if strict and any(stats[k] for k in ("boundary_edges", "nonmanifold_edges", "orientation_conflicts")):
            raise ValueError("mesh edge checks failed")
        publish(output, destination)
        return {"output": str(destination), **stats,
                "warnings_reported": bool(re.search(r"(?im)^\s*WARNING:", result.stderr + "\n" + result.stdout))}


def batch(source, folder, jobs, binary, **kwargs):
    folder = Path(folder).resolve(strict=True)
    if not folder.is_dir() or not isinstance(jobs, list) or not jobs:
        raise ValueError("batch requires a directory and non-empty JSON array")
    prepared, seen = [], set()
    for job in jobs:
        if not isinstance(job, dict) or set(job) != {"output", "params"}:
            raise ValueError("job requires output and params")
        filename = job["output"]
        if (not isinstance(filename, str) or Path(filename).name != filename
                or PureWindowsPath(filename).name != filename or ":" in filename
                or filename.endswith((" ", ".")) or filename in ("", ".", "..")
                or Path(filename).suffix.lower() != ".stl"
                or PureWindowsPath(filename).is_reserved()):
            raise ValueError("batch output must be a portable STL filename")
        path = folder / filename
        if filename.casefold() in seen or path.exists() or path.is_symlink():
            raise ValueError(f"duplicate or existing output: {filename}")
        seen.add(filename.casefold())
        definitions(job["params"])
        prepared.append((path, job["params"]))
    reports = []
    for path, params in prepared:
        try:
            reports.append(render(source, path, params, binary, **kwargs))
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            reports.append({"output": str(path), "error": str(exc)})
    return reports


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    output = parser.add_mutually_exclusive_group(required=True)
    output.add_argument("--output", type=Path)
    output.add_argument("--batch", type=Path, help="JSON array of output/params jobs")
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--params", type=Path)
    parser.add_argument("--openscad")
    parser.add_argument("--font-dir", type=Path)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--strict-mesh", action="store_true")
    args = parser.parse_args(argv)
    try:
        binary = detect(args.openscad)
        options = dict(timeout=args.timeout, font_dir=args.font_dir, strict=args.strict_mesh)
        if args.batch:
            if not args.output_dir or args.params:
                raise ValueError("batch requires --output-dir and per-job params")
            result = batch(args.source, args.output_dir,
                           json.loads(args.batch.read_text(encoding="utf-8")), binary, **options)
        else:
            if args.output_dir:
                raise ValueError("--output-dir is only for batch")
            params = json.loads(args.params.read_text(encoding="utf-8")) if args.params else {}
            result = [render(args.source, args.output, params, binary, **options)]
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return int(any("error" in item for item in result))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"STL generation failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
