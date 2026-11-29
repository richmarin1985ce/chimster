"""Optional xatlas UV backend. Keep source texture coordinates until rebaked."""
from collections import Counter,defaultdict,deque
from math import isfinite
from .flora import Mesh
from .lod import validate_mesh

def unwrap(mesh, resolution=1024, padding=4):
    if type(resolution) is not int or resolution not in (256,512,1024,2048,4096):raise ValueError("Invalid atlas resolution")
    if type(padding) is not int or not 2<=padding<=16:raise ValueError("Invalid atlas padding")
    validate_mesh(mesh)
    if max(len(mesh.vertices),len(mesh.faces))>60000:raise ValueError("UV atlas geometry budget")
    if mesh.colors:raise ValueError("Vertex color transfer not implemented")
    try:
        import numpy as np
        import xatlas
    except ImportError as exc:raise RuntimeError("Optional xatlas backend not installed") from exc
    vertices=np.asarray(mesh.vertices,dtype=np.float32)
    triangles=np.asarray([t for t,g in mesh.faces],dtype=np.uint32)
    atlas=xatlas.Atlas()
    atlas.add_mesh(vertices,triangles)
    options=xatlas.PackOptions();options.resolution=resolution;options.padding=padding
    atlas.generate(pack_options=options)
    mapping,indices,uvs=atlas[0]
    if atlas.atlas_count!=1:raise ValueError("Multiple atlas pages not supported")
    if max(len(mapping),len(indices))>120000 or len(indices)!=len(triangles):raise ValueError("Unexpected atlas output size")
    old=[int(i) for i in mapping];new_uv=[tuple(float(v) for v in p) for p in uvs]
    if any(not 0<=i<len(mesh.vertices) for i in old) or len(new_uv)!=len(old):raise ValueError("Invalid atlas mapping")
    if any(len(p)!=2 or any(not isfinite(v) or not 0<=v<=1 for v in p) for p in new_uv):raise ValueError("Invalid atlas UV")
    # Resolve each output triangle against the original oriented triangle,
    # allowing cyclic rotation but never winding reversal or group reassignment.
    def key(t):return min(tuple(t[i:]+t[:i]) for i in range(3))
    source=defaultdict(deque)
    for t,g in mesh.faces:source[key(list(t))].append(g)
    faces=[]
    for t in indices:
        t=tuple(int(i) for i in t)
        if len(t)!=3 or any(not 0<=i<len(old) for i in t):raise ValueError("Invalid atlas triangle")
        k=key([old[i] for i in t])
        if not source[k]:raise ValueError("Atlas changed triangle topology or winding")
        faces.append((t,source[k].popleft()))
    if any(source.values()):raise ValueError("Atlas lost source triangles")
    result=Mesh([mesh.vertices[i] for i in old],new_uv,faces)
    validate_mesh(result)
    return result,{"backend":"xatlas","atlas_width":atlas.width,"atlas_height":atlas.height,
                   "padding":padding,"source_vertex_indices":old,
                   "source_uv":[mesh.uv[i] for i in old],"triangles":len(faces),
                   "texture_rebake_required":True}
