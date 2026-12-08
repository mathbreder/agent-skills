"""Read-only legacy migration preflight; never reads queue contents or credentials."""
import argparse
import json
import hashlib
import re
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUEUE = Path("breder-github-workflow/queue.json")
TARGETS = ("plugins/tools/github-workflow", "plugins/disciplines/project-quality-devops")
BASELINE = "7b90d872b4abe2942afc9e17cfff40c7e5b92db7"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          stdin=subprocess.DEVNULL, capture_output=True,
                          text=True, encoding="utf-8", timeout=30).stdout.strip()


def regular(root, relative):
    path = root / relative
    require(path.is_file() and not path.is_symlink()
            and path.resolve() == path and path.is_relative_to(root),
            f"missing or unsafe inventory path: {relative}")
    return path


def inventory(root=ROOT):
    root = Path(root).resolve(strict=True)
    data = json.loads(regular(root, "marketplace/legacy-inventory.json").read_text(encoding="utf-8"))
    require(data["schema"] == 1 and data["baseline"] == BASELINE, "unexpected inventory baseline")
    require(data["queue_path"] == QUEUE.as_posix() and data["schema_name"] == "breder_queue",
            "queue contract changed")
    seen = set()
    for item in data["mappings"]:
        relative = item["legacy"]
        require(relative not in seen and relative.startswith(("skills/", "references/", "integrations/")),
                "invalid or duplicate legacy mapping")
        seen.add(relative)
        prefix = TARGETS[1] if relative.startswith("skills/project-quality-devops/") else TARGETS[0]
        require(item["target"] == prefix + "/" + relative, "invalid successor mapping")
        original = regular(root, relative)
        target = regular(root, item["target"])
        # Normalize checkout line endings for the tracked text snapshot.
        content = original.read_bytes().replace(b'\r\n', b'\n')
        blob = hashlib.sha1(b'blob ' + str(len(content)).encode('ascii') + b'\0' + content).hexdigest()
        require(blob == item['baseline_blob'], f'legacy snapshot changed: {relative}')
        # Canonical SQL must remain unchanged relative to the legacy snapshot.
        if relative in ("integrations/supabase/schema.sql", "integrations/supabase/smoke.sql"):
            require(original.read_bytes() == target.read_bytes(), "Supabase SQL contract drift")
    actual = {p.relative_to(root).as_posix() for directory in ("skills", "references", "integrations")
              for p in (root / directory).rglob("*") if p.is_file()}
    require(actual == seen, "legacy snapshot inventory drift")
    for relative in data["legacy_entrypoints"] + data["retained_history"]:
        regular(root, relative)
    for relative in ("plugin.json", ".codex-plugin/plugin.json"):
        manifest = json.loads(regular(root, relative).read_text(encoding="utf-8"))
        require(manifest["name"] == data["legacy_plugin"] and manifest["version"] == data["legacy_version"],
                "legacy plugin identity changed")
    for relative in (".agents/plugins/marketplace.json", ".claude-plugin/marketplace.json"):
        catalog = json.loads(regular(root, relative).read_text(encoding="utf-8"))
        names = [p["name"] for p in catalog["plugins"]]
        require(catalog["name"] == data["marketplace"] and data["legacy_plugin"] not in names
                and {"github-workflow", "project-quality-devops"} <= set(names),
                "marketplace migration identity drift")
    for prefix in TARGETS:
        for client in ("codex", "claude"):
            manifest = json.loads(regular(root, prefix + f"/.{client}-plugin/plugin.json").read_text(encoding="utf-8"))
            require(manifest["name"] == prefix.split("/")[-1], "successor identity drift")
    return {"legacy_plugin": data["legacy_plugin"], "mapped_files": len(seen),
            "sql_files_equal": True, "legacy_snapshot_retained": True,
            "marketplace": data["marketplace"]}


def queue_location(repo):
    repo = Path(repo).resolve(strict=True)
    common = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    require(common.is_absolute() and common.is_dir() and not common.is_symlink(),
            "invalid Git common directory")
    common = common.resolve(strict=True)
    path = common / QUEUE
    # Inspect metadata only; reject symlinks/junctions and unusual file types.
    for part in (path.parent, path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        require(not part.is_symlink() and part.resolve() == part
                and not (getattr(info, "st_file_attributes", 0) & 0x400),
                "linked queue path; stop and inspect privately")
        require(stat.S_ISDIR(info.st_mode) if part == path.parent else stat.S_ISREG(info.st_mode),
                "unexpected queue path type")
    return path


def preflight(repo):
    path = queue_location(repo)
    return {"queue_path": str(path), "local_queue_present": path.is_file(),
            "contents_read": False, "credentials_read": False,
            "central_backend_checked": False,
            "status": "read-only path inspection; not migration or reservation approval"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, help="trusted target repository; optional local queue location check")
    args = parser.parse_args(argv)
    try:
        result = {"inventory": inventory()}
        if args.repo is not None:
            result["target"] = preflight(args.repo)
        print(json.dumps(result, ensure_ascii=True, indent=2))
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        print(f"Migration preflight failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
