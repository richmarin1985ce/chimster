"""Exact axis-aligned collision decomposition for unchamfered box CSG.

Creates review candidates from the same operation recipe as architectural geometry.
Rejects bevels rather than filling an opening with a bounding box.
"""
from .production_solid import vector
from .collision_materials import validate

def collision(spec,material="stone",game="newvegas"):
    if spec.get("schema")!="chimster.architecture-solid.v1":raise ValueError("Expected architectural solid job")
    rows=spec["operations"]
    if not isinstance(rows,list) or not 1<=len(rows)<=64:raise ValueError("Invalid operation count")
    operations=[];planes=[set(),set(),set()]
    for r in rows:
        op=r["op"]
        if op not in ("add","subtract","intersect") or not operations and op!="add" or r.get("bevel",0)!=0:
            raise ValueError("Collision decomposition requires unchamfered box operations")
        lo=vector(r["origin"]);size=vector(r["size"],True);hi=tuple(a+b for a,b in zip(lo,size))
        operations.append((op,lo,hi))
        for k in range(3):planes[k].update((lo[k],hi[k]))
    p=[sorted(v) for v in planes];nx,ny,nz=(len(v)-1 for v in p)
    if nx*ny*nz*len(operations)>2000000:raise ValueError("Collision subdivision work budget")
    solid=set()
    for z in range(nz):
        for y in range(ny):
            for x in range(nx):
                point=tuple((p[k][i]+p[k][i+1])/2 for k,i in enumerate((x,y,z)))
                filled=False
                for op,lo,hi in operations:
                    inside=all(a<v<b for a,v,b in zip(lo,point,hi))
                    filled=(filled or inside) if op=="add" else (filled and not inside) if op=="subtract" else (filled and inside)
                if filled:solid.add((x,y,z))
    boxes=[]
    while solid:
        x,y,z=min(solid);a,b,c=x+1,y+1,z+1
        while (a,y,z) in solid:a+=1
        while all((i,b,z) in solid for i in range(x,a)):b+=1
        while all((i,j,c) in solid for i in range(x,a) for j in range(y,b)):c+=1
        for i in range(x,a):
            for j in range(y,b):
                for k in range(z,c):solid.remove((i,j,k))
        boxes.append({"id":"solid_"+str(len(boxes)),"min":[p[0][x],p[1][y],p[2][z]],
                      "max":[p[0][a],p[1][b],p[2][c]],"material":material})
        if len(boxes)>256:raise ValueError("Collision box budget exceeded")
    recipe={"kind":"compound_aabb","boxes":boxes,"list_material":material,
            "status":"review required: exact unchamfered recipe decomposition, not retail validation"}
    validate(recipe,game)
    return recipe
