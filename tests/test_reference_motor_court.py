import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from chimster.reference_motor_court import run,PARTS
from chimster.asset_project import load
from chimster.scene import Scene
from chimster.reference_sockets import contains

class MotorCourtFixtureTests(unittest.TestCase):
    def test_public_expansion_mod_fixture(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"motor"
            r=run(root)
            self.assertEqual(len(r["modules"]),4)
            self.assertEqual(len(r["assembly"]["instances"]),5)
            self.assertEqual(len(r["assembly"]["links"]),1)
            self.assertEqual(r["plugin_records"]["STAT"],4)
            self.assertEqual(r["plugin_records"]["REFR"],5)
            self.assertTrue((root/"MotorCourtFixture.esp").is_file())
            self.assertEqual(len(Scene.load(root/"assembly"/"assembly.json").instances),5)
            self.assertEqual(r["native_packages"],{})
            for module in r["modules"]:
                self.assertEqual(module["geometry_audit"]["degenerate_triangles"],0)
                self.assertEqual(module["geometry_audit"]["duplicate_triangles"],0)
                self.assertTrue(all(v>=.95 for v in module["silhouette_iou"].values()))
            # The door-frame's central opening should remain unobstructed in front/back projection.
            name="motor_court_door_frame"
            mesh=load(root/"kit"/name/(name+".casset")).mesh
            p=(.8,0,1.2)
            for ids,group in mesh.faces:
                if group not in ("ref_front","ref_back"):continue
                self.assertFalse(contains(p,[mesh.vertices[i] for i in ids],(0,2),1e-9))
