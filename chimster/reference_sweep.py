"""Game-neutral explicit path reconstruction; no inferred centerline claims."""
from math import sin, cos, pi, sqrt, isfinite
from .flora import Mesh
from .lod import validate_mesh
from .reference_quality import audit

def sub(a,b): return tuple(x-y for x,y in zip(a,b))
def dot(a,b): return sum(x*y for x,y in zip(a,b))
def cross(a,b): return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def unit(a):
    n=sqrt(dot(a,a))
    if n<1e-9: raise ValueError("Degenerate sweep direction")
    return tuple(x/n for x in a)

def sweep(points, radii, *, wall=None, sides=32):
    """Sweep editable circular sections along a polyline in model units.

    Hollow ends use annular rims; solid ends use disk caps. Tight bends
    and global self-intersections require review even after edge auditing.
    """
    points=[tuple(p) for p in points]; radii=list(radii)
    if not 2<=len(points)<=256 or len(radii)!=len(points):
        raise ValueError("Expected 2–256 points and matching radii")
    if type(sides) is not int or not 8<=sides<=96:
        raise ValueError("Invalid sweep tessellation")
    if any(len(p)!=3 or any(not isfinite(v) or abs(v)>10000 for v in p) for p in points):
        raise ValueError("Invalid centerline")
    if any(not isfinite(r) or not 0<r<=1000 for r in radii):
        raise ValueError("Invalid radii")
    if wall is not None and (not isfinite(wall) or not 0<wall<min(radii)):
        raise ValueError("Wall must be smaller than every radius")
    segments=[sub(b,a) for a,b in zip(points,points[1:])]
    directions=[unit(s) for s in segments]
    lengths=[0.]
    for s in segments: lengths.append(lengths[-1]+sqrt(dot(s,s)))
    tangents=[directions[0]]+[unit(tuple(x+y for x,y in zip(a,b))) for a,b in zip(directions,directions[1:])]+[directions[-1]]
    axis=min(((1,0,0),(0,1,0),(0,0,1)),key=lambda a:abs(dot(a,tangents[0])))
    normal=unit(cross(axis,tangents[0]))
    frames=[]
    for t in tangents:
        normal=unit(sub(normal,tuple(dot(normal,t)*v for v in t)))
        frames.append((normal,cross(t,normal)))
    m=Mesh()
    def ring(j,r):
        p=points[j];u,v=frames[j]
        return [tuple(p[k]+r*(cos(2*pi*i/sides)*u[k]+sin(2*pi*i/sides)*v[k]) for k in range(3)) for i in range(sides)]
    outer=[ring(j,r) for j,r in enumerate(radii)]
    inner=[ring(j,r-wall) for j,r in enumerate(radii)] if wall is not None else None
    def surface(rings,group,reverse=False):
        base=len(m.vertices)
        for j,rr in enumerate(rings):
            m.vertices.extend(rr+[rr[0]])
            m.uv.extend((i/sides,lengths[j]/lengths[-1]) for i in range(sides+1))
        for j in range(len(points)-1):
            for i in range(sides):
                a=base+j*(sides+1)+i;b=a+1;c=a+sides+1;d=c+1
                for tri in ((a,b,d),(a,d,c)):
                    m.faces.append((tri[::-1] if reverse else tri,group))
    surface(outer,"outer")
    if inner is not None: surface(inner,"inner",True)
    for j in (0,len(points)-1):
        base=len(m.vertices)
        rr=outer[j]+(inner[j] if inner is not None else [points[j]])
        m.vertices.extend(rr)
        for k,p in enumerate(rr):
            delta=sub(p,points[j]);u,v=frames[j]
            m.uv.append((.5+dot(delta,u)/(2*radii[j]),.5+dot(delta,v)/(2*radii[j])))
        for i in range(sides):
            a=base+i;b=base+(i+1)%sides;c=base+sides
            tris=((a,b,c+(i+1)%sides),(a,c+(i+1)%sides,c+i)) if inner is not None else ((a,b,c),)
            for tri in tris: m.faces.append((tri[::-1] if j==0 else tri,"end_rim" if inner is not None else "end_cap"))
    validate_mesh(m); quality=audit(m)
    if any(quality[k] for k in ("boundary_edges","nonmanifold_edges","duplicate_triangles","degenerate_triangles")):
        raise ValueError("Sweep failed edge audit")
    return m,{"method":"explicit path sweep","parameters":{"points":points,"radii":radii,"wall":wall,"sides":sides},"geometry_audit":quality,"review_required":True,"provenance":{"centerline":"user supplied","sections":"assumed circular","limitations":"self-intersection not certified"},**m.stats()}
