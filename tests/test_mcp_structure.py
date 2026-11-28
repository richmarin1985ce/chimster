import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
from chimster.project import Project
from chimster.mcp_bridge import Bridge
from chimster.mcp_extended import native_session
from chimster.mcp_structure import sub
from chimster.native_parser import Node
from chimster.native_profiles import PROFILES
from chimster.native_serialization import serialize
from chimster.worldspace import Terrain
from chimster.fnv_world import build
from chimster.scene import Scene,Instance
from chimster.flora import Mesh

def fixture(profile):
    size=PROFILES[profile].record_header
    def rec(sig,body,form=0):
        header=struct.pack("<4sIIII",sig,len(body),0,form,0)+bytes(size-20)
        return Node(sig,header,body)
    head=rec(b"TES4",sub(b"HEDR",struct.pack("<fII",1.,2,0x801)))
    glob=rec(b"GLOB",sub(b"EDID",b"Original\0")+sub(b"FNAM",b"f")+sub(b"FLTV",struct.pack("<f",1.)),0x800)
    group=Node(b"GRUP",struct.pack("<4sI4siI",b"GRUP",size,b"GLOB",0,0)+bytes(size-20),b"",(glob,))
    return serialize(profile,(head,group))

class StructureTests(unittest.TestCase):
    def test_synthetic_profiles(self):
        for game,profile in (("oblivion","oblivion"),("fallout3","fallout3"),("newvegas","new-vegas"),("skyrim","skyrim"),("skyrimse","skyrim-se"),("fallout4","fallout4")):
            with self.subTest(game=game),tempfile.TemporaryDirectory() as d:
                root=Path(d);p=Project.create(root/"project","Demo",game)
                src=root/"Example.esp";src.write_bytes(fixture(profile))
                p.add("plugin","plugin",src,0)
                b=Bridge(p,allow_edit=True,allow_native=True)
                self.addCleanup(b.jobs.close)
                m,a,s,_=native_session(p,"plugin")
                ident=s.identity_token(next(iter(s.rows)))
                args=dict(id="plugin",identity=ident,operation="duplicate-global",revision=1,sha256=a["sha256"],new_edid="Copy")
                readonly=Bridge(p)
                self.addCleanup(readonly.jobs.close)
                self.assertIsNone(readonly.structure.preview(**args)["proposal_token"])
                q=b.structure.preview(**args)
                self.assertEqual(p.read()["revision"],1)
                b.structure.apply(q["proposal_token"])
                _,a,s,_=native_session(p,"plugin")
                self.assertEqual(len(s.rows),2)
                duplicate=q["summary"]["new_identity"]
                self.assertEqual(dict(s.rows[s.resolve_identity(duplicate)]["parts"])[b"EDID"],b"Copy\0")
                q=b.structure.preview(id="plugin",identity=duplicate,operation="set-global",revision=2,sha256=a["sha256"],value="3.5")
                b.structure.apply(q["proposal_token"])
                _,_,s,_=native_session(p,"plugin")
                self.assertEqual(struct.unpack("<f",dict(s.rows[s.resolve_identity(duplicate)]["parts"])[b"FLTV"])[0],3.5)
                b.creation.recover("undo",3)
                b.creation.recover("undo",4)
                self.assertEqual(p.object("plugin").read_bytes(),src.read_bytes())

    def test_static_rotation_and_scale(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=Project.create(root/"project","Demo","newvegas")
            t=Terrain(tuple(tuple(0. for _ in range(65)) for _ in range(65)))
            src=root/"World.esp"
            build(t,src,origin=(0,0),content={"statics":[{"id":"Tree","model":"meshes/tree.nif","bounds":[0,0,0,1,1,1]}],
                 "placements":[{"id":"TreeA","base":"Tree","x_m":0,"y_m":0,"z_m":0}]})
            p.add("world","plugin",src,0)
            b=Bridge(p,allow_edit=True,allow_native=True)
            self.addCleanup(b.jobs.close)
            _,a,s,_=native_session(p,"world")
            ref=next(path for path in s.rows if s.node(path).signature==b"REFR")
            ident=s.identity_token(ref)
            before=dict(s.rows[ref]["parts"])
            args=dict(id="world",identity=ident,revision=1,sha256=a["sha256"])
            for rotation in (dict(rx=0,ry=0),dict(rx=361,ry=0,rz=0)):
                with self.assertRaises(ValueError):
                    b.structure.preview(**args,operation="rotate-reference",**rotation)
            for scale in ("nan","inf","0","2.1"):
                with self.assertRaises(ValueError):
                    b.structure.preview(**args,operation="scale-reference",value=scale)
            self.assertEqual(p.read()["revision"],1)
            q=b.structure.preview(**args,operation="rotate-reference",rx=0,ry=0,rz=90)
            self.assertAlmostEqual(q["summary"]["after_radians"][2],1.5707963268,places=6)
            b.structure.apply(q["proposal_token"])
            _,a,s,_=native_session(p,"world")
            self.assertEqual(s.resolve_identity(ident),ref)
            rotated=dict(s.rows[ref]["parts"])
            self.assertEqual(rotated[b"DATA"][:12],before[b"DATA"][:12])
            self.assertEqual({k:v for k,v in rotated.items() if k!=b"DATA"},
                             {k:v for k,v in before.items() if k!=b"DATA"})
            for revision,scale in ((2,"1.5"),(3,"0.75")):
                q=b.structure.preview(id="world",identity=ident,revision=revision,
                                      sha256=a["sha256"],operation="scale-reference",value=scale)
                b.structure.apply(q["proposal_token"])
                _,a,s,_=native_session(p,"world")
                self.assertEqual(s.resolve_identity(ident),ref)
                fields=dict(s.rows[ref]["parts"])
                self.assertEqual(struct.unpack("<f",fields[b"XSCL"])[0],float(scale))
                self.assertEqual({k:v for k,v in fields.items() if k!=b"XSCL"},
                                 {k:v for k,v in rotated.items() if k!=b"XSCL"})
            for revision in (4,5,6):
                b.creation.recover("undo",revision)
            self.assertEqual(p.object("world").read_bytes(),src.read_bytes())

    def test_same_cell_movement(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=Project.create(root/"project","Demo","newvegas")
            t=Terrain(tuple(tuple(0. for _ in range(65)) for _ in range(65)))
            src=root/"World.esp"
            build(t,src,origin=(0,0),content={"statics":[{"id":"Tree","model":"meshes/tree.nif","bounds":[0,0,0,1,1,1]}],
                 "placements":[{"id":"TreeA","base":"Tree","x_m":0,"y_m":0,"z_m":0}]})
            p.add("world","plugin",src,0)
            b=Bridge(p,allow_edit=True,allow_native=True)
            self.addCleanup(b.jobs.close)
            _,a,s,_=native_session(p,"world")
            ref=next(path for path in s.rows if s.node(path).signature==b"REFR")
            ident=s.identity_token(ref)
            old=s.node(ref)
            args=dict(id="world",identity=ident,operation="move-reference",revision=1,
                      sha256=a["sha256"],x=120,y=240,z=10)
            with self.assertRaises(ValueError):b.structure.preview(**{**args,"x":4100})
            with self.assertRaises(ValueError):b.structure.preview(**{**args,"destination":ident})
            readonly=Bridge(p)
            self.addCleanup(readonly.jobs.close)
            self.assertIsNone(readonly.structure.preview(**args)["proposal_token"])
            q=b.structure.preview(**args)
            self.assertEqual(p.read()["revision"],1)
            self.assertEqual(q["summary"]["source_cell"],q["summary"]["destination_cell"])
            self.assertEqual(q["summary"]["after"],[120,240,10])
            b.structure.apply(q["proposal_token"])
            _,_,after,_=native_session(p,"world")
            self.assertEqual(after.resolve_identity(ident),ref)
            self.assertEqual(after.node(ref).header[8:],old.header[8:])
            before_fields=dict(s.rows[ref]["parts"])
            after_fields=dict(after.rows[ref]["parts"])
            self.assertEqual({k:v for k,v in before_fields.items() if k!=b"DATA"},
                             {k:v for k,v in after_fields.items() if k!=b"DATA"})
            self.assertEqual(before_fields[b"DATA"][12:],after_fields[b"DATA"][12:])
            self.assertEqual(struct.unpack("<3f",after_fields[b"DATA"][:12]),(120.,240.,10.))
            b.creation.recover("undo",2)
            self.assertEqual(p.object("world").read_bytes(),src.read_bytes())

    def test_static_duplication(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=Project.create(root/"project","Demo","newvegas")
            t=Terrain(tuple(tuple(0. for _ in range(65)) for _ in range(65)))
            src=root/"World.esp"
            build(t,src,origin=(0,0),content={"statics":[{"id":"Tree","model":"meshes/tree.nif","bounds":[0,0,0,1,1,1]}],
                 "placements":[{"id":"TreeA","base":"Tree","x_m":0,"y_m":0,"z_m":0}]})
            p.add("world","plugin",src,0)
            b=Bridge(p,allow_edit=True,allow_native=True)
            self.addCleanup(b.jobs.close)
            _,a,s,_=native_session(p,"world")
            ref=next(path for path in s.rows if s.node(path).signature==b"REFR")
            ident=s.identity_token(ref)
            source=s.node(ref)
            dest=next(path for path,row in s.rows.items() if s.node(path).signature==b"CELL" and any(k==b"XCLC" and struct.unpack_from("<ii",v)==(1,0) for k,v in row["parts"]))
            destination=s.identity_token(dest)
            args=dict(id="world",identity=ident,operation="duplicate-reference",revision=1,
                      sha256=a["sha256"],x=120,y=240,z=10)
            with self.assertRaises(ValueError):b.structure.preview(**{**args,"x":4100})
            with self.assertRaises(ValueError):b.structure.preview(**{**args,"x":None})
            readonly=Bridge(p)
            self.addCleanup(readonly.jobs.close)
            self.assertIsNone(readonly.structure.preview(**args)["proposal_token"])
            from chimster.native_parser import subrecords
            initial_header=dict(subrecords(s.profile,s.nodes[0]))[b"HEDR"]
            q=b.structure.preview(**args)
            self.assertEqual(p.read()["revision"],1)
            first=q["summary"]["new_identity"]
            self.assertNotEqual(first,ident)
            b.structure.apply(q["proposal_token"])
            _,a,s1,_=native_session(p,"world")
            self.assertEqual(len(s1.rows),len(s.rows)+1)
            self.assertEqual(s1.node(s1.resolve_identity(ident)).payload,source.payload)
            first_path=s1.resolve_identity(first)
            self.assertEqual(first_path[:-1],ref[:-1])
            first_fields=dict(s1.rows[first_path]["parts"])
            before_fields=dict(s.rows[ref]["parts"])
            self.assertEqual(first_fields[b"DATA"][12:],before_fields[b"DATA"][12:])
            self.assertEqual({k:v for k,v in first_fields.items() if k!=b"DATA"},
                             {k:v for k,v in before_fields.items() if k!=b"DATA"})
            q=b.structure.preview(**{**args,"revision":2,"sha256":a["sha256"],"destination":destination,"x":4100})
            second=q["summary"]["new_identity"]
            self.assertNotIn(second,(first,ident))
            b.structure.apply(q["proposal_token"])
            _,_,s2,_=native_session(p,"world")
            self.assertEqual(len(s2.rows),len(s.rows)+2)
            second_path=s2.resolve_identity(second)
            self.assertEqual(s2.node(second_path[:-1]).header[8:12],s.node(dest).header[12:16])
            final_header=dict(subrecords(s2.profile,s2.nodes[0]))[b"HEDR"]
            self.assertEqual(struct.unpack("<fII",final_header)[1],struct.unpack("<fII",initial_header)[1]+2)
            self.assertGreater(struct.unpack("<fII",final_header)[2],struct.unpack("<fII",initial_header)[2])
            b.creation.recover("undo",3)
            b.creation.recover("undo",4)
            self.assertEqual(p.object("world").read_bytes(),src.read_bytes())

    def test_exterior_relocation(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=Project.create(root/"project","Demo","newvegas")
            t=Terrain(tuple(tuple(0. for _ in range(65)) for _ in range(65)))
            src=root/"World.esp"
            build(t,src,origin=(0,0),content={"statics":[{"id":"Tree","model":"meshes/tree.nif","bounds":[0,0,0,1,1,1]}],
                 "placements":[{"id":"TreeA","base":"Tree","x_m":0,"y_m":0,"z_m":0}]})
            p.add("world","plugin",src,0)
            b=Bridge(p,allow_edit=True,allow_native=True)
            self.addCleanup(b.jobs.close)
            _,a,s,_=native_session(p,"world")
            ref=next(path for path in s.rows if s.node(path).signature==b"REFR")
            dest=next(path for path,row in s.rows.items() if s.node(path).signature==b"CELL" and any(k==b"XCLC" and struct.unpack_from("<ii",v)==(1,0) for k,v in row["parts"]))
            args=dict(id="world",identity=s.identity_token(ref),operation="relocate-reference",revision=1,
                      sha256=a["sha256"],destination=s.identity_token(dest),x=4100,y=10,z=0)
            with self.assertRaises(ValueError):b.structure.preview(**{**args,"x":10})
            q=b.structure.preview(**args)
            self.assertEqual(q["summary"]["after"],[4100,10,0])
            b.structure.apply(q["proposal_token"])
            _,_,after,_=native_session(p,"world")
            self.assertEqual(len(after.rows),len(s.rows))
            self.assertEqual(after.node(after.resolve_identity(args["identity"])[:-1]).header[8:12],s.node(dest).header[12:16])
            b.creation.recover("undo",2)
            self.assertEqual(p.object("world").read_bytes(),src.read_bytes())

    def test_scene_render_adapter(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=Project.create(root/"project","Demo","newvegas")
            mesh=Mesh([(0,0,0),(1,0,0),(0,0,1)],[(0,0),(1,0),(0,1)],[((0,1,2),"default")])
            src=root/"scene.json";Scene({"mesh":mesh},[Instance("one","mesh"),Instance("two","mesh",x=2)]).save(src)
            p.add("scene","scene",src,0)
            b=Bridge(p,allow_create=True)
            self.addCleanup(b.jobs.close)
            with patch("chimster.gpu_viewport.Renderer") as renderer:
                instance=renderer.return_value
                instance.render.return_value=(bytes(960*540*4),{"objects":2})
                q=b.production.preview("scene-render","scene","screenshot",1)
                self.assertEqual(q["summary"]["instances"],2)
                self.assertEqual(q["summary"]["triangles"],2)
                instance.close.assert_called_once()
            b.production.apply(q["proposal_token"])
            self.assertTrue(p.object("screenshot").read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

if __name__=="__main__":
    unittest.main()
