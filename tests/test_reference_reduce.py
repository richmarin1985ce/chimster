import unittest
from chimster.flora import Mesh
from chimster.reference_reduce import reduce_mesh
from chimster.reference_quality import audit

def grid(n=21, split=False):
    vertices=[(x/(n-1),y/(n-1),0.) for y in range(n) for x in range(n)]
    uv=[p[:2] for p in vertices]
    faces=[]
    for y in range(n-1):
        for x in range(n-1):
            a=y*n+x;b=a+1;c=a+n;d=c+1
            group="left" if not split or x<n//2 else "right"
            faces.extend([((a,b,d),group),((a,d,c),group)])
    return Mesh(vertices,uv,faces)

class ReferenceReductionTests(unittest.TestCase):
    def test_planar_patch_and_boundary(self):
        m=grid();original=list(m.vertices)
        out,r=reduce_mesh(m,.8,.04)
        self.assertLess(len(out.faces),len(m.faces))
        self.assertGreaterEqual(len(out.faces),r["target"])
        self.assertLessEqual(r["max_displacement_bound"],r["error_limit"])
        self.assertEqual(m.vertices,original)
        border={p for p in m.vertices if p[0] in (0,1) or p[1] in (0,1)}
        self.assertTrue(border<=set(out.vertices))
        before,after=audit(m),audit(out)
        self.assertEqual(before["boundary_edges"],after["boundary_edges"])
        self.assertEqual(after["nonmanifold_edges"],0)
        self.assertEqual(after["degenerate_triangles"],0)
        self.assertEqual(after["duplicate_triangles"],0)
        self.assertEqual(after["position_connected_components"],1)
        self.assertTrue(all(p[:2]==v for p,v in zip(out.vertices,out.uv)))
        other,report=reduce_mesh(m,.8,.04)
        self.assertEqual(out.faces,other.faces)
        self.assertEqual(out.vertices,other.vertices)
        self.assertEqual(r,report)

    def test_material_boundary_and_limits(self):
        m=grid(split=True)
        seam={p for p in m.vertices if p[0]==.5}
        out,r=reduce_mesh(m,.5,.04)
        self.assertTrue(seam<=set(out.vertices))
        self.assertEqual({g for _,g in out.faces},{"left","right"})
        tight,report=reduce_mesh(m,.5,.00001)
        self.assertEqual(len(tight.faces),len(m.faces))
        self.assertEqual(report["collapses"],0)
        for ratio in (0,2,float("nan"),True):
            with self.assertRaises(ValueError):reduce_mesh(m,ratio)
        m.faces.append(m.faces[0])
        same,report=reduce_mesh(m)
        self.assertIs(same,m)
        self.assertEqual(report["status"],"skipped defective input")

    def test_hard_edged_single_quad_unchanged(self):
        m=grid(2)
        out,r=reduce_mesh(m,.5,.04)
        self.assertEqual(out.faces,m.faces)
        self.assertEqual(out.vertices,m.vertices)
