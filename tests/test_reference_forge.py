import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image, ImageDraw
from chimster.reference_forge import reconstruct, read_reference, build, uv_for
from chimster.asset_project import load
from chimster.flora import cross

def reference(color=(210,40,20), rect=(8,8,23,23)):
    im=Image.new("RGBA",(32,32))
    ImageDraw.Draw(im).rectangle(rect,fill=(*color,255))
    return im.convert("RGB"),im.getchannel("A")

class ReferenceForgeTests(unittest.TestCase):
    def test_calibrated_cube_and_winding(self):
        refs={name:reference() for name in ("front","right","top")}
        mesh,report=reconstruct(refs,(8,8,8),8)
        self.assertEqual(report["occupied_voxels"],64)
        self.assertEqual(report["triangles"],12)
        self.assertEqual(set(report["silhouette_iou"].values()),{1.0})
        self.assertEqual(set(report["unobserved_views"]),{"left","back","bottom"})
        for tri,mat in mesh.faces:
            a,b,c=[mesh.vertices[i] for i in tri]
            n=cross(tuple(y-x for x,y in zip(a,b)),tuple(y-x for x,y in zip(a,c)))
            self.assertGreater(sum(n[k]*(a[k]-4) for k in range(3)),0)
            for i in tri:
                self.assertTrue(all(0<=v<=1 for v in mesh.uv[i]))
        self.assertEqual(uv_for("back",(2,0,6),(8,8,8)),(.75,.75))

    def test_extrusion_and_inconsistent_alignment(self):
        mesh,report=reconstruct({"front":reference()},(8,4,8),8)
        self.assertEqual(report["method"],"front extrusion")
        self.assertEqual(report["occupied_voxels"],64)
        self.assertEqual(set(m for _,m in mesh.faces),{"ref_front","ref_unobserved"})
        with self.assertRaises(ValueError):reconstruct({"front":reference(),"top":reference()},(8,8,8))
        with self.assertRaises(ValueError):
            reconstruct({"front":reference(rect=(0,8,3,23)),
                         "right":reference(),"top":reference(rect=(24,8,31,23))},(8,8,8),8)

    def test_bundle_roundtrip_and_safe_paths(self):
        with TemporaryDirectory() as td:
            root=Path(td); colors={"front":(210,40,20),"right":(20,210,40),"top":(20,40,210)}
            for name,color in colors.items():
                rgb,alpha=reference(color);rgb.putalpha(alpha);rgb.save(root/(name+".png"))
            spec={"schema":"chimster.reference.v1","asset":"cube","dimensions":[8,8,8],
                  "resolution":8,"texture_size":128,
                  "views":{n:{"file":n+".png"} for n in colors}}
            s,report=build(spec,root,root/"output")
            loaded=load(root/"output"/"cube.casset")
            self.assertEqual(s.mesh.faces,loaded.mesh.faces)
            self.assertEqual(s.materials,loaded.materials)
            for name,color in colors.items():
                with Image.open(root/"output"/"textures"/"reference"/"cube"/(name+".dds")) as im:
                    self.assertEqual(im.convert("RGB").getpixel((64,64)),color)
            self.assertEqual(len(report["input_sha256"]),3)
            self.assertIn("mtllib cube.mtl",(root/"output"/"cube.obj").read_text())
            with self.assertRaises(FileExistsError):build(spec,root,root/"output")
            spec["views"]["front"]["file"]="../outside.png"
            with self.assertRaises(ValueError):build(spec,root,root/"bad")
            self.assertFalse((root/"bad").exists())

    def test_sheet_crop_and_flat_background(self):
        with TemporaryDirectory() as td:
            p=Path(td)/"sheet.png";im=Image.new("RGB",(64,32),"white")
            ImageDraw.Draw(im).rectangle((8,8,23,23),fill="black");im.save(p)
            rgb,mask=read_reference(p,"corner",24,(0,0,32,32))
            self.assertEqual(mask.getbbox(),(8,8,24,24))
            with self.assertRaises(ValueError):read_reference(p,"alpha")
