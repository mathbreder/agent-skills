"""Generate both marketplace catalogs from explicit plugin publication metadata."""
import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

# Support both direct execution and import by unittest.
if __package__:
    from .validate_marketplace import (ROOT, CODEX, CLAUDE, Invalid, mapping, name,
                                      nonempty, require, read_under, validate_catalogs)
else:
    from validate_marketplace import (ROOT, CODEX, CLAUDE, Invalid, mapping, name,
                                      nonempty, require, read_under, validate_catalogs)

CONFIG = "marketplace/config.json"
DESCRIPTOR = "marketplace.json"
CLIENTS = ("codex", "claude")
RESERVED = {"name", "source", "category", "description"}


def ordinary_dir(path, parent):
    require(not path.is_symlink() and path.is_dir() and path.resolve() == parent / path.name,
            path, "expected ordinary directory inside marketplace")
    return path


def headers(root):
    data = read_under(root, CONFIG, root, CONFIG)
    require(set(data) == set(CLIENTS), CONFIG, "expected codex and claude headers")
    for client in CLIENTS:
        header = mapping(data[client], f"{CONFIG}.{client}")
        require("plugins" not in header, CONFIG, "headers must not contain plugin entries")
    return data


def discover(root, *, include_development=False):
    plugins = ordinary_dir(root / "plugins", root)
    seen = set()
    for category in sorted(plugins.iterdir()):
        if category.name.startswith("."):
            continue
        if not category.is_dir() and not category.is_symlink():
            continue
        ordinary_dir(category, plugins)
        name(category.name, category)
        for plugin in sorted(category.iterdir()):
            if plugin.name.startswith("."):
                continue
            if not plugin.is_dir() and not plugin.is_symlink():
                continue
            ordinary_dir(plugin, category)
            identifier = name(plugin.name, plugin)
            require(identifier not in seen, plugin, f"duplicate plugin name: {identifier}")
            seen.add(identifier)
            path = plugin / DESCRIPTOR
            if not path.exists() and not path.is_symlink():
                if include_development:
                    require(not any((plugin / marker).exists() or (plugin / marker).is_symlink()
                                    for marker in ("version.json", ".codex-plugin", ".claude-plugin")),
                            path, "managed plugin requires publication metadata")
                continue  # Unmanaged directories are not catalog entries.
            data = read_under(plugin, DESCRIPTOR, plugin, path)
            require(set(data) == {"status", "description", "category", "clients"}, path,
                    "expected status, description, category and clients")
            require(data["status"] in ("development", "published"), path, "unknown status")
            description = nonempty(data["description"], f"{path}.description")
            label = nonempty(data["category"], f"{path}.category")
            clients = mapping(data["clients"], f"{path}.clients")
            require(set(clients) <= set(CLIENTS), path, "unknown client")
            require(bool(clients), path, "managed plugin requires at least one declared client")
            for client, options in clients.items():
                options = mapping(options, f"{path}.clients.{client}")
                require(not RESERVED.intersection(options), path,
                        "client options cannot override shared metadata or source")
                if client == "codex":
                    require("policy" in options, path, "Codex publication requires policy")
            if include_development or data["status"] == "published":
                yield identifier, plugin, description, label, clients


def catalog_data(root, *, include_development=False):
    config = headers(root)
    entries = {client: [] for client in CLIENTS}
    for identifier, plugin, description, label, clients in sorted(discover(root, include_development=include_development)):
        source = "./" + plugin.relative_to(root).as_posix()
        for client, options in clients.items():
            entry = {"name": identifier}
            if client == "codex":
                entry["source"] = {"source": "local", "path": source}
            else:
                entry["description"] = description
                entry["source"] = source
            # Preserve intentional client-specific fields, in canonical order.
            entry.update({key: canonical(options[key]) for key in sorted(options)})
            entry["category"] = label
            # The shared description must agree even for single-client plugins.
            manifest_path = f".{client}-plugin/plugin.json"
            manifest = read_under(plugin, manifest_path, plugin, manifest_path)
            require(manifest.get("description") == description, plugin,
                    f"{client} manifest description differs from publication metadata")
            entries[client].append(entry)
    codex = dict(config["codex"], plugins=entries["codex"])
    claude = dict(config["claude"], plugins=entries["claude"])
    return codex, claude


def validate_managed(root):
    """Validate all declared clients, including unpublished development plugins.

    The in-memory catalog is never written or exposed. Published dependencies
    are independently checked against only the public catalog in render().
    """
    root = Path(root).resolve()
    return validate_catalogs(root, *catalog_data(root, include_development=True))


def render(root):
    root = Path(root).resolve()
    validate_managed(root)
    codex, claude = catalog_data(root)
    validate_catalogs(root, codex, claude)
    return {CODEX: encode(codex), CLAUDE: encode(claude)}


def canonical(value):
    if isinstance(value, dict):
        return {key: canonical(value[key]) for key in sorted(value)}
    if isinstance(value, list):
        return [canonical(item) for item in value]
    return value


def encode(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def output_path(root, relative):
    target = root / relative
    require(target.parent.is_dir() and target.parent.resolve() == target.parent,
            target, "unsafe or missing catalog directory")
    require(not target.is_symlink() and (not target.exists() or target.is_file()),
            target, "unsafe catalog output")
    return target


def generate(root=ROOT, *, check=False):
    root = Path(root).resolve()
    outputs = render(root)  # Validate everything before touching either catalog.
    targets = {relative: output_path(root, relative) for relative in outputs}
    stale = [relative for relative, data in outputs.items()
             if not targets[relative].exists() or targets[relative].read_bytes() != data]
    if check:
        require(not stale, root, "stale catalogs: " + ", ".join(stale)
                + "; run python scripts/generate_marketplace.py")
        return []
    # Stage both changed files before replacement; each replace is atomic.
    # Two separate paths cannot be replaced as a single filesystem transaction.
    pending = []
    try:
        for relative in stale:
            target = targets[relative]
            with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".marketplace-",
                                             delete=False) as stream:
                pending.append((Path(stream.name), target))
                stream.write(outputs[relative])
        for temporary, target in pending:
            os.replace(temporary, target)
    finally:
        for temporary, _ in pending:
            temporary.unlink(missing_ok=True)
    return stale


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="trusted marketplace root")
    parser.add_argument("--check", action="store_true", help="fail on drift without writing")
    args = parser.parse_args(argv)
    try:
        changed = generate(args.root, check=args.check)
    except (Invalid, OSError, ValueError, RuntimeError) as exc:
        print(f"Catalog generation failed: {exc}", file=sys.stderr)
        return 1
    print("Catalogs up to date" if not changed else "Generated: " + ", ".join(changed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
