"""Build offline Python wheelhouses and an npm cache on the USB drive."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import List

from .common import host_platform_id, repo_root
from .drives import Drive
from .extract import find_file, workdir
from .manifests import load_manifest


PLATFORM_TAGS = {
    "macos-arm64": ["macosx_11_0_arm64", "macosx_12_0_arm64"],
    "macos-x64": ["macosx_10_9_x86_64", "macosx_10_13_x86_64"],
    "linux-x64": ["manylinux2014_x86_64", "manylinux_2_17_x86_64"],
    "windows-x64": ["win_amd64"],
}


def python_bin() -> Path:
    extracted = find_file(workdir() / "python", ("python3", "python.exe", "python"))
    if extracted:
        return extracted
    return Path(sys.executable)


def node_bin() -> Path | None:
    return find_file(workdir() / "node", ("node", "node.exe"))


def npm_bin() -> Path | None:
    return find_file(workdir() / "node", ("npm", "npm.cmd", "npm.exe"))


def build_python_wheelhouse(drive: Drive, platform_id: str | None = None) -> Path:
    platform_id = platform_id or host_platform_id()
    packages = load_manifest("packages.json")["python"]
    dest = drive.outpost_root / "packages" / "python" / platform_id
    dest.mkdir(parents=True, exist_ok=True)
    staging = drive.outpost_root / "staging" / "pip"
    staging.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["TMPDIR"] = str(staging)
    env["PIP_CACHE_DIR"] = str(staging / "cache")
    env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
    cmd: List[str] = [
        str(python_bin()),
        "-m",
        "pip",
        "download",
        "--dest",
        str(dest),
        "--disable-pip-version-check",
    ]
    # Cross-platform wheel collection when not building for the current interpreter platform.
    if platform_id != host_platform_id():
        cmd.extend(["--only-binary=:all:", "--python-version", "3.13"])
        for tag in PLATFORM_TAGS[platform_id]:
            cmd.extend(["--platform", tag])
    cmd.extend(packages)
    subprocess.check_call(cmd, env=env)
    return dest


def build_npm_cache(drive: Drive) -> Path:
    node = node_bin()
    npm = npm_bin()
    if not node or not npm:
        raise RuntimeError("Extract the portable Node.js runtime before building the npm cache")
    packages = load_manifest("packages.json")["node"]
    cache = drive.outpost_root / "packages" / "node" / "npm-cache"
    project = drive.outpost_root / "staging" / "npm-project"
    cache.mkdir(parents=True, exist_ok=True)
    project.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["PATH"] = str(node.parent) + os.pathsep + env.get("PATH", "")
    env["npm_config_cache"] = str(cache)
    env["TMPDIR"] = str(drive.outpost_root / "staging")
    pkg = project / "package.json"
    if not pkg.exists():
        pkg.write_text('{"name":"outpost-offline","private":true,"version":"0.1.0"}\n', encoding="utf-8")
    subprocess.check_call(
        [str(npm), "install", "--package-lock-only", "--ignore-scripts", *packages],
        cwd=project,
        env=env,
    )
    lock_src = project / "package-lock.json"
    lock_dest = drive.outpost_root / "packages" / "node" / "package-lock.json"
    if lock_src.exists():
        lock_dest.write_bytes(lock_src.read_bytes())
        (drive.outpost_root / "packages" / "node" / "package.json").write_bytes(pkg.read_bytes())
    subprocess.check_call(
        [str(npm), "ci", "--ignore-scripts", "--cache", str(cache)],
        cwd=project,
        env=env,
    )
    return cache


def install_python_offline(drive: Drive, target: Path) -> None:
    wheelhouse = drive.outpost_root / "packages" / "python" / host_platform_id()
    subprocess.check_call(
        [
            str(python_bin()),
            "-m",
            "pip",
            "install",
            "--no-index",
            "--find-links",
            str(wheelhouse),
            "--target",
            str(target),
            *load_manifest("packages.json")["python"],
        ]
    )
