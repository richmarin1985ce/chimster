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
