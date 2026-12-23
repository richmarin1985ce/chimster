import tempfile
import unittest
from pathlib import Path
from chimster.plugin_session import create_esp, resolve
from chimster.native_parser import parse, subrecords

class PluginSessionTests(unittest.TestCase):
    def test_roundtrip(self):
        for profile in ("new-vegas", "oblivion"):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                base = create_esp(profile, root / "Base.esp", [])
                patch = create_esp(profile, root / "Patch.esp", [base])
                self.assertEqual(resolve(profile, root, ["Patch.esp"]), (base, patch))
                nodes = parse(profile, patch.read_bytes())
                self.assertIn((b"MAST", b"Base.esp"+bytes(1)), list(subrecords(profile,nodes[0])))
                with self.assertRaises(FileExistsError):
                    create_esp(profile, patch, [])
                base.unlink()
                with self.assertRaisesRegex(ValueError, "Missing master"):
                    resolve(profile, root, ["Patch.esp"])
