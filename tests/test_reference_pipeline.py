import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PIL import Image
from chimster.flora import Mesh
from chimster.reference_conform import conform
from chimster.reference_depth import reconstruct_depth
from chimster.reference_native import package
from chimster.reference_showcase import briefs
from chimster.asset_forge import Session
from chimster.asset_project import save
from chimster.mcp_production import Production
from chimster.project import Project

class ReferencePipelineTests(unittest.TestCase):
    def test_grid_t_junction(self):
        vertices=[(0,0,0),(1,0,0),(1,2,0),(1,1,0),(2,1,0)]
        mesh=Mesh(vertices,[(x/2,y/2) for x,y,_ in vertices],
                  [((0,1,2),"left"),((1,4,3),"right"),((3,4,2),"right")])
        out,r=conform(mesh)
        self.assertGreater(r["edge_insertions"],0)
        self.assertLess(r["boundary_edges_after"],r["boundary_edges_before"])
        self.assertEqual(set(g for _,g in out.faces),{"left","right"})

    def test_calibrated_depth_and_discontinuity(self):
        rgb=Image.new("RGB",(4,4))
        depth=Image.new("I",(4,4),100)
        mesh,r=reconstruct_depth(rgb,depth,2,2,1.5,1.5,.01)
        self.assertEqual(r["triangles"],18)
        self.assertEqual(mesh.vertices[0],(-.75,1.,.75))
        self.assertFalse(r["depth_inferred"])
        depth.putpixel((0,0),400)
        _,r2=reconstruct_depth(rgb,depth,2,2,1.5,1.5,.01)
        self.assertLess(r2["triangles"],r["triangles"])

    def test_native_package_contract(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            mesh=Mesh([(0,0,0),(1,0,0),(0,1,0)],[(0,0),(1,0),(0,1)],[((0,1,2),"panel")])
            s=Session(mesh)
            t=root/"textures";t.mkdir()
            Image.new("RGB",(8,8),"red").save(t/"panel.dds")
            s.bind("panel","textures/panel.dds")
            save(s,root/"panel.casset")
            def fake_export(self,path,game,scale):
                Path(path).write_bytes(b"test-only")
                return {"triangles":1}
            with patch.object(Session,"export_nif",fake_export):
                r=package(root/"panel.casset",root/"out","newvegas",1)
                self.assertIn("textures/panel.dds",r["files"])
                self.assertTrue((root/"out"/r["model"]).is_file())
            with self.assertRaises(ValueError):package(root/"panel.casset",root/"bad","oblivion",1)

    def test_artifact_scoped_ai_preview(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);project=Project.create(root/"project","Reference","newvegas")
            im=Image.new("RGBA",(16,16));im.paste((200,0,0,255),(4,4,12,12));im.save(root/"front.png")
            project.add("front","texture",root/"front.png",0)
            spec={"schema":"chimster.reference.v1","asset":"panel","dimensions":[1,1,1],
                  "resolution":8,"texture_size":128,"views":{"front":{"artifact_id":"front"}}}
            p=root/"job.json";p.write_text(json.dumps(spec))
            project.add("job","other",p,1)
            prod=Production(project,None,False)
            report=prod.preview("reference-reconstruct","job","result",2)
            self.assertEqual(report["outputs"][0]["kind"],"package")
            self.assertEqual(project.read()["revision"],2)
            self.assertIsNone(report["proposal_token"])
            self.assertEqual(report["summary"]["triangles"],12)

    def test_ai_calibrated_depth_preview(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);project=Project.create(root/"project","Depth","newvegas")
            Image.new("RGB",(4,4),(120,100,80)).save(root/"rgb.png")
            Image.new("I;16",(4,4),100).save(root/"depth.png")
            project.add("rgb","texture",root/"rgb.png",0)
            project.add("depth","texture",root/"depth.png",1)
            spec={"schema":"chimster.reference-depth.v1","asset":"panel",
                  "rgb_artifact_id":"rgb","depth_artifact_id":"depth",
                  "camera":{"fx":2,"fy":2,"cx":1.5,"cy":1.5,"depth_scale":.01}}
            p=root/"job.json";p.write_text(json.dumps(spec))
            project.add("job","other",p,2)
            prod=Production(project,None,False)
            report=prod.preview("reference-depth","job","result",3)
            self.assertEqual(report["summary"]["triangles"],18)
            self.assertTrue(report["summary"]["open_surface"])
            self.assertFalse(report["summary"]["depth_inferred"])
            self.assertIsNone(report["proposal_token"])
            self.assertEqual(project.read()["revision"],3)

    def test_all_six_expansion_briefs(self):
        p=Path(__file__).resolve().parents[1]/"examples/expansions/architecture-kits.json"
        items=briefs(json.loads(p.read_text()))
        self.assertEqual(len(items),24)
        self.assertEqual(len({i["project"] for i in items}),6)
        self.assertEqual(sum(len(i["modules"]) for i in items),96)
        self.assertTrue(all(min(a["dimensions"])>0 for i in items for a in i["reference_job"]["assets"]))
        self.assertIn("trial_ring_marker",[a["asset"] for i in items for a in i["reference_job"]["assets"]])
