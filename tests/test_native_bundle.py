import unittest,hashlib,sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from chimster.modern_nif import bundled_helper
class BundleTests(unittest.TestCase):
    def test_discovery_and_integrity(self):
        with TemporaryDirectory() as d:
            root=Path(d);folder=root/"native";folder.mkdir()
            helper=folder/"chimster-nifbridge.exe";helper.write_bytes(b"fixture")
            (folder/"SHA256.txt").write_text(hashlib.sha256(b"fixture").hexdigest(),encoding="ascii")
            with patch.object(sys,"frozen",True,create=True),patch.object(sys,"executable",str(root/"chimster.exe")):
                self.assertEqual(bundled_helper(),helper.resolve())
                helper.write_bytes(b"changed")
                with self.assertRaises(ValueError):bundled_helper()
    def test_source_checkout_no_path_search(self):
        with patch.object(sys,"frozen",False,create=True):
            with self.assertRaises(ValueError):bundled_helper()
