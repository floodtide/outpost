"""Load and validate OUTPOST manifests."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from .common import load_json, manifests_dir


REQUIRED_MANIFESTS = (
    "models.json",
    "runtimes.json",
    "tools.json",
    "knowledge.json",
    "packages.json",
    "assets.lock.json",
)


class ManifestError(ValueError):
    pass


def manifest_path(name: str) -> Path:
    return manifests_dir() / name


def load_manifest(name: str) -> Dict[str, Any]:
    path = manifest_path(name)
    if not path.is_file():
        raise ManifestError(f"Missing manifest: {path}")
    data = load_json(path)
    if not isinstance(data, dict):
        raise ManifestError(f"Manifest {name} must be a JSON object")
    return data


def load_all() -> Dict[str, Dict[str, Any]]:
    return {name: load_manifest(name) for name in REQUIRED_MANIFESTS}


def iter_assets(manifests: Optional[Dict[str, Dict[str, Any]]] = None) -> Iterable[Dict[str, Any]]:
    manifests = manifests or load_all()
    for name in ("models.json", "runtimes.json", "tools.json", "knowledge.json"):
        data = manifests[name]
        for asset in data.get("assets", []):
            item = dict(asset)
            item["_manifest"] = name
            yield item


def validate_asset(asset: Dict[str, Any]) -> List[str]:
    errors = []
    for key in ("id", "filename", "dest"):
        if not asset.get(key):
            errors.append(f"asset missing {key}")
    url = asset.get("url")
    if url and not str(url).startswith(("https://", "http://")):
        errors.append(f"{asset.get('id')}: url must be http(s)")
    size = asset.get("size_bytes")
    if size is not None and (not isinstance(size, int) or size < 0):
        errors.append(f"{asset.get('id')}: size_bytes must be a non-negative integer")
    sha = asset.get("sha256")
    if sha is not None and (not isinstance(sha, str) or len(sha) != 64):
        errors.append(f"{asset.get('id')}: sha256 must be 64 hex chars")
    return errors


def validate_all(manifests: Optional[Dict[str, Dict[str, Any]]] = None) -> List[str]:
    manifests = manifests or load_all()
    errors: List[str] = []
    ids = set()
    for name in REQUIRED_MANIFESTS:
        if name not in manifests:
            errors.append(f"missing {name}")
    models = manifests.get("models.json", {})
    for model in models.get("models", []):
        if not model.get("id") or not model.get("files"):
            errors.append("model entry missing id or files")
    for asset in iter_assets(manifests):
        errors.extend(validate_asset(asset))
        asset_id = asset.get("id")
        if asset_id in ids:
            errors.append(f"duplicate asset id {asset_id}")
        ids.add(asset_id)
        if asset.get("required", True) and not asset.get("url"):
            errors.append(f"{asset_id}: required asset missing url")
    packages = manifests.get("packages.json", {})
    if "python" not in packages or "node" not in packages:
        errors.append("packages.json must contain python and node lists")
    return errors


def planned_bytes(assets: Iterable[Dict[str, Any]], include_optional: bool = False) -> int:
    total = 0
    for asset in assets:
        if not include_optional and asset.get("optional"):
            continue
        if asset.get("enabled") is False:
            continue
        size = asset.get("size_bytes") or 0
        total += int(size)
    return total


def model_by_id(model_id: str, manifests: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
    manifests = manifests or load_all()
    for model in manifests["models.json"].get("models", []):
        if model.get("id") == model_id:
            return model
    raise ManifestError(f"Unknown model id: {model_id}")
