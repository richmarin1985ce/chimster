"""Conform exact-position T-junctions on grid-aligned reference triangles.

A conservative triangle remesher, not automatic quad flow or general topology repair.
"""
from collections import defaultdict
from bisect import bisect_left,bisect_right
from .flora import Mesh
from .reference_quality import audit

def conform(mesh):
    before=audit(mesh)
    if mesh.colors:raise ValueError("Unsupported vertex color channel")
    if before["degenerate_triangles"] or before["duplicate_triangles"] or before["nonmanifold_edges"]:
        return mesh,{"status":"skipped defective input","triangles_before":len(mesh.faces),"triangles_after":len(mesh.faces)}
    lines=defaultdict(set)
    for p in mesh.vertices:
        for axis in range(3):
            key=(axis,tuple(p[k] for k in range(3) if k!=axis))
            lines[key].add(p[axis])
    lines={k:sorted(v) for k,v in lines.items()}
    out=Mesh();index={};splits=0
    def add(p,uv,group):
        key=(tuple(p),tuple(uv),group)
        if key not in index:
            index[key]=len(out.vertices);out.vertices.append(key[0]);out.uv.append(key[1])
        return index[key]
    for tri,group in mesh.faces:
        polygon=[]
        for a,b in zip(tri,tri[1:]+tri[:1]):
            p,q=mesh.vertices[a],mesh.vertices[b];u,v=mesh.uv[a],mesh.uv[b]
            polygon.append((p,u))
            axes=[k for k in range(3) if p[k]!=q[k]]
            if len(axes)!=1:continue
            k=axes[0];key=(k,tuple(p[i] for i in range(3) if i!=k))
            values=lines[key];lo,hi=sorted((p[k],q[k]))
            inner=values[bisect_right(values,lo):bisect_left(values,hi)]
            if q[k]<p[k]:inner.reverse()
            for value in inner:
                t=(value-p[k])/(q[k]-p[k])
                r=list(p);r[k]=value
                polygon.append((tuple(r),tuple(x+(y-x)*t for x,y in zip(u,v))))
                splits+=1
        ids=[add(p,u,group) for p,u in polygon]
        if len(ids)==3:out.faces.append((tuple(ids),group))
        else:
            p=tuple(sum(mesh.vertices[i][k] for i in tri)/3 for k in range(3))
            u=tuple(sum(mesh.uv[i][k] for i in tri)/3 for k in range(2))
            centre=add(p,u,group)
            for a,b in zip(ids,ids[1:]+ids[:1]):out.faces.append(((centre,a,b),group))
        if max(len(out.vertices),len(out.faces))>60000:raise ValueError("Conforming topology exceeds mesh budget")
    after=audit(out)
    if any(after[k]>before[k] for k in ("degenerate_triangles","duplicate_triangles","boundary_edges","nonmanifold_edges")) or after["position_connected_components"]!=before["position_connected_components"]:
        return mesh,{"status":"rejected by audit","triangles_before":len(mesh.faces),"triangles_after":len(mesh.faces)}
    return out,{"status":"conformed axis-aligned edges","edge_insertions":splits,
                "triangles_before":len(mesh.faces),"triangles_after":len(out.faces),
                "boundary_edges_before":before["boundary_edges"],"boundary_edges_after":after["boundary_edges"]}
