"""Portable executable discovery, bounded subprocesses and no-clobber publishing."""
import os
import shutil
import subprocess
from pathlib import Path


def executable(explicit, env_key, names, candidates=()):
    chosen = explicit or os.environ.get(env_key)
    if chosen:
        found = shutil.which(str(chosen)) or (str(Path(chosen).resolve()) if Path(chosen).is_file() else None)
        if not found:
            raise ValueError(f"executable configured by {env_key} or option not found")
        return found
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    for path in candidates:
        if Path(path).is_file():
            return str(Path(path).resolve())
    raise ValueError(f"executable not found; set {env_key} or supply explicit path")


def run(command, timeout, *, env=None, cwd=None):
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    return subprocess.run(command, shell=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, encoding="utf-8", errors="replace", timeout=timeout,
                          env=env, cwd=cwd, check=False)


def publish(source, destination):
    destination = Path(destination)
    if destination.is_symlink() or destination.exists():
        raise FileExistsError(f"output already exists: {destination}")
    if not destination.parent.is_dir():
        raise ValueError(f"output directory does not exist: {destination.parent}")
    # Exclusive create; no overwrite even if a different process wins the race.
    with destination.open("xb") as out:
        try:
            with Path(source).open("rb") as inp:
                shutil.copyfileobj(inp, out)
        except BaseException:
            out.close()
            destination.unlink(missing_ok=True)
            raise


def candidates(app, windows_names, mac_binary):
    paths = [Path("/Applications") / (app + ".app") / "Contents/MacOS" / mac_binary]
    for key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        value = os.environ.get(key)
        if value:
            paths.extend(Path(value) / app / filename for filename in windows_names)
            paths.extend(Path(value) / "Programs" / app / filename for filename in windows_names)
    return paths
