"""Regression fixtures for sketch-derived curved geometry."""
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from PIL import Image,ImageDraw
from chimster.reference_curve import silhouette,profile,loft,smooth_sample

class CurveTests(unittest.TestCase):
    def test_closed_outline_and_symmetry(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"vase.bmp";im=Image.new("RGB",(128,160),"white")
            d=ImageDraw.Draw(im);d.polygon([(44,16),(83,16),(83,50),(108,90),(108,125),(83,144),(44,144),(19,125),(19,90),(44,50)],outline="black",width=2)
            im.save(p);mask=silhouette(p)
            self.assertEqual(mask.getpixel((63,90)),255)
            self.assertEqual(mask.getpixel((5,5)),0)
            _,info=profile(mask);self.assertGreater(info["bilateral_symmetry_iou"],.9)
            mesh,r=loft(mask,height=2.,depth_ratio=.7,rings=48,sides=32)
            self.assertEqual(r["geometry_audit"]["boundary_edges"],0)
            self.assertEqual(r["geometry_audit"]["nonmanifold_edges"],0)
            self.assertEqual(r["geometry_audit"]["degenerate_triangles"],0)
            self.assertAlmostEqual(r["depth"],r["width"]*.7)
            self.assertEqual(r["provenance"]["cross_sections"],"inferred elliptical geometry")
            self.assertEqual(len(mesh.faces),2*48*32+2*32)
            self.assertEqual(min(p[2] for p in mesh.vertices),0)
            self.assertEqual(max(p[2] for p in mesh.vertices),2)

    def test_two_view_elliptical_loft(self):
        front=Image.new("L",(128,128));side=Image.new("L",(128,128))
        ImageDraw.Draw(front).ellipse((20,10,107,117),fill=255)
        ImageDraw.Draw(side).ellipse((42,10,85,117),fill=255)
        _,r=loft(front,side=side)
        self.assertAlmostEqual(r["depth"]/r["width"],.5)
        self.assertEqual(r["provenance"]["side_profile"],"observed silhouette")
        self.assertEqual(r["geometry_audit"]["boundary_edges"],0)

    def test_reject_open_or_multispan(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"open.png";im=Image.new("RGB",(64,64),"white")
            ImageDraw.Draw(im).line([(10,10),(10,50),(50,50)],fill="black",width=2);im.save(p)
            with self.assertRaises(ValueError):silhouette(p)
        m=Image.new("L",(64,64));d=ImageDraw.Draw(m)
        d.rectangle((10,10,20,50),fill=255);d.rectangle((30,10,40,50),fill=255)
        with self.assertRaises(ValueError):profile(m)

    def test_smooth_samples_bounded(self):
        vals=[.1,.5,.2,.8]
        for i in range(3):
            for j in range(11):
                self.assertTrue(min(vals[i:i+2])-1e-9<=smooth_sample(vals,(i+j/10)/3)<=max(vals[i:i+2])+1e-9)

    def test_automatic_profile_bundle(self):
        from chimster.reference_curve import analyze,build
        from chimster.asset_project import load
        with TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/"urn.png"
            im=Image.new("RGBA",(96,128),(0,0,0,0))
            ImageDraw.Draw(im).ellipse((15,12,80,115),fill=(160,130,100,255))
            im.save(p)
            _,info=analyze(p)
            self.assertTrue(info["profile_supported"])
            self.assertGreater(info["bilateral_symmetry_iou"],.9)
            session,r=build(p,root/"out",rings=32,sides=24)
            self.assertEqual(len(session.mesh.faces),len(load(root/"out"/"curved_asset.casset").mesh.faces))
            self.assertTrue((root/"out"/"front-mask.png").is_file())
            self.assertTrue((root/"out"/"curved_asset.obj").is_file())
            self.assertTrue(r["review_required"])
            self.assertEqual(r["provenance"]["side_profile"],"inferred depth ratio")
            with self.assertRaises(FileExistsError):build(p,root/"out")

    def test_auto_preserves_enclosed_openings(self):
        with TemporaryDirectory() as tmp:
            for transparent in (True,False):
                p=Path(tmp)/("alpha.png" if transparent else "ink.png")
                im=Image.new("RGBA" if transparent else "RGB",(100,100),
                             (0,0,0,0) if transparent else "white")
                d=ImageDraw.Draw(im)
                d.rectangle((10,10,89,89),fill="black")
                d.rectangle((35,35,64,64),fill=(0,0,0,0) if transparent else "white")
                im.save(p)
                mask=silhouette(p,"auto")
                self.assertEqual(mask.getpixel((50,50)),0)
                self.assertEqual(mask.getpixel((20,20)),255)
                with self.assertRaises(ValueError):profile(mask)
                self.assertEqual(silhouette(p,"outline").getpixel((50,50)),255)

    def test_opening_extrusion_bundle(self):
        from chimster.reference_curve import build
        with TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/"frame.png"
            im=Image.new("RGBA",(100,100),(0,0,0,0))
            d=ImageDraw.Draw(im)
            d.rectangle((10,10,89,89),fill="black")
            d.rectangle((35,35,64,64),fill=(0,0,0,0))
            im.save(p)
            session,r=build(p,root/"out",height=2.,depth_ratio=.2)
            self.assertEqual(r["method"],"silhouette extrusion")
            self.assertAlmostEqual(r["depth"],.4)
            for key in ("boundary_edges","nonmanifold_edges","degenerate_triangles","duplicate_triangles"):
                self.assertEqual(r["geometry_audit"][key],0)
            self.assertEqual(r["occupied_cells"],5500)
            for ids,group in session.mesh.faces:
                if group in ("front","back"):
                    points=[session.mesh.vertices[i] for i in ids]
                    x=sum(v[0] for v in points)/3
                    z=sum(v[2] for v in points)/3
                    self.assertFalse(abs(x)<.375 and .625<z<1.375)
            self.assertTrue((root/"out"/"curved_asset.obj").is_file())

    def test_backend_selection(self):
        from chimster.reference_curve import select_backend
        rect=Image.new("L",(64,64));oval=rect.copy();frame=rect.copy()
        ImageDraw.Draw(rect).rectangle((8,8,55,55),fill=255)
        ImageDraw.Draw(oval).ellipse((8,8,55,55),fill=255)
        d=ImageDraw.Draw(frame);d.rectangle((8,8,55,55),fill=255);d.rectangle((20,20,43,43),fill=0)
        self.assertEqual(select_backend(rect)["backend"],"extrusion")
        self.assertEqual(select_backend(oval)["backend"],"loft")
        self.assertEqual(select_backend(frame)["backend"],"extrusion")
        self.assertEqual(select_backend(rect,rect)["backend"],"hull")
        self.assertEqual(select_backend(oval,oval)["backend"],"loft")
        self.assertEqual(select_backend(oval,requested="extrusion")["backend"],"extrusion")
        with self.assertRaises(ValueError):select_backend(frame,requested="loft")
        with self.assertRaises(ValueError):select_backend(rect,oval,requested="extrusion")

    def test_paired_hull_opening(self):
        from chimster.reference_curve import visual_hull,select_backend
        front=Image.new("L",(48,48));side=front.copy()
        d=ImageDraw.Draw(front);d.rectangle((8,8,39,39),fill=255)
        d.rectangle((16,16,31,31),fill=0)
        ImageDraw.Draw(side).rectangle((16,8,31,39),fill=255)
        self.assertEqual(select_backend(front,side)["backend"],"hull")
        mesh,r=visual_hull(front,side,height=2.,resolution=16)
        self.assertEqual(r["sample_grid"],[16,8,16])
        self.assertEqual(r["occupied_cells"],1536)
        self.assertAlmostEqual(r["depth"],1.)
        for key in ("boundary_edges","nonmanifold_edges","duplicate_triangles","degenerate_triangles"):
            self.assertEqual(r["geometry_audit"][key],0)
        for ids,group in mesh.faces:
            if group in ("front","back"):
                pts=[mesh.vertices[i] for i in ids]
                x=sum(p[0] for p in pts)/3;z=sum(p[2] for p in pts)/3
                self.assertFalse(abs(x)<.5 and .5<z<1.5)
        with self.assertRaises(ValueError):select_backend(front,requested="hull")

    def test_three_view_hull_plan_opening(self):
        from chimster.reference_curve import visual_hull,select_backend
        front=Image.new("L",(16,16),255)
        side=front.copy()
        top=front.copy()
        ImageDraw.Draw(top).rectangle((4,4,11,11),fill=0)
        self.assertEqual(select_backend(front,side,top=top)["backend"],"hull")
        _,report=visual_hull(front,side,resolution=16,top=top)
        self.assertEqual(report["occupied_cells"],16*(256-64))
        self.assertEqual(report["geometry_audit"]["boundary_edges"],0)
        self.assertEqual(report["provenance"]["top_profile"],"observed silhouette")
        with self.assertRaises(ValueError):
            select_backend(front,side,"loft",top=top)
        with self.assertRaises(ValueError):
            select_backend(front,top=top)
        incompatible=front.copy()
        ImageDraw.Draw(incompatible).rectangle((4,0,11,15),fill=0)
        with self.assertRaises(ValueError):
            visual_hull(incompatible,side,resolution=16,top=top)
