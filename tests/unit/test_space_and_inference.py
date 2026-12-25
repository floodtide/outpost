import os
import tempfile
import unittest
from pathlib import Path

from src.common import human_bytes
from src.drives import free_space_ok, inspect_mount
from src.inference import context_size, gpu_layers


class SpaceAndInferenceTests(unittest.TestCase):
    def test_human_bytes(self):
        self.assertEqual(human_bytes(512), "512 B")
        self.assertTrue(human_bytes(10 * 1024 * 1024).endswith("MiB"))

    def test_free_space_reserve(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["OUTPOST_VOLUMES_ROOT"] = tmp
            os.environ["OUTPOST_ALLOW_NONSTANDARD_MOUNTS"] = "1"
            try:
                mount = Path(tmp) / "OUTPOST1"
                mount.mkdir()
                drive = inspect_mount(mount)
                self.assertTrue(free_space_ok(drive, 0, reserve=0))
                self.assertFalse(free_space_ok(drive, drive.free_bytes + 1, reserve=0))
            finally:
                os.environ.pop("OUTPOST_VOLUMES_ROOT", None)
                os.environ.pop("OUTPOST_ALLOW_NONSTANDARD_MOUNTS", None)

    def test_context_profiles(self):
        self.assertEqual(context_size(32 * 1024 ** 3), 8192)
        self.assertEqual(context_size(16 * 1024 ** 3), 4096)
        self.assertEqual(context_size(8 * 1024 ** 3), 2048)
        self.assertEqual(context_size(32 * 1024 ** 3, override=1024), 1024)

    def test_cpu_gpu_default_on_intel(self):
        # gpu_layers reads the real host. On this Intel iMac it should be 0 unless overridden.
        self.assertEqual(gpu_layers(override=0), 0)
        self.assertEqual(gpu_layers(override=12), 12)
