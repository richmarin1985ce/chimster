import json,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from PIL import Image,ImageDraw
from chimster.reference_describer import inspect,extract

class ConceptBoardTests(unittest.TestCase):
    def test_mixed_board_description(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/"board.bmp"
            im=Image.new("RGB",(160,120),(225,225,225));d=ImageDraw.Draw(im)
            for x in (25,65,105):d.rectangle((x,60,x+15,80),fill=(50,80,110))
            im.save(p)
            spec={"schema":"chimster.kit-description.v1","source_sha256":sha256(p.read_bytes()).hexdigest(),
                  "source_size":[160,120],"sections":[{"kind":"orthographic_views","crop":[20,50,130,90]}],
                  "assets":[{"asset":"walkway","dimensions":None,"views":{
                  "side":{"crop":[20,55,45,85]},"top":{"crop":[60,55,85,85]},"front":{"crop":[100,55,125,85]}}},
                  {"asset":"fence","views":{}}]}
            result=extract(spec,p,root/"output")
            self.assertEqual(result["ready_count"],0)
            self.assertEqual(len(list((root/"output").glob("*.png"))),3)
            with Image.open(root/"output"/"walkway_side.png") as view:
                self.assertEqual(view.size,(25,30));self.assertEqual(view.getpixel((10,10)),(50,80,110,255))
            spec["assets"][0]["views"]["right"]=spec["assets"][0]["views"].pop("side")
            spec["assets"][0].update(dimensions=[2,4,3],calibration_reviewed=True)
            self.assertEqual(inspect(spec,p)["ready_count"],1)
            spec["source_sha256"]="invalid"
            with self.assertRaises(ValueError):inspect(spec,p)
