"""Detect and validate OUTPOST USB volumes.

Never create a missing mount directory. Never write unless the path is an
actual mounted volume that matches the expected identity rules.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, List, Optional, Sequence

from .common import RESERVE_BYTES, host_os, human_bytes


EXPECTED_NAMES = ("OUTPOST_A", "OUTPOST_B", "OUTPOST1", "OUTPOST2")
VOLUME_MARKER = ".outpost-volume"
MIN_VOLUME_BYTES = 100 * 1024 * 1024 * 1024  # 100 GiB; 128 GB sticks report ~115 GiB
MAX_VOLUME_BYTES = 140 * 1024 * 1024 * 1024


class DriveError(RuntimeError):
    pass


@dataclass
class Drive:
    name: str
    mount: Path
    role: str  # primary or replica, assigned after pairing
    filesystem: str
    total_bytes: int
    free_bytes: int
    used_bytes: int
    uuid: Optional[str] = None
    device: Optional[str] = None
    protocol: Optional[str] = None
    removable: Optional[bool] = None
    external: Optional[bool] = None
    writable: bool = False
    notes: List[str] = field(default_factory=list)

    @property
    def outpost_root(self) -> Path:
        return self.mount / "OUTPOST"

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "mount": str(self.mount),
            "role": self.role,
            "filesystem": self.filesystem,
            "total_bytes": self.total_bytes,
            "free_bytes": self.free_bytes,
            "used_bytes": self.used_bytes,
            "uuid": self.uuid,
            "device": self.device,
            "protocol": self.protocol,
            "removable": self.removable,
            "external": self.external,
            "writable": self.writable,
            "notes": list(self.notes),
        }


def volumes_root() -> Path:
    override = os.environ.get("OUTPOST_VOLUMES_ROOT")
    if override:
        return Path(override)
    system = host_os()
    if system == "macos":
        return Path("/Volumes")
    if system == "linux":
        for candidate in (Path("/media"), Path("/mnt"), Path("/run/media")):
            if candidate.exists():
                return candidate
        return Path("/media")
    return Path("/")


def _is_under_volumes_root(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except (ValueError, OSError):
        return False


def _diskutil_info(mount: Path) -> dict:
    if host_os() != "macos":
        return {}
    try:
        out = subprocess.check_output(
            ["diskutil", "info", str(mount)],
            text=True,
            stderr=subprocess.STDOUT,
        )
    except (OSError, subprocess.CalledProcessError):
        return {}
    info = {}
    for line in out.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        info[key.strip()] = value.strip()
    return info


def _linux_findmnt(mount: Path) -> dict:
    if host_os() != "linux":
        return {}
    try:
        out = subprocess.check_output(
            ["findmnt", "-n", "-o", "SOURCE,FSTYPE,TARGET", str(mount)],
            text=True,
            stderr=subprocess.STDOUT,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return {}
    parts = out.split()
    if len(parts) >= 3:
        return {"device": parts[0], "filesystem": parts[1], "mount": parts[2]}
    return {}


def _windows_volume(mount: Path) -> dict:
    if host_os() != "windows":
        return {}
    letter = str(mount).rstrip("\\/")
    try:
        import ctypes

        fs_name = ctypes.create_unicode_buffer(261)
        serial = ctypes.c_uint()
        max_comp = ctypes.c_uint()
        flags = ctypes.c_uint()
        ok = ctypes.windll.kernel32.GetVolumeInformationW(
            ctypes.c_wchar_p(letter + "\\"),
            None,
            0,
            ctypes.byref(serial),
            ctypes.byref(max_comp),
            ctypes.byref(flags),
            fs_name,
            261,
        )
        if not ok:
            return {}
        return {"filesystem": fs_name.value, "uuid": f"{serial.value:08X}"}
    except Exception:
        return {}


def inspect_mount(mount: Path, volumes: Optional[Path] = None) -> Drive:
    volumes = volumes or volumes_root()
    mount = Path(mount)
    if not mount.exists():
        raise DriveError(f"Mount path does not exist: {mount}")
    if not mount.is_dir():
        raise DriveError(f"Mount path is not a directory: {mount}")
    if host_os() == "macos" and not _is_under_volumes_root(mount, volumes) and not os.environ.get("OUTPOST_ALLOW_NONSTANDARD_MOUNTS"):
        raise DriveError(f"Refusing path outside {volumes}: {mount}")
    if host_os() == "macos" and mount.resolve() == volumes.resolve():
        raise DriveError("Refusing to treat /Volumes itself as a drive")

    # A real mount is either a distinct device from its parent, or an explicit test root.
    parent = mount.parent
    try:
        same_device = mount.stat().st_dev == parent.stat().st_dev
    except OSError as exc:
        raise DriveError(f"Cannot stat mount {mount}: {exc}") from exc

    usage = shutil.disk_usage(mount)
    info = _diskutil_info(mount)
    linux = _linux_findmnt(mount)
    windows = _windows_volume(mount)

    filesystem = (
        info.get("File System Personality")
        or info.get("Type (Bundle)")
        or linux.get("filesystem")
        or windows.get("filesystem")
        or "unknown"
    )
    filesystem_norm = filesystem.lower().replace(" ", "")
    uuid = info.get("Volume UUID") or windows.get("uuid")
    device = info.get("Device Node") or linux.get("device")
    protocol = info.get("Protocol")
    removable = None
    if "Removable Media" in info:
        removable = info.get("Removable Media", "").lower().startswith("removable")
    external = None
    if "Device Location" in info:
        external = info.get("Device Location", "").lower() == "external"
    writable = os.access(mount, os.W_OK)

    notes: List[str] = []
    test_root = bool(os.environ.get("OUTPOST_VOLUMES_ROOT"))
    if same_device and not test_root:
        notes.append("path is on the same device as its parent; not treated as a mounted volume")
    if filesystem_norm not in ("exfat", "exfatfilesystem"):
        notes.append(f"filesystem is {filesystem}, expected exFAT")
    if usage.total < MIN_VOLUME_BYTES:
        notes.append(f"volume is smaller than expected ({human_bytes(usage.total)})")
    if usage.total > MAX_VOLUME_BYTES:
        notes.append(f"volume is larger than expected ({human_bytes(usage.total)})")
    if protocol and protocol.upper() != "USB":
        notes.append(f"protocol is {protocol}, expected USB")
    if external is False:
        notes.append("diskutil reports the volume is not external")
    if not writable:
        notes.append("volume is not writable")

    return Drive(
        name=mount.name,
        mount=mount,
        role="unassigned",
        filesystem=filesystem,
        total_bytes=usage.total,
        free_bytes=usage.free,
        used_bytes=usage.used,
        uuid=uuid,
        device=device,
        protocol=protocol,
        removable=removable,
        external=external,
        writable=writable,
        notes=notes,
    )


def is_valid_outpost_drive(drive: Drive, require_empty_ok: bool = True) -> bool:
    test_root = bool(os.environ.get("OUTPOST_VOLUMES_ROOT"))
    fs = drive.filesystem.lower().replace(" ", "")
    if fs not in ("exfat", "exfatfilesystem") and not test_root:
        return False
    if not drive.writable:
        return False
    if drive.notes and any("same device as its parent" in n for n in drive.notes) and not test_root:
        return False
    if drive.external is False:
        return False
    if drive.protocol and drive.protocol.upper() not in ("USB", "UNKNOWN"):
        # Allow unknown protocol in case diskutil is unavailable.
        if drive.protocol.upper() != "USB":
            return False
    if not test_root and drive.total_bytes < MIN_VOLUME_BYTES:
        return False
    return True


def candidate_mounts(volumes: Optional[Path] = None) -> List[Path]:
    volumes = volumes or volumes_root()
    found: List[Path] = []
    env_a = os.environ.get("OUTPOST_DRIVE_A")
    env_b = os.environ.get("OUTPOST_DRIVE_B")
    for raw in (env_a, env_b):
        if raw:
            found.append(Path(raw))
    if host_os() == "windows":
        # Drive letters D: through Z:
        for code in range(ord("D"), ord("Z") + 1):
            letter = Path(f"{chr(code)}:/")
            if letter.exists():
                found.append(letter)
        return _unique_paths(found)
    if not volumes.exists():
        return _unique_paths(found)
    try:
        children = list(volumes.iterdir())
    except OSError:
        return _unique_paths(found)
    for child in children:
        name = child.name
        if name in EXPECTED_NAMES or name.upper().startswith("OUTPOST"):
            found.append(child)
    return _unique_paths(found)


def _unique_paths(paths: Sequence[Path]) -> List[Path]:
    seen = set()
    out = []
    for path in paths:
        key = str(path)
        if key in seen:
            continue
        seen.add(key)
        out.append(path)
    return out


def discover_drives(volumes: Optional[Path] = None) -> List[Drive]:
    drives: List[Drive] = []
    for mount in candidate_mounts(volumes):
        if not mount.exists():
            continue
        try:
            drive = inspect_mount(mount, volumes=volumes)
        except DriveError:
            continue
        if is_valid_outpost_drive(drive):
            drives.append(drive)
    drives.sort(key=lambda d: d.name)
    return drives


def assign_roles(drives: Sequence[Drive]) -> List[Drive]:
    """Primary is the download target. Prefer OUTPOST_A, then OUTPOST1, then name order."""
    ordered = list(drives)
    preferred = ["OUTPOST_A", "OUTPOST1", "OUTPOST_B", "OUTPOST2"]
    ordered.sort(key=lambda d: (preferred.index(d.name) if d.name in preferred else 99, d.name))
    if ordered:
        ordered[0].role = "primary"
    if len(ordered) > 1:
        ordered[1].role = "replica"
    for extra in ordered[2:]:
        extra.role = "extra"
    return ordered


def require_drives(min_count: int = 1) -> List[Drive]:
    drives = assign_roles(discover_drives())
    if len(drives) < min_count:
        expected = ", ".join(f"/Volumes/{name}" for name in ("OUTPOST_A", "OUTPOST_B", "OUTPOST1", "OUTPOST2"))
        raise DriveError(
            f"Found {len(drives)} valid OUTPOST drive(s); need {min_count}. "
            f"Expected mounted exFAT USB volumes such as {expected}. "
            "Missing mount points are never created."
        )
    return drives


def require_writable_outpost_root(drive: Drive, dry_run: bool = False) -> Path:
    """Return OUTPOST/ on a verified drive. Create it only on the mounted volume."""
    live = inspect_mount(drive.mount)
    if not is_valid_outpost_drive(live):
        raise DriveError(f"Drive failed re-validation before write: {drive.mount}")
    root = live.outpost_root
    if dry_run:
        return root
    root.mkdir(parents=False, exist_ok=True)
    marker = root / VOLUME_MARKER
    if not marker.exists():
        marker.write_text(
            f"name={live.name}\nuuid={live.uuid or ''}\nmount={live.mount}\n",
            encoding="utf-8",
        )
    return root


def ensure_layout(root: Path, dry_run: bool = False) -> List[Path]:
    dirs = [
        "models/muse",
        "models/qwen",
        "models/gemma",
        "inference/macos-arm64",
        "inference/macos-x64",
        "inference/windows-x64",
        "inference/linux-x64",
        "runtimes/python",
        "runtimes/node",
        "runtimes/sqlite",
        "tools/opencode",
        "tools/kiwix",
        "tools/git",
        "packages/python",
        "packages/node",
        "knowledge/wikipedia",
        "knowledge/engineering",
        "knowledge/electrical",
        "knowledge/mechanical",
        "knowledge/water",
        "knowledge/power",
        "knowledge/hvac",
        "knowledge/agriculture",
        "knowledge/medical",
        "knowledge/software",
        "docs",
        "scripts",
        "manifests",
        "checksums",
        "licenses",
        "logs",
        "staging",
        "project",
    ]
    created = []
    for rel in dirs:
        path = root / rel
        created.append(path)
        if not dry_run:
            path.mkdir(parents=True, exist_ok=True)
    return created


def free_space_ok(drive: Drive, needed: int, reserve: int = RESERVE_BYTES) -> bool:
    return drive.free_bytes >= needed + reserve


def describe_drive(drive: Drive) -> str:
    flags = []
    if drive.writable:
        flags.append("writable")
    if drive.external:
        flags.append("external")
    if drive.protocol:
        flags.append(drive.protocol)
    note = f" notes={drive.notes}" if drive.notes else ""
    return (
        f"{drive.name} role={drive.role} mount={drive.mount} fs={drive.filesystem} "
        f"total={human_bytes(drive.total_bytes)} free={human_bytes(drive.free_bytes)} "
        f"uuid={drive.uuid or 'unknown'} {' '.join(flags)}{note}"
    )
