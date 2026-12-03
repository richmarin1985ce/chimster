import unittest
from pathlib import Path
from unittest.mock import patch
from chimster.flagstaff_regional import load_recipe,tile_windows,world_position

class RegionalTests(unittest.TestCase):
    def setUp(self):
        self.r=load_recipe(Path(__file__).resolve().parents[1]/"examples/flagstaff/regional-recipe.json")
    def test_scale(self):
        r=self.r
        self.assertAlmostEqual(r["extent_m"]/20,64*4096/70)
        self.assertEqual(r["samples"],64*32+1)
        with patch("chimster.flagstaff_regional.source_origin",return_value=(100000,3000000)):
            self.assertEqual(world_position(r,100000,3000000),(-131072,-131072))
            half=r["extent_m"]/2
            for v in world_position(r,100000+half,3000000+half):
                self.assertAlmostEqual(v,0)
            for v in world_position(r,100000+r["extent_m"],3000000+r["extent_m"]):
                self.assertAlmostEqual(v,131072)
    def test_tile_seams(self):
        windows=list(tile_windows(64,16))
        self.assertEqual(len(windows),16)
        for x,y,ys,xs in windows:
            self.assertEqual(xs.stop-xs.start,513)
            self.assertEqual(ys.stop-ys.start,513)
        self.assertEqual(windows[0][3].stop-1,windows[1][3].start)
        self.assertEqual(windows[0][2].stop-1,windows[4][2].start)
        self.assertEqual(windows[-1][2].stop,2049)
        with self.assertRaises(ValueError):list(tile_windows(64,15))
