"""Extract portable archives to a local working directory.

exFAT does not preserve Unix executable bits reliably, so runtime binaries
are extracted off the USB drive. Large models and ZIM files stay on the drive.
"""

from __future__ import annotations

import os
import shutil
import tarfile
import zipfile
from pathlib import Path
from typing import Iterable, Optional

from .common import host_platform_id
from .drives import Drive


class ExtractError(RuntimeError):
    pass


def workdir() -> Path:
    return Path(os.environ.get("OUTPOST_WORKDIR", Path.home() / ".outpost" / "work"))


def _safe_extract_tar(archive: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r:*") as tf:
        for member in tf.getmembers():
            target = (dest / member.name).resolve()
            if not str(target).startswith(str(dest.resolve())):
                raise ExtractError(f"Refusing tar path traversal: {member.name}")
        tf.extractall(dest)


def _safe_extract_zip(archive: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as zf:
        for name in zf.namelist():
            target = (dest / name).resolve()
            if not str(target).startswith(str(dest.resolve())):
                raise ExtractError(f"Refusing zip path traversal: {name}")
        zf.extractall(dest)


def extract_archive(archive: Path, dest: Path) -> Path:
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    name = archive.name.lower()
    if name.endswith((".tar.gz", ".tgz", ".tar.xz", ".tar")):
        _safe_extract_tar(archive, dest)
    elif name.endswith(".zip"):
        _safe_extract_zip(archive, dest)
    else:
        raise ExtractError(f"Unsupported archive type: {archive}")
    _mark_executables(dest)
    return dest


def _mark_executables(root: Path) -> None:
    if os.name == "nt":
        return
    for dirpath, _, filenames in os.walk(root):
        for filename in filenames:
            path = Path(dirpath) / filename
            if filename.endswith((".exe", ".dll")):
                continue
            if os.access(path, os.X_OK):
                continue
            # Heuristic: binaries and scripts without extensions, or known names.
            if "." not in filename or filename.endswith((".sh", ".command")):
                try:
                    mode = path.stat().st_mode
                    path.chmod(mode | 0o111)
                except OSError:
                    pass


def find_file(root: Path, names: Iterable[str]) -> Optional[Path]:
    wanted = set(names)
    if not root.exists():
        return None
    for dirpath, _, filenames in os.walk(root):
        for filename in filenames:
            if filename in wanted:
                return Path(dirpath) / filename
    return None


def extract_current_platform(drive: Drive) -> dict:
    plat = host_platform_id()
    root = drive.outpost_root
    work = workdir()
    results = {}

    mapping = {
        "llama": (
            _first_archive(root / "inference" / plat, ("llama-",)),
            work / "inference" / plat,
        ),
        "python": (
            _python_archive(root / "runtimes" / "python", plat),
            work / "python",
        ),
        "node": (
            _node_archive(root / "runtimes" / "node", plat),
            work / "node",
        ),
        "sqlite": (
            _sqlite_archive(root / "runtimes" / "sqlite", plat),
            work / "sqlite",
        ),
        "kiwix": (
            _first_archive(root / "tools" / "kiwix" / plat, ("kiwix-tools",)),
            work / "kiwix",
        ),
        "opencode": (
            _opencode_archive(root / "tools" / "opencode", plat),
            work / "opencode",
        ),
        "llama-ui": (
            _llama_ui_archive(root / "inference"),
            work / "inference" / "ui",
        ),
    }
    for key, (archive, dest) in mapping.items():
        if archive is None:
            results[key] = {"ok": False, "reason": "archive missing"}
            continue
        extract_archive(archive, dest)
        results[key] = {"ok": True, "archive": str(archive), "dest": str(dest)}
    return results


def _first_archive(directory: Path, prefixes: tuple) -> Optional[Path]:
    if not directory.exists():
        return None
    matches = []
    for path in directory.iterdir():
        if path.name.startswith("._"):
            continue
        if path.suffix.lower() in {".gz", ".xz", ".zip", ".tgz"} or path.name.endswith(".tar.gz"):
            if any(path.name.startswith(prefix) or prefix in path.name for prefix in prefixes):
                matches.append(path)
    return sorted(matches)[0] if matches else None


def _python_archive(directory: Path, plat: str) -> Optional[Path]:
    token = {
        "macos-arm64": "aarch64-apple-darwin",
        "macos-x64": "x86_64-apple-darwin",
        "linux-x64": "x86_64-unknown-linux-gnu",
        "windows-x64": "x86_64-pc-windows-msvc",
    }.get(plat)
    if not token or not directory.exists():
        return None
    for path in sorted(directory.glob("*.tar.gz")):
        if path.name.startswith("._"):
            continue
        if token in path.name and "install_only" in path.name:
            return path
    return None


def _sqlite_archive(directory: Path, plat: str) -> Optional[Path]:
    token = {
        "macos-arm64": "osx-arm64",
        "macos-x64": "osx-x64",
        "linux-x64": "linux-x64",
        "windows-x64": "win-x64",
    }.get(plat)
    if not token or not directory.exists():
        return None
    matches = [p for p in directory.glob(f"*{token}*.zip") if not p.name.startswith("._")]
    return matches[0] if matches else None


def _opencode_archive(directory: Path, plat: str) -> Optional[Path]:
    token = {
        "macos-arm64": "darwin-arm64",
        "macos-x64": "darwin-x64",
        "linux-x64": "linux-x64",
        "windows-x64": "windows-x64",
    }.get(plat)
    if not token or not directory.exists():
        return None
    matches = [p for p in directory.iterdir() if token in p.name and not p.name.startswith("._")]
    return matches[0] if matches else None


def _node_archive(directory: Path, plat: str) -> Optional[Path]:
    token = {
        "macos-arm64": "darwin-arm64",
        "macos-x64": "darwin-x64",
        "linux-x64": "linux-x64",
        "windows-x64": "win-x64",
    }.get(plat)
    if not token or not directory.exists():
        return None
    matches = [
        p
        for p in directory.iterdir()
        if token in p.name and not p.name.startswith("._") and p.is_file()
    ]
    return sorted(matches)[0] if matches else None


def _llama_ui_archive(directory: Path) -> Optional[Path]:
    if not directory.exists():
        return None
    matches = [
        p
        for p in directory.iterdir()
        if p.is_file() and not p.name.startswith("._") and "ui" in p.name and p.name.endswith(".tar.gz")
    ]
    return sorted(matches)[0] if matches else None


def llama_ui_dir() -> Optional[Path]:
    index = find_file(workdir() / "inference" / "ui", ("index.html",))
    return index.parent if index else None
