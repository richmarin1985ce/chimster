import unittest
from PIL import Image, ImageDraw
from chimster.reference_alignment import register
from chimster.reference_quality import audit
from chimster.reference_forge import VIEWS, reconstruct
from chimster.flora import Mesh

def ref(box, color):
    mask=Image.new("L",(40,40),0)
    ImageDraw.Draw(mask).rectangle(box,fill=255)
    rgb=Image.new("RGB",mask.size,(128,128,128))
    rgb.paste(color,(0,0,40,40),mask)
    return rgb,mask

class ReferenceAlignmentTests(unittest.TestCase):
    def test_shared_axis_and_color(self):
        refs={"front":ref((10,10,29,29),(255,0,0)),
              "right":ref((10,14,29,33),(0,255,0)),
              "top":ref((14,10,33,29),(0,0,255))}
        aligned,report=register(refs,VIEWS)
        self.assertEqual(report["views"]["front"]["pixel_shift"],[2,2])
        self.assertEqual(report["views"]["right"]["pixel_shift"],[0,-2])
        self.assertEqual(report["views"]["top"]["pixel_shift"],[-2,0])
        self.assertEqual(aligned["right"][0].getpixel((20,12)),(0,255,0))
        self.assertEqual(refs["right"][1].getbbox(),(10,14,30,34))
        self.assertEqual(aligned["front"][1].getbbox(),(12,12,32,32))
        _,r=reconstruct(aligned,(1,1,1),20)
        self.assertEqual(set(r["silhouette_iou"].values()),{1.0})
        self.assertFalse(report["scale_or_rotation_changed"])

    def test_reject_clipping_and_scale_disagreement(self):
        with self.assertRaises(ValueError):
            register({"front":ref((0,10,29,29),(255,0,0))},VIEWS)
        with self.assertRaises(ValueError):
            register({"front":ref((10,10,29,29),(255,0,0)),
                      "right":ref((10,16,29,23),(0,255,0))},VIEWS)

    def test_geometric_audit_across_seams(self):
        refs={v:ref((10,10,29,29),(255,0,0)) for v in ("front","right","top")}
        mesh,_=reconstruct(refs,(1,1,1),8)
        r=audit(mesh)
        self.assertEqual(r["unique_positions"],8)
        self.assertGreater(r["seam_or_duplicate_vertices"],0)
        self.assertEqual(r["boundary_edges"],0)
        self.assertEqual(r["nonmanifold_edges"],0)
        self.assertEqual(r["position_connected_components"],1)
        self.assertEqual(r["degenerate_triangles"],0)
        self.assertEqual(r["duplicate_triangles"],0)
        mesh.faces.append(mesh.faces[0])
        self.assertEqual(audit(mesh)["duplicate_triangles"],1)
        self.assertGreater(audit(mesh)["nonmanifold_edges"],0)
