"""Portable executable discovery, bounded subprocesses and no-clobber publishing."""
import ctypes
import errno
import os
import shutil
import subprocess
import sys
import tempfile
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


def _atomic_rename_noreplace(staged, destination):
    """Atomically rename ``staged`` onto ``destination`` without replacing existing files.

    Raises ``FileExistsError`` if ``destination`` already exists, or ``OSError(errno.ENOTSUP, ...)``
    if the platform/filesystem cannot guarantee atomic no-clobber rename.
    """
    if sys.platform == "win32":
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        move_file_ex = kernel32.MoveFileExW
        move_file_ex.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32]
        move_file_ex.restype = ctypes.c_int
        if move_file_ex(os.fspath(staged), os.fspath(destination), 0):
            return
        winerr = ctypes.get_last_error()
        if winerr in (80, 183):  # ERROR_FILE_EXISTS, ERROR_ALREADY_EXISTS
            raise FileExistsError(f"output already exists: {destination}")
        if winerr in (1, 50):  # ERROR_INVALID_FUNCTION, ERROR_NOT_SUPPORTED
            raise OSError(
                errno.ENOTSUP,
                f"atomic no-clobber publish unsupported on target filesystem: {destination}",
            ) from ctypes.WinError(winerr)
        raise ctypes.WinError(winerr)

    if sys.platform.startswith("linux"):
        libc = ctypes.CDLL(None, use_errno=True)
        renameat2 = getattr(libc, "renameat2", None)
        if renameat2 is None:
            raise OSError(
                errno.ENOTSUP,
                f"atomic no-clobber publish unsupported (renameat2 unavailable): {destination}",
            )
        renameat2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
        renameat2.restype = ctypes.c_int
        ctypes.set_errno(0)
        if renameat2(-100, os.fsencode(staged), -100, os.fsencode(destination), 1) == 0:
            return
        err = ctypes.get_errno()
        if err == errno.EEXIST:
            raise FileExistsError(f"output already exists: {destination}")
        if err in (errno.EINVAL, errno.ENOSYS, errno.ENOTSUP, getattr(errno, "EOPNOTSUPP", -1)):
            raise OSError(
                errno.ENOTSUP,
                f"atomic no-clobber publish unsupported on target filesystem: {destination}",
            )
        raise OSError(err, os.strerror(err), str(destination))

    if sys.platform == "darwin":
        libc = ctypes.CDLL(None, use_errno=True)
        renamex_np = getattr(libc, "renamex_np", None)
        if renamex_np is None:
            raise OSError(
                errno.ENOTSUP,
                f"atomic no-clobber publish unsupported (renamex_np unavailable): {destination}",
            )
        renamex_np.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
        renamex_np.restype = ctypes.c_int
        ctypes.set_errno(0)
        if renamex_np(os.fsencode(staged), os.fsencode(destination), 0x00000004) == 0:
            return
        err = ctypes.get_errno()
        if err == errno.EEXIST:
            raise FileExistsError(f"output already exists: {destination}")
        if err in (errno.EINVAL, errno.ENOSYS, errno.ENOTSUP, getattr(errno, "EOPNOTSUPP", -1)):
            raise OSError(
                errno.ENOTSUP,
                f"atomic no-clobber publish unsupported on target filesystem: {destination}",
            )
        raise OSError(err, os.strerror(err), str(destination))

    raise OSError(
        errno.ENOTSUP,
        f"atomic no-clobber publish unsupported on platform {sys.platform}: {destination}",
    )


def publish(source, destination):
    """Publish ``source`` to ``destination`` atomically without overwriting.

    Stages the complete file in ``destination.parent``, fsyncs it, then publishes via
    ``os.link``. When hard links are unsupported by the filesystem/environment, falls
    back to an OS-level atomic no-replace rename (``MoveFileExW`` on Windows,
    ``renameat2(RENAME_NOREPLACE)`` on Linux, ``renamex_np(RENAME_EXCL)`` on macOS).
    Fails closed with ``OSError(errno.ENOTSUP, ...)`` if atomic no-clobber publishing
    is unavailable; never streams directly into ``destination``.
    """
    source = Path(source)
    destination = Path(destination)
    if destination.is_symlink() or destination.exists():
        raise FileExistsError(f"output already exists: {destination}")
    if not destination.parent.is_dir():
        raise ValueError(f"output directory does not exist: {destination.parent}")
    # Stage completely in destination.parent, fsync, then atomically publish without overwrite.
    fd, staged_raw = tempfile.mkstemp(dir=destination.parent, prefix=".publish-", suffix=".tmp")
    staged = Path(staged_raw)
    try:
        with os.fdopen(fd, "wb") as out:
            with source.open("rb") as inp:
                shutil.copyfileobj(inp, out)
            out.flush()
            os.fsync(out.fileno())
        try:
            os.link(staged, destination)
        except FileExistsError:
            raise FileExistsError(f"output already exists: {destination}") from None
        except OSError as exc:
            unsupported_errnos = (
                errno.EPERM,
                errno.EXDEV,
                errno.ENOTSUP,
                getattr(errno, "EOPNOTSUPP", -1),
                errno.EACCES,
                errno.EINVAL,
            )
            unsupported_winerrors = (1, 5, 50)
            if (
                exc.errno not in unsupported_errnos
                and getattr(exc, "winerror", None) not in unsupported_winerrors
            ):
                raise
            _atomic_rename_noreplace(staged, destination)
    finally:
        staged.unlink(missing_ok=True)


def candidates(app, windows_names, mac_binary):
    paths = [Path("/Applications") / (app + ".app") / "Contents/MacOS" / mac_binary]
    for key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        value = os.environ.get(key)
        if value:
            paths.extend(Path(value) / app / filename for filename in windows_names)
            paths.extend(Path(value) / "Programs" / app / filename for filename in windows_names)
    return paths
