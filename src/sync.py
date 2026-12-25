"""Copy verified assets between redundant OUTPOST drives.

Never copy a damaged file. Never delete a healthy file because the other
drive is missing it.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import List, Optional

from .common import sha256_file
from .drives import Drive, DriveError, inspect_mount, is_valid_outpost_drive, require_writable_outpost_root
from .manifests import iter_assets, load_all
from .verify import asset_path, verify_asset


def _healthy(drive: Drive, asset: dict) -> Optional[Path]:
    result = verify_asset(drive, asset, compute_hash=True)
    if result["ok"]:
        return asset_path(drive, asset)
    return None


def sync_drives(drives: List[Drive], dry_run: bool = False) -> dict:
    if len(drives) < 2:
        raise DriveError("sync requires two verified OUTPOST drives")
    left, right = drives[0], drives[1]
    for drive in (left, right):
        live = inspect_mount(drive.mount)
        if not is_valid_outpost_drive(live):
            raise DriveError(f"Drive failed validation: {drive.mount}")
        require_writable_outpost_root(drive, dry_run=dry_run)

    actions = []
    skipped = []
    manifests = load_all()
    for asset in iter_assets(manifests):
        if asset.get("enabled") is False:
            continue
        left_ok = _healthy(left, asset)
        right_ok = _healthy(right, asset)
        left_path = asset_path(left, asset)
        right_path = asset_path(right, asset)
        if left_ok and right_ok:
            skipped.append({"id": asset["id"], "reason": "both healthy"})
            continue
        if left_ok and not right_ok:
            actions.append(_copy_action(asset, left_ok, right_path, dry_run))
            continue
        if right_ok and not left_ok:
            actions.append(_copy_action(asset, right_ok, left_path, dry_run))
            continue
        skipped.append({"id": asset["id"], "reason": "no healthy source"})
    return {"copied": actions, "skipped": skipped, "dry_run": dry_run}


def _copy_action(asset: dict, source: Path, dest: Path, dry_run: bool) -> dict:
    record = {
        "id": asset["id"],
        "source": str(source),
        "dest": str(dest),
        "dry_run": dry_run,
    }
    if dry_run:
        return record
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".sync-part")
    shutil.copy2(source, tmp)
    digest = sha256_file(tmp)
    expected = asset.get("sha256")
    source_digest = sha256_file(source)
    if digest != source_digest:
        tmp.unlink(missing_ok=True)
        raise DriveError(f"Copy checksum mismatch for {asset['id']}")
    if expected and digest != expected.lower():
        tmp.unlink(missing_ok=True)
        raise DriveError(f"Refusing to propagate hash mismatch for {asset['id']}")
    tmp.replace(dest)
    record["sha256"] = digest
    return record


def copy_primary_to_replica(primary: Drive, replica: Drive, asset: dict, dry_run: bool = False) -> dict:
    source = _healthy(primary, asset)
    if not source:
        raise DriveError(f"Primary copy of {asset['id']} is not verified")
    dest = asset_path(replica, asset)
    existing = verify_asset(replica, asset, compute_hash=True)
    if existing["ok"]:
        return {"id": asset["id"], "skipped": True, "reason": "replica already healthy"}
    return _copy_action(asset, source, dest, dry_run)
