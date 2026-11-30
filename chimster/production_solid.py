"""Optional Manifold CSG for original architectural solids.

New UVs are planar projections, not preserved source texture coordinates.
"""
from math import isfinite
from itertools import product
from .flora import Mesh,cross
from .lod import validate_mesh
from .reference_quality import audit

def vector(v,positive=False):
    if not isinstance(v,(tuple,list)) or len(v)!=3 or any(type(x) not in (int,float) or not isfinite(x) or abs(x)>10000 or positive and x<=0 for x in v):
        raise ValueError("Invalid solid dimensions or position")
    return tuple(v)

def chamfer_points(size,bevel):
    """24 points defining a flat-chamfered rectangular solid, exact outer bounds."""
    if type(bevel) not in (int,float) or not isfinite(bevel) or not 0<=bevel<min(size)/2:
        raise ValueError("Chamfer must be less than half the smallest dimension")
    points=set()
    for axis in range(3):
        for signs in product((0,1),repeat=3):
            points.add(tuple((size[k] if signs[k] else 0) if k==axis else
                             (size[k]-bevel if signs[k] else bevel) for k in range(3)))
    return sorted(points)

def construct(spec):
    if spec.get("schema")!="chimster.architecture-solid.v1":raise ValueError("Unknown solid schema")
    operations=spec["operations"]
    if not isinstance(operations,list) or not 1<=len(operations)<=64:raise ValueError("Expected 1–64 solid operations")
    try:
        from manifold3d import Manifold
    except ImportError as exc:raise RuntimeError("Optional Manifold backend not installed") from exc
    solid=None
    for row in operations:
        if not {"op","size","origin"}<=set(row) or set(row)-{"op","size","origin","bevel"}:raise ValueError("Invalid box operation")
        op=row["op"]
        size=vector(row["size"],True);origin=vector(row["origin"])
        bevel=row.get("bevel",0)
        points=chamfer_points(size,bevel)
        box=(Manifold.hull_points(points) if bevel else Manifold.cube(size)).translate(origin)
        if solid is None:
            if op!="add":raise ValueError("Start with an additive solid")
            solid=box
        elif op=="add":solid=solid+box
        elif op=="subtract":solid=solid-box
        elif op=="intersect":solid=solid^box
        else:raise ValueError("Unknown solid operation")
        if solid.is_empty() or solid.num_tri()>60000:raise ValueError("Empty or excessive solid")
    raw=solid.to_mesh()
    points=[tuple(float(x) for x in p[:3]) for p in raw.vert_properties]
    volume=float(solid.volume())
    if not isfinite(volume) or volume<=0:raise ValueError("Nonpositive solid volume")
    mesh=Mesh()
    # Split planar material seams, retain geometric positions for topology audit.
    ids={}
    for row in raw.tri_verts:
        t=[int(i) for i in row]
        a,b,c=[points[i] for i in t]
        n=cross(tuple(y-x for x,y in zip(a,b)),tuple(y-x for x,y in zip(a,c)))
        axis=max(range(3),key=lambda i:abs(n[i]));sign=1 if n[axis]>=0 else -1
        group="solid_"+"xyz"[axis]+("_pos" if sign>0 else "_neg")
        axes=[i for i in range(3) if i!=axis]
        tri=[]
        for i in t:
            key=(i,group)
            if key not in ids:
                ids[key]=len(mesh.vertices);mesh.vertices.append(points[i])
                mesh.uv.append((points[i][axes[0]],points[i][axes[1]]))
            tri.append(ids[key])
        mesh.faces.append((tuple(tri),group))
    # Normalize each planar projection to its shared extents; no authored UVs.
    groups={}
    for (i,g),j in ids.items():groups.setdefault(g,[]).append(j)
    for g,indices in groups.items():
        lo=[min(mesh.uv[i][k] for i in indices) for k in (0,1)]
        hi=[max(mesh.uv[i][k] for i in indices) for k in (0,1)]
        for i in indices:mesh.uv[i]=tuple((mesh.uv[i][k]-lo[k])/(hi[k]-lo[k]) if hi[k]>lo[k] else 0. for k in (0,1))
    validate_mesh(mesh);quality=audit(mesh)
    if any(quality[k] for k in ("boundary_edges","nonmanifold_edges","degenerate_triangles","duplicate_triangles")):
        raise ValueError("Solid failed topology audit")
    return mesh,{"backend":"manifold3d","volume":volume,"geometry_audit":quality,
                "status":"original solid with provisional planar UVs; review materials and collision",**mesh.stats()}
