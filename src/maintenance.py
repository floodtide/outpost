"""Doctor, plan, status, provision skeleton, tests, and monthly maintenance."""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from .common import (
    RESERVE_BYTES,
    dump_json,
    host_arch,
    host_os,
    host_platform_id,
    human_bytes,
    load_json,
    repo_root,
    total_ram_bytes,
)
from .download import download_file
from .extract import extract_current_platform
from .knowledge import build_index
from .opencode import run_opencode
from .packages import build_npm_cache, build_python_wheelhouse
from .drives import (
    Drive,
    DriveError,
    assign_roles,
    describe_drive,
    discover_drives,
    ensure_layout,
    inspect_mount,
    require_drives,
    require_writable_outpost_root,
    volumes_root,
)
from .manifests import iter_assets, load_all, planned_bytes, validate_all
from .sync import copy_primary_to_replica, sync_drives
from .verify import summarize_report, verify_drive


def cmd_doctor() -> int:
    print("OUTPOST doctor")
    print(f"  host: {platform.platform()}")
    print(f"  os/arch: {host_os()} {host_arch()} ({host_platform_id()})")
    ram = total_ram_bytes()
    print(f"  ram: {human_bytes(ram) if ram else 'unknown'}")
    print(f"  python: {sys.version.split()[0]} ({sys.executable})")
    print(f"  repo: {repo_root()}")
    print(f"  volumes root: {volumes_root()}")
    local = shutil.disk_usage(repo_root())
    print(f"  local free: {human_bytes(local.free)} of {human_bytes(local.total)}")
    print("  expected mounts OUTPOST_A / OUTPOST_B: checked, never assumed")
    drives = assign_roles(discover_drives())
    if not drives:
        print("  drives: none found")
        print("  note: currently attached volumes may use other names; doctor lists valid OUTPOST* mounts")
        _print_raw_volumes()
        return 1
    for drive in drives:
        print("  " + describe_drive(drive))
        if drive.free_bytes < RESERVE_BYTES:
            print(f"    WARNING: free space below reserve {human_bytes(RESERVE_BYTES)}")
    errors = validate_all()
    if errors:
        print("  manifest errors:")
        for err in errors:
            print("   -", err)
        return 1
    print("  manifests: ok")
    if ram and ram < 16 * 1024 ** 3:
        print("  WARNING: less than 16 GiB RAM. Muse and Qwen will not fit. Gemma 12B is also unlikely to fit.")
    if host_platform_id() == "macos-x64":
        print("  NOTE: official llama.cpp nightlies currently ship macOS Apple Silicon builds only.")
        print("        Intel Macs use the last official macos-x64 binary (b13171).")
    return 0 if len(drives) >= 1 else 1


def _print_raw_volumes() -> None:
    root = volumes_root()
    if not root.exists():
        print(f"  volumes root missing: {root}")
        return
    try:
        children = sorted(root.iterdir())
    except OSError as exc:
        print(f"  cannot list {root}: {exc}")
        return
    for child in children:
        print(f"  seen: {child}")
        try:
            drive = inspect_mount(child)
            print(
                f"    fs={drive.filesystem} total={human_bytes(drive.total_bytes)} "
                f"free={human_bytes(drive.free_bytes)} external={drive.external} notes={drive.notes}"
            )
        except DriveError as exc:
            print(f"    inspect failed: {exc}")


def cmd_plan() -> int:
    manifests = load_all()
    errors = validate_all(manifests)
    if errors:
        print("Manifest validation failed:")
        for err in errors:
            print(" -", err)
        return 1
    assets = list(iter_assets(manifests))
    enabled = [a for a in assets if a.get("enabled") is not False]
    required = [a for a in enabled if not a.get("optional")]
    total = planned_bytes(required)
    optional = planned_bytes([a for a in enabled if a.get("optional")], include_optional=True)
    print("OUTPOST plan")
    print(f"  required assets: {len(required)}  {human_bytes(total)}")
    print(f"  optional assets: {human_bytes(optional)}")
    print(f"  reserve per drive: {human_bytes(RESERVE_BYTES)}")
    print(f"  required + reserve: {human_bytes(total + RESERVE_BYTES)}")
    print("  note: Python wheelhouses and the npm cache are not in this total yet; they are built with `python3 outpost.py packages`.")
    drives = assign_roles(discover_drives())
    for drive in drives:
        fits = drive.total_bytes >= total + RESERVE_BYTES
        print(
            f"  {drive.name}: capacity {human_bytes(drive.total_bytes)} "
            f"free {human_bytes(drive.free_bytes)} fits_required={fits}"
        )
    budget = manifests.get("knowledge.json", {}).get("wikipedia_alternatives", [])
    if budget:
        print("  Wikipedia alternatives:")
        for item in budget:
            print(f"    - {item['id']}: {item['filename']} {human_bytes(item['size_bytes'])} — {item['notes']}")
    issues = manifests.get("models.json", {}).get("compatibility_notes", [])
    if issues:
        print("  Compatibility notes:")
        for note in issues:
            print("   -", note)
    print("")
    print(f"{'ID':<36} {'SIZE':>12}  SOURCE")
    for asset in enabled:
        flag = "optional" if asset.get("optional") else "required"
        print(
            f"{asset['id']:<36} {human_bytes(asset.get('size_bytes')):>12}  "
            f"{flag}  {asset.get('url')}"
        )
    return 0


def cmd_status() -> int:
    drives = assign_roles(discover_drives())
    if not drives:
        print("No OUTPOST drives found.")
        return 1
    manifests = load_all()
    assets = [a for a in iter_assets(manifests) if a.get("enabled") is not False]
    for drive in drives:
        print(describe_drive(drive))
        root = drive.outpost_root
        if not root.exists():
            print("  OUTPOST directory: missing")
            continue
        present = 0
        missing = 0
        for asset in assets:
            path = root / asset["dest"] / asset["filename"]
            if path.is_file():
                present += 1
            elif not asset.get("optional"):
                missing += 1
                print(f"  missing: {asset['id']}")
        print(f"  present={present} missing_required={missing}")
        last = root / "checksums" / "last-verify.json"
        if last.is_file():
            data = json.loads(last.read_text(encoding="utf-8"))
            print(f"  last verify: {data.get('verified_at')} ok={data.get('ok')} missing={data.get('missing')} damaged={data.get('damaged')}")
    return 0


def cmd_verify(compute_hash: bool = True) -> int:
    drives = require_drives(1)
    failed = False
    for drive in drives:
        if not drive.outpost_root.exists():
            print(f"{drive.name}: OUTPOST directory missing")
            failed = True
            continue
        report = verify_drive(drive, compute_hash=compute_hash, write_report=True)
        print(summarize_report(report))
        if report["missing"] or report["damaged"]:
            failed = True
            for item in report["results"]:
                if not item["ok"]:
                    print(f"  {item['id']}: {', '.join(item['errors'])}")
    return 1 if failed else 0


def cmd_sync(dry_run: bool = False) -> int:
    drives = require_drives(2)
    result = sync_drives(drives, dry_run=dry_run)
    print(f"sync dry_run={dry_run} copied={len(result['copied'])} skipped={len(result['skipped'])}")
    for item in result["copied"]:
        print(f"  copy {item['id']}: {item['source']} -> {item['dest']}")
    return 0


def cmd_provision(dry_run: bool = False, yes: bool = False, include_optional: bool = False) -> int:
    errors = validate_all()
    if errors:
        print("Manifest validation failed:")
        for err in errors:
            print(" -", err)
        return 1
    drives = require_drives(2)
    primary, replica = drives[0], drives[1]
    print(f"primary={primary.name} replica={replica.name} dry_run={dry_run}")
    for drive in drives:
        root = require_writable_outpost_root(drive, dry_run=dry_run)
        ensure_layout(root, dry_run=dry_run)
        print(f"  layout ready: {root}")
    assets = [a for a in iter_assets() if a.get("enabled") is not False]
    if not include_optional:
        assets = [a for a in assets if not a.get("optional")]
    assets.sort(key=lambda a: (a.get("size_bytes") or 0, a["id"]))
    if dry_run:
        print("Dry run: no downloads or copies will be performed.")
        for asset in assets:
            print(f"  would fetch {asset['id']} -> {primary.outpost_root / asset['dest'] / asset['filename']}")
        return 0
    if not yes:
        print("Provision writes to the USB drives and downloads large files.")
        print("Re-run with --yes after reviewing `python3 outpost.py plan`.")
        return 2
    snapshot_project(primary)
    snapshot_project(replica)
    lock_path = repo_root() / "manifests" / "assets.lock.json"
    lock = load_json(lock_path) if lock_path.is_file() else {"assets": {}}
    lock.setdefault("assets", {})
    for asset in assets:
        dest = primary.outpost_root / asset["dest"] / asset["filename"]
        print(f"download {asset['id']} ({human_bytes(asset.get('size_bytes'))})")
        result = download_file(
            asset["url"],
            dest,
            expected_size=asset.get("size_bytes"),
            expected_sha256=asset.get("sha256"),
            drive=primary,
        )
        copy_primary_to_replica(primary, replica, asset, dry_run=False)
        lock["assets"][asset["id"]] = {
            "filename": asset["filename"],
            "url": asset["url"],
            "size_bytes": result.get("size_bytes") or dest.stat().st_size,
            "sha256": result.get("sha256"),
            "skipped": result.get("skipped", False),
        }
        lock["generated_at"] = datetime.now(timezone.utc).isoformat()
        dump_json(lock_path, lock)
        dump_json(primary.outpost_root / "checksums" / "assets.lock.json", lock)
        dump_json(replica.outpost_root / "checksums" / "assets.lock.json", lock)
    snapshot_project(primary)
    snapshot_project(replica)
    print("Extracting runtimes for this computer")
    extract_rc = cmd_extract()
    print("Building offline package caches")
    packages_rc = cmd_packages(dry_run=False)
    print("Writing knowledge index")
    index_rc = cmd_index()
    return 0 if extract_rc == 0 and packages_rc == 0 and index_rc == 0 else 1


def snapshot_project(drive: Drive) -> None:
    root = require_writable_outpost_root(drive)
    dest = root / "project"
    src = repo_root()
    ignore = shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", "*.pyc", ".DS_Store")
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(src, dest, ignore=ignore)
    for name in ("docs", "scripts", "manifests"):
        target = root / name
        source = src / name
        if source.exists():
            if target.exists():
                shutil.rmtree(target)
            shutil.copytree(source, target, ignore=ignore)
    start = src / "docs" / "START_HERE.txt"
    if start.is_file():
        shutil.copy2(start, root / "START_HERE.txt")


def cmd_test() -> int:
    loader = unittest.TestLoader()
    suite = loader.discover(str(repo_root() / "tests"), pattern="test_*.py")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


def cmd_update(check: bool, apply: bool) -> int:
    print("OUTPOST update")
    print("Automatic model replacement is disabled. Review upstream versions yourself.")
    if apply:
        print("update --apply is intentionally conservative and currently reports only.")
        print("Select replacements by editing manifests after evaluating a new model.")
        return 0
    print("Pinned versions:")
    manifests = load_all()
    for model in manifests["models.json"].get("models", []):
        print(f"  model {model['id']}: {model.get('repo')} rev {model.get('revision')}")
    for asset in iter_assets(manifests):
        if asset.get("version"):
            print(f"  {asset['id']}: {asset.get('version')}")
    if check:
        print("Online update checks will compare these pins with upstream catalogs.")
        print("No assets were modified.")
    return 0


def cmd_maintenance() -> int:
    print("OUTPOST monthly maintenance")
    doctor_rc = cmd_doctor()
    print("")
    status_rc = cmd_status()
    print("")
    verify_rc = cmd_verify(compute_hash=True)
    print("")
    print("Lightweight tests:")
    test_rc = cmd_test()
    print("")
    cmd_update(check=True, apply=False)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "doctor": doctor_rc,
        "status": status_rc,
        "verify": verify_rc,
        "test": test_rc,
        "drives": [d.as_dict() for d in assign_roles(discover_drives())],
    }
    out_dir = repo_root() / "logs"
    try:
        out_dir.mkdir(exist_ok=True)
        path = out_dir / f"maintenance-{datetime.now().strftime('%Y%m%d')}.json"
        dump_json(path, report)
        print(f"Wrote {path}")
    except OSError as exc:
        print(f"Could not write local maintenance report: {exc}")
    drives = assign_roles(discover_drives())
    for drive in drives:
        logs = drive.outpost_root / "logs"
        if drive.outpost_root.exists():
            logs.mkdir(parents=True, exist_ok=True)
            dump_json(logs / f"maintenance-{datetime.now().strftime('%Y%m%d')}.json", report)
    return 0 if doctor_rc == 0 and verify_rc == 0 and test_rc == 0 else 1


def cmd_wiki(drive: Optional[Drive] = None) -> int:
    drives = [drive] if drive else require_drives(1)
    drive = drives[0]
    zim_dir = drive.outpost_root / "knowledge" / "wikipedia"
    zims = (
        sorted(p for p in zim_dir.glob("*.zim") if not p.name.startswith("._"))
        if zim_dir.exists()
        else []
    )
    if not zims:
        print(f"No Wikipedia ZIM found in {zim_dir}")
        return 1
    from .extract import extract_current_platform, find_file, workdir

    plat = host_platform_id()
    serve = find_file(workdir() / "kiwix", ("kiwix-serve", "kiwix-serve.exe"))
    if not serve:
        extract_current_platform(drive)
        serve = find_file(workdir() / "kiwix", ("kiwix-serve", "kiwix-serve.exe"))
    if not serve:
        kiwix_root = drive.outpost_root / "tools" / "kiwix" / plat
        serve = find_file(kiwix_root, ("kiwix-serve", "kiwix-serve.exe"))
    if not serve:
        print("kiwix-serve not found. Run python3 outpost.py extract after provision.")
        print(f"ZIM present: {zims[0]}")
        return 1
    print(f"Serving {zims[0]} at http://127.0.0.1:8081")
    return subprocess.call([str(serve), "--port", "8081", "--address", "127.0.0.1", str(zims[0])])


def cmd_extract() -> int:
    drives = require_drives(1)
    drive = drives[0]
    results = extract_current_platform(drive)
    failed = False
    for name, item in results.items():
        if item.get("ok"):
            print(f"extracted {name}: {item['dest']}")
        else:
            print(f"missing {name}: {item.get('reason')}")
            failed = True
    return 1 if failed else 0


def cmd_packages(dry_run: bool = False) -> int:
    drives = require_drives(1)
    drive = drives[0]
    if dry_run:
        print(f"Would build wheelhouses and npm cache on {drive.outpost_root}")
        return 0
    platforms = [host_platform_id()]
    if host_platform_id() == "macos-x64":
        platforms.append("macos-arm64")
    elif host_platform_id() == "macos-arm64":
        platforms.append("macos-x64")
    for platform_id in platforms:
        print("Building Python wheelhouse for", platform_id)
        dest = build_python_wheelhouse(drive, platform_id=platform_id)
        print("Wheelhouse:", dest)
    try:
        cache = build_npm_cache(drive)
        print("npm cache:", cache)
    except Exception as exc:
        print("npm cache not built:", exc)
        return 1
    drives = require_drives(1)
    if len(drives) > 1:
        replica = drives[1]
        src_packages = drive.outpost_root / "packages"
        dest_packages = replica.outpost_root / "packages"
        if dest_packages.exists():
            shutil.rmtree(dest_packages)
        shutil.copytree(src_packages, dest_packages)
        print("Copied packages to", dest_packages)
    return 0


def cmd_index() -> int:
    drives = require_drives(1)
    for drive in drives:
        path = build_index(drive)
        print("Wrote", path)
    return 0


def cmd_code(model_id: str = "muse") -> int:
    drives = require_drives(1)
    return run_opencode(drives[0], model_id=model_id)
