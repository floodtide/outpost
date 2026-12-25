"""Offline integrity verification of OUTPOST drives."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from .common import dump_json, human_bytes, md5_file, sha256_file, sha3_256_file
from .drives import Drive
from .manifests import iter_assets, load_all


def asset_path(drive: Drive, asset: dict) -> Path:
    return drive.outpost_root / asset["dest"] / asset["filename"]


def verify_asset(drive: Drive, asset: dict, compute_hash: bool = True) -> dict:
    path = asset_path(drive, asset)
    result = {
        "id": asset["id"],
        "path": str(path),
        "present": path.is_file(),
        "ok": False,
        "errors": [],
    }
    if not path.is_file():
        result["errors"].append("missing")
        return result
    size = path.stat().st_size
    result["size_bytes"] = size
    expected_size = asset.get("size_bytes")
    if expected_size is not None and size != expected_size:
        result["errors"].append(f"size {size} != expected {expected_size}")
    if compute_hash:
        digest = sha256_file(path)
        result["sha256"] = digest
        expected = asset.get("sha256")
        if expected and digest != expected.lower():
            result["errors"].append("sha256 mismatch")
        md5_expected = asset.get("md5")
        if md5_expected:
            md5 = md5_file(path)
            result["md5"] = md5
            if md5 != md5_expected.lower():
                result["errors"].append("md5 mismatch")
        sha3_expected = asset.get("sha3_256")
        if sha3_expected:
            sha3 = sha3_256_file(path)
            result["sha3_256"] = sha3
            if sha3 != sha3_expected.lower():
                result["errors"].append("sha3_256 mismatch")
    result["ok"] = not result["errors"]
    return result


def verify_drive(drive: Drive, compute_hash: bool = True, write_report: bool = True) -> dict:
    manifests = load_all()
    results = []
    missing = 0
    bad = 0
    ok = 0
    for asset in iter_assets(manifests):
        if asset.get("enabled") is False:
            continue
        if asset.get("optional") and not asset_path(drive, asset).exists():
            continue
        item = verify_asset(drive, asset, compute_hash=compute_hash)
        results.append(item)
        if item["ok"]:
            ok += 1
        elif not item["present"]:
            missing += 1
        else:
            bad += 1
    report = {
        "drive": drive.name,
        "mount": str(drive.mount),
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "ok": ok,
        "missing": missing,
        "damaged": bad,
        "results": results,
    }
    if write_report and drive.outpost_root.exists():
        checksums = drive.outpost_root / "checksums"
        checksums.mkdir(parents=True, exist_ok=True)
        dump_json(checksums / "last-verify.json", report)
        lines = []
        for item in results:
            if item.get("sha256"):
                rel = Path(item["path"]).relative_to(drive.outpost_root)
                lines.append(f"{item['sha256']}  {rel}")
        (checksums / "SHA256SUMS").write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return report


def summarize_report(report: dict) -> str:
    return (
        f"{report['drive']}: ok={report['ok']} missing={report['missing']} "
        f"damaged={report['damaged']}"
    )
