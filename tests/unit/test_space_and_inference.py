import os
import tempfile
import unittest
from pathlib import Path

from src.common import human_bytes
from src.drives import free_space_ok, inspect_mount
from src.inference import cache_ram_mib, context_size, gpu_layers, is_llama_command, serve_usage_lines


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
        self.assertEqual(context_size(32 * 1024 ** 3), 32768)
        self.assertEqual(context_size(16 * 1024 ** 3), 4096)
        self.assertEqual(context_size(8 * 1024 ** 3), 2048)
        self.assertEqual(context_size(32 * 1024 ** 3, override=1024), 1024)

    def test_cpu_gpu_layer_overrides(self):
        # gpu_layers reads the real host. Assert override values so the test does not depend on the current CPU.
        self.assertEqual(gpu_layers(override=0), 0)
        self.assertEqual(gpu_layers(override=12), 12)

    def test_cache_ram_profiles(self):
        self.assertEqual(cache_ram_mib(32 * 1024 ** 3), 1024)
        self.assertEqual(cache_ram_mib(16 * 1024 ** 3), 512)
        self.assertEqual(cache_ram_mib(8 * 1024 ** 3), 0)

    def test_llama_command_detection(self):
        self.assertTrue(is_llama_command("/tmp/.outpost/work/inference/macos-arm64/llama-b13705/llama-server -m model.gguf"))
        self.assertTrue(is_llama_command("llama-cli -m model.gguf"))
        self.assertFalse(is_llama_command("python3 outpost.py serve qwen"))
        self.assertFalse(is_llama_command("Cursor Helper"))

    def test_serve_usage_lines(self):
        self.assertEqual(
            serve_usage_lines(8080),
            [
                "Command-line chat:",
                "  python3 outpost.py chat muse",
                "  python3 outpost.py chat qwen",
                "Web chat: http://127.0.0.1:8080",
            ],
        )
        self.assertIn("http://127.0.0.1:8081", serve_usage_lines(8081)[-1])
