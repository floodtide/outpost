import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class CliDoctorTests(unittest.TestCase):
    def test_plan_runs(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "outpost.py"), "plan"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("OUTPOST plan", proc.stdout)
        self.assertIn("wikipedia_en_all_nopic_2026-06.zim", proc.stdout)

    def test_doctor_runs(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "outpost.py"), "doctor"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertIn("OUTPOST doctor", proc.stdout)
        self.assertIn(proc.returncode, (0, 1))
