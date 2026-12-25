import tarfile
import tempfile
import unittest
from pathlib import Path

from src.extract import ExtractError, _node_archive, extract_archive, find_file


class ExtractTests(unittest.TestCase):
    def test_extract_tar_and_find_binary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = root / "hello.txt"
            payload.write_text("ok", encoding="utf-8")
            archive = root / "sample.tar.gz"
            with tarfile.open(archive, "w:gz") as tf:
                tf.add(payload, arcname="bin/hello.txt")
            dest = root / "out"
            extract_archive(archive, dest)
            found = find_file(dest, ("hello.txt",))
            self.assertIsNotNone(found)
            self.assertEqual(found.read_text(encoding="utf-8"), "ok")

    def test_node_archive_matches_platform(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "node-v26.15.1-darwin-arm64.tar.gz").write_bytes(b"arm")
            (root / "node-v26.15.1-darwin-x64.tar.gz").write_bytes(b"x64")
            (root / "._node-v26.15.1-darwin-x64.tar.gz").write_bytes(b"junk")
            chosen = _node_archive(root, "macos-x64")
            self.assertIsNotNone(chosen)
            self.assertEqual(chosen.name, "node-v26.15.1-darwin-x64.tar.gz")

    def test_rejects_unknown_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "file.bin"
            path.write_bytes(b"abc")
            with self.assertRaises(ExtractError):
                extract_archive(path, Path(tmp) / "out")
