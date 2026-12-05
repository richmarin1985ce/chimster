"""Bounded, deterministic original asset creation using Asset Forge's mesh model."""
from math import cos, sin, pi, radians, isfinite
import re
from .flora import Mesh
from .asset_forge import Session

RECIPE_EXAMPLE = {"schema": 1, "parts": [
    {"shape": "box", "size": [2, 1, 1], "center": [0, 0, .5], "material": "body"},
    {"shape": "cylinder", "size": [.5, .5, 1], "center": [0, 0, 1.5],
     "material": "trim", "sides": 16, "yaw": 0}
]}

def vector(value, positive=False):
    if not isinstance(value,list) or len(value)!=3 or any(
        type(x) not in (int,float) or not isfinite(x) or abs(x)>100000
        or (positive and x<.001) for x in value):
        raise ValueError("invalid recipe vector")
    return value

def create(spec):
    """Generate original, triangulated, UV-mapped component geometry; no external assets."""
    if not isinstance(spec,dict) or set(spec)!={"schema","parts"} or type(spec["schema"]) is not int or spec["schema"]!=1:
        raise ValueError("invalid asset recipe schema")
    parts=spec["parts"]
    if not isinstance(parts,list) or not 1<=len(parts)<=128:
        raise ValueError("recipe part limit")
    mesh=Mesh()
    for part in parts:
        if not isinstance(part,dict) or not {"shape","size","center","material"}<=part.keys() or set(part)-{"shape","size","center","material","yaw","sides"}:
            raise ValueError("invalid part fields")
        shape=part["shape"]; material=part["material"]
        if shape not in ("box","cylinder") or not isinstance(material,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",material):
            raise ValueError("invalid shape or material")
        sx,sy,sz=[v/2 for v in vector(part["size"],True)]
        cx,cy,cz=vector(part["center"])
        yaw=part.get("yaw",0)
        if type(yaw) not in (int,float) or not isfinite(yaw) or abs(yaw)>360:
            raise ValueError("invalid yaw")
        angle=radians(yaw); c,s=cos(angle),sin(angle)
        def transform(p):
            x,y,z=p
            return (cx+c*x-s*y,cy+s*x+c*y,cz+z)
        def add(points,uv,faces):
            mesh.add([transform(p) for p in points],uv,faces,material)
        quv=[(0,0),(1,0),(1,1),(0,1)]
        if shape=="box":
            if "sides" in part:raise ValueError("sides only applies to cylinder")
            x,y,z=sx,sy,sz
            for face in (
                [(-x,-y,-z),(-x,y,-z),(x,y,-z),(x,-y,-z)],
                [(-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)],
                [(-x,-y,-z),(x,-y,-z),(x,-y,z),(-x,-y,z)],
                [(x,-y,-z),(x,y,-z),(x,y,z),(x,-y,z)],
                [(x,y,-z),(-x,y,-z),(-x,y,z),(x,y,z)],
                [(-x,y,-z),(-x,-y,-z),(-x,-y,z),(-x,y,z)]):
                add(face,quv,[(0,1,2),(0,2,3)])
        else:
            n=part.get("sides",16)
            if type(n) is not int or not 3<=n<=64:raise ValueError("invalid cylinder sides")
            for i in range(n):
                a,b=2*pi*i/n,2*pi*(i+1)/n
                p=(sx*cos(a),sy*sin(a)); q=(sx*cos(b),sy*sin(b))
                add([(*p,-sz),(*q,-sz),(*q,sz),(*p,sz)],
                    [(i/n,0),((i+1)/n,0),((i+1)/n,1),(i/n,1)],[(0,1,2),(0,2,3)])
                pu=(.5+.5*cos(a),.5+.5*sin(a)); qu=(.5+.5*cos(b),.5+.5*sin(b))
                add([(0,0,sz),(*p,sz),(*q,sz)],[(.5,.5),pu,qu],[(0,1,2)])
                add([(0,0,-sz),(*q,-sz),(*p,-sz)],[(.5,.5),qu,pu],[(0,1,2)])
    return Session(mesh)
