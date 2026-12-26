"""Launch llama.cpp chat and server processes from an OUTPOST drive."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional

from .common import host_platform_id, host_os, total_ram_bytes
from .drives import Drive
from .extract import find_file, llama_ui_dir, workdir
from .manifests import load_all, model_by_id

LLAMA_PROCESS_NAMES = {
    "llama-server",
    "llama-cli",
    "llama-server.exe",
    "llama-cli.exe",
}


class InferenceError(RuntimeError):
    pass


def llama_dir(drive: Drive) -> Path:
    plat = host_platform_id()
    extracted = drive.outpost_root / "inference" / plat / "bin"
    if extracted.is_dir():
        return extracted
    return drive.outpost_root / "inference" / plat


def find_binary(drive: Drive, name: str) -> Path:
    plat = host_platform_id()
    search_roots = [
        drive.outpost_root / "inference" / plat,
        workdir() / "inference" / plat,
    ]
    for root in search_roots:
        found = find_file(root, (name, f"{name}.exe"))
        if found:
            return found
    raise InferenceError(
        f"Could not find {name} for {plat} on {drive.mount}. "
        "Extract the llama.cpp archive first with: python3 outpost.py extract"
    )


def context_size(ram_bytes: Optional[int], override: Optional[int] = None) -> int:
    if override:
        return override
    env = os.environ.get("OUTPOST_CTX")
    if env:
        return int(env)
    ram = ram_bytes or 0
    gb = ram / (1024 ** 3)
    if gb >= 30:
        return 32768
    if gb >= 16:
        return 4096
    return 2048


def gpu_layers(override: Optional[int] = None) -> int:
    if override is not None:
        return override
    env = os.environ.get("OUTPOST_NGL")
    if env:
        return int(env)
    if host_os() == "macos" and host_platform_id() == "macos-arm64":
        return 999
    return 0


def cache_ram_mib(ram_bytes: Optional[int] = None) -> int:
    env = os.environ.get("OUTPOST_CACHE_RAM")
    if env:
        return int(env)
    ram = ram_bytes if ram_bytes is not None else (total_ram_bytes() or 0)
    gb = ram / (1024 ** 3)
    if gb >= 30:
        return 1024
    if gb >= 16:
        return 512
    return 0


def is_llama_command(command: str) -> bool:
    parts = command.strip().split()
    if not parts:
        return False
    name = Path(parts[0]).name.lower()
    return name in LLAMA_PROCESS_NAMES


def running_llama_processes() -> List[str]:
    found: List[str] = []
    try:
        if host_os() == "windows":
            out = subprocess.check_output(
                ["tasklist", "/FO", "CSV", "/NH"],
                text=True,
                stderr=subprocess.DEVNULL,
            )
            for line in out.splitlines():
                lower = line.lower()
                if "llama-server.exe" in lower or "llama-cli.exe" in lower:
                    found.append(line.strip())
            return found
        out = subprocess.check_output(["ps", "-ax", "-o", "pid=", "-o", "command="], text=True)
    except (OSError, subprocess.CalledProcessError):
        return []
    for line in out.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        pieces = stripped.split(None, 1)
        if len(pieces) != 2:
            continue
        if is_llama_command(pieces[1]):
            found.append(stripped)
    return found


def require_single_llama() -> None:
    running = running_llama_processes()
    if not running:
        return
    preview = "; ".join(running[:3])
    raise InferenceError(
        "Another llama.cpp process is already running. "
        "OUTPOST loads one model at a time. A second Muse or Qwen process "
        "exhausts GPU memory on a 32 GB Mac and fails with a Metal Compute error. "
        "Stop the existing chat or server, then retry. "
        f"Running: {preview}"
    )


def memory_args(ram_bytes: Optional[int]) -> List[str]:
    return ["--cache-ram", str(cache_ram_mib(ram_bytes))]


def model_paths(drive: Drive, model_id: str) -> Dict[str, Path]:
    model = model_by_id(model_id)
    paths = {}
    for item in model["files"]:
        path = drive.outpost_root / item["dest"] / item["filename"]
        paths[item["role"]] = path
    return paths


def build_server_args(
    drive: Drive,
    model_id: str,
    ctx: Optional[int] = None,
    ngl: Optional[int] = None,
    host: str = "127.0.0.1",
    port: int = 8080,
) -> List[str]:
    binary = find_binary(drive, "llama-server")
    paths = model_paths(drive, model_id)
    model_file = paths.get("model")
    if not model_file or not model_file.is_file():
        raise InferenceError(f"Model file missing for {model_id}: {model_file}")
    ram = total_ram_bytes()
    args = [
        str(binary),
        "-m",
        str(model_file),
        "--host",
        host,
        "--port",
        str(port),
        "-c",
        str(context_size(ram, ctx)),
        "-ngl",
        str(gpu_layers(ngl)),
        "--alias",
        model_id,
        "--parallel",
        "1",
    ]
    args.extend(memory_args(ram))
    mmproj = paths.get("mmproj")
    if mmproj and mmproj.is_file():
        args.extend(["--mmproj", str(mmproj)])
    ui = llama_ui_dir()
    if ui:
        args.extend(["--path", str(ui)])
    return args


def build_cli_args(
    drive: Drive,
    model_id: str,
    prompt: Optional[str] = None,
    ctx: Optional[int] = None,
    ngl: Optional[int] = None,
) -> List[str]:
    binary = find_binary(drive, "llama-cli")
    paths = model_paths(drive, model_id)
    model_file = paths.get("model")
    if not model_file or not model_file.is_file():
        raise InferenceError(f"Model file missing for {model_id}: {model_file}")
    ram = total_ram_bytes()
    args = [
        str(binary),
        "-m",
        str(model_file),
        "-c",
        str(context_size(ram, ctx)),
        "-ngl",
        str(gpu_layers(ngl)),
    ]
    args.extend(memory_args(ram))
    mmproj = paths.get("mmproj")
    if mmproj and mmproj.is_file():
        args.extend(["--mmproj", str(mmproj)])
    if prompt:
        args.extend(["-p", prompt, "-n", "256"])
    return args


def serve_usage_lines(port: int = 8080) -> List[str]:
    return [
        "Command-line chat:",
        "  python3 outpost.py chat muse",
        "  python3 outpost.py chat qwen",
        "Web chat: http://127.0.0.1:%s" % port,
    ]


def ram_warning(model_id: str) -> Optional[str]:
    ram = total_ram_bytes() or 0
    gb = ram / (1024 ** 3)
    needed = {"muse": 24, "qwen": 24, "gemma": 12}.get(model_id, 8)
    if gb and gb < needed:
        return (
            f"This machine has {gb:.1f} GiB RAM. {model_id} is expected to need "
            f"about {needed} GiB. Inference may fail or swap heavily."
        )
    return None


def run_chat(drive: Drive, model_id: str, ctx: Optional[int] = None, ngl: Optional[int] = None) -> int:
    require_single_llama()
    warning = ram_warning(model_id)
    if warning:
        print(warning, file=sys.stderr)
    args = build_cli_args(drive, model_id, ctx=ctx, ngl=ngl)
    print("Running:", " ".join(args), file=sys.stderr)
    return subprocess.call(args)


def run_server(
    drive: Drive,
    model_id: str,
    ctx: Optional[int] = None,
    ngl: Optional[int] = None,
    host: str = "127.0.0.1",
    port: int = 8080,
) -> int:
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise InferenceError("Refusing to bind llama-server to a non-localhost address by default")
    require_single_llama()
    warning = ram_warning(model_id)
    if warning:
        print(warning, file=sys.stderr)
    args = build_server_args(drive, model_id, ctx=ctx, ngl=ngl, host=host, port=port)
    print("OpenAI-compatible API: http://127.0.0.1:%s/v1" % port, file=sys.stderr)
    for line in serve_usage_lines(port):
        print(line, file=sys.stderr)
    print("Running:", " ".join(args), file=sys.stderr)
    return subprocess.call(args)
