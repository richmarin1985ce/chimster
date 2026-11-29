"""Conservative edge-collapse reduction for reference meshes.

Not a general quad retopologizer. Preserve material/UV seams, open boundaries,
sharp edges and local triangle orientation. Stop rather than force a budget.
"""
from collections import Counter, defaultdict
from math import ceil, dist, isfinite, sqrt
from .flora import Mesh, cross
from .reference_quality import audit

def normal(a,b,c):
    return cross(tuple(y-x for x,y in zip(a,b)),tuple(y-x for x,y in zip(a,c)))

def dot(a,b):return sum(x*y for x,y in zip(a,b))
def edge(a,b):return (min(a,b),max(a,b))

def reduce_mesh(mesh, ratio=.5, error_fraction=.02, rounds=12):
    if type(ratio) not in (int,float) or not isfinite(ratio) or not .1<=ratio<=1:
        raise ValueError("Reduction ratio must be 0.1–1")
    if type(error_fraction) not in (int,float) or not isfinite(error_fraction) or not 0<error_fraction<=.1:
        raise ValueError("Error fraction must be >0 and <=0.1")
    if type(rounds) is not int or not 1<=rounds<=24:raise ValueError("Invalid reduction rounds")
    if not mesh.vertices or not mesh.faces or len(mesh.vertices)>60000 or len(mesh.faces)>60000:
        raise ValueError("Invalid reduction geometry budget")
    if mesh.colors:raise ValueError("Reference reduction does not support vertex colors")
    before=audit(mesh)
    verts=list(map(tuple,mesh.vertices));uv=list(map(tuple,mesh.uv))
    faces=list(mesh.faces);original=len(faces);target=max(4,ceil(original*ratio))
    diagonal=sqrt(sum((max(p[k] for p in verts)-min(p[k] for p in verts))**2 for k in range(3)))
    limit=diagonal*error_fraction
    radius=[0.]*len(verts);collapsed=0
    # Reject input defects instead of trying to repair unrelated topology.
    if before["degenerate_triangles"] or before["duplicate_triangles"] or before["nonmanifold_edges"]:
        return mesh,{"status":"skipped defective input","triangles_before":original,"triangles_after":original,
                     "target":target,"collapses":0,"max_displacement_bound":0.}
    for _ in range(rounds):
        if len(faces)<=target:break
        incident=defaultdict(set);links=defaultdict(set);edges=defaultdict(list);normals=[]
        for i,(t,group) in enumerate(faces):
            a,b,c=t;normals.append(normal(*(verts[j] for j in t)))
            for v in t:incident[v].add(i)
            for a,b in ((a,b),(b,c),(c,a)):
                edges[edge(a,b)].append(i);links[a].add(b);links[b].add(a)
        positions=Counter(verts[i] for i in incident)
        pinned={i for i in incident if positions[verts[i]]>1}
        for (a,b),adj in edges.items():
            sharp=len(adj)!=2
            if not sharp:
                i,j=adj;ni,nj=normals[i],normals[j]
                sharp=faces[i][1]!=faces[j][1] or dot(ni,nj)<.70710678*sqrt(dot(ni,ni)*dot(nj,nj))
            if sharp:pinned.update((a,b))
        candidates=[]
        for (a,b),adj in edges.items():
            if a in pinned or b in pinned or len(adj)!=2:continue
            opposite={v for i in adj for v in faces[i][0] if v not in (a,b)}
            if len(opposite)!=2 or links[a]&links[b]!=opposite:continue
            p=tuple((x+y)*.5 for x,y in zip(verts[a],verts[b]))
            bound=max(radius[a]+dist(verts[a],p),radius[b]+dist(verts[b],p))
            if bound>limit:continue
            candidates.append((dist(verts[a],verts[b]),a,b,p,bound))
        used=set();replace={};removed=set();chosen=0
        for _,a,b,p,bound in sorted(candidates):
            if len(faces)-2*chosen-2<target:break
            neighborhood={a,b}|links[a]|links[b]
            if used&neighborhood:continue
            adj=set(edges[(a,b)]);valid=True;seen=set()
            for i in (incident[a]|incident[b])-adj:
                t=tuple(a if v==b else v for v in faces[i][0])
                key=tuple(sorted(t))
                if len(set(t))!=3 or key in seen:valid=False;break
                seen.add(key)
                n=normal(*(p if v==a else verts[v] for v in t));old=normals[i]
                # Limit area loss and normal rotation.
                if dot(n,n)<.0225*dot(old,old) or dot(n,old)<=.70710678*sqrt(dot(n,n)*dot(old,old)):
                    valid=False;break
            if not valid:continue
            used.update(neighborhood);removed.update(adj);replace[b]=a
            verts[a]=p;uv[a]=tuple((x+y)*.5 for x,y in zip(uv[a],uv[b]));radius[a]=bound
            chosen+=1
        if not chosen:break
        faces=[(tuple(replace.get(v,v) for v in t),g) for i,(t,g) in enumerate(faces) if i not in removed]
        collapsed+=chosen
    active=sorted({v for t,_ in faces for v in t});mapping={v:i for i,v in enumerate(active)}
    out=Mesh([verts[v] for v in active],[uv[v] for v in active],
             [(tuple(mapping[v] for v in t),g) for t,g in faces])
    after=audit(out)
    if (any(after[k]>before[k] for k in ("degenerate_triangles","duplicate_triangles","boundary_edges","nonmanifold_edges"))
            or after["position_connected_components"]!=before["position_connected_components"]
            or set(g for _,g in faces)!=set(g for _,g in mesh.faces)):
        return mesh,{"status":"rejected by topology audit","triangles_before":original,"triangles_after":original,
                     "target":target,"collapses":0,"max_displacement_bound":0.}
    return out,{"status":"target met" if len(faces)<=target else "stopped at protected features or error limit",
                "triangles_before":original,"triangles_after":len(faces),"target":target,"collapses":collapsed,
                "max_displacement_bound":max((radius[v] for v in active),default=0.),
                "error_limit":limit,"note":"Vertex displacement bound, not a full surface Hausdorff error."}
