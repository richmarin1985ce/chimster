import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from PIL import Image,ImageDraw
from chimster.reference_board_kit import plan,run
from chimster.reference_structure import generate

class BoardProductionTests(unittest.TestCase):
    def test_mixed_board_build_and_provenance(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/"board.png"
            im=Image.new("RGBA",(96,32),(0,0,0,0));d=ImageDraw.Draw(im)
            for x in (0,32,64):d.rectangle((x+8,8,x+23,23),fill=(170,100,45,255))
            im.save(p)
            views={k:{"crop":[i*32,0,(i+1)*32,32]} for i,k in enumerate(("front","right","top"))}
            spec={"schema":"chimster.kit-description.v1","source_sha256":sha256(p.read_bytes()).hexdigest(),
                  "source_size":[96,32],"sections":[{"kind":"orthographic","crop":[0,0,96,32]}],
                  "assets":[{"asset":"module","dimensions":[2,2,2],"calibration_reviewed":True,
                             "views":views,"approved_symmetry":["y"]},
                            {"asset":"unknown","views":{"perspective":{"crop":[0,0,32,32]}}}]}
            self.assertEqual(plan(spec,p,"strict")["assets"][0]["inferred"],{})
            result=run(spec,p,root/"kit","symmetric",16,128)
            self.assertEqual(len(result["modules"]),1)
            self.assertEqual(len(result["skipped"]),1)
            self.assertEqual(result["modules"][0]["provenance"]["inferred"]["back"]["confidence"],"derived")
            self.assertTrue((root/"kit/module/module.casset").is_file())
            self.assertTrue((root/"kit/references/module_back_inferred.png").is_file())
            self.assertFalse((root/"kit/unknown").exists())

    def test_construction_graph_mirror_repeat(self):
        spec={"schema":"chimster.construction-graph.v1","parts":[
            {"id":"post","origin":[0,0,0],"size":[.2,.2,2],"material":"steel","confidence":"observed"}],
            "rules":[{"kind":"mirror","id":"opposite","source":"post","axis":"x","plane":2,"approved":True},
                     {"kind":"repeat","id":"railpost","source":"post","step":[0,1,0],"count":3,"approved":True}]}
        mesh,r=generate(spec)
        self.assertEqual(len(mesh.faces),60)
        self.assertEqual(len(r["parts"]),5)
        self.assertEqual(r["parts"][1]["origin"],(3.8,0,0))
        self.assertEqual(r["parts"][1]["confidence"],"derived")
        spec["rules"][0]["approved"]=False
        with self.assertRaises(ValueError):generate(spec)
