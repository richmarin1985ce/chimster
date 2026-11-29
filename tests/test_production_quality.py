import unittest,importlib.util
from tempfile import TemporaryDirectory
from pathlib import Path
from struct import unpack_from
from chimster.flora import Mesh
from chimster.production_material import maps,build,PRESETS
from chimster.production_uv import unwrap

class ProductionQualityTests(unittest.TestCase):
    def test_weathering_and_mipmaps(self):
        for preset in PRESETS:
            a=maps(preset,128,7,.8);b=maps(preset,128,7,.8)
            self.assertEqual(set(a),{"diffuse","height","normal","roughness","metallic","specular"})
            self.assertEqual(a["diffuse"].tobytes(),b["diffuse"].tobytes())
            self.assertGreater(len(set(a["diffuse"].getdata())),20)
            self.assertNotEqual(a["diffuse"].tobytes(),maps(preset,128,8,.8)["diffuse"].tobytes())
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"material";build("rusted_steel",p,128,7,.9,True)
            raw=(p/"normal.dds").read_bytes()
            self.assertEqual(raw[:4],b"DDS ")
            self.assertEqual(unpack_from("<I",raw,28)[0],8)

    @unittest.skipUnless(importlib.util.find_spec("xatlas") and importlib.util.find_spec("numpy"),"optional UV backend unavailable")
    def test_xatlas_geometry_and_source_uv(self):
        mesh=Mesh([(0.,0.,0.),(1.,0.,0.),(1.,1.,0.),(0.,1.,0.)],
                  [(0.,0.),(1.,0.),(1.,1.),(0.,1.)],
                  [((0,1,2),"wall"),((0,2,3),"trim")])
        out,r=unwrap(mesh,256,4)
        self.assertEqual(len(out.faces),2)
        self.assertEqual({g for _,g in out.faces},{"wall","trim"})
        self.assertEqual(out.vertices,[mesh.vertices[i] for i in r["source_vertex_indices"]])
        self.assertEqual(r["source_uv"],[mesh.uv[i] for i in r["source_vertex_indices"]])
        self.assertTrue(r["texture_rebake_required"])
        self.assertTrue(all(0<=v<=1 for p in out.uv for v in p))

    def test_color_rebake_and_padding(self):
        from PIL import Image
        from chimster.production_bake import bake
        mesh=Mesh([(0.,0.,0.),(1.,0.,0.),(0.,1.,0.)],
                  [(.25,.25),(.75,.25),(.25,.75)],[((0,1,2),"wall")])
        out,r=bake(mesh,[(0,0),(1,0),(0,1)],{"wall":Image.new("RGB",(8,8),(180,100,40))},128,4)
        self.assertGreater(r["covered_texels"],1000)
        self.assertGreater(r["padded_texels"],0)
        self.assertEqual(out.getpixel((40,80)),(180,100,40))
        self.assertEqual(out.getpixel((0,0)),(0,0,0))

    @unittest.skipUnless(importlib.util.find_spec("manifold3d"),"optional solid backend unavailable")
    def test_doorway_boolean(self):
        from chimster.production_solid import construct
        spec={"schema":"chimster.architecture-solid.v1","operations":[
            {"op":"add","size":[4,.4,3],"origin":[0,0,0]},
            {"op":"subtract","size":[1.2,1,2.2],"origin":[1.4,-.3,-.1]}]}
        mesh,r=construct(spec)
        self.assertAlmostEqual(r["volume"],4*.4*3-1.2*.4*2.1,places=5)
        self.assertEqual(r["geometry_audit"]["boundary_edges"],0)
        self.assertEqual(r["geometry_audit"]["nonmanifold_edges"],0)
        self.assertTrue(all(0<=v<=1 for uv in mesh.uv for v in uv))

    @unittest.skipUnless(importlib.util.find_spec("xatlas") and importlib.util.find_spec("numpy"),"optional UV backend unavailable")
    def test_diffuse_bundle_preserves_source(self):
        from PIL import Image
        from chimster.asset_forge import Session
        from chimster.asset_project import save,load
        from chimster.production_atlas import build
        with TemporaryDirectory() as tmp:
            root=Path(tmp);(root/"textures").mkdir()
            Image.new("RGB",(16,16),(160,110,70)).save(root/"textures"/"wall.dds")
            mesh=Mesh([(0.,0.,0.),(1.,0.,0.),(1.,1.,0.),(0.,1.,0.)],
                      [(0.,0.),(1.,0.),(1.,1.),(0.,1.)],
                      [((0,1,2),"wall"),((0,2,3),"wall")])
            s=Session(mesh);s.bind("wall","textures/wall.dds");p=root/"wall.casset";save(s,p)
            original=p.read_bytes()
            out,r=build(p,root/"rebaked",256)
            self.assertEqual(p.read_bytes(),original)
            self.assertGreater(r["covered_texels"],0)
            self.assertEqual(load(root/"rebaked"/"wall_atlas.casset").groups(),out.groups())
            self.assertTrue((root/"rebaked"/"textures"/"reference"/"wall_atlas"/"diffuse.dds").is_file())
