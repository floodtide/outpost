"""Resumable, streaming downloads with retries and capacity checks."""

from __future__ import annotations

import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urlparse

from .common import USER_AGENT, eprint, human_bytes, sha256_file, ssl_context
from .drives import Drive, DriveError, free_space_ok, inspect_mount, is_valid_outpost_drive


ProgressFn = Callable[[int, Optional[int], float], None]


class DownloadError(RuntimeError):
    pass


def _request(url: str, headers: Optional[dict] = None, method: str = "GET"):
    hdrs = {"User-Agent": USER_AGENT}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs, method=method)
    return urllib.request.urlopen(req, context=ssl_context(), timeout=60)


def head_info(url: str) -> dict:
    last_error = None
    for method in ("HEAD", "GET"):
        try:
            with _request(url, method=method) as resp:
                length = resp.headers.get("Content-Length") or resp.headers.get("X-Linked-Size")
                etag = resp.headers.get("X-Linked-ETag") or resp.headers.get("ETag")
                return {
                    "url": resp.geturl(),
                    "status": getattr(resp, "status", None),
                    "size_bytes": int(length) if length and str(length).isdigit() else None,
                    "etag": etag.strip('"') if etag else None,
                    "accept_ranges": (resp.headers.get("Accept-Ranges") or "").lower() == "bytes",
                    "sha256_hint": _etag_sha256(etag),
                }
        except Exception as exc:  # noqa: BLE001 - surface the last network error
            last_error = exc
            continue
    raise DownloadError(f"HEAD failed for {url}: {last_error}")


def _etag_sha256(etag: Optional[str]) -> Optional[str]:
    if not etag:
        return None
    value = etag.strip().strip('"')
    if len(value) == 64 and all(c in "0123456789abcdefABCDEF" for c in value):
        return value.lower()
    return None


def default_progress(done: int, total: Optional[int], speed: float) -> None:
    if total:
        pct = done / total * 100.0
        remain = max(total - done, 0)
        eta = remain / speed if speed > 0 else 0
        eprint(
            f"\r  {human_bytes(done)} / {human_bytes(total)} "
            f"({pct:5.1f}%) {human_bytes(int(speed))}/s remain {human_bytes(remain)} "
            f"eta {int(eta)}s   ",
        )
    else:
        eprint(f"\r  {human_bytes(done)} {human_bytes(int(speed))}/s   ")


def download_file(
    url: str,
    dest: Path,
    expected_size: Optional[int] = None,
    expected_sha256: Optional[str] = None,
    drive: Optional[Drive] = None,
    retries: int = 5,
    progress: Optional[ProgressFn] = default_progress,
    dry_run: bool = False,
) -> dict:
    dest = Path(dest)
    part = dest.with_name(dest.name + ".part")
    dest.parent.mkdir(parents=True, exist_ok=True)

    if dest.is_file() and expected_size and dest.stat().st_size == expected_size:
        digest = sha256_file(dest)
        if expected_sha256 and digest != expected_sha256.lower():
            raise DownloadError(f"Existing file hash mismatch: {dest}")
        return {"path": str(dest), "sha256": digest, "skipped": True, "size_bytes": dest.stat().st_size}

    if drive is not None:
        live = inspect_mount(drive.mount)
        if not is_valid_outpost_drive(live):
            raise DriveError(f"Refusing download onto invalid drive {drive.mount}")
        needed = expected_size or 0
        existing = part.stat().st_size if part.exists() else 0
        remaining = max(needed - existing, 0)
        if needed and not free_space_ok(live, remaining):
            raise DownloadError(
                f"Not enough free space on {live.mount} for {human_bytes(remaining)} "
                f"plus reserve; free={human_bytes(live.free_bytes)}"
            )

    if dry_run:
        return {"path": str(dest), "dry_run": True, "url": url}

    attempt = 0
    last_error: Optional[Exception] = None
    while attempt < retries:
        attempt += 1
        try:
            return _download_once(url, dest, part, expected_size, expected_sha256, progress)
        except (DownloadError, urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            wait = min(2 ** attempt, 30)
            eprint(f"\n  download attempt {attempt}/{retries} failed: {exc}; retry in {wait}s")
            time.sleep(wait)
    raise DownloadError(f"Failed to download {url}: {last_error}")


def _download_once(
    url: str,
    dest: Path,
    part: Path,
    expected_size: Optional[int],
    expected_sha256: Optional[str],
    progress: Optional[ProgressFn],
) -> dict:
    existing = part.stat().st_size if part.exists() else 0
    headers = {}
    if existing:
        headers["Range"] = f"bytes={existing}-"
    started = time.time()
    last_print = started
    downloaded = existing
    with _request(url, headers=headers) as resp:
        status = getattr(resp, "status", 200)
        if existing and status == 200:
            # Server ignored Range; restart.
            existing = 0
            downloaded = 0
            part.unlink(missing_ok=True)
        mode = "ab" if existing and status == 206 else "wb"
        total = expected_size
        length = resp.headers.get("Content-Length")
        if length and length.isdigit():
            if status == 206:
                total = existing + int(length)
            elif not total:
                total = int(length)
        with part.open(mode) as out:
            while True:
                chunk = resp.read(1024 * 256)
                if not chunk:
                    break
                out.write(chunk)
                downloaded += len(chunk)
                now = time.time()
                if progress and now - last_print >= 0.25:
                    elapsed = max(now - started, 0.001)
                    progress(downloaded, total, (downloaded - existing) / elapsed)
                    last_print = now
    if progress:
        elapsed = max(time.time() - started, 0.001)
        progress(downloaded, total or downloaded, (downloaded - existing) / elapsed)
        eprint("")
    size = part.stat().st_size
    if expected_size is not None and size != expected_size:
        raise DownloadError(f"Size mismatch for {dest.name}: got {size}, expected {expected_size}")
    digest = sha256_file(part, progress=size > 64 * 1024 * 1024)
    if expected_sha256 and digest != expected_sha256.lower():
        raise DownloadError(f"SHA-256 mismatch for {dest.name}: got {digest}, expected {expected_sha256}")
    part.replace(dest)
    return {"path": str(dest), "sha256": digest, "skipped": False, "size_bytes": size, "url": url}


def filename_from_url(url: str) -> str:
    path = urlparse(url).path
    return Path(path).name
