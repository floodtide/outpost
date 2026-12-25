"""Shared paths, formatting, hashing, and TLS helpers."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import ssl
import sys
from pathlib import Path
from typing import Any, Iterable, Optional


VERSION = "0.1.0"
USER_AGENT = "OUTPOST/0.1 (offline environment provisioner)"
RESERVE_BYTES = 10 * 1024 * 1024 * 1024  # 10 GiB kept free on each drive
HASH_CHUNK = 1024 * 1024


def repo_root() -> Path:
    env = os.environ.get("OUTPOST_REPO")
    if env:
        return Path(env).expanduser().resolve()
    here = Path(__file__).resolve()
    # src/common.py -> repo root
    candidate = here.parent.parent
    if (candidate / "outpost.py").exists() or (candidate / "manifests").exists():
        return candidate
    # Drive snapshot: OUTPOST/project/src/common.py
    if candidate.name == "project" and (candidate.parent / "START_HERE.txt").exists():
        return candidate
    return candidate


def manifests_dir() -> Path:
    return repo_root() / "manifests"


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def dump_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, sort_keys=False)
        fh.write("\n")
    tmp.replace(path)


def human_bytes(n: Optional[int]) -> str:
    if n is None:
        return "unknown"
    sign = "-" if n < 0 else ""
    value = float(abs(n))
    units = ["B", "KiB", "MiB", "GiB", "TiB"]
    for unit in units:
        if value < 1024.0 or unit == units[-1]:
            if unit == "B":
                return f"{sign}{int(value)} {unit}"
            return f"{sign}{value:.2f} {unit}"
        value /= 1024.0
    return f"{sign}{n} B"


def sha256_file(path: Path, progress: bool = False) -> str:
    digest = hashlib.sha256()
    total = path.stat().st_size
    done = 0
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(HASH_CHUNK)
            if not chunk:
                break
            digest.update(chunk)
            done += len(chunk)
            if progress and total:
                pct = (done / total) * 100.0
                # Keep progress sparse so long hashes do not flood logs.
                if int(pct) % 5 == 0:
                    sys.stderr.write(f"\r  hashing {path.name}: {pct:5.1f}%")
                    sys.stderr.flush()
    if progress:
        sys.stderr.write("\n")
    return digest.hexdigest()


def md5_file(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(HASH_CHUNK)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def sha3_256_file(path: Path) -> str:
    digest = hashlib.sha3_256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(HASH_CHUNK)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def ssl_context() -> ssl.SSLContext:
    """Create a verifying TLS context, including macOS Python.org installs."""
    ctx = ssl.create_default_context()
    if ctx.get_ca_certs():
        return ctx
    candidates = [
        os.environ.get("SSL_CERT_FILE"),
        "/etc/ssl/cert.pem",
        "/private/etc/ssl/cert.pem",
        "/etc/pki/tls/certs/ca-bundle.crt",
        "/etc/ssl/certs/ca-certificates.crt",
    ]
    for cafile in candidates:
        if cafile and Path(cafile).is_file():
            try:
                loaded = ssl.create_default_context(cafile=cafile)
                if loaded.get_ca_certs():
                    return loaded
            except ssl.SSLError:
                continue
    return ctx


def host_os() -> str:
    system = platform.system().lower()
    if system == "darwin":
        return "macos"
    if system == "windows":
        return "windows"
    if system == "linux":
        return "linux"
    return system


def host_arch() -> str:
    machine = platform.machine().lower()
    if machine in ("arm64", "aarch64"):
        return "arm64"
    if machine in ("x86_64", "amd64"):
        return "x64"
    return machine


def host_platform_id() -> str:
    os_name = host_os()
    arch = host_arch()
    if os_name == "macos" and arch == "arm64":
        return "macos-arm64"
    if os_name == "macos" and arch == "x64":
        return "macos-x64"
    if os_name == "windows" and arch == "x64":
        return "windows-x64"
    if os_name == "linux" and arch == "x64":
        return "linux-x64"
    return f"{os_name}-{arch}"


def total_ram_bytes() -> Optional[int]:
    try:
        if hasattr(os, "sysconf"):
            pages = os.sysconf("SC_PHYS_PAGES")
            page_size = os.sysconf("SC_PAGE_SIZE")
            if pages and page_size:
                return int(pages) * int(page_size)
    except (ValueError, OSError, AttributeError):
        pass
    if host_os() == "macos":
        try:
            import subprocess

            out = subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True)
            return int(out.strip())
        except (OSError, ValueError, subprocess.CalledProcessError):
            return None
    if host_os() == "windows":
        try:
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return int(stat.ullTotalPhys)
        except Exception:
            return None
    return None


def eprint(*args: Any, **kwargs: Any) -> None:
    print(*args, file=sys.stderr, **kwargs)


def confirm_or_exit(prompt: str, assume_yes: bool) -> None:
    if assume_yes:
        return
    if not sys.stdin.isatty():
        raise SystemExit("Refusing to continue without a TTY. Re-run with --yes if you intend to proceed.")
    answer = input(f"{prompt} [y/N] ").strip().lower()
    if answer not in ("y", "yes"):
        raise SystemExit("Cancelled.")


def iter_files(root: Path) -> Iterable[Path]:
    if not root.exists():
        return
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in (".Spotlight-V100", ".fseventsd", ".Trashes")]
        for name in filenames:
            yield Path(dirpath) / name
