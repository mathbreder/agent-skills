"""Opt-in client installation smoke test in a disposable local marketplace.

No model prompts, login, skill execution, printer actions or production credentials.
Run only on reviewed code with trusted client binaries in a disposable OS account/VM.
"""
import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

if __package__:
    from .generate_marketplace import catalog_data, validate_managed, encode
    from .validate_marketplace import ROOT, CODEX, CLAUDE, read_json, skill_paths, read_skill
else:
    from generate_marketplace import catalog_data, validate_managed, encode
    from validate_marketplace import ROOT, CODEX, CLAUDE, read_json, skill_paths, read_skill

ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
ALLOWED_ENV = {"PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "LANG", "LC_ALL",
               "LC_CTYPE", "SYSTEMDRIVE", "PROCESSOR_ARCHITECTURE", "NUMBER_OF_PROCESSORS"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def isolated_environment(root):
    root = root.resolve()
    env = {k: v for k, v in os.environ.items() if k.upper() in ALLOWED_ENV}
    for directory in ("home", "config", "cache", "data", "tmp", "codex", "claude"):
        (root / directory).mkdir()
    env.update(HOME=str(root / "home"), USERPROFILE=str(root / "home"),
               APPDATA=str(root / "config"), LOCALAPPDATA=str(root / "data"),
               XDG_CONFIG_HOME=str(root / "config"), XDG_CACHE_HOME=str(root / "cache"),
               XDG_DATA_HOME=str(root / "data"), TMPDIR=str(root / "tmp"),
               TMP=str(root / "tmp"), TEMP=str(root / "tmp"),
               CODEX_HOME=str(root / "codex"), CLAUDE_CONFIG_DIR=str(root / "claude"),
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never",
               CI="true", NO_COLOR="1", TERM="dumb",
               DISABLE_TELEMETRY="1", DISABLE_ERROR_REPORTING="1",
               CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1")
    return env


def run(args, cwd, env, timeout=90):
    # No shell, stdin, raw environment dump or model calls.
    result = subprocess.run([str(x) for x in args], cwd=cwd, env=env,
                            stdin=subprocess.DEVNULL, capture_output=True,
                            text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if result.returncode:
        # Do not expose arbitrary client output or authentication diagnostics in CI.
        raise ValueError(f"client command failed: {args[1:4]} (exit {result.returncode})")
    return ANSI.sub("", result.stdout)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage(root, target, client, candidates=False):
    """Copy only tracked plugin files from a clean, trusted checkout."""
    root = root.resolve()
    validate_managed(root)
    codex, claude = catalog_data(root, include_development=candidates)
    data = codex if client == "codex" else claude
    catalog_path = CODEX if client == "codex" else CLAUDE
    target.mkdir()
    catalog_file = target / catalog_path
    catalog_file.parent.mkdir(parents=True)
    catalog_file.write_bytes(encode(data))
    tracked = subprocess.check_output(["git", "ls-files", "-z", "--", "plugins"],
                                      cwd=root).decode("utf-8").split("\0")
    expected = {}
    for entry in data["plugins"]:
        source = entry["source"]["path"] if client == "codex" else entry["source"]
        rel = Path(source)
        plugin = root / rel
        manifest = read_json(plugin / ("." + client + "-plugin/plugin.json"))
        names = sorted(read_skill(path)[0] for path in
                       skill_paths(manifest, plugin, client == "codex", str(plugin)))
        hashes = {}
        for raw in tracked:
            if not raw or not Path(raw).is_relative_to(rel):
                continue
            path = root / raw
            require(path.is_file() and path.resolve() == path.absolute() and not path.is_symlink(),
                    "nonregular or linked tracked plugin path")
            within = Path(raw).relative_to(rel)
            # Test source packages only. Do not stage local credentials or executable
            # installer manifests/hooks/MCP configs; unsupported types block the smoke.
            require(not any(part.lower() in {".env", ".git", "node_modules", "__pycache__"}
                            or part.lower().startswith(".env.") for part in within.parts),
                    "unsafe tracked plugin path")
            destination = target / raw
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, destination)
            hashes[within.as_posix()] = digest(destination)
        require(hashes, "no tracked plugin files")
        require(not any(manifest.get(key) for key in ("mcpServers", "hooks", "lspServers", "apps", "userConfig"))
                and not any(entry.get(key) for key in ("mcpServers", "hooks", "lspServers", "apps", "userConfig",
                                                      "dependencies", "commands", "installCommand"))
                and not any(manifest.get(key) for key in ("dependencies", "commands"))
                and not any((target / rel / path).exists() for path in
                            ("hooks", ".mcp.json", "mcp.json", ".app.json", ".lsp.json", "package.json",
                             "plugin.json", "commands", "agents", "monitors")),
                "plugin has active or unsupported components; requires separate reviewed test")
        expected[entry["name"]] = {"skills": names, "hashes": hashes, "source": rel.as_posix()}
    require(expected, "no plugins for requested client")
    return data["name"], expected


def verify_resources(location, sandbox, expected):
    require(isinstance(location, str) and location, "client did not report plugin root")
    path = Path(location).resolve(strict=True)
    require(path.is_dir() and path.is_relative_to(sandbox.resolve()), "plugin root outside disposable sandbox")
    for relative, checksum in expected["hashes"].items():
        file = path / relative
        require(file.is_file() and not file.is_symlink() and file.resolve().is_relative_to(path),
                f"installed resource missing or unsafe: {relative}")
        require(digest(file) == checksum, f"installed resource differs: {relative}")
    return len(expected["hashes"])


def installed_rows(raw, client):
    data = json.loads(raw)
    rows = data.get("installed") if client == "codex" and isinstance(data, dict) else data
    require(isinstance(rows, list) and all(isinstance(row, dict) for row in rows),
            "unsupported client list JSON schema")
    return rows


def installed_row(rows, client, qualified):
    key = "pluginId" if client == "codex" else "id"
    found = [row for row in rows if row.get(key) == qualified]
    require(len(found) == 1, f"missing or duplicate installed plugin: {qualified}")
    row = found[0]
    require(row.get("enabled") is True and not row.get("errors"), f"plugin not enabled or load errors: {qualified}")
    if client == "codex":
        require(row.get("installed") is True, f"plugin not installed: {qualified}")
    else:
        require(row.get("scope") == "user", f"unexpected install scope: {qualified}")
    return row


def verify_inventory(raw, names):
    # Claude's details command is human-readable. Require the documented Skills
    # count and each exact token within Component inventory, not elsewhere.
    plain = ANSI.sub("", raw)
    require("Component inventory" in plain and "Projected token cost" in plain,
            "unsupported Claude component inventory output")
    section = plain.split("Component inventory", 1)[1].split("Projected token cost", 1)[0]
    counts = re.findall(r"\bSkills\s*\((\d+)\)", section, re.I)
    require(counts == [str(len(names))], "Claude skill count differs or output format unsupported")
    for name in names:
        require(re.search(r"(?<![a-zA-Z0-9_-])" + re.escape(name) + r"(?![a-zA-Z0-9_-])", section),
                f"Claude inventory missing skill: {name}")


def smoke(root, client, executable, candidates=False):
    # This is config isolation, not an OS security boundary. System-wide managed
    # configuration and keychains are outside this script's control.
    with tempfile.TemporaryDirectory(prefix="marketplace client ") as temp:
        sandbox = Path(temp).resolve()
        env = isolated_environment(sandbox)
        cwd = sandbox / "workspace"
        cwd.mkdir()
        marketplace = sandbox / "marketplace"
        market, expected = stage(root, marketplace, client, candidates)
        cmd = lambda *args: run([executable, *args], cwd, env)
        version = cmd("--version").strip()
        require(bool(version) and len(version) < 256, "invalid client version")
        if client == "claude":
            cmd("plugin", "validate", str(marketplace))
            for data in expected.values():
                cmd("plugin", "validate", str(marketplace / data["source"]))
        cmd("plugin", "marketplace", "add", str(marketplace))
        added = {}
        for name in expected:
            qualified = name + "@" + market
            if client == "codex":
                # Supported by builds exposing plugin add/list. Older clients
                # fail explicitly instead of substituting a fake installation.
                data = json.loads(cmd("plugin", "add", qualified, "--json"))
                require(data.get("pluginId") == qualified, "Codex install identity differs")
                added[name] = data.get("installedPath")
            else:
                cmd("plugin", "install", qualified, "--scope", "user")
        raw = (cmd("plugin", "list", "--marketplace", market, "--json") if client == "codex"
               else cmd("plugin", "list", "--json"))
        rows = installed_rows(raw, client)
        results = []
        for name, data in expected.items():
            qualified = name + "@" + market
            row = installed_row(rows, client, qualified)
            location = added[name] if client == "codex" else row.get("readFromFolder") or row.get("installPath")
            count = verify_resources(location, sandbox, data)
            if client == "claude":
                verify_inventory(cmd("plugin", "details", qualified), data["skills"])
            results.append({"id": qualified, "installed_enabled": True,
                            "resource_files_verified": count, "expected_skills": data["skills"],
                            "skill_discovery": "client component inventory passed" if client == "claude"
                            else "not verified; session-level skill discovery required"})
        return {"client": client, "version": version, "platform": platform.platform(),
                "candidate_catalog": candidates, "marketplace": market, "plugins": results,
                "status": "installation/resource checks passed; no skill execution or model calls"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", required=True, choices=("codex", "claude"))
    parser.add_argument("--executable", required=True, type=Path,
                        help="trusted native executable (not a .cmd/.bat wrapper)")
    parser.add_argument("--include-development", action="store_true")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    try:
        executable = args.executable.resolve(strict=True)
        require(executable.is_file() and executable.suffix.lower() not in (".cmd", ".bat"),
                "use a trusted executable, not a shell wrapper")
        root = args.root.resolve()
        status = subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=all"], cwd=root)
        require(not status.strip(), "client smoke requires a clean checkout")
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
        result = smoke(root, args.client, executable, args.include_development)
        result["commit"] = sha
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return 0
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        print(f"Client smoke failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
