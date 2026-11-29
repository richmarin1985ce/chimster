"""Explicit construction graph for game-neutral structural completion.

A vision assistant or user supplies observed boxes and approved rules.
All added geometry retains provenance; no physical engineering claims.
"""
from math import isfinite
from .flora import Mesh
from .reference_quality import audit

def vec(v,positive=False):
    if not isinstance(v,(tuple,list)) or len(v)!=3 or any(type(x) not in (int,float) or not isfinite(x) or abs(x)>10000 or (positive and x<=0) for x in v):
        raise ValueError("Invalid construction vector")
    return tuple(v)

def generate(spec):
    if spec.get("schema")!="chimster.construction-graph.v1":raise ValueError("Unknown construction graph")
    parts=spec["parts"];rules=spec.get("rules",[])
    if not isinstance(parts,list) or not 1<=len(parts)<=128 or not isinstance(rules,list) or len(rules)>128:
        raise ValueError("Construction graph budget")
    import re
    rows={}
    def add(name,origin,size,material,confidence,source):
        if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}",name) or name.casefold() in {k.casefold() for k in rows}:
            raise ValueError("Invalid or repeated part ID")
        if not isinstance(material,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",material):raise ValueError("Invalid material")
        if len(rows)>=512:raise ValueError("Expanded part budget")
        rows[name]={"id":name,"origin":vec(origin),"size":vec(size,True),"material":material,"confidence":confidence,"source":source}
    for p in parts:
        if p.get("confidence") not in ("observed","derived","speculative"):raise ValueError("Explicit part confidence required")
        if p["confidence"]!="observed" and p.get("approved") is not True:raise ValueError("Unapproved inferred part")
        add(p["id"],p["origin"],p["size"],p["material"],p["confidence"],p.get("source","descriptor"))
    for rule in rules:
        if rule.get("approved") is not True:raise ValueError("Unapproved construction rule")
        p=rows[rule["source"]];o=p["origin"];s=p["size"]
        name=rule["id"]
        if rule["kind"]=="mirror":
            axis=rule["axis"]
            if axis not in ("x","y","z"):raise ValueError("Unknown mirror axis")
            plane=rule["plane"]
            if type(plane) not in (int,float) or not isfinite(plane):raise ValueError("Invalid symmetry plane")
            k="xyz".index(axis);new=list(o);new[k]=2*plane-o[k]-s[k]
            add(name,new,s,p["material"],"derived",p["id"])
        elif rule["kind"]=="repeat":
            step=vec(rule["step"]);count=rule["count"]
            if type(count) is not int or not 1<=count<=64 or not any(step):raise ValueError("Invalid repetition")
            for i in range(1,count+1):
                add(name+"_"+str(i),[a+i*b for a,b in zip(o,step)],s,p["material"],"derived",p["id"])
        else:raise ValueError("Unknown construction rule")
    mesh=Mesh()
    for p in rows.values():
        x,y,z=p["origin"];w,d,h=p["size"]
        pts=[(x,y,z),(x+w,y,z),(x+w,y+d,z),(x,y+d,z),(x,y,z+h),(x+w,y,z+h),(x+w,y+d,z+h),(x,y+d,z+h)]
        for ids in ((3,2,1,0),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7)):
            mesh.add([pts[i] for i in ids],[(0,0),(1,0),(1,1),(0,1)],[(0,1,2),(0,2,3)],p["material"])
    return mesh,{"parts":list(rows.values()),"geometry_audit":audit(mesh),**mesh.stats(),
                 "status":"explicit box construction candidate; overlapping components are not Boolean fused"}
