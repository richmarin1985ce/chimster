"""Self-contained glTF 2.0 binary export for portable static and skinned assets."""
import json
import struct
from math import sqrt, radians, sin, cos
from pathlib import Path
from .flora import cross

def export(session,path,pose=None):
    from .asset_forge import checked
    m=checked(session.mesh);rig=session.rig
    if rig:rig.transforms(pose)
    elif pose:raise ValueError("Pose requires a rig")
    p=Path(path)
    if p.suffix.lower()!=".glb":raise ValueError("Expected .glb")
    # Z-up to glTF's Y-up with a right-handed rotation, preserving triangle winding.
    def axis(v):return v[0],v[2],-v[1]
    positions=[axis(v) for v in m.vertices]
    normals=[[0.,0.,0.] for _ in positions]
    for t,_ in m.faces:
        a,b,c=[positions[i] for i in t]
        n=cross(tuple(b[k]-a[k] for k in range(3)),tuple(c[k]-a[k] for k in range(3)))
        for i in t:
            for k in range(3):normals[i][k]+=n[k]
    def normalized(v):
        length=sqrt(sum(x*x for x in v))
        return tuple(x/length for x in v) if length else (0.,1.,0.)
    doc={"asset":{"version":"2.0","generator":"Chimster Asset Forge"},"scene":0,
         "scenes":[{"nodes":[0]}],"nodes":[{"mesh":0,"name":"Asset"}],
         "meshes":[{"primitives":[]}],"materials":[],"bufferViews":[],"accessors":[]}
    blob=bytearray()
    def acc(rows,fmt,kind,component,target=None,limits=False):
        offset=len(blob)
        for row in rows:blob.extend(struct.pack("<"+fmt,*row))
        length=len(blob)-offset;blob.extend(b"\0"*(-len(blob)%4))
        view={"buffer":0,"byteOffset":offset,"byteLength":length}
        if target:view["target"]=target
        vi=len(doc["bufferViews"]);doc["bufferViews"].append(view)
        a={"bufferView":vi,"componentType":component,"count":len(rows),"type":kind}
        if limits:
            a["min"]=[min(r[k] for r in rows) for k in range(len(rows[0]))]
            a["max"]=[max(r[k] for r in rows) for k in range(len(rows[0]))]
        i=len(doc["accessors"]);doc["accessors"].append(a);return i
    attrs={"POSITION":acc(positions,"3f","VEC3",5126,34962,True),
           "NORMAL":acc([normalized(n) for n in normals],"3f","VEC3",5126,34962),
           "TEXCOORD_0":acc([(u,1-v) for u,v in m.uv],"2f","VEC2",5126,34962)}
    if m.colors:attrs["COLOR_0"]=acc(m.colors,"4f","VEC4",5126,34962)
    if rig:
        # Node 0 is the identity mesh; skin joints live under the scene root.
        doc["scenes"][0]["nodes"].append(1);doc["nodes"][0]["skin"]=0
        mats=[];joint_rows=[];weight_rows=[]
        for i,b in enumerate(rig.bones):
            parent=rig.bones[b.parent].pivot if b.parent>=0 else (0,0,0)
            tx=axis(tuple(b.pivot[k]-parent[k] for k in range(3)))
            node={"name":b.name,"translation":list(tx)}
            doc["nodes"].append(node)
            if b.parent>=0:doc["nodes"][b.parent+1].setdefault("children",[]).append(i+1)
            x,y,z=axis(b.pivot)
            mats.append((1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.,0.,-x,-y,-z,1.))
        for row in rig.weights:
            joint_rows.append(tuple([j for j,_ in row]+[0]*(4-len(row))))
            weight_rows.append(tuple([w for _,w in row]+[0.]*(4-len(row))))
        attrs["JOINTS_0"]=acc(joint_rows,"4H","VEC4",5123,34962)
        attrs["WEIGHTS_0"]=acc(weight_rows,"4f","VEC4",5126,34962)
        doc["skins"]=[{"name":"Portable rig","joints":list(range(1,len(rig.bones)+1)),
                       "skeleton":1,"inverseBindMatrices":acc(mats,"16f","MAT4",5126)}]
        if pose:
            # One repeatable motion sanity check, not an authored combat animation.
            ticks=acc([(0.,),(1.,),(2.,)],"f","SCALAR",5126,limits=True)
            anim={"name":"Bind - preview pose - bind","samplers":[],"channels":[]}
            for i,b in enumerate(rig.bones):
                if not pose.get(b.name):continue
                angle=radians(pose[b.name])/2
                out=acc([(0.,0.,0.,1.),(0.,0.,-sin(angle),cos(angle)),(0.,0.,0.,1.)],"4f","VEC4",5126)
                anim["channels"].append({"sampler":len(anim["samplers"]),"target":{"node":i+1,"path":"rotation"}})
                anim["samplers"].append({"input":ticks,"output":out,"interpolation":"LINEAR"})
            if anim["channels"]:doc["animations"]=[anim]
    for group in session.groups():
        mat=len(doc["materials"]);doc["materials"].append({"name":group,"doubleSided":True,
            "pbrMetallicRoughness":{"baseColorFactor":[1,1,1,1],"metallicFactor":0.0,"roughnessFactor":0.8}})
        indices=[(v,) for t,g in m.faces if g==group for v in t]
        doc["meshes"][0]["primitives"].append({"attributes":dict(attrs),
            "indices":acc(indices,"I","SCALAR",5125,34963),"material":mat})
    doc["buffers"]=[{"byteLength":len(blob)}]
    if session.concept:doc["asset"]["extras"]={"conceptName":session.concept["name"],"conceptSHA256":session.concept["sha256"]}
    metadata=json.dumps(doc,allow_nan=False,separators=(",",":")).encode("utf-8")
    metadata+=b" "*(-len(metadata)%4)
    payload=struct.pack("<4sII",b"glTF",2,12+8+len(metadata)+8+len(blob))+struct.pack("<I4s",len(metadata),b"JSON")+metadata+struct.pack("<I4s",len(blob),b"BIN\0")+blob
    with p.open("xb") as f:
        try:f.write(payload)
        except OSError:
            f.close();p.unlink(missing_ok=True);raise
    return {"status":"Portable GLB exported","vertices":len(positions),"joints":len(rig.bones) if rig else 0}
