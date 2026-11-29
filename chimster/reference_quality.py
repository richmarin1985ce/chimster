"""Mesh diagnostics for reference assets, preserving per-material UV seams."""
from collections import Counter, defaultdict
from .flora import cross

def audit(mesh):
    # Group exact geometric positions; do not weld UV/material boundaries.
    unique={}; points=[]; mapping=[]
    for v in mesh.vertices:
        p=tuple(v)
        if p not in unique:unique[p]=len(points);points.append(p)
        mapping.append(unique[p])
    edges=Counter(); faces=Counter(); neighbors=defaultdict(set);degenerate=0
    for ids,_ in mesh.faces:
        t=tuple(mapping[i] for i in ids)
        a,b,c=(points[i] for i in t)
        n=cross(tuple(y-x for x,y in zip(a,b)),tuple(y-x for x,y in zip(a,c)))
        if len(set(t))!=3 or not any(n):degenerate+=1;continue
        faces[tuple(sorted(t))]+=1
        for u,v in ((t[0],t[1]),(t[1],t[2]),(t[2],t[0])):
            edges[tuple(sorted((u,v)))]+=1
            neighbors[u].add(v);neighbors[v].add(u)
    remaining=set(neighbors);components=0
    while remaining:
        components+=1;stack=[remaining.pop()]
        while stack:
            for v in neighbors[stack.pop()]:
                if v in remaining:remaining.remove(v);stack.append(v)
    return {"unique_positions":len(points),"seam_or_duplicate_vertices":len(mapping)-len(points),
            "degenerate_triangles":degenerate,"duplicate_triangles":sum(n-1 for n in faces.values()),
            "boundary_edges":sum(n==1 for n in edges.values()),
            "nonmanifold_edges":sum(n>2 for n in edges.values()),
            "position_connected_components":components,
            "note":"Exact-position edge counts only; T-junctions may be reported as open edges. Not a manifold certification."}
