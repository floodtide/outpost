"""Launch OpenCode against the local llama.cpp server with isolated config."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from .common import repo_root
from .drives import Drive
from .extract import find_file, workdir
from .inference import InferenceError


def config_dir(drive: Drive) -> Path:
    return drive.outpost_root / "tools" / "opencode" / "config"


def prepare_config(drive: Drive, model_id: str = "muse") -> Path:
    dest = config_dir(drive)
    dest.mkdir(parents=True, exist_ok=True)
    src = repo_root() / "config" / "opencode" / "opencode.json"
    target = dest / "opencode.json"
    text = src.read_text(encoding="utf-8")
    if model_id != "muse":
        text = text.replace('"model": "llamacpp/muse"', f'"model": "llamacpp/{model_id}"')
    target.write_text(text, encoding="utf-8")
    return dest


def find_opencode() -> Path:
    binary = find_file(workdir() / "opencode", ("opencode", "opencode.exe"))
    if not binary:
        raise InferenceError("OpenCode binary not extracted. Run extract after provision.")
    return binary


def run_opencode(drive: Drive, model_id: str = "muse", extra_args: list[str] | None = None) -> int:
    prepare_config(drive, model_id=model_id)
    binary = find_opencode()
    env = os.environ.copy()
    env["OPENCODE_CONFIG_DIR"] = str(config_dir(drive))
    env["OPENCODE_DISABLE_FREE_MODELS"] = "1"
    # Keep OUTPOST isolated from the user's existing OpenCode config and credentials.
    env.pop("OPENCODE_API_KEY", None)
    args = [str(binary)]
    if extra_args:
        args.extend(extra_args)
    print("Using OpenCode config:", env["OPENCODE_CONFIG_DIR"])
    print("Start the local API first if it is not already running:")
    print(f"  python3 outpost.py serve {model_id}")
    return subprocess.call(args, env=env)
