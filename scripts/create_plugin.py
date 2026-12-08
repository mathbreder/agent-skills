"""Create an unpublished plugin from the repository template (Python 3.10+)."""
import argparse
import json
import re
import sys
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_ROOT = ROOT / "templates" / "plugin"
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)),
            *(f"lpt{i}" for i in range(1, 10))}
FILES = {
    "version.json.tmpl": "version.json",
    "marketplace.json.tmpl": "marketplace.json",
    ".codex-plugin/plugin.json.tmpl": ".codex-plugin/plugin.json",
    ".claude-plugin/plugin.json.tmpl": ".claude-plugin/plugin.json",
    "README.md.tmpl": "README.md",
    "CHANGELOG.md.tmpl": "CHANGELOG.md",
    "skills/example/SKILL.md.tmpl": "skills/{name}/SKILL.md",
}


class ScaffoldError(ValueError):
    """Invalid scaffold request or collision."""


def slug(value, label):
    if not isinstance(value, str) or len(value) > 64 or not SLUG.fullmatch(value):
        raise ScaffoldError(f"{label}: use 1-64 lowercase letters/digits in kebab-case")
    if value in RESERVED:
        raise ScaffoldError(f"{label}: Windows reserved name: {value}")
    return value


def one_line(value, label, limit):
    if (not isinstance(value, str) or not value.strip() or len(value) > limit
            or any(ord(char) < 32 or ord(char) == 127 for char in value)
            or len(value.splitlines()) != 1):
        raise ScaffoldError(f"{label}: expected non-empty single-line text up to {limit} characters")
    return value.strip()


def ordinary_dir(path, parent):
    if path.is_symlink() or not path.is_dir() or path.resolve() != parent / path.name:
        raise ScaffoldError(f"unsafe or missing directory: {path}")
    return path


def ensure_category(plugins, category):
    for entry in plugins.iterdir():
        if entry.name.casefold() == category.casefold():
            if entry.name != category:
                raise ScaffoldError(f"category case collision: {entry}")
            return ordinary_dir(entry, plugins)
    candidate = plugins / category
    try:
        candidate.mkdir()
    except FileExistsError as exc:
        raise ScaffoldError(f"category changed during creation: {candidate}") from exc
    return candidate


def check_collision(plugins, name):
    for category in plugins.iterdir():
        if category.is_symlink() or (category.is_dir() and category.resolve() != plugins / category.name):
            raise ScaffoldError(f"unsafe category directory: {category}")
        if not category.is_dir():
            continue
        for entry in category.iterdir():
            if entry.name.casefold() == name.casefold():
                raise ScaffoldError(f"plugin name already exists: {entry}")


def render_files(name, category, description, catalog_category):
    display = name.replace("-", " ").title()
    values = {
        "name": name,
        "category": category,
        "display": display,
        "description": description,
        "name_json": json.dumps(name, ensure_ascii=False),
        "display_json": json.dumps(display, ensure_ascii=False),
        "description_json": json.dumps(description, ensure_ascii=False),
        "catalog_category_json": json.dumps(catalog_category, ensure_ascii=False),
    }
    rendered = {}
    for source, destination in FILES.items():
        template = Template((TEMPLATE_ROOT / source).read_text(encoding="utf-8"))
        content = template.substitute(values)
        target = destination.format(name=name)
        if target.endswith(".json"):
            json.loads(content)
        rendered[target] = content
    # License documents are copied verbatim, not treated as string templates.
    for filename in ("LICENSE", "LICENSE-SCOPE.md"):
        rendered[filename] = (TEMPLATE_ROOT / filename).read_text(encoding="utf-8")
    return rendered


def create_plugin(root, name, category, description, catalog_category="Developer Tools"):
    name = slug(name, "name")
    category = slug(category, "category")
    description = one_line(description, "description", 1024)
    catalog_category = one_line(catalog_category, "catalog category", 100)
    root = Path(root).resolve(strict=True)
    plugins = ordinary_dir(root / "plugins", root)
    check_collision(plugins, name)
    rendered = render_files(name, category, description, catalog_category)
    category_dir = ensure_category(plugins, category)
    destination = category_dir / name
    try:
        destination.mkdir()
    except FileExistsError as exc:
        raise ScaffoldError(f"plugin destination already exists: {destination}") from exc
    created_dirs = [destination]
    created_files = []
    try:
        for relative, content in rendered.items():
            target = destination / relative
            missing = []
            parent = target.parent
            while parent != destination and not parent.exists():
                missing.append(parent)
                parent = parent.parent
            if parent.resolve() != parent or not parent.is_relative_to(destination):
                raise ScaffoldError(f"unsafe scaffold path: {parent}")
            for folder in reversed(missing):
                folder.mkdir()
                created_dirs.append(folder)
            # Exclusive creation: never overwrite any file, even on a collision.
            with target.open("x", encoding="utf-8", newline="\n") as stream:
                created_files.append(target)
                stream.write(content)
    except (OSError, ValueError):
        # Roll back only files/directories created by this invocation.
        for target in reversed(created_files):
            target.unlink(missing_ok=True)
        for folder in reversed(created_dirs):
            try:
                folder.rmdir()
            except OSError:
                pass
        raise
    return destination


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True, help="globally unique plugin slug")
    parser.add_argument("--category", required=True, help="directory category slug")
    parser.add_argument("--description", required=True, help="single-line description")
    parser.add_argument("--catalog-category", default="Developer Tools",
                        help="client-facing category label (default: Developer Tools)")
    parser.add_argument("--root", type=Path, default=ROOT,
                        help="trusted marketplace root containing plugins/")
    args = parser.parse_args(argv)
    try:
        path = create_plugin(args.root, args.name, args.category, args.description,
                             args.catalog_category)
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        print(f"Plugin creation failed: {exc}", file=sys.stderr)
        return 1
    print(f"Created unpublished plugin: {path}")
    print("Complete the skill, review both manifests, and publish via marketplace metadata when ready.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
