import unittest, tempfile, math, struct, zlib
from pathlib import Path
from chimster.fallout66_terrain import REGION, CELL, STEP, region_of, local_cell
from chimster.native_plugins.worldspace.fnv_world import decode_height

class Fallout66TerrainTests(unittest.TestCase):
    def test_regions(self):
        for x in (-129,-65,-64,-1,0,63,64,129):
            for y in (-65,-1,0,31,64):
                rx,ry=region_of(x,y);lx,ly=local_cell(x,y)
                self.assertTrue(-32<=lx<=31 and -32<=ly<=31)
                self.assertEqual((rx*REGION+lx+32,ry*REGION+ly+32),(x,y))
        self.assertEqual(local_cell(-1,0),(31,-32))
        self.assertAlmostEqual(STEP*32,CELL)
    def test_native_land(self):
        try:import numpy as np
        except ImportError:self.skipTest("optional numpy")
        from chimster.fallout66_terrain import native_land
        from chimster.native_plugins.records.fnv_records import subs
        q=np.add.outer(np.arange(67,dtype=np.int32),np.arange(67,dtype=np.int32))
        a=dict(subs(native_land(q,0,0)));b=dict(subs(native_land(q,32,0)))
        h=decode_height(a[b'VHGT']);j=decode_height(b[b'VHGT'])
        self.assertEqual([r[-1] for r in h],[r[0] for r in j])
        self.assertEqual(a[b'VNML'][:3],b[b'VNML'][:3])
        self.assertEqual(len(a[b'VCLR']),3267)
    def test_plan(self):
        try:import pyproj
        except ImportError:self.skipTest("optional pyproj")
        from chimster.fallout66_terrain import plan
        t=pyproj.Transformer.from_crs(5070,4326,always_xy=True)
        a=t.transform(-CELL/2,10);b=t.transform(CELL/2,10)
        route={"features":[{"geometry":{"type":"LineString","coordinates":[a,b]}}]}
        regions,edges,_=plan(route,0)
        self.assertEqual(set(regions),{(-1,0),(0,0)})
        self.assertIn(((-1,0),(0,0)),edges)
    def test_patch_seam(self):
        try:
            import rasterio
            import numpy as np
        except ImportError:self.skipTest("optional geospatial stack")
        from chimster.fallout66_terrain import patch_grid,PATCH
        with tempfile.TemporaryDirectory() as d:
            p=str(Path(d)/"fixture.tif")
            with rasterio.open(p,"w",driver="GTiff",width=100,height=100,count=1,dtype="float32",
                               crs="EPSG:5070",transform=rasterio.transform.from_origin(-2000,30000,500,500)) as ds:
                ds.write(np.add.outer(np.arange(100),np.arange(100)).astype(np.float32),1)
            a=patch_grid(p,0,0);b=patch_grid(p,PATCH,0)
            np.testing.assert_array_equal(a[:,-3:],b[:,:3])
    def test_two_region_esm(self):
        try:
            import rasterio
            import numpy as np
        except ImportError:self.skipTest("optional geospatial stack")
        from chimster.fallout66_terrain import build_esm, verify_seams
        from chimster.world_validator import validate
        with tempfile.TemporaryDirectory() as d:
            p=str(Path(d)/"fixture.tif");out=Path(d)/"fixture.esm"
            with rasterio.open(p,"w",driver="GTiff",width=120,height=100,count=1,dtype="float32",
                               crs="EPSG:5070",transform=rasterio.transform.from_origin(-30000,30000,500,500)) as ds:
                ds.write(np.add.outer(np.arange(100),np.arange(120)).astype(np.float32),1)
            regions={(-1,0):[(-1,0)],(0,0):[(0,0)]}
            report=build_esm(regions,p,out)
            seams=verify_seams(out,{"plugin":report})
            self.assertEqual(seams["cross_region_edges"],1)
            self.assertEqual(seams["height_mismatch_count"],0)
            self.assertEqual(seams["normal_mismatch_count"],0)
            self.assertTrue(validate([out])["valid"])
