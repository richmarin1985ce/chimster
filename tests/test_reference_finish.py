import unittest
from PIL import Image
from chimster.flora import Mesh
from chimster.reference_seams import blend
from chimster.reference_sockets import propose, translation
from chimster.reference_forge import reconstruct

class ReferenceFinishTests(unittest.TestCase):
    def test_seam_color_and_protected_background(self):
        # Adjacent triangles with duplicated seam vertices and independent UVs.
        m=Mesh([(0,0,0),(1,0,0),(0,1,0),(1,0,0),(0,0,0),(0,0,1)],
               [(.2,.5),(.8,.5),(.2,.8),(.8,.5),(.2,.5),(.2,.8)],
               [((0,1,2),"red"),((3,4,5),"blue")])
        images={"red":Image.new("RGB",(32,32),(200,0,0)),
                "blue":Image.new("RGB",(32,32),(0,0,200))}
        masks={g:Image.new("L",(32,32),255) for g in images}
        for mask in masks.values():mask.putpixel((16,16),0)
        out,r=blend(m,images,masks,2,1)
        self.assertEqual(r["matched_edges"],1)
        self.assertGreater(r["samples"],0)
        self.assertLess(r["mean_rgb_difference_after"],r["mean_rgb_difference_before"])
        self.assertEqual(out["red"].getpixel((16,16)),(200,0,0))
        self.assertEqual(out["red"].getpixel((0,0)),(200,0,0))
        self.assertEqual(images["red"].getpixel((8,16)),(200,0,0))
        other,_=blend(m,images,masks,2,1)
        self.assertEqual(out["blue"].tobytes(),other["blue"].tobytes())
        with self.assertRaises(ValueError):blend(m,images,masks,0)

    def test_box_sockets_and_alignment(self):
        mask=Image.new("L",(8,8),0)
        mask.paste(255,(2,2,6,6))
        refs={v:(Image.new("RGB",(8,8)),mask) for v in ("front","right","top")}
        m,_=reconstruct(refs,(2,2,2),8)
        sockets={s["id"]:s for s in propose(m)}
        self.assertEqual(set(sockets),{"x_min","x_max","y_min","y_max","z_min","z_max"})
        self.assertTrue(all(s["review_required"] and s["projected_coverage"]==1 for s in sockets.values()))
        self.assertEqual(translation(sockets["x_max"],sockets["x_min"])["translation"],[1.,0.,0.])
        with self.assertRaises(ValueError):translation(sockets["x_max"],sockets["y_min"])
        with self.assertRaises(ValueError):translation(sockets["x_max"],dict(sockets["x_min"],face_span=[.1,1]))
