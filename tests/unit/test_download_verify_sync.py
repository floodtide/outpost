import hashlib
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from src.common import sha256_file
from src.download import download_file
from src.drives import inspect_mount
from src.sync import _copy_action
from src.verify import verify_asset


PAYLOAD = b"OUTPOST test payload for resume and checksums.\n" * 200
DIGEST = hashlib.sha256(PAYLOAD).hexdigest()


class RangeHandler(BaseHTTPRequestHandler):
    interrupt_after = None

    def log_message(self, format, *args):
        return

    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-Length", str(len(PAYLOAD)))
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()

    def do_GET(self):
        data = PAYLOAD
        start = 0
        range_header = self.headers.get("Range")
        status = 200
        if range_header and range_header.startswith("bytes="):
            start = int(range_header.split("=", 1)[1].split("-", 1)[0] or 0)
            data = PAYLOAD[start:]
            status = 206
        self.send_response(status)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Accept-Ranges", "bytes")
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{len(PAYLOAD)-1}/{len(PAYLOAD)}")
        self.end_headers()
        limit = self.interrupt_after
        if limit is not None and start == 0:
            self.wfile.write(data[:limit])
            return
        self.wfile.write(data)


class DownloadVerifySyncTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), RangeHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}/file.bin"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_download_and_checksum(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "file.bin"
            result = download_file(self.base, dest, expected_size=len(PAYLOAD), expected_sha256=DIGEST, progress=None)
            self.assertFalse(result["skipped"])
            self.assertEqual(sha256_file(dest), DIGEST)
            again = download_file(self.base, dest, expected_size=len(PAYLOAD), expected_sha256=DIGEST, progress=None)
            self.assertTrue(again["skipped"])

    def test_resume_partial_download(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "file.bin"
            part = Path(tmp) / "file.bin.part"
            part.write_bytes(PAYLOAD[:100])
            result = download_file(self.base, dest, expected_size=len(PAYLOAD), expected_sha256=DIGEST, progress=None)
            self.assertEqual(dest.read_bytes(), PAYLOAD)
            self.assertEqual(result["sha256"], DIGEST)

    def test_checksum_mismatch_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "file.bin"
            with self.assertRaises(Exception):
                download_file(
                    self.base,
                    dest,
                    expected_size=len(PAYLOAD),
                    expected_sha256="0" * 64,
                    retries=1,
                    progress=None,
                )
            self.assertFalse(dest.exists())

    def test_verify_and_safe_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["OUTPOST_VOLUMES_ROOT"] = tmp
            os.environ["OUTPOST_ALLOW_NONSTANDARD_MOUNTS"] = "1"
            try:
                mount = Path(tmp) / "OUTPOST1"
                mount.mkdir()
                drive = inspect_mount(mount)
                asset = {
                    "id": "sample",
                    "filename": "sample.bin",
                    "dest": "staging",
                    "size_bytes": len(PAYLOAD),
                    "sha256": DIGEST,
                }
                path = drive.outpost_root / "staging" / "sample.bin"
                path.parent.mkdir(parents=True)
                path.write_bytes(PAYLOAD)
                report = verify_asset(drive, asset)
                self.assertTrue(report["ok"])
                replica = Path(tmp) / "copy.bin"
                action = _copy_action(asset, path, replica, dry_run=False)
                self.assertEqual(action["sha256"], DIGEST)
                path.write_bytes(b"damaged")
                bad = verify_asset(drive, asset)
                self.assertFalse(bad["ok"])
            finally:
                os.environ.pop("OUTPOST_VOLUMES_ROOT", None)
                os.environ.pop("OUTPOST_ALLOW_NONSTANDARD_MOUNTS", None)
