"""Public synthetic surface fixtures, no game or private data required."""
import unittest
from collections import Counter
from PIL import Image, ImageDraw
from chimster.reference_forge import reconstruct
from chimster.flora import cross

class ReferenceSurfaceTests(unittest.TestCase):
    def test_interpolated_closed_surface_and_winding(self):
        im=Image.new("L",(32,32),0)
        ImageDraw.Draw(im).rectangle((8,8,23,23),fill=255)
        refs={v:(im.convert("RGB"),im) for v in ("front","right","top")}
        block,b=reconstruct(refs,(8,8,8),8)
        mesh,r=reconstruct(refs,(8,8,8),8,"interpolated")
        self.assertEqual(b["occupied_voxels"],r["occupied_voxels"])
        self.assertEqual(r["surface"],"interpolated")
        self.assertEqual(b["triangles"],12)
        self.assertGreater(r["triangles"],12)
        edges=Counter();oblique=False
        for t,group in mesh.faces:
            a,b,c=[mesh.vertices[i] for i in t]
            n=cross(tuple(b[k]-a[k] for k in range(3)),tuple(c[k]-a[k] for k in range(3)))
            self.assertGreater(sum(n[k]*(a[k]-4) for k in range(3)),0)
            oblique |= sum(abs(v)>1e-9 for v in n)>1
            for p,q in ((a,b),(b,c),(c,a)):
                edges[tuple(sorted((p,q)))]+=1
            for i in t:self.assertTrue(all(0<=v<=1 for v in mesh.uv[i]))
        self.assertTrue(oblique)
        self.assertEqual(set(edges.values()),{2})
        with self.assertRaises(ValueError):reconstruct(refs,(8,8,8),8,"unknown")

    def test_sphere_like_hull_reproducible(self):
        im=Image.new("L",(64,64),0)
        ImageDraw.Draw(im).ellipse((8,8,55,55),fill=255)
        refs={v:(im.convert("RGB"),im) for v in ("front","right","top")}
        a,report=reconstruct(refs,(1,1,1),16,"interpolated")
        b,other=reconstruct(refs,(1,1,1),16,"interpolated")
        self.assertEqual(a.vertices,b.vertices)
        self.assertEqual(a.faces,b.faces)
        self.assertEqual(report,other)
        self.assertLess(report["triangles"],60000)
        self.assertTrue(all(0<=v<=1 for p in a.vertices for v in p))
