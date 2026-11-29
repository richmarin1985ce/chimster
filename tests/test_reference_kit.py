import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image, ImageDraw
from chimster.reference_materials import bake_maps
from chimster.reference_kit import compile_jobs, build_kit

class ReferenceKitTests(unittest.TestCase):
    def test_material_defaults_and_mask(self):
        image=Image.new("RGB",(16,16),"white")
        ImageDraw.Draw(image).rectangle((5,5,9,9),fill="black")
        mask=Image.new("L",image.size,255)
        maps=bake_maps(image,mask,{})
        self.assertEqual(maps["_n"].getextrema(),((128,128),(128,128),(255,255),(255,255)))
        self.assertEqual(maps["_metallic"].getpixel((0,0)),(0,0,0))
        maps=bake_maps(image,Image.new("L",image.size,0),{"relief_strength":8,"roughness":.2,"metallic":1})
        self.assertEqual(maps["_n"].getpixel((7,7)),(128,128,255,255))
        self.assertEqual(maps["_roughness"].getpixel((0,0)),(51,51,51))
        self.assertEqual(maps["_metallic"].getpixel((0,0)),(255,255,255))
        with self.assertRaises(ValueError):bake_maps(image,mask,{"roughness":2})

    def test_batch(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            sheet=Image.new("RGBA",(64,32))
            draw=ImageDraw.Draw(sheet)
            draw.rectangle((8,8,23,23),fill="red")
            draw.rectangle((40,8,55,23),fill="blue")
            for view in ("front","right","top"):sheet.save(root/(view+".png"))
            spec={"schema":"chimster.reference-kit.v1","grid":[2,1],
                  "sheets":{n:{"file":n+".png"} for n in ("front","right","top")},
                  "resolution":8,"texture_size":128,
                  "assets":[{"asset":"red","dimensions":[1,1,1]},
                            {"asset":"blue","dimensions":[1,1,1],"materials":{"metallic":1}}]}
            jobs=compile_jobs(spec,root)
            self.assertEqual(jobs[1]["views"]["front"]["crop"],[32,0,64,32])
            out=root/"kit";reports=build_kit(spec,root,out)
            self.assertEqual(len(reports),2)
            self.assertEqual(reports[0]["triangles"],12)
            for asset,color in (("red",(255,0,0)),("blue",(0,0,255))):
                t=out/asset/"textures"/"reference"/asset
                with Image.open(t/"front.png") as im:self.assertEqual(im.getpixel((64,64)),color)
                self.assertTrue((t/"front_n.dds").is_file())
                self.assertTrue((out/asset/(asset+".casset")).is_file())
            spec["assets"][1]["asset"]="RED"
            with self.assertRaises(ValueError):build_kit(spec,root,root/"bad")
            self.assertFalse((root/"bad").exists())
