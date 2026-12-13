"""Regression coverage for the root Windows setup contract."""
import os
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]

class WindowsSetupTests(unittest.TestCase):
    def test_install_and_launch_paths(self):
        install = (ROOT / "INSTALL-WINDOWS.cmd").read_text(encoding="utf-8")
        launch = (ROOT / "LAUNCH-WINDOWS.cmd").read_text(encoding="utf-8")
        self.assertIn('cd /d "%~dp0"', install)
        self.assertIn('cd /d "%~dp0"', launch)
        self.assertIn('-m venv ".venv"', install)
        self.assertIn('LAUNCH-WINDOWS.cmd', install)
        self.assertIn(r'".venv\Scripts\python.exe" -m chimster ui', launch)
        self.assertIn('INSTALL-WINDOWS.cmd', launch)
        self.assertIn('exit /b 1', install)
        self.assertIn('Download and install on Windows', (ROOT / "README.md").read_text(encoding="utf-8"))

    @unittest.skipUnless(os.name == "nt", "Windows command interpreter required")
    def test_help_is_noninteractive(self):
        for name in ("INSTALL-WINDOWS.cmd", "LAUNCH-WINDOWS.cmd"):
            with self.subTest(name=name):
                result = subprocess.run(["cmd.exe", "/d", "/c", name, "--help"], cwd=ROOT, capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("Chimster", result.stdout)

if __name__ == "__main__":
    unittest.main()
