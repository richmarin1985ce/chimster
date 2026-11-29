"""Calibrated perspective RGB-D surface reconstruction.

Depth is supplied, not estimated from a photograph. Output is an open
camera-visible surface, in Chimster Z-up coordinates.
"""
from math import isfinite
from PIL import Image
from .flora import Mesh
from .lod import validate_mesh

def reconstruct_depth(rgb,depth,fx,fy,cx,cy,depth_scale=1.,stride=1,max_jump=.1):
    if rgb.size!=depth.size or depth.mode not in ("I","I;16","F"):
        raise ValueError("Matching RGB and integer/float depth image required")
    w,h=rgb.size
    if not 2<=w<=1024 or not 2<=h<=1024:
        raise ValueError("Depth frame exceeds bounded dimensions")
    if any(type(v) not in (int,float) or not isfinite(v) for v in (fx,fy,cx,cy,depth_scale,max_jump)):
        raise ValueError("Invalid camera calibration")
    if min(fx,fy,depth_scale,max_jump)<=0 or type(stride) is not int or not 1<=stride<=32:
        raise ValueError("Invalid focal length, depth scale or stride")
    xs=list(range(0,w,stride));ys=list(range(0,h,stride))
    if len(xs)*len(ys)>30000 or min(len(xs),len(ys))<2:
        raise ValueError("Increase stride within geometry budget")
    m=Mesh();ids={};z={}
    for y in ys:
        for x in xs:
            d=depth.getpixel((x,y))*depth_scale
            if not isfinite(d) or not 0<d<=10000:continue
            p=((x-cx)*d/fx,d,(cy-y)*d/fy)
            ids[x,y]=len(m.vertices);z[x,y]=d
            m.vertices.append(p);m.uv.append((x/(w-1),1-y/(h-1)))
    skipped=0
    for a,b in zip(ys,ys[1:]):
        for c,d in zip(xs,xs[1:]):
            for tri in (((c,a),(c,b),(d,b)),((c,a),(d,b),(d,a))):
                if any(p not in ids for p in tri) or max(z[p] for p in tri)-min(z[p] for p in tri)>max_jump:
                    skipped+=1;continue
                m.faces.append((tuple(ids[p] for p in tri),"ref_perspective"))
    if not m.faces:raise ValueError("No continuous calibrated depth surface")
    used=sorted({i for t,_ in m.faces for i in t});mapping={j:i for i,j in enumerate(used)}
    m=Mesh([m.vertices[i] for i in used],[m.uv[i] for i in used],
           [(tuple(mapping[j] for j in t),g) for t,g in m.faces])
    validate_mesh(m)
    return m,{"method":"calibrated RGB-D visible surface","skipped_triangles":skipped,
              "open_surface":True,"depth_inferred":False,**m.stats()}

def build(spec,source_dir,output):
    from pathlib import Path
    from tempfile import TemporaryDirectory
    import json,re
    from .asset_forge import Session
    from .asset_project import save
    if spec.get("schema")!="chimster.reference-depth.v1":raise ValueError("Unknown depth job schema")
    asset=spec["asset"]
    if not isinstance(asset,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",asset):raise ValueError("Invalid asset ID")
    base=Path(source_dir).resolve()
    def read(key):
        p=(base/spec[key]).resolve()
        if not p.is_relative_to(base) or not p.is_file() or p.stat().st_size>16*1024*1024:raise ValueError("Invalid local image")
        with Image.open(p) as im:
            if im.format not in ("PNG","TIFF") or max(im.size)>1024:raise ValueError("Use bounded PNG or TIFF RGB-D frames")
            return im.copy()
    rgb=read("rgb").convert("RGB");depth=read("depth")
    mesh,report=reconstruct_depth(rgb,depth,**spec["camera"])
    session=Session(mesh);root=Path(output)
    if root.exists():raise FileExistsError(root)
    root.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=root.parent) as temp:
        stage=Path(temp)/"depth";stage.mkdir()
        tex=stage/"textures"/"reference"/asset;tex.mkdir(parents=True)
        rgb.save(tex/"perspective.png");rgb.save(tex/"perspective.dds")
        session.bind("ref_perspective",f"textures/reference/{asset}/perspective.dds")
        save(session,stage/(asset+".casset"))
        report["status"]="open visible surface; not a completed solid or inferred hidden geometry"
        (stage/"manifest.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        root.mkdir()
        for p in stage.iterdir():p.rename(root/p.name)
    return session,report

def main():
    from pathlib import Path
    import argparse,json
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("job",type=Path);p.add_argument("output",type=Path)
    a=p.parse_args();_,r=build(json.loads(a.job.read_text(encoding="utf-8")),a.job.parent,a.output)
    print(json.dumps(r,indent=2))
if __name__=="__main__":main()
