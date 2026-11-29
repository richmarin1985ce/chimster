"""Socket-linked reference module assemblies and portable scene output.

No native plugin edits, no implicit installation. All transforms are exact
quarter-turn yaw and translations in the source model's units.
"""
from pathlib import Path
from math import isfinite, floor, ceil
from tempfile import TemporaryDirectory
import re,json
from .scene import Scene,Instance
from .reference_sockets import propose,translation

def ident(value):
    if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,47}",value):
        raise ValueError("Expected safe assembly ID")
    return value

def point(v):
    if not isinstance(v,(list,tuple)) or len(v)!=3 or any(type(n) not in (int,float) or not isfinite(n) or abs(n)>1e7 for n in v):
        raise ValueError("Invalid assembly position")
    return tuple(v)

def yaw_value(v):
    if type(v) is not int or v not in (0,90,180,270):raise ValueError("Yaw must be 0, 90, 180 or 270")
    return v

def rotate(p,yaw):
    x,y,z=p
    return ((x,y,z),(-y,x,z),(-x,-y,z),(y,-x,z))[yaw_value(yaw)//90]

def transform_socket(socket,yaw,origin):
    n=rotate(socket["normal"],yaw)
    p=rotate(socket["position"],yaw)
    axes=[next(i for i,x in enumerate(rotate(tuple(int(j==a) for j in range(3)),yaw)) if x)
          for a in socket["tangent_axes"]]
    spans=sorted(zip(axes,socket["face_span"]))
    return {**socket,"normal":list(n),"position":[a+b for a,b in zip(p,origin)],
            "tangent_axes":[a for a,_ in spans],"face_span":[s for _,s in spans]}

def aabb(mesh,yaw,origin):
    pts=[tuple(a+b for a,b in zip(rotate(p,yaw),origin)) for p in mesh.vertices]
    return [[min(p[i] for p in pts) for i in range(3)],[max(p[i] for p in pts) for i in range(3)]]

def plan(spec,assets):
    if spec.get("schema")!="chimster.reference-assembly.v1":raise ValueError("Unknown assembly schema")
    rows=spec["instances"]
    if not isinstance(rows,list) or not 1<=len(rows)<=256:raise ValueError("Expected 1–256 instances")
    names=set();instances={};bounds={};links=[];used=set()
    sockets={k:{s["id"]:s for s in propose(m)} for k,m in assets.items()}
    for row in rows:
        name=ident(row["id"]);asset=ident(row["asset"])
        if name.casefold() in names or asset not in assets:raise ValueError("Duplicate instance or unknown asset")
        names.add(name.casefold());yaw=yaw_value(row.get("yaw",0))
        if "attach" in row:
            if "position" in row:raise ValueError("Choose attachment or explicit position")
            link=row["attach"];parent=link["to"]
            if parent not in instances:raise ValueError("Attach only to a prior instance")
            fixed=instances[parent]
            f,m=link["target_socket"],link["socket"]
            if f not in sockets[fixed.asset] or m not in sockets[asset]:raise ValueError("Unknown or unsupported socket")
            if (parent,f) in used:raise ValueError("Socket already occupied")
            fs=sockets[fixed.asset][f];ms=sockets[asset][m]
            if fs["overlap_possible"] or ms["overlap_possible"]:raise ValueError("Ambiguous socket support")
            a=transform_socket(fs,int(fixed.yaw),(fixed.x,fixed.y,fixed.z))
            b=transform_socket(ms,yaw,(0,0,0))
            origin=point(translation(a,b)["translation"])
            used.update(((parent,f),(name,m)))
            links.append({"from":parent,"target_socket":f,"to":name,"socket":m,"review_required":True})
        else:origin=point(row["position"])
        box=aabb(assets[asset],yaw,origin)
        for other,old in bounds.items():
            overlap=[min(box[1][i],old[1][i])-max(box[0][i],old[0][i]) for i in range(3)]
            if all(v>1e-7 for v in overlap):raise ValueError("Bounding-box overlap: "+name+" / "+other)
        bounds[name]=box
        instances[name]=Instance(name,asset,*origin,yaw=yaw)
    scene=Scene({i.asset:assets[i.asset] for i in instances.values()},instances.values())
    report={"schema":"chimster.reference-assembly.result.v1","links":links,
            "bounds":bounds,"instances":[vars(i) for i in scene.instances],
            "status":"portable assembly candidate; bounding-box overlap screening only",
            "review_required":True}
    return scene,report

def world_content(scene,models,metres_per_model_unit,origin_m,game_units_per_model_unit):
    """Adapt to the existing experimental FNV writer's static/placement contract.
    Model paths refer to separately exported NIFs; no NIF is created here.
    """
    from .fnv_content import static
    if type(metres_per_model_unit) not in (int,float) or not isfinite(metres_per_model_unit) or not 0<metres_per_model_unit<=10000:
        raise ValueError("Explicit metres per model unit required")
    if type(game_units_per_model_unit) not in (int,float) or not isfinite(game_units_per_model_unit) or not 0<game_units_per_model_unit<=100000:
        raise ValueError("Explicit NIF export scale required")
    origin=point(origin_m);statics=[];ids={}
    if set(models)!=set(scene.assets):raise ValueError("Explicit native model path required for every asset")
    for asset in sorted(scene.assets):
        key=ident(asset);base=ident("RF_"+key) if len(key)<=45 else None
        if not base:raise ValueError("Asset ID too long for native adapter")
        lo,hi=aabb(scene.assets[asset],0,(0,0,0))
        native_bounds=[floor(v*game_units_per_model_unit) for v in lo]+[ceil(v*game_units_per_model_unit) for v in hi]
        row={"id":base,"model":models[asset],"bounds":native_bounds}
        static(0x800,row) # use existing writer validation; no output
        statics.append(row);ids[asset]=base
    placements=[]
    for i in scene.instances:
        x,y,z=point([a+b*metres_per_model_unit for a,b in zip(origin,(i.x,i.y,i.z))])
        placements.append({"id":"RFI_"+ident(i.id),"base":ids[i.asset],"x_m":x,"y_m":y,"z_m":z,"yaw":i.yaw,"scale":i.scale})
    return {"statics":statics,"placements":placements}

def build(spec,source_dir,output):
    from .asset_project import load
    base=Path(source_dir).resolve();assets={}
    if not isinstance(spec.get("assets"),dict) or not 1<=len(spec["assets"])<=24:
        raise ValueError("Expected 1–24 asset projects")
    for key,name in spec["assets"].items():
        ident(key);path=(base/name).resolve()
        if not path.is_relative_to(base):raise ValueError("Asset path outside job directory")
        assets[key]=load(path).mesh
    scene,report=plan(spec,assets)
    root=Path(output)
    if root.exists():raise FileExistsError(root)
    root.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=root.parent) as tmp:
        stage=Path(tmp)/"assembly";stage.mkdir()
        scene.save(stage/"assembly.json")
        if (stage/"assembly.json").stat().st_size>64*1024*1024:raise ValueError("Scene exceeds loader budget")
        if "fnv" in spec:
            f=spec["fnv"];content=world_content(scene,f["models"],f["metres_per_model_unit"],f["origin_m"],f["game_units_per_model_unit"])
            (stage/"fnv-content.json").write_text(json.dumps(content,indent=2,allow_nan=False),encoding="utf-8")
            report["fnv_status"]="content candidate only; native NIFs, terrain and target verification required"
        (stage/"manifest.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
        root.mkdir()
        for item in stage.iterdir():item.rename(root/item.name)
    return scene,report

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("job",type=Path);p.add_argument("output",type=Path)
    a=p.parse_args();_,r=build(json.loads(a.job.read_text(encoding="utf-8")),a.job.parent,a.output)
    print(json.dumps(r,indent=2))
if __name__=="__main__":main()
