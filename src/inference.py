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
        return 8192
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
    ]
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
    mmproj = paths.get("mmproj")
    if mmproj and mmproj.is_file():
        args.extend(["--mmproj", str(mmproj)])
    if prompt:
        args.extend(["-p", prompt, "-n", "256"])
    return args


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
    warning = ram_warning(model_id)
    if warning:
        print(warning, file=sys.stderr)
    args = build_server_args(drive, model_id, ctx=ctx, ngl=ngl, host=host, port=port)
    print("OpenAI-compatible API: http://127.0.0.1:%s/v1" % port, file=sys.stderr)
    print("Browser UI is served by llama-server when the bundled web UI is present.", file=sys.stderr)
    print("Running:", " ".join(args), file=sys.stderr)
    return subprocess.call(args)
