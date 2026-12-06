import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
import json
from chimster.flagstaff_landscape import classify,choices,build

class LandscapeTests(unittest.TestCase):
    def test_lava_overrides_forest_and_barren_stays_barren(self):
        self.assertEqual(classify(1,1,0),("young_lava",0,.9))
        self.assertEqual(classify(1,2,0)[0],"young_lava")
        self.assertLess(classify(1,2,0)[1],classify(4,2,0)[1])
        self.assertTrue(all(choices(1,1,0,66,0,x)[1] is None for x in range(100)))
    def test_species_and_determinism(self):
        a=[choices(4,2,0,66,0,x) for x in range(100)]
        self.assertEqual(a,[choices(4,2,0,66,0,x) for x in range(100)])
        self.assertIn("ponderosa_pine",{p for _,p,_ in a})
        self.assertEqual(classify(1,8,0),("developed",0,0))
        with self.assertRaises(ValueError): classify(999,2,0)
    def test_raster_alignment_and_output(self):
        try:
            import rasterio
            from rasterio.transform import from_origin
            from rasterio.enums import ColorInterp
            import numpy as np
        except ImportError: self.skipTest("Optional geospatial dependencies")
        with TemporaryDirectory() as d:
            p=Path(d); tr=from_origin(430000,3900000,10,10)
            def write(name,arr,transform=tr):
                with rasterio.open(p/name,"w",driver="GTiff",height=3,width=3,
                    count=arr.shape[0],dtype=arr.dtype,crs="EPSG:32612",transform=transform) as ds:
                    ds.write(arr)
                    if arr.shape[0]==3:ds.colorinterp=(ColorInterp.red,ColorInterp.green,ColorInterp.blue)
            write("dem.tif",np.full((1,3,3),2200,dtype="float32"))
            write("geo.tif",np.ones((1,3,3),dtype="uint8"))
            write("cover.tif",np.ones((1,3,3),dtype="uint8"))
            write("rgb.tif",np.full((3,3,3),40,dtype="uint8"))
            args=[p/x for x in ("dem.tif","geo.tif","cover.tif","rgb.tif")]
            self.assertEqual(build(*args,p/"out"),{"young_lava":9})
            self.assertTrue((p/"out"/"orthophoto-reference.png").exists())
            placements=json.loads((p/"out"/"placements.json").read_text())
            self.assertTrue(all(x["kind"]=="rock" for x in placements))
            write("cover.tif",np.ones((1,3,3),dtype="uint8"),from_origin(430010,3900000,10,10))
            with self.assertRaises(ValueError):build(*args,p/"bad")
