import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree
from chimster.asset_project import load
from chimster.showcase_kits import produce, PROJECTS

SPEC=Path(__file__).resolve().parents[1]/"examples/expansions/architecture-kits.json"

class ShowcaseKitsTests(unittest.TestCase):
    def test_all_six_native_asset_projects(self):
        spec=json.loads(SPEC.read_text(encoding="utf-8"))
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"kits"
            result=produce(spec,root)
            self.assertEqual(len(result),24)
            self.assertEqual({r["project"] for r in result},set(PROJECTS))
            for entry in result:
                folder=root/entry["project"]/entry["kit"]
                manifest=json.loads((folder/"manifest.json").read_text())
                self.assertEqual(len(manifest["parts"]),entry["modules"])
                assembly=load(folder/"assembly.casset")
                self.assertEqual(len(assembly.mesh.faces),12*entry["modules"])
                for part in manifest["parts"]:
                    module=load(folder/(part["id"]+".casset"))
                    self.assertEqual(len(module.mesh.faces),12)
                    self.assertEqual(module.groups(),[part["material"]])
                svg=ElementTree.parse(folder/"orthographic.svg")
                self.assertEqual(svg.getroot().tag,"{http://www.w3.org/2000/svg}svg")
            ring=json.loads((root/"hunting"/"trial_ring"/"manifest.json").read_text())
            self.assertNotIn("roof",{p["id"] for p in ring["parts"]})
            with self.assertRaises(FileExistsError): produce(spec,root)

    def test_single_rotation_and_invalid_spec(self):
        spec=json.loads(SPEC.read_text(encoding="utf-8"))
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"flagstaff"
            self.assertEqual(len(produce(spec,root,"flagstaff")),4)
            self.assertFalse((root/"baltimore").exists())
            spec["projects"][0]["kits"][0]["id"]="../invalid"
            bad=Path(tmp)/"bad"
            with self.assertRaises(ValueError): produce(spec,bad)
            self.assertFalse(bad.exists())
