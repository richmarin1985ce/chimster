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

    def test_chamfer_points_and_bounds(self):
        from chimster.production_solid import chamfer_points
        p=chamfer_points((4,2,3),.1)
        self.assertEqual(len(p),24)
        self.assertEqual([min(v[i] for v in p) for i in range(3)],[0,0,0])
        self.assertEqual([max(v[i] for v in p) for i in range(3)],[4,2,3])
        with self.assertRaises(ValueError):chamfer_points((4,2,3),1)

    @unittest.skipUnless(importlib.util.find_spec("manifold3d"),"optional solid backend unavailable")
    def test_chamfered_solid(self):
        from chimster.production_solid import construct
        m,r=construct({"schema":"chimster.architecture-solid.v1","operations":[
            {"op":"add","size":[4,2,3],"origin":[0,0,0],"bevel":.1}]})
        self.assertGreater(r["volume"],23)
        self.assertLess(r["volume"],24)
        self.assertEqual(r["geometry_audit"]["boundary_edges"],0)
        self.assertGreater(len(m.faces),12)

    def test_geometric_normal_ao_bake(self):
        from chimster.production_high_bake import bake
        uv=[(0.,0.),(1.,0.),(0.,1.)]
        low=Mesh([(0.,0.,0.),(1.,0.,0.),(0.,1.,0.)],uv,[((0,1,2),"wall")])
        high=Mesh([(0.,0.,.02),(1.,0.,.02),(0.,1.,.02)],uv,[((0,1,2),"wall")])
        maps,r=bake(low,high,64,cage=.1,ao_samples=4)
        self.assertGreater(r["hits"],1000)
        self.assertEqual(r["misses"],0)
        self.assertEqual(maps["normal"].getpixel((8,56)),(128,128,255))
        self.assertEqual(maps["ao"].getpixel((8,56)),255)
        self.assertEqual(maps["coverage"].getpixel((8,56)),255)

    def test_spatial_index_matches_bruteforce(self):
        from chimster.production_high_bake import triangle,ray
        from chimster.production_bvh import BVH
        triangles=[triangle((i*3.,0.,0.),(i*3.+1.,0.,0.),(i*3.,1.,0.)) for i in range(100)]
        index=BVH(triangles)
        for i in (0,19,50,99):
            origin=(i*3.+.2,.2,1.)
            direction=(0.,0.,-1.)
            expected=min((h[0],j) for j,t in enumerate(triangles)
                         if (h:=ray(t,origin,direction,2)) is not None)
            hit,tests,visits=index.nearest(origin,direction,2,ray)
            self.assertEqual((hit[0],hit[2]),expected)
            self.assertLess(tests,20)
            self.assertIsNone(index.nearest(origin,direction,2,ray,ignore=i)[0])
        self.assertIsNone(index.nearest((-2.,0.,1.),(0.,0.,-1.),2,ray)[0])

    def test_collision_preserves_door_opening(self):
        from chimster.production_collision import collision
        spec={"schema":"chimster.architecture-solid.v1","operations":[
            {"op":"add","size":[4,.4,3],"origin":[0,0,0]},
            {"op":"subtract","size":[1.2,1,2.2],"origin":[1.4,-.3,-.1]}]}
        recipe=collision(spec,"stone")
        boxes=recipe["boxes"]
        self.assertEqual(len(boxes),3)
        volume=sum((b["max"][0]-b["min"][0])*(b["max"][1]-b["min"][1])*(b["max"][2]-b["min"][2]) for b in boxes)
        self.assertAlmostEqual(volume,4*.4*3-1.2*.4*2.1)
        self.assertFalse(any(all(a<v<c for a,v,c in zip(b["min"],(2.,.2,1.),b["max"])) for b in boxes))
        spec["operations"][0]["bevel"]=.01
        with self.assertRaises(ValueError):collision(spec)

    def test_lod_ladder_omits_unsafe_or_redundant_tiers(self):
        from chimster.production_lod import ladder
        mesh=Mesh([(0.,0.,0.),(1.,0.,0.),(1.,1.,0.),(0.,1.,0.)],
                  [(0.,0.),(1.,0.),(1.,1.),(0.,1.)],
                  [((0,1,2),"wall"),((0,2,3),"wall")])
        levels=ladder(mesh)
        self.assertEqual(len(levels),3)
        self.assertTrue(all(m is None for m,_ in levels))
        self.assertTrue(all("omitted" in r["status"] for _,r in levels))
        self.assertEqual(len(mesh.faces),2)

    def test_motor_court_art_mesh(self):
        from chimster.production_motor_court import facade,MATERIALS
        from chimster.asset_forge import Session
        mesh=facade();s=Session(mesh)
        self.assertEqual(len(mesh.faces),564)
        self.assertEqual(set(s.groups()),set(MATERIALS))
        self.assertTrue(all(0<=v<=1 for uv in mesh.uv for v in uv))
        self.assertGreater(max(p[2] for p in mesh.vertices),3)

    def test_motor_court_modular_art_bundle(self):
        from chimster.production_motor_court_kit import run,room,door
        from chimster.asset_project import load
        from chimster.production_weather_detail import crack_mask
        from chimster.scene import Scene
        mask=crack_mask(128,12,.9)
        self.assertIsNotNone(mask.getbbox())
        self.assertEqual(mask.tobytes(),crack_mask(128,12,.9).tobytes())
        self.assertIsNone(crack_mask(128,12,0).getbbox())
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"motor-court"
            report=run(root,128)
            self.assertEqual(set(report["assets"]),{"room_shell","room_door","bed","nightstand","dresser","roadside_sign"})
            self.assertEqual(len(Scene.load(root/"assembly.json").instances),6)
            self.assertGreater(report["triangles"],1000)
            self.assertEqual(min(p[0] for p in door().vertices),0)
            for name,row in report["assets"].items():
                s=load(root/row["file"])
                self.assertEqual(len(s.mesh.faces),row["triangles"])
                for m in s.materials.values():
                    for f in ("diffuse","normal"):
                        if m[f]:self.assertTrue((root/m[f].replace(chr(92),"/")).is_file())
            self.assertIn("signface",load(root/"roadside_sign.casset").groups())
