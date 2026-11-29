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
