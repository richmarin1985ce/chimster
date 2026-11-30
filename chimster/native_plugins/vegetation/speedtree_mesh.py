"""Typed legacy SPT embedded leaf-mesh interchange.

The 71000 section stores reusable mesh templates, not a fully generated tree.
Channels 71007–71009 are preserved by numeric identifier because their precise
normal/tangent ordering is not confirmed for all variants.
"""
import struct
from math import isfinite
from .speedtree import parse

CHANNELS={71006:3,71007:3,71008:3,71009:3,71010:2}
MAX_VERTICES=65535
MAX_INDICES=196605

def read_meshes(raw):
    info=parse(raw)
    if not info["complete"] or info["fields"]["signature"]!="__IdvSpt_02_":raise ValueError("Unsupported or incomplete SPT")
    tokens=info["tokens"];starts=[i for i,t in enumerate(tokens) if t["tag"]==71000]
    if not starts:return []
    if len(starts)!=1:raise ValueError("Ambiguous leaf mesh section")
    i=starts[0]+1;meshes=[]
    def next_token(tag):
        nonlocal i
        if i>=len(tokens) or tokens[i]["tag"]!=tag:raise ValueError("Unexpected leaf mesh token; expected "+str(tag))
        t=tokens[i];i+=1;return raw[t["payload"]:t["end"]]
    def count(tag,limit):
        value,=struct.unpack("<I",next_token(tag))
        if value>limit:raise ValueError("Leaf mesh count limit")
        return value
    n=count(71001,128)
    for _ in range(n):
        start=tokens[i]["offset"] if i<len(tokens) else len(raw)
        next_token(71002)
        name=next_token(71003)
        name=name[4:].rstrip(b"\0").decode("latin-1")
        vcount=count(71004,MAX_VERTICES)
        vertices=[]
        for _ in range(vcount):
            next_token(71005)
            row={}
            for tag,width in CHANNELS.items():
                vals=struct.unpack("<"+"f"*width,next_token(tag))
                if not all(isfinite(v) for v in vals):raise ValueError("Nonfinite mesh channel")
                row[str(tag)]=list(vals)
            next_token(71011);vertices.append(row)
        icount=count(71012,MAX_INDICES)
        if icount%3:raise ValueError("Nontriangular index count")
        indices=[count(71013,MAX_VERTICES) for _ in range(icount)]
        if any(v>=vcount for v in indices):raise ValueError("Out-of-range leaf mesh index")
        next_token(71014)
        meshes.append({"name":name,"vertices":vertices,"indices":indices,
                       "offset":start,"end":tokens[i-1]["end"]})
    next_token(71015)
    return meshes

def encode_mesh(mesh):
    if not isinstance(mesh,dict) or set(mesh)!={"name","vertices","indices"}:raise ValueError("Invalid leaf mesh schema")
    name=mesh["name"]
    if not isinstance(name,str) or not name or len(name)>1024 or any(ord(v)<32 for v in name):raise ValueError("Invalid mesh name")
    name=name.encode("latin-1")
    verts=mesh["vertices"];indices=mesh["indices"]
    if not isinstance(verts,list) or not 1<=len(verts)<=MAX_VERTICES or not isinstance(indices,list) or not 3<=len(indices)<=MAX_INDICES or len(indices)%3:raise ValueError("Invalid mesh dimensions")
    if any(type(v)!=int or not 0<=v<len(verts) for v in indices):raise ValueError("Invalid mesh index")
    if any(len(set(indices[i:i+3]))!=3 for i in range(0,len(indices),3)):raise ValueError("Degenerate leaf mesh triangle")
    def tag(n):return struct.pack("<I",n)
    out=bytearray(tag(71002)+tag(71003)+tag(len(name))+name+tag(71004)+tag(len(verts)))
    for row in verts:
        if not isinstance(row,dict) or set(row)!={str(t) for t in CHANNELS}:raise ValueError("Invalid vertex channel set")
        out.extend(tag(71005))
        for t,w in CHANNELS.items():
            values=row[str(t)]
            if not isinstance(values,list) or len(values)!=w or any(type(v) not in (float,int) or not isfinite(v) or abs(v)>1e8 for v in values):raise ValueError("Invalid vertex channel")
            out.extend(tag(t)+struct.pack("<"+"f"*w,*values))
        out.extend(tag(71011))
    out.extend(tag(71012)+tag(len(indices)))
    for value in indices:out.extend(tag(71013)+tag(value))
    out.extend(tag(71014))
    return bytes(out)

def replace_mesh(raw,index,mesh):
    """Replace exactly one existing mesh definition; preserve mesh selection indices."""
    existing=read_meshes(raw)
    if type(index)!=int or not 0<=index<len(existing):raise ValueError("Invalid leaf mesh index")
    old=existing[index]
    # Preserve whether the original string included trailing NULs.
    info=parse(raw)
    name_token=next(t for t in info["tokens"] if t["tag"]==71003 and old["offset"]<=t["offset"]<old["end"])
    original_name=raw[name_token["payload"]+4:name_token["end"]]
    encoded=encode_mesh(mesh)
    suffix=len(original_name)-len(original_name.rstrip(b"\0"))
    if suffix:
        length,=struct.unpack_from("<I",encoded,8)
        encoded=encoded[:8]+struct.pack("<I",length+suffix)+encoded[12:12+length]+b"\0"*suffix+encoded[12+length:]
    out=raw[:old["offset"]]+encoded+raw[old["end"]:]
    result=read_meshes(out)
    if len(result)!=len(existing) or result[index]["name"]!=mesh["name"] or result[index]["indices"]!=mesh["indices"]:raise ValueError("Mesh replacement roundtrip failed")
    for i,(a,b) in enumerate(zip(existing,result)):
        if i!=index and raw[a["offset"]:a["end"]]!=out[b["offset"]:b["end"]]:raise ValueError("Unrelated leaf mesh changed")
    return out

def export_obj(raw,index,output):
    """Write an ordinary OBJ of the embedded mesh; not the complete tree."""
    from pathlib import Path
    meshes=read_meshes(raw)
    if type(index)!=int or not 0<=index<len(meshes):raise ValueError("Invalid mesh index")
    mesh=meshes[index]
    with Path(output).open("x",encoding="utf-8",newline="\n") as f:
        f.write("# Embedded SPT leaf mesh; channels 71006 (position), 71010 (UV)\n")
        for v in mesh["vertices"]:f.write("v "+" ".join(map(str,v["71006"]))+"\n")
        for v in mesh["vertices"]:f.write("vt "+" ".join(map(str,v["71010"]))+"\n")
        for i in range(0,len(mesh["indices"]),3):
            f.write("f "+" ".join(f"{j+1}/{j+1}" for j in mesh["indices"][i:i+3])+"\n")
    return {"vertices":len(mesh["vertices"]),"triangles":len(mesh["indices"])//3,"output":str(output)}
