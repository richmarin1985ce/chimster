import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image
from chimster.reference_forge import reconstruct
from chimster.reference_assembly import plan,build,world_content
from chimster.asset_forge import Session
from chimster.asset_project import save
from chimster.scene import Scene

def cube():
    mask=Image.new("L",(8,8),0);mask.paste(255,(2,2,6,6))
    return reconstruct({v:(Image.new("RGB",(8,8)),mask) for v in ("front","right","top")},(2,2,2),8)[0]

def job():
    return {"schema":"chimster.reference-assembly.v1","assets":{"wall":"wall.casset"},
            "instances":[{"id":"first","asset":"wall","position":[0,0,0]},
                         {"id":"second","asset":"wall","yaw":90,"attach":{"to":"first","target_socket":"x_max","socket":"y_max"}}]}

class ReferenceAssemblyTests(unittest.TestCase):
    def test_rotated_snap(self):
        scene,r=plan(job(),{"wall":cube()})
        self.assertEqual(len(scene.instances),2)
        self.assertEqual(r["bounds"]["first"][1][0],r["bounds"]["second"][0][0])
        self.assertEqual(r["bounds"]["first"][0][1],r["bounds"]["second"][0][1])
        self.assertEqual(scene.instances[1].yaw,90)
        self.assertTrue(r["review_required"])

    def test_reject_overlap_and_reuse(self):
        spec=job();spec["instances"].append({"id":"third","asset":"wall","position":[0,0,0]})
        with self.assertRaisesRegex(ValueError,"overlap"):plan(spec,{"wall":cube()})
        spec["instances"][-1]={"id":"third","asset":"wall","yaw":90,"attach":spec["instances"][1]["attach"]}
        with self.assertRaisesRegex(ValueError,"occupied"):plan(spec,{"wall":cube()})

    def test_bundle_and_native_content(self):
        with TemporaryDirectory() as temp:
            root=Path(temp);save(Session(cube()),root/"wall.casset")
            spec=job();spec["fnv"]={"models":{"wall":"reference/wall.nif"},"metres_per_model_unit":1,
                "origin_m":[20,30,100],"game_units_per_model_unit":64}
            scene,r=build(spec,root,root/"out")
            self.assertEqual(Scene.load(root/"out"/"assembly.json").instances,scene.instances)
            content=world_content(scene,spec["fnv"]["models"],1,[20,30,100],64)
            self.assertEqual(content["statics"][0]["bounds"],[32,32,32,96,96,96])
            self.assertEqual(content["placements"][0]["x_m"],20)
            self.assertTrue((root/"out"/"fnv-content.json").is_file())
            self.assertIn("candidate",r["fnv_status"])
            with self.assertRaises(ValueError):world_content(scene,{},1,[0,0,0],64)
