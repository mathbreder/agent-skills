"""Read-only per-plugin release planning and explicit approval preflight.

Never writes tags, pushes, creates releases or changes marketplace status.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

if __package__:
    from .sync_plugin_versions import managed_plugins, release_metadata, changelog, sync
    from .generate_marketplace import generate
    from .validate_marketplace import ROOT, Invalid, read_under
else:
    from sync_plugin_versions import managed_plugins, release_metadata, changelog, sync
    from generate_marketplace import generate
    from validate_marketplace import ROOT, Invalid, read_under

SHA = re.compile(r"[0-9a-f]{40}\Z")
REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")
STABLE = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z")
RUN = re.compile(r"[1-9][0-9]{0,19}\Z")
EMPTY_UNRELEASED = {"- Sem alterações registradas.", "- No changes recorded."}
WORKFLOW = ".github/workflows/marketplace-pages.yml"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def command(root, *args):
    result = subprocess.run(args, cwd=root, stdin=subprocess.DEVNULL,
                            capture_output=True, text=True, encoding="utf-8",
                            timeout=90)
    require(result.returncode == 0, f"{args[0]} {args[1]} failed (exit {result.returncode})")
    return result.stdout


def repository(root):
    raw = command(root, "git", "remote", "get-url", "origin").strip()
    for prefix in ("https://github.com/", "git@github.com:", "ssh://git@github.com/"):
        if raw.startswith(prefix):
            value = raw[len(prefix):].removesuffix(".git")
            require(REPO.fullmatch(value) and all(x not in (".", "..") for x in value.split("/")),
                    "invalid GitHub origin repository")
            return value
    raise ValueError("origin must be an explicit github.com repository URL without credentials")


def remote_state(root, repo):
    refs = {}
    for line in command(root, "git", "ls-remote", "--refs", "origin",
                        "refs/heads/main", "refs/tags/*").splitlines():
        sha, sep, ref = line.partition("\t")
        require(sep and SHA.fullmatch(sha) and ref not in refs, "invalid remote ref inventory")
        refs[ref] = sha
    require("refs/heads/main" in refs, "remote main not found")
    # Include drafts visible to the authenticated operator. Fail closed if the
    # inventory cannot be read, rather than assuming a missing tag is available.
    pages = json.loads(command(root, "gh", "api", "--hostname", "github.com",
                               "--paginate", "--slurp", f"repos/{repo}/releases?per_page=100"))
    require(isinstance(pages, list) and all(isinstance(p, list) for p in pages),
            "unexpected release inventory")
    releases = set()
    for page in pages:
        for row in page:
            require(isinstance(row, dict) and isinstance(row.get("tag_name"), str),
                    "invalid release inventory")
            releases.add(row["tag_name"])
    return refs, releases


def ci_record(root, repo, run_id, sha):
    if run_id is None:
        return None
    require(RUN.fullmatch(run_id), "invalid CI run ID")
    data = json.loads(command(root, "gh", "api", "--hostname", "github.com",
                              f"repos/{repo}/actions/runs/{run_id}"))
    require(isinstance(data, dict), "invalid CI run response")
    return {"id": run_id, "sha": data.get("head_sha"), "branch": data.get("head_branch"),
            "path": data.get("path"), "event": data.get("event"),
            "status": data.get("status"), "conclusion": data.get("conclusion"),
            "url": f"https://github.com/{repo}/actions/runs/{run_id}",
            "same_main_success": (data.get("head_sha") == sha
                                  and data.get("head_branch") == "main"
                                  and data.get("path") == WORKFLOW
                                  and data.get("event") in ("push", "workflow_dispatch")
                                  and data.get("status") == "completed"
                                  and data.get("conclusion") == "success")}


def release_sections(plugin, version, status):
    changelog(plugin, version, status)
    lines = (plugin / "CHANGELOG.md").read_text(encoding="utf-8").splitlines()
    headings = [i for i, line in enumerate(lines) if line.startswith("## ")]
    pending = [line.strip() for line in lines[headings[0]+1:headings[1]]
               if line.strip() and line.strip() not in EMPTY_UNRELEASED]
    end = headings[2] if len(headings) > 2 else len(lines)
    current = lines[headings[1]+1:end]
    notes = "\n".join(current).strip() + "\n"
    evidence = [line[len("- Verification: "):].strip() for line in current
                if line.startswith("- Verification: ")]
    return pending, notes, evidence


def entry(plugin, identifier, descriptor, version, status, pending, notes,
          evidence, refs, releases, local_tags, ci, runtime_reference):
    tag = f"{identifier}/v{version}"
    blockers = []
    if descriptor["status"] != "published":
        blockers.append("plugin is not published in the marketplace")
    if status != "verified":
        blockers.append("release_status is not verified")
    if not STABLE.fullmatch(version):
        blockers.append("stable release requires MAJOR.MINOR.PATCH")
    if pending:
        blockers.append("Unreleased contains changes; finalize version and changelog first")
    if "refs/tags/" + tag in refs or tag in local_tags or tag in releases:
        blockers.append("tag or release already exists; choose a new version")
    if not ci or not ci["same_main_success"]:
        blockers.append("successful full Marketplace Pages run for exact main SHA required")
    if not evidence:
        blockers.append("current version lacks Verification changelog evidence")
    if not runtime_reference:
        blockers.append("independently reviewed runtime evidence reference required")
    return {"plugin": identifier, "path": plugin, "version": version,
            "release_status": status, "marketplace_status": descriptor["status"],
            "clients": sorted(descriptor["clients"]), "tag": tag,
            "title": f"{identifier} v{version}", "notes": notes,
            "verification_entries": evidence, "runtime_reference": runtime_reference,
            "unreleased": pending, "blockers": blockers,
            "eligible_for_manual_approval": not blockers}


def plan_digest(plan):
    encoded = json.dumps(plan, sort_keys=True, ensure_ascii=True, separators=(",", ":"),
                         allow_nan=False).encode("ascii")
    return hashlib.sha256(encoded).hexdigest()


def create_plan(root, plugin=None, run_id=None, runtime_reference=None):
    root = root.resolve()
    require(not command(root, "git", "status", "--porcelain", "--untracked-files=all").strip(),
            "clean checkout required")
    sha = command(root, "git", "rev-parse", "HEAD").strip()
    require(SHA.fullmatch(sha), "invalid checkout SHA")
    repo = repository(root)
    refs, releases = remote_state(root, repo)
    require(refs["refs/heads/main"] == sha, "checkout must equal current remote main")
    sync(root, check=True)
    generate(root, check=True)
    local_tags = set(command(root, "git", "tag", "--list").splitlines())
    ci = ci_record(root, repo, run_id, sha)
    if runtime_reference is not None:
        require(plugin is not None and 0 < len(runtime_reference.strip()) <= 512
                and "\n" not in runtime_reference and "\r" not in runtime_reference,
                "runtime evidence must reference one selected plugin")
    entries = []
    for identifier, path in managed_plugins(root):
        if plugin is not None and identifier != plugin:
            continue
        relative = path.relative_to(root).as_posix()
        descriptor = read_under(path, "marketplace.json", path, path)
        version, status = release_metadata(path)
        pending, notes, evidence = release_sections(path, version, status)
        entries.append(entry(relative, identifier, descriptor, version, status, pending, notes,
                             evidence, refs, releases, local_tags, ci, runtime_reference))
    require(entries, "unknown plugin or empty marketplace")
    return {"schema": 1, "repository": repo, "main_sha": sha, "ci": ci, "plugins": entries,
            "policy": "stable releases only; manual maintainer approval; no repository mutations"}


def approve(plan, digest, confirmation):
    require(re.fullmatch(r"[0-9a-f]{64}", digest) and plan_digest(plan) == digest,
            "plan digest changed; review a fresh plan")
    require(len(plan["plugins"]) == 1, "approve exactly one plugin")
    item = plan["plugins"][0]
    require(item["eligible_for_manual_approval"], "release blocked: " + "; ".join(item["blockers"]))
    require(confirmation == item["tag"] + "@" + plan["main_sha"],
            "confirmation must equal TAG@MAIN_SHA")
    # No shell evaluation or command execution. Explicitly expose each argv
    # and notes; maintainers execute only after authorization and review.
    tag, sha = item["tag"], plan["main_sha"]
    return {"plan_sha256": digest, "confirmation": confirmation,
            "repository": plan["repository"], "main_sha": sha, "tag": tag,
            "notes": item["notes"], "ci": plan["ci"],
            "runtime_reference": item["runtime_reference"],
            "manual_commands": [
                ["git", "tag", "-a", tag, sha, "-m", item["title"]],
                ["git", "push", "origin", "refs/tags/" + tag],
                ["gh", "release", "create", tag, "--repo", plan["repository"],
                 "--verify-tag", "--title", item["title"], "--notes-file", "REVIEWED_NOTES.md"]
            ],
            "status": "approval preflight passed; no tag or release created"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--plugin")
    parser.add_argument("--ci-run")
    parser.add_argument("--runtime-reference",
                        help="reviewed evidence reference for the exact selected plugin/version/SHA")
    parser.add_argument("--approve-digest")
    parser.add_argument("--confirm", help="explicit TAG@MAIN_SHA confirmation")
    args = parser.parse_args(argv)
    try:
        plan = create_plan(args.root, args.plugin, args.ci_run, args.runtime_reference)
        require((args.approve_digest is None) == (args.confirm is None),
                "approval requires both digest and explicit confirmation")
        result = (approve(plan, args.approve_digest, args.confirm) if args.approve_digest
                  else {"plan": plan, "plan_sha256": plan_digest(plan)})
        print(json.dumps(result, ensure_ascii=True, indent=2, allow_nan=False))
    except (Invalid, OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        print(f"Release planning failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
