"""Validate the local Agent Skills marketplace without executing plugins."""
import argparse
import json
import re
import sys
from pathlib import Path, PurePosixPath, PureWindowsPath
from urllib.parse import unquote, urlsplit

import yaml

ROOT = Path(__file__).resolve().parents[1]
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
VERSION = re.compile(
    r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
    r"(?:-(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)"
    r"(?:\.(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*))*)?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?\Z"
)
CODEX = ".agents/plugins/marketplace.json"
CLAUDE = ".claude-plugin/marketplace.json"
# Third-party marketplace names reserved by Claude Code. This project only
# generates lowercase kebab-case identifiers; other spellings are rejected by NAME.
# Reference: https://code.claude.com/docs/en/plugins/marketplace-reference
# Keep this snapshot current; the installed CLI remains the final authority.
CLAUDE_RESERVED_MARKETPLACE_NAMES = frozenset({
    "agent-skills", "anthropic-agent-skills", "anthropic-marketplace",
    "anthropic-plugins", "anthropic-plugin-directory", "claude-code-marketplace",
    "claude-code-plugins", "claude-community", "claude-plugins-community",
    "claude-plugins-official", "claude-plugin-directory", "claude-for-legal",
    "claude-for-financial-services", "claude-tag-plugins", "financial-services-plugins",
    "first-party-plugins", "healthcare", "knowledge-work-plugins", "life-sciences",
    "inline", "builtin", "skills-dir", "synced", "claude-plugin-test", "constructor",
})
LINK = re.compile(r"(?<!!)\[[^\]\n]+\]\(([^)\s]+)(?:\s+[^)]*)?\)")
REFERENCE = re.compile(
    r"\x60((?:[a-z0-9-]+:)?(?:\.\.?/|references/|scripts/|evals/|integrations/|skills/)"
    r"[^\x60\s]+)\x60"
)


class Invalid(ValueError):
    """A validation error with its location."""


def require(condition, location, message):
    if not condition:
        raise Invalid(f"{location}: {message}")


def mapping(value, location):
    require(isinstance(value, dict), location, "expected an object")
    return value


def nonempty(value, location):
    require(isinstance(value, str) and bool(value.strip()), location,
            "expected a non-empty string")
    return value


def name(value, location):
    value = nonempty(value, location)
    require(NAME.fullmatch(value), location, "expected lowercase kebab-case name")
    return value


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


def read_json(path):
    try:
        return mapping(json.loads(path.read_text(encoding="utf-8"),
                                  object_pairs_hook=unique_pairs,
                                  parse_constant=reject_constant), path)
    except (OSError, UnicodeError, ValueError) as exc:
        raise Invalid(f"{path}: {exc}") from exc


def safe_path(base, raw, boundary, location, *, parent=False):
    raw = nonempty(raw, location)
    posix = PurePosixPath(raw)
    windows = PureWindowsPath(raw)
    require(not posix.is_absolute() and not windows.drive and not windows.root
            and "\\" not in raw and ":" not in raw and "\x00" not in raw,
            location, f"expected portable relative path: {raw!r}")
    require(parent or ".." not in posix.parts, location,
            f"path traversal is not allowed: {raw}")
    try:
        result = (base / raw).resolve(strict=True)
    except (OSError, RuntimeError, ValueError) as exc:
        raise Invalid(f"{location}: missing or invalid path {raw!r}: {exc}") from exc
    require(result.is_relative_to(boundary), location,
            f"path escapes allowed directory: {raw}")
    return result


def read_under(base, relative, boundary, location):
    path = safe_path(base, relative, boundary, location)
    require(path.is_file(), location, f"expected a file: {relative}")
    return read_json(path)


def catalog(root, relative, codex, data=None):
    if data is None:
        data = read_under(root, relative, root, relative)
    data = mapping(data, relative)
    marketplace_name = name(data.get("name"), f"{relative}.name")
    if codex:
        interface = mapping(data.get("interface"), f"{relative}.interface")
        nonempty(interface.get("displayName"), f"{relative}.interface.displayName")
    else:
        require(marketplace_name not in CLAUDE_RESERVED_MARKETPLACE_NAMES
                and not marketplace_name.startswith("claudeai-"),
                f"{relative}.name", "reserved Claude marketplace name")
        owner = mapping(data.get("owner"), f"{relative}.owner")
        nonempty(owner.get("name"), f"{relative}.owner.name")
    plugins = data.get("plugins")
    require(isinstance(plugins, list), relative,
            "plugins must be a list")
    result, paths = {}, set()
    for index, item in enumerate(plugins):
        loc = f"{relative}.plugins[{index}]"
        item = mapping(item, loc)
        plugin = name(item.get("name"), loc + ".name")
        require(plugin not in result, loc, f"duplicate plugin name: {plugin}")
        category = nonempty(item.get("category"), loc + ".category")
        source = item.get("source")
        if codex:
            source = mapping(source, loc + ".source")
            require(source.get("source") == "local", loc, "only local sources supported")
            policy = mapping(item.get("policy"), loc + ".policy")
            require(policy.get("installation") in ("AVAILABLE", "INSTALLED_BY_DEFAULT"),
                    loc, "unsupported installation policy")
            require(policy.get("authentication") in ("ON_INSTALL", "ON_USE"),
                    loc, "unsupported authentication policy")
            source = source.get("path")
        else:
            nonempty(item.get("description"), loc + ".description")
        path = safe_path(root, source, root / "plugins", loc)
        require(path.is_dir() and path != root / "plugins" and path.name == plugin,
                loc, "source must be a plugin directory matching its name")
        require(path not in paths, loc, f"duplicate source: {path}")
        paths.add(path)
        result[plugin] = (path, category, item)
    return marketplace_name, result


def path_values(value, loc, *, inline=False):
    """Declared component paths; inline JSON objects are allowed where supported."""
    values = value if isinstance(value, list) else [value]
    require(bool(values), loc, "component list cannot be empty")
    for entry in values:
        if inline and isinstance(entry, dict):
            require(bool(entry), loc, "inline configuration cannot be empty")
        else:
            yield nonempty(entry, loc)


def component_paths(manifest, plugin, codex, loc):
    fields = {"skills": "directory", "mcpServers": "json", "hooks": "json"}
    if not codex:
        fields.update(commands="markdown", agents="markdown", lspServers="json")
    for field, kind in fields.items():
        if field not in manifest:
            continue
        value = manifest[field]
        if codex:
            require(isinstance(value, str), f"{loc}.{field}", "expected a path string")
        for raw in path_values(value, f"{loc}.{field}", inline=not codex and kind == "json"):
            target = safe_path(plugin, raw, plugin, f"{loc}.{field}")
            if kind == "directory":
                require(target.is_dir(), loc, f"{field} must reference a directory")
            elif kind == "json":
                require(target.is_file() and target.suffix == ".json", loc,
                        f"{field} must reference a JSON file")
                read_json(target)
            else:
                require(target.is_dir() or (target.is_file() and target.suffix == ".md"),
                        loc, f"{field} must reference a directory or Markdown file")


def skill_paths(manifest, plugin, codex, loc):
    declared = manifest.get("skills", "./skills/")
    if codex:
        require(isinstance(declared, str), loc, "skills must be a path string")
    roots = [safe_path(plugin, raw, plugin, loc)
             for raw in path_values(declared, loc)]
    if not codex and (plugin / "skills").is_dir():
        roots.append(safe_path(plugin, "skills", plugin, loc))
    result = set()
    for directory in roots:
        require(directory.is_dir(), loc, "skills path must be a directory")
        for child in sorted(directory.iterdir()):
            if child.name.startswith(".") or not child.is_dir():
                continue
            skill = safe_path(directory, child.name + "/SKILL.md", plugin, loc)
            require(skill.is_file(), loc, f"missing skill entrypoint: {child.name}")
            result.add(skill)
    require(bool(result), loc, "no skill entrypoints found")
    return result


def validate_manifest(plugin, identifier, codex, entry):
    relative = (".codex-plugin" if codex else ".claude-plugin") + "/plugin.json"
    loc = f"{plugin}/{relative}"
    manifest = read_under(plugin, relative, plugin, loc)
    require(name(manifest.get("name"), loc) == identifier, loc,
            "manifest name differs from catalog")
    version = nonempty(manifest.get("version"), loc + ".version")
    require(VERSION.fullmatch(version), loc, f"invalid SemVer: {version}")
    description = nonempty(manifest.get("description"), loc + ".description")
    if codex:
        interface = mapping(manifest.get("interface"), loc + ".interface")
        nonempty(interface.get("displayName"), loc + ".interface.displayName")
        require(interface.get("category") == entry["category"], loc,
                "interface category differs from catalog")
    else:
        require(description == entry["description"], loc,
                "manifest description differs from catalog")
    component_paths(manifest, plugin, codex, loc)
    return version, description, skill_paths(manifest, plugin, codex, loc)


def read_skill(path):
    try:
        content = path.read_text(encoding="utf-8")
        lines = content.splitlines()
        require(lines and lines[0] == "---", path, "missing YAML frontmatter")
        end = lines.index("---", 1)
        data = mapping(yaml.safe_load("\n".join(lines[1:end])), path)
    except (OSError, UnicodeError, ValueError, yaml.YAMLError) as exc:
        raise Invalid(f"{path}: invalid skill frontmatter: {exc}") from exc
    identifier = name(data.get("name"), f"{path}.name")
    require(identifier == path.parent.name, path, "skill name differs from directory")
    nonempty(data.get("description"), f"{path}.description")
    require(any(line.strip() for line in lines[end+1:]), path, "empty skill body")
    return identifier, "\n".join(lines[end+1:])


def check_references(path, body, plugin, published):
    for raw in LINK.findall(body):
        if raw.startswith("#") or urlsplit(raw).scheme or raw.startswith("//"):
            continue
        target = unquote(raw.split("#", 1)[0])
        if target:
            safe_path(path.parent, target, plugin, path, parent=True)
    for raw in REFERENCE.findall(body):
        if ":" in raw:
            identifier, relative = raw.split(":", 1)
            require(identifier in published, path, f"unknown referenced plugin: {identifier}")
            other = published[identifier][0]
            safe_path(other, relative, other, path)
        else:
            safe_path(path.parent, raw, plugin, path, parent=True)


def validate_catalogs(root, codex_data=None, claude_data=None):
    """Validate generated data in memory, or load both versioned catalogs."""
    root = Path(root).resolve()
    require((root / "plugins").is_dir() and not (root / "plugins").is_symlink(),
            root, "missing or symlinked plugins directory")
    codex_name, codex = catalog(root, CODEX, True, codex_data)
    claude_name, claude = catalog(root, CLAUDE, False, claude_data)
    require(codex_name == claude_name, root, "marketplace names differ")
    for identifier in codex.keys() & claude.keys():
        plugin, category, _ = codex[identifier]
        other, other_category, _ = claude[identifier]
        require((plugin, category) == (other, other_category), identifier,
                "catalog paths or categories differ")
    results = {}
    for is_codex, published in ((True, codex), (False, claude)):
        for identifier, (plugin, _, entry) in published.items():
            version, description, skills = validate_manifest(plugin, identifier, is_codex, entry)
            if identifier in results:
                cv, cd, cs = results[identifier]
                require(cv == version, identifier, "manifest versions differ")
                require(cd == description, identifier, "manifest descriptions differ")
                require(cs == skills, identifier, "skill entrypoints differ between clients")
            results[identifier] = (version, description, skills)
            seen = set()
            for skill in sorted(skills):
                skill_name, body = read_skill(skill)
                require(skill_name not in seen, skill, "duplicate skill name")
                seen.add(skill_name)
                check_references(skill, body, plugin, published)
    return len(results)


def validate(root=ROOT):
    return validate_catalogs(root)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="marketplace root")
    args = parser.parse_args(argv)
    try:
        count = validate(args.root)
    except (Invalid, OSError, UnicodeError, ValueError) as exc:
        print(f"Marketplace validation failed: {exc}", file=sys.stderr)
        return 1
    print(f"Marketplace catalogs consistent: {count} plugins")
    return 0


if __name__ == "__main__":
    sys.exit(main())
