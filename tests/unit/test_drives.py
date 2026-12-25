import os
import tempfile
import unittest
from pathlib import Path

from src.drives import DriveError, discover_drives, inspect_mount, require_writable_outpost_root


class DriveDetectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.volumes = Path(self.tmp.name)
        os.environ["OUTPOST_VOLUMES_ROOT"] = str(self.volumes)
        os.environ["OUTPOST_ALLOW_NONSTANDARD_MOUNTS"] = "1"

    def tearDown(self):
        os.environ.pop("OUTPOST_VOLUMES_ROOT", None)
        os.environ.pop("OUTPOST_ALLOW_NONSTANDARD_MOUNTS", None)
        os.environ.pop("OUTPOST_DRIVE_A", None)
        os.environ.pop("OUTPOST_DRIVE_B", None)
        self.tmp.cleanup()

    def test_missing_mount_is_not_created(self):
        missing = self.volumes / "OUTPOST_A"
        self.assertFalse(missing.exists())
        with self.assertRaises(DriveError):
            inspect_mount(missing, volumes=self.volumes)
        self.assertFalse(missing.exists())
        self.assertFalse((Path("/Volumes") / "OUTPOST_A_TEST_SHOULD_NOT_EXIST").exists())

    def test_discover_finds_named_test_volumes(self):
        (self.volumes / "OUTPOST1").mkdir()
        (self.volumes / "OUTPOST2").mkdir()
        (self.volumes / "OTHER").mkdir()
        drives = discover_drives(self.volumes)
        names = sorted(d.name for d in drives)
        self.assertEqual(names, ["OUTPOST1", "OUTPOST2"])

    def test_write_creates_outpost_only_on_existing_mount(self):
        mount = self.volumes / "OUTPOST1"
        mount.mkdir()
        drive = inspect_mount(mount, volumes=self.volumes)
        root = require_writable_outpost_root(drive, dry_run=False)
        self.assertTrue(root.is_dir())
        self.assertEqual(root.parent, mount)
        self.assertFalse((self.volumes / "OUTPOST_A").exists())


class RealVolumeGuardTests(unittest.TestCase):
    def test_does_not_invent_expected_mount_names(self):
        for name in ("OUTPOST_A", "OUTPOST_B"):
            path = Path("/Volumes") / name
            if not path.exists():
                with self.assertRaises(DriveError):
                    inspect_mount(path)
                self.assertFalse(path.exists())
