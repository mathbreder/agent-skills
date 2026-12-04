"""Report actual CI capabilities and fail if tests changed the checkout."""
import argparse
import json
import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clean-checkout", action="store_true")
    args = parser.parse_args()
    if args.clean_checkout:
        result = subprocess.run(["git", "status", "--porcelain=v1", "--untracked-files=all"],
                                check=True, capture_output=True)
        if result.stdout:
            print(result.stdout.decode("utf-8", errors="replace"), file=sys.stderr)
            return 1
        print("Checkout unchanged")
        return 0
    git = subprocess.run(["git", "--version"], check=True, capture_output=True,
                         text=True, encoding="utf-8").stdout.strip()
    with tempfile.TemporaryDirectory(prefix="agent-skills ambiente ") as tmp:
        root = Path(tmp)
        target = root / "diretório"
        target.mkdir()
        link = root / "link"
        try:
            link.symlink_to(target, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            symlink = {"available": False, "reason": str(exc)}
        else:
            symlink = {"available": True}
            link.unlink()
    print(json.dumps({"os": platform.platform(), "python": sys.version,
                      "git": git, "utf8_mode": sys.flags.utf8_mode,
                      "directory_symlink": symlink}, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
