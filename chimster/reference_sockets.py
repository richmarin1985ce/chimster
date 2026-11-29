"""Propose local modular attachment sockets from supported bounding faces.

These are reviewed candidates, not inferred mechanical joints. No geometry
is modified and no game records are authored by this module.
"""
from math import isfinite
from .flora import cross

def normal(a,b,c):
    return cross(tuple(y-x for x,y in zip(a,b)),tuple(y-x for x,y in zip(a,c)))

def contains(point,tri,axes,tol):
    a,b=axes
    def side(p,q):
        return (q[a]-p[a])*(point[b]-p[b])-(q[b]-p[b])*(point[a]-p[a])
    values=[side(tri[i],tri[(i+1)%3]) for i in range(3)]
    return min(values)>=-tol or max(values)<=tol

def propose(mesh, min_coverage=.2):
    if type(min_coverage) not in (int,float) or not isfinite(min_coverage) or not 0<min_coverage<=1:
        raise ValueError("Invalid socket coverage")
    if not mesh.vertices or not mesh.faces:raise ValueError("Empty mesh")
    lo=[min(p[i] for p in mesh.vertices) for i in range(3)]
    hi=[max(p[i] for p in mesh.vertices) for i in range(3)]
    span=[b-a for a,b in zip(lo,hi)]
    if min(span)<=0:return []
    tolerance=max(span)*1e-7
    center=tuple((a+b)/2 for a,b in zip(lo,hi))
    result=[]
    for axis in range(3):
        axes=[i for i in range(3) if i!=axis]
        face_area=span[axes[0]]*span[axes[1]]
        for sign in (-1,1):
            plane=lo[axis] if sign<0 else hi[axis]
            supported=[]
            for ids,group in mesh.faces:
                tri=tuple(mesh.vertices[i] for i in ids)
                if not all(abs(p[axis]-plane)<=tolerance for p in tri):continue
                n=normal(*tri)
                if n[axis]*sign<=0:continue
                area=abs(n[axis])*.5
                if area>0:supported.append((area,tri,group))
            if not supported:continue
            coverage=sum(a for a,_,_ in supported)/face_area
            if coverage<min_coverage:continue
            # Overlapping geometry may inflate coverage; flag rather than hide it.
            p=list(center);p[axis]=plane
            at_center=any(contains(p,t,axes,tolerance*max(span)) for _,t,_ in supported)
            if not at_center:
                _,tri,_=max(supported,key=lambda v:v[0])
                p=[sum(v[k] for v in tri)/3 for k in range(3)]
                p[axis]=plane
            n=[0,0,0];n[axis]=sign
            result.append({"id":"xyz"[axis]+("_min" if sign<0 else "_max"),
                "position":p,"normal":n,"tangent_axes":axes,
                "face_span":[span[i] for i in axes],"projected_coverage":round(coverage,6),
                "anchor":"face_center" if at_center else "supported_triangle_centroid",
                "review_required":True,"overlap_possible":coverage>1.000001})
    return result

def translation(fixed,moving,relative_span_tolerance=.05):
    """Align opposing axis sockets; does not rotate or certify collision clearance."""
    if type(relative_span_tolerance) not in (int,float) or not isfinite(relative_span_tolerance) or not 0<=relative_span_tolerance<=.5:
        raise ValueError("Invalid span tolerance")
    a,b=fixed["normal"],moving["normal"]
    if len(a)!=3 or len(b)!=3 or sum(abs(x) for x in a)!=1 or any(x not in (-1,0,1) for x in a) or any(x!=-y for x,y in zip(a,b)):
        raise ValueError("Sockets must have opposing axis normals")
    if fixed["tangent_axes"]!=moving["tangent_axes"]:raise ValueError("Inconsistent socket axes")
    a,b=fixed["face_span"],moving["face_span"]
    if len(a)!=2 or len(b)!=2 or any(not isfinite(v) or v<=0 for v in [*a,*b]):
        raise ValueError("Invalid socket spans")
    if any(abs(x-y)>relative_span_tolerance*max(x,y) for x,y in zip(a,b)):
        raise ValueError("Socket spans differ beyond tolerance")
    a,b=fixed["position"],moving["position"]
    if len(a)!=3 or len(b)!=3 or any(not isfinite(v) for v in [*a,*b]):
        raise ValueError("Invalid socket positions")
    return {"translation":[x-y for x,y in zip(a,b)],"rotation":[0,0,0],
            "review_required":True,"note":"Check physical clearance and actual mating surface before placement."}
