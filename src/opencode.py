"""Launch OpenCode against the local llama.cpp server with isolated config."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .common import repo_root
from .drives import Drive
from .extract import find_file, workdir
from .inference import InferenceError

DEFAULT_API_BASE = "http://127.0.0.1:8080"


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


def _get_json(url: str, timeout: float = 2.0) -> Any:
    request = urllib.request.Request(url)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def served_model_ids(api_base: str = DEFAULT_API_BASE) -> list[str]:
    payload = _get_json(api_base.rstrip("/") + "/v1/models")
    ids = []
    for item in payload.get("data") or []:
        model_id = item.get("id")
        if model_id:
            ids.append(str(model_id))
    for item in payload.get("models") or []:
        model_id = item.get("model") or item.get("name")
        if model_id:
            ids.append(str(model_id))
    return ids


def require_served_model(model_id: str, api_base: str = DEFAULT_API_BASE) -> None:
    health_url = api_base.rstrip("/") + "/health"
    try:
        health = _get_json(health_url)
    except urllib.error.HTTPError as exc:
        if exc.code == 503:
            raise InferenceError(
                "The local model server is still loading. "
                "Wait until `python3 outpost.py serve %s` reports that it is listening, then retry."
                % model_id
            ) from exc
        raise InferenceError(
            "The local model server at %s returned HTTP %s. "
            "Start the model first with: python3 outpost.py serve %s"
            % (api_base, exc.code, model_id)
        ) from exc
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise InferenceError(
            "The %s model is not being served at %s. "
            "Start it first with: python3 outpost.py serve %s"
            % (model_id, api_base, model_id)
        ) from exc
    status = str((health or {}).get("status") or "").lower()
    if status and status != "ok":
        raise InferenceError(
            "The local model server is not ready (%s). "
            "Wait until `python3 outpost.py serve %s` reports that it is listening, then retry."
            % (status, model_id)
        )
    try:
        ids = served_model_ids(api_base)
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError, json.JSONDecodeError):
        ids = []
    if ids and model_id not in ids:
        raise InferenceError(
            "OpenCode is set to use %s, but the local server is serving %s. "
            "Start the matching model with: python3 outpost.py serve %s"
            % (model_id, ", ".join(ids), model_id)
        )


def run_opencode(drive: Drive, model_id: str = "muse", extra_args: list[str] | None = None) -> int:
    require_served_model(model_id)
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
    print("Local model API: %s/v1" % DEFAULT_API_BASE)
    return subprocess.call(args, env=env)
