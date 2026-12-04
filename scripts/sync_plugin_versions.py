"""Check or synchronize manifest versions from each plugin's version.json.

Does not create tags, releases, change publication status or infer verification.
"""
import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path

if __package__:
    from .generate_marketplace import CLIENTS, DESCRIPTOR, ordinary_dir
    from .validate_marketplace import ROOT, VERSION, Invalid, name, nonempty, mapping, require, read_under
else:
    from generate_marketplace import CLIENTS, DESCRIPTOR, ordinary_dir
    from validate_marketplace import ROOT, VERSION, Invalid, name, nonempty, mapping, require, read_under

VERSION_FILE = "version.json"
SECTION = re.compile(r"^## \[([^\]]+)\] - (candidate|verified|historical)$")


def managed_plugins(root):
    plugins = ordinary_dir(root / "plugins", root)
    seen = set()
    for category in sorted(plugins.iterdir()):
        if category.name.startswith(".") or (not category.is_dir() and not category.is_symlink()):
            continue
        ordinary_dir(category, plugins)
        name(category.name, category)
        for plugin in sorted(category.iterdir()):
            if plugin.name.startswith(".") or (not plugin.is_dir() and not plugin.is_symlink()):
                continue
            ordinary_dir(plugin, category)
            identifier = name(plugin.name, plugin)
            require(identifier not in seen, plugin, f"duplicate plugin name: {identifier}")
            seen.add(identifier)
            if any((plugin / f).exists() or (plugin / f).is_symlink()
                   for f in (DESCRIPTOR, VERSION_FILE, ".codex-plugin", ".claude-plugin")):
                yield identifier, plugin


def release_metadata(plugin):
    data = read_under(plugin, VERSION_FILE, plugin, plugin / VERSION_FILE)
    require(set(data) == {"version", "release_status"}, plugin, "version.json requires version and release_status")
    version = nonempty(data["version"], plugin / VERSION_FILE)
    require(VERSION.fullmatch(version), plugin, f"invalid SemVer: {version}")
    status = data["release_status"]
    require(status in ("candidate", "verified"), plugin, "release_status must be candidate or verified")
    return version, status


def changelog(plugin, version, status):
    path = plugin / "CHANGELOG.md"
    require(path.is_file() and not path.is_symlink() and path.resolve() == path,
            path, "missing or unsafe changelog")
    lines = path.read_text(encoding="utf-8").splitlines()
    headings = [(i, line) for i, line in enumerate(lines) if line.startswith("## ")]
    require(headings and headings[0][1] == "## Unreleased", path, "first section must be ## Unreleased")
    releases = headings[1:]
    require(bool(releases), path, "missing version section")
    seen = set()
    for index, (start, heading) in enumerate(releases):
        match = SECTION.fullmatch(heading)
        require(match is not None, path, f"invalid version heading: {heading}")
        listed, listed_status = match.groups()
        require(VERSION.fullmatch(listed), path, f"invalid changelog SemVer: {listed}")
        require(listed not in seen, path, f"duplicate changelog version: {listed}")
        seen.add(listed)
        end = releases[index + 1][0] if index + 1 < len(releases) else len(lines)
        body = lines[start + 1:end]
        require(any(line.startswith("- ") and line[2:].strip() for line in body),
                path, f"empty version entry: {listed}")
        if index == 0:
            require((listed, listed_status) == (version, status), path,
                    f"current heading must be ## [{version}] - {status}")
        if listed_status == "verified":
            require(any(line.startswith("- Verification: ") and line[len("- Verification: "):].strip()
                        for line in body), path, f"verified version needs a Verification entry: {listed}")


def manifest_updates(plugin, identifier, version):
    descriptor = read_under(plugin, DESCRIPTOR, plugin, plugin / DESCRIPTOR)
    clients = mapping(descriptor.get("clients"), plugin / DESCRIPTOR)
    require(set(clients) <= set(CLIENTS), plugin, "unknown client in publication metadata")
    for client in CLIENTS:
        relative = f".{client}-plugin/plugin.json"
        target = plugin / relative
        if client not in clients and not target.exists() and not target.is_symlink():
            continue
        require(not target.is_symlink() and target.parent.resolve() == target.parent,
                target, "unsafe manifest path")
        manifest = read_under(plugin, relative, plugin, target)
        require(manifest.get("name") == identifier, target, "manifest name differs from directory")
        existing = nonempty(manifest.get("version"), target)
        require(VERSION.fullmatch(existing), target, "invalid existing manifest SemVer")
        if existing != version:
            manifest["version"] = version
            yield target, (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def sync(root=ROOT, *, plugin=None, check=False):
    root = Path(root).resolve()
    if plugin is not None:
        name(plugin, "--plugin")
    selected = [(identifier, path) for identifier, path in managed_plugins(root)
                if plugin is None or plugin == identifier]
    require(plugin is None or bool(selected), root, f"unknown plugin: {plugin}")
    updates = {}
    for identifier, path in selected:
        version, status = release_metadata(path)
        changelog(path, version, status)
        updates.update(manifest_updates(path, identifier, version))
    if check:
        require(not updates, root, "version drift: " + ", ".join(
            p.relative_to(root).as_posix() for p in updates) +
            "; run python scripts/sync_plugin_versions.py --plugin <name>")
        return []
    # Preflight every selected plugin, then stage all changed files.
    # Each replacement is atomic; the filesystem has no multi-file transaction.
    pending = []
    try:
        for target, content in updates.items():
            with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".version-",
                                             delete=False) as stream:
                pending.append((Path(stream.name), target))
                stream.write(content)
        for temporary, target in pending:
            os.replace(temporary, target)
    finally:
        for temporary, _ in pending:
            temporary.unlink(missing_ok=True)
    return list(updates)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="trusted marketplace root")
    parser.add_argument("--plugin", help="select exactly one plugin by name")
    parser.add_argument("--check", action="store_true", help="validate without writing")
    args = parser.parse_args(argv)
    try:
        updated = sync(args.root, plugin=args.plugin, check=args.check)
    except (Invalid, OSError, ValueError, RuntimeError) as exc:
        print(f"Plugin version validation failed: {exc}", file=sys.stderr)
        return 1
    print("Plugin versions and changelogs consistent" if not updated else
          "Updated: " + ", ".join(str(path) for path in updated))
    return 0


if __name__ == "__main__":
    sys.exit(main())
