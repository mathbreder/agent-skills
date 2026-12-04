"""Fail-closed public artifact inventory and post-deployment byte verification."""
import argparse
import hashlib
import json
import os
import re
import stat
import sys
import time
from pathlib import Path
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener

EXPECTED_URL = "https://mathbreder.github.io/agent-skills/"
BASE_FILES = {"index.html", "assets/style.css", "assets/search.js"}
PLUGIN_PAGE = re.compile(r"plugins/[a-z0-9]+(?:-[a-z0-9]+)*/index\.html\Z")
DIGEST = re.compile(r"[a-f0-9]{64}\Z")
MAX_BYTES = 8 * 1024 * 1024


def validate_manifest(data):
    if not isinstance(data, dict) or not BASE_FILES <= data.keys():
        raise ValueError("manifest missing required public files")
    for relative, digest in data.items():
        if (not isinstance(relative, str) or
                (relative not in BASE_FILES and not PLUGIN_PAGE.fullmatch(relative))):
            raise ValueError(f"unexpected public path: {relative!r}")
        if not isinstance(digest, str) or not DIGEST.fullmatch(digest):
            raise ValueError("invalid SHA-256 digest")
    return data


def inventory(root, output):
    if __package__:
        from .build_marketplace_site import collect
    else:
        from build_marketplace_site import collect
    output = Path(output)
    if not output.is_dir() or output.is_symlink():
        raise ValueError("expected generated site directory")
    output = output.resolve()
    expected = BASE_FILES | {f"plugins/{p['name']}/index.html" for p in collect(root)}
    allowed_dirs = {parent.as_posix() for relative in expected
                    for parent in Path(relative).parents if parent != Path(".")}
    result = {}
    for current, dirs, names in os.walk(output, followlinks=False):
        for entry in dirs + names:
            path = Path(current) / entry
            relative = path.relative_to(output).as_posix()
            if path.is_symlink() or path.resolve() != path:
                raise ValueError(f"linked artifact entry: {relative}")
            info = path.stat()
            if entry in dirs:
                if not stat.S_ISDIR(info.st_mode) or relative not in allowed_dirs:
                    raise ValueError(f"unexpected artifact directory: {relative}")
                continue
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or
                    relative not in expected or not 0 < info.st_size <= MAX_BYTES):
                raise ValueError(f"unexpected or invalid artifact file: {relative}")
            result[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    if set(result) != expected:
        raise ValueError("artifact does not exactly match the published catalog")
    return validate_manifest(dict(sorted(result.items())))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("unexpected redirect from Pages")


def verify(url, manifest, sha, *, attempts=12, delay=10, opener=None):
    if not isinstance(url, str) or url.rstrip("/") + "/" != EXPECTED_URL:
        raise ValueError("unexpected Pages URL; review repository Pages settings")
    if not re.fullmatch(r"[0-9a-f]{40}", sha or ""):
        raise ValueError("invalid build SHA")
    validate_manifest(manifest)
    opener = opener or build_opener(NoRedirect())
    for attempt in range(attempts):
        try:
            checks = [("", manifest["index.html"]), *sorted(manifest.items())]
            for relative, digest in checks:
                target = EXPECTED_URL + quote(relative, safe="/") + "?build=" + sha
                req = Request(target, headers={"Cache-Control": "no-cache",
                                               "User-Agent": "AgentSkillsPagesVerifier/1.0"})
                with opener.open(req, timeout=15) as response:
                    if response.status != 200 or response.geturl() != target:
                        raise ValueError(f"unexpected HTTP response: {relative}")
                    payload = response.read(MAX_BYTES + 1)
                    if len(payload) > MAX_BYTES or hashlib.sha256(payload).hexdigest() != digest:
                        raise ValueError(f"published content differs from build: {relative}")
            print(f"Verified {len(manifest)} public files at {EXPECTED_URL}")
            return
        except (OSError, ValueError) as exc:
            if attempt == attempts - 1:
                raise ValueError(f"public verification failed: {exc}") from exc
            print(f"Pages not yet verified (attempt {attempt + 1}/{attempts}): {exc}", file=sys.stderr)
            time.sleep(delay)
    raise ValueError("verification requires at least one attempt")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    command = sub.add_parser("manifest")
    command.add_argument("output", type=Path)
    command.add_argument("--github-output", action="store_true")
    sub.add_parser("verify")
    args = parser.parse_args()
    try:
        if args.command == "manifest":
            data = inventory(Path(__file__).resolve().parents[1], args.output)
            encoded = json.dumps(data, separators=(",", ":"), sort_keys=True)
            if args.github_output:
                with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
                    stream.write("manifest=" + encoded + "\n")
            print(f"Verified artifact allowlist: {len(data)} files")
        else:
            verify(os.environ["PAGES_URL"], json.loads(os.environ["PAGES_MANIFEST"]),
                   os.environ["BUILD_SHA"])
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        print(f"Pages check failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
