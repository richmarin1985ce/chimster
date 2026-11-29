"""Experimental interpolated voxel boundary (marching tetrahedra).

Neutral geometry; no proprietary formats, network or extra dependency.
The scalar field is binary occupancy sampled at cell centres, padded by empty cells.
Interpolation rounds voxel corners but cannot recover unseen geometry.
"""
from .flora import Mesh, cross
from math import isfinite

CORNERS=tuple((i&1,(i>>1)&1,(i>>2)&1) for i in range(8))
TETS=((0,1,3,7),(0,3,2,7),(0,2,6,7),(0,6,4,7),(0,4,5,7),(0,5,1,7))

def extract(solid,counts,step,views,uv_for,observed,dimensions):
    if not solid or len(counts)!=3 or len(step)!=3 or any(type(n) is not int or not 1<=n<=48 for n in counts):
        raise ValueError("Invalid surface grid")
    if any(not isfinite(s) or s<=0 for s in step):raise ValueError("Invalid grid spacing")
    mesh=Mesh();indices={}
    direction={(a,s):name for name,(a,s,*_) in views.items()}
    def midpoint(a,b):
        return tuple((a[k]+b[k]+1)*step[k]/2 for k in range(3))
    def tri(p,out):
        a,b,c=p
        n=cross(tuple(b[k]-a[k] for k in range(3)),tuple(c[k]-a[k] for k in range(3)))
        if sum(n[k]*out[k] for k in range(3))<0:
            b,c=c,b;n=tuple(-v for v in n)
        axis=max(range(3),key=lambda k:abs(n[k]))
        if n[axis]==0:raise ValueError("Degenerate interpolated triangle")
        name=direction[(axis,1 if n[axis]>0 else -1)]
        group="ref_"+name if name in observed else "ref_unobserved"
        face=[]
        for v in (a,b,c):
            uv=uv_for(name,v,dimensions)
            key=(v,uv,group)
            if key not in indices:
                indices[key]=len(mesh.vertices);mesh.vertices.append(v);mesh.uv.append(uv)
            face.append(indices[key])
        mesh.faces.append((tuple(face),group))
        if len(mesh.vertices)>60000 or len(mesh.faces)>60000:
            raise ValueError("Interpolated geometry budget exceeded; reduce resolution")
    # Empty padding closes boundary faces even when a silhouette touches the frame.
    for x in range(-1,counts[0]):
        for y in range(-1,counts[1]):
            for z in range(-1,counts[2]):
                p=[(x+dx,y+dy,z+dz) for dx,dy,dz in CORNERS]
                flags=[v in solid for v in p]
                if all(flags) or not any(flags):continue
                for tet in TETS:
                    inside=[p[i] for i in tet if flags[i]]
                    outside=[p[i] for i in tet if not flags[i]]
                    if not inside or not outside:continue
                    out=tuple(step[k]*(sum(v[k] for v in outside)/len(outside)-sum(v[k] for v in inside)/len(inside)) for k in range(3))
                    if len(inside)==1:
                        tri([midpoint(inside[0],v) for v in outside],out)
                    elif len(outside)==1:
                        tri([midpoint(v,outside[0]) for v in inside],out)
                    else:
                        a,b=inside;c,d=outside
                        q0,q1,q2,q3=midpoint(a,c),midpoint(a,d),midpoint(b,d),midpoint(b,c)
                        tri((q0,q1,q2),out);tri((q0,q2,q3),out)
    if not mesh.faces:raise ValueError("No interpolated surface")
    return mesh
