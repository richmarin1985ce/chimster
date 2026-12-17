import json, math, struct, unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
from chimster.asset_forge import Session
from chimster.asset_project import save,load
from chimster.asset_rig import Rig
from chimster.asset_concept import decode
from chimster.asset_legion import NAMES,POSE,sample,build_all
from chimster.flora import Mesh
from chimster.scene import Scene,Instance,Camera,frame

def read_glb(path):
    raw=path.read_bytes()
    assert struct.unpack_from("<4sII",raw)==(b"glTF",2,len(raw))
    size,kind=struct.unpack_from("<I4s",raw,12)
    assert kind==b"JSON"
    doc=json.loads(raw[20:20+size])
    n,kind=struct.unpack_from("<I4s",raw,20+size)
    blob=raw[28+size:]
    assert kind==b"BIN\0" and n==len(blob)==doc["buffers"][0]["byteLength"]
    def accessor(idx):
        a=doc["accessors"][idx];v=doc["bufferViews"][a["bufferView"]]
        assert v["byteOffset"]%4==0 and v["byteOffset"]+v["byteLength"]<=len(blob)
        c={5123:"H",5125:"I",5126:"f"}[a["componentType"]]
        k={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4,"MAT4":16}[a["type"]]
        return list(struct.iter_unpack("<"+c*k,blob[v["byteOffset"]:v["byteOffset"]+v["byteLength"]]))
    return doc,accessor

class AssetRigTests(unittest.TestCase):
    def test_original_models(self):
        for name in NAMES:
            s=sample(name,True)
            self.assertGreater(len(s.mesh.faces),100)
            self.assertEqual(len(s.mesh.colors),len(s.mesh.vertices))
            self.assertEqual(set(s.materials),set(s.groups()))
            self.assertTrue(frame(Scene({"m":s.mesh},[Instance("i","m")]),Camera(),128,128))
            if s.rig:
                self.assertEqual(len(s.rig.bones),16)
                self.assertTrue(any(len(row)>1 for row in s.rig.weights))
                self.assertTrue(all(abs(sum(v for _,v in row)-1)<1e-9 for row in s.rig.weights))
                for a,b in zip(s.mesh.vertices,s.posed().vertices):
                    self.assertLess(math.dist(a,b),1e-10)
                self.assertGreater(sum(math.dist(a,b)>1e-6 for a,b in zip(s.mesh.vertices,s.posed(POSE).vertices)),100)
                self.assertEqual(s.mesh.faces,s.posed(POSE).faces)
    def test_rigid_attachment(self):
        for name in NAMES[2:]:
            s=sample(name,True);m=s.posed(POSE)
            idx=next(i for i,b in enumerate(s.rig.bones) if b.name=="hand_R")
            ids=[i for i,w in enumerate(s.rig.weights) if w==((idx,1.),)]
            self.assertGreater(len(ids),100)
            self.assertGreater(math.dist(s.mesh.vertices[ids[-1]],m.vertices[ids[-1]]),.01)
            a=ids[-1]
            for b in ids[::13]:
                self.assertAlmostEqual(math.dist(s.mesh.vertices[a],s.mesh.vertices[b]),math.dist(m.vertices[a],m.vertices[b]))
    def test_malformed_binding(self):
        s=sample(NAMES[2]);data=s.rig.data();n=len(s.mesh.vertices)
        for key,value in [("parent",2),("name","root"),("pivot",[0,float("nan"),0])]:
            invalid=deepcopy(data);invalid["bones"][1][key]=value
            with self.assertRaises(ValueError):Rig.from_data(invalid,n)
        for row in [[],[[127,1]],[[0,.2]],[[0,.5],[0,.5]],[[True,1]],[[0,float("inf")]]]:
            invalid=deepcopy(data);invalid["weights"][0]=row
            with self.assertRaises(ValueError):Rig.from_data(invalid,n)
    def test_safe_editing_and_native_gate(self):
        s=sample(NAMES[2]);before=deepcopy(s.mesh)
        for op in (lambda:s.transform(2),lambda:s.split_edge(0),lambda:s.delete_faces([0]),
                   lambda:s.move_selection("vertex",[0],(1,0,0)),lambda:s.export_nif("never.nif","newvegas",1),
                   lambda:s.export_obj("never.obj")):
            with self.assertRaises(ValueError):op()
            self.assertEqual(s.mesh,before)
        s.bind(s.groups()[0],"textures/test.dds");s.undo();self.assertEqual(s.mesh,before)
        with self.assertRaises(ValueError):s.posed({"bad_joint":5})
    def test_project_and_concept_integrity(self):
        from PIL import Image
        with TemporaryDirectory() as d:
            p=Path(d);art=p/"concept.png"
            Image.new("RGB",(8,8),"red").save(art)
            s=sample(NAMES[2],True);s.attach_concept(art)
            dest=p/"rig.casset";save(s,dest);r=load(dest)
            self.assertEqual(r.mesh,s.mesh);self.assertEqual(r.rig,s.rig)
            self.assertEqual(r.materials,s.materials);self.assertEqual(decode(r.concept),art.read_bytes())
            bad=json.loads(dest.read_text());bad["concept"]["sha256"]="0"*64
            other=p/"bad.casset";other.write_text(json.dumps(bad))
            with self.assertRaises(ValueError):load(other)
            art.write_bytes(b"not image")
            with self.assertRaises(ValueError):s.attach_concept(art)
    def test_glb_accessors_and_skin(self):
        with TemporaryDirectory() as d:
            for name in NAMES:
                s=sample(name,True);p=Path(d)/(name+".glb")
                s.export_glb(p,POSE if s.rig else None)
                doc,acc=read_glb(p);total=0
                for prim in doc["meshes"][0]["primitives"]:
                    a=prim["attributes"];pos=acc(a["POSITION"]);uv=acc(a["TEXCOORD_0"])
                    self.assertEqual(len(pos),len(uv));self.assertEqual(len(pos),len(s.mesh.vertices))
                    self.assertLess(math.dist(pos[0],(s.mesh.vertices[0][0],s.mesh.vertices[0][2],-s.mesh.vertices[0][1])),1e-7)
                    self.assertEqual(len(acc(a["COLOR_0"])),len(pos))
                    idx=acc(prim["indices"]);self.assertTrue(all(0<=v[0]<len(pos) for v in idx));total+=len(idx)//3
                    if s.rig:
                        rows=acc(a["WEIGHTS_0"]);joints=acc(a["JOINTS_0"])
                        self.assertTrue(all(abs(sum(r)-1)<1e-6 for r in rows))
                        self.assertTrue(all(max(r)<16 for r in joints))
                        self.assertEqual(len(rows),len(pos))
                    else:self.assertNotIn("JOINTS_0",a)
                self.assertEqual(total,len(s.mesh.faces))
                if s.rig:
                    skin=doc["skins"][0];self.assertEqual(len(acc(skin["inverseBindMatrices"])),16)
                    anim=doc["animations"][0];self.assertTrue(anim["channels"])
                    for track in anim["samplers"]:
                        self.assertEqual(acc(track["input"]),[(0.,),(1.,),(2.,)])
                        self.assertTrue(all(abs(sum(x*x for x in row)-1)<1e-6 for row in acc(track["output"])))
                else:self.assertNotIn("skins",doc)
                with self.assertRaises(FileExistsError):s.export_glb(p)
    def test_batch_writes_original_texture_and_project_pack(self):
        from PIL import Image
        with TemporaryDirectory() as d:
            root=Path(d);art=root/"a.jpg";Image.new("RGB",(16,16),"red").save(art)
            output=root/"out";build_all(output,art)
            self.assertEqual(len(list(output.glob("*.casset"))),4)
            self.assertEqual(len(list(output.glob("*.glb"))),4)
            for p in output.glob("*.casset"):
                s=load(p)
                for bind in s.materials.values():
                    texture=output/bind["diffuse"].replace("\\","/")
                    with Image.open(texture) as img:self.assertEqual(img.size,(16,16))
