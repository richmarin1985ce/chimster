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
    def test_one_file_embedded_helper(self):
        with TemporaryDirectory() as d:
            root=Path(d);embedded=root/"extracted"/"native";embedded.mkdir(parents=True)
            helper=embedded/"chimster-nifbridge.exe";helper.write_bytes(b"embedded")
            (embedded/"SHA256.txt").write_text(hashlib.sha256(b"embedded").hexdigest(),encoding="ascii")
            with patch.object(sys,"frozen",True,create=True),patch.object(sys,"_MEIPASS",str(embedded.parent),create=True),patch.object(sys,"executable",str(root/"Chimster.exe")):
                self.assertEqual(bundled_helper(),helper.resolve())
    def test_source_checkout_no_path_search(self):
        with patch.object(sys,"frozen",False,create=True):
            with self.assertRaises(ValueError):bundled_helper()

    def test_collision_uses_bundled_helper(self):
        import json
        from types import SimpleNamespace
        from chimster.modern_nif import extract_collision
        with TemporaryDirectory() as d:
            root=Path(d);source=root/"mesh.nif";source.write_bytes(b"fixture")
            helper=root/"native.exe";helper.write_bytes(b"fixture")
            payload={"vertices":[[0,0,0],[1,0,0],[0,1,0]],"triangles":[[0,1,2]]}
            with patch("chimster.modern_nif.bundled_helper",return_value=helper) as bundled, patch("chimster.modern_nif.subprocess.run",return_value=SimpleNamespace(returncode=0,stdout=json.dumps(payload),stderr="")) as run:
                result=extract_collision(source,None,1)
                bundled.assert_called_once_with()
                self.assertEqual(run.call_args.args[0][:3],[str(helper),"extract-collision",str(source.resolve())])
                self.assertEqual(result["triangles"],[[0,1,2]])
