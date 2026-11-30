import json
import unittest
from importlib.resources import files
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from chimster.profile_nif import nif_spec, modern_targets, collision_material_profile
from chimster.profile_registry import build_registry
from chimster.collision_materials import material_id
from chimster.modern_nif import export
from chimster.flora import Mesh

class NifProfileTests(unittest.TestCase):
    def test_native_targets(self):
        self.assertEqual(modern_targets(), {"fallout3","newvegas","skyrim","skyrimse","skyrimvr","fallout4","fallout4vr"})
        for game, target, user, stream in (
            ("fallout3","fallout3",11,34), ("new-vegas","newvegas",11,34),
            ("skyrim","skyrim",12,83), ("skyrim-ae","skyrimse",12,100),
            ("skyrim-vr","skyrimvr",12,100), ("fallout4","fallout4",12,130),
            ("fallout4-vr","fallout4vr",12,130)):
            spec=nif_spec(game,"nifly")
            self.assertEqual((spec.helper_target,spec.user_version,spec.stream_version),(target,user,stream))
        self.assertEqual(nif_spec("openmw","pyffi-4002"), nif_spec("morrowind","pyffi-4002"))
        for game in ("oblivion","oblivion-remastered","starfield","morrowind"):
            with self.assertRaises(ValueError):
                nif_spec(game,"nifly")
        self.assertEqual(material_id("wood","new-vegas"),9)
        self.assertIsNone(collision_material_profile("skyrim-vr"))
        with self.assertRaises(ValueError):
            material_id("wood","skyrim-vr")

    def test_manifest_cannot_assign_wrong_family(self):
        path=files("chimster").joinpath("game_profiles","05-skyrim.json")
        m=json.loads(path.read_text(encoding="utf-8"))
        m["nif_adapter"]="fnv"
        with self.assertRaises(ValueError):
            build_registry([m])

    def test_helper_wrong_version_not_published(self):
        mesh=Mesh()
        mesh.add([(0.,0.,0.),(1.,0.,0.),(0.,1.,0.)],[(0.,0.),(1.,0.),(0.,1.)],[(0,1,2)],"test")
        with TemporaryDirectory() as d:
            helper=Path(d)/"helper.exe"; helper.touch()
            output=Path(d)/"test.nif"
            def run(args, **kwargs):
                self.assertEqual(args[1],"skyrimse")
                Path(args[3]).write_bytes(b"Gamebryo File Format")
                return SimpleNamespace(returncode=0,stdout=json.dumps({"triangles":1,"user_version":11,"stream_version":34}),stderr="")
            with patch("chimster.modern_nif.subprocess.run",side_effect=run), self.assertRaisesRegex(ValueError,"profile version mismatch"):
                export(mesh,"skyrim-ae",output,helper)
            self.assertFalse(output.exists())
