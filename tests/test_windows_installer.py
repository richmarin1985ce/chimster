"""Verify the root downloadable installer is a real Windows PE with the shipped checksum."""
import hashlib
import pathlib
import struct
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
NAME = "Chimster-Setup.exe"

class WindowsInstallerTests(unittest.TestCase):
    def test_installer_is_windows_gui_pe(self):
        data = (ROOT / NAME).read_bytes()
        self.assertGreater(len(data), 100_000)
        self.assertEqual(data[:2], b"MZ")
        offset = struct.unpack_from("<I", data, 0x3c)[0]
        self.assertEqual(data[offset:offset+4], b"PE\x00\x00")
        self.assertEqual(struct.unpack_from("<H", data, offset+24+68)[0], 2)
        checksum = (ROOT / (NAME + ".sha256")).read_text().split()[0]
        self.assertEqual(hashlib.sha256(data).hexdigest(), checksum)

    def test_readme_and_rebuild_sources(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"[Download {NAME}]({NAME})", readme)
        for path in ("setup.nsi", "prepare-runtime.ps1", "build-installer.py", "windows_launch.py", "product.json", "NSIS-LICENSE.txt"):
            self.assertTrue((ROOT / "packaging/windows" / path).is_file(), path)

if __name__ == "__main__":
    unittest.main()
