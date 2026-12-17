"""Portable Z-up skeletal binding and deterministic pose preview, not native NIF skinning."""
from dataclasses import dataclass
from math import cos, sin, radians, isfinite
import re
from .flora import Mesh

def _vec(value):
    if not isinstance(value,(list,tuple)) or len(value)!=3 or any(
            type(x) not in (float,int) or not isfinite(x) or abs(x)>1e8 for x in value):
        raise ValueError("Invalid bone pivot")
    return tuple(float(x) for x in value)

@dataclass(frozen=True)
class Bone:
    name: str
    parent: int
    pivot: tuple  # global bind position, identity bind orientation

@dataclass(frozen=True)
class Rig:
    bones: tuple
    weights: tuple  # per vertex tuples of (joint index, normalized weight)

    @classmethod
    def from_data(cls,data,vertex_count):
        if not isinstance(data,dict) or set(data)!={"bones","weights"}:
            raise ValueError("Malformed rig")
        raw,rows=data["bones"],data["weights"]
        if not isinstance(raw,list) or not 1<=len(raw)<=128 or not isinstance(rows,list) or len(rows)!=vertex_count:
            raise ValueError("Invalid rig size or weight count")
        bones=[]; names=set()
        for i,b in enumerate(raw):
            if not isinstance(b,dict) or set(b)!={"name","parent","pivot"}:
                raise ValueError("Invalid bone")
            name,p=b["name"],b["parent"]
            if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",name) or name in names:
                raise ValueError("Invalid or duplicate bone name")
            if type(p) is not int or (p!=-1 if i==0 else not 0<=p<i):
                raise ValueError("Rig must be a parent-ordered single-root hierarchy")
            names.add(name);bones.append(Bone(name,p,_vec(b["pivot"])))
        weights=[]
        for row in rows:
            if not isinstance(row,list) or not 1<=len(row)<=4:
                raise ValueError("Every vertex requires one to four influences")
            seen=set();result=[]
            for pair in row:
                if not isinstance(pair,(list,tuple)) or len(pair)!=2:raise ValueError("Invalid influence")
                j,w=pair
                if type(j) is not int or not 0<=j<len(bones) or j in seen or type(w) not in (float,int) or not isfinite(w) or not 0<w<=1:
                    raise ValueError("Invalid joint or weight")
                seen.add(j);result.append((j,float(w)))
            total=sum(w for _,w in result)
            if abs(total-1)>1e-5:raise ValueError("Skin weights must sum to one")
            weights.append(tuple((j,w/total) for j,w in result))
        return cls(tuple(bones),tuple(weights))

    def data(self):
        return {"bones":[{"name":b.name,"parent":b.parent,"pivot":list(b.pivot)} for b in self.bones],
                "weights":[[list(pair) for pair in row] for row in self.weights]}

    def transforms(self,angles=None):
        angles={} if angles is None else angles
        if not isinstance(angles,dict) or set(angles)-{b.name for b in self.bones} or any(
                type(a) not in (float,int) or not isfinite(a) or abs(a)>360 for a in angles.values()):
            raise ValueError("Invalid pose angles")
        result=[]
        for b in self.bones:
            own=radians(angles.get(b.name,0))
            if b.parent==-1:result.append((b.pivot,own));continue
            parent=self.bones[b.parent];pos,angle=result[b.parent]
            delta=tuple(b.pivot[k]-parent.pivot[k] for k in range(3))
            off=_rotate(delta,angle)
            result.append((tuple(pos[k]+off[k] for k in range(3)),angle+own))
        return result

    def deform(self,mesh,angles=None):
        if len(mesh.vertices)!=len(self.weights):raise ValueError("Skin no longer matches mesh")
        transforms=self.transforms(angles)
        verts=[]
        for p,row in zip(mesh.vertices,self.weights):
            result=[0.,0.,0.]
            for j,w in row:
                b=self.bones[j];position,angle=transforms[j]
                delta=_rotate(tuple(p[k]-b.pivot[k] for k in range(3)),angle)
                for k in range(3):result[k]+=w*(position[k]+delta[k])
            verts.append(tuple(result))
        return Mesh(verts,list(mesh.uv),list(mesh.faces),list(mesh.colors))

def _rotate(p,a):
    x,y,z=p;c,s=cos(a),sin(a)
    return c*x+s*z,y,-s*x+c*z
