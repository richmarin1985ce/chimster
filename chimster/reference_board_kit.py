"""Game-neutral, reviewed concept-board to editable kit production."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import json
from PIL import Image,ImageOps
from .reference_describer import inspect,extract
from .reference_forge import build,VIEWS

OPPOSITE={"front":"back","back":"front","right":"left","left":"right","top":"bottom","bottom":"top"}

def plan(spec,source,mode="strict"):
    review=inspect(spec,source)
    if mode not in ("strict","symmetric","structural"):raise ValueError("Unknown inference mode")
    rows=[]
    for a,r in zip(spec["assets"],review["assets"]):
        views={k:v for k,v in a.get("views",{}).items() if k in VIEWS}
        inferred={};warnings=list(r["warnings"])
        if mode!="strict":
            axes=a.get("approved_symmetry",[])
            if not isinstance(axes,list) or any(v not in ("x","y","z") for v in axes):
                raise ValueError("Unknown approved symmetry axis")
            for view in tuple(views):
                axis="xyz"[VIEWS[view][0]]
                opposite=OPPOSITE[view]
                if axis in axes and opposite not in views:
                    inferred[opposite]={"source":view,"operation":"flip_vertical" if axis=="z" else "flip_horizontal",
                                        "confidence":"derived","assumption":"approved reflection across "+axis+" midplane"}
        known=set(views)|set(inferred)
        ready=a.get("calibration_reviewed") is True and r["dimensions_known"] and {"front","right","top"}<=known
        extrusion=(mode=="structural" and a.get("approved_extrusion") is True and set(views)=={"front"}
                   and a.get("calibration_reviewed") is True and r["dimensions_known"])
        if extrusion:
            inferred={};ready=True
            warnings.append("Constant-depth extrusion; back and thickness not observed.")
        rows.append({"asset":a["asset"],"observed":sorted(views),"inferred":inferred,
                     "ready":ready,"method":"approved front extrusion" if extrusion else "visual hull",
                     "warnings":warnings})
    return {"mode":mode,"assets":rows,"ready_count":sum(r["ready"] for r in rows),
            "source_sha256":review["source_sha256"],"status":"inferred surfaces are review candidates, not measured geometry"}

def run(spec,source,output,mode="strict",resolution=32,texture_size=256):
    proposal=plan(spec,source,mode)
    if not proposal["ready_count"]:raise ValueError("No calibrated assets ready")
    root=Path(output)
    if root.exists() or root.is_symlink():raise FileExistsError(root)
    root.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=root.parent) as tmp:
        stage=Path(tmp)/"kit";stage.mkdir()
        refs=stage/"references";extract(spec,source,refs)
        reports=[]
        for a,p in zip(spec["assets"],proposal["assets"]):
            if not p["ready"]:continue
            views={}
            for v in p["observed"]:
                e=a["views"][v]
                views[v]={"file":a["asset"]+"_"+v+".png","background":e.get("background","auto"),
                          "tolerance":e.get("tolerance",32)}
            for v,e in p["inferred"].items():
                prior=views[e["source"]]
                name=a["asset"]+"_"+v+"_inferred.png"
                with Image.open(refs/prior["file"]) as im:
                    (ImageOps.flip(im) if e["operation"]=="flip_vertical" else ImageOps.mirror(im)).save(refs/name)
                views[v]={**prior,"file":name}
            job={"schema":"chimster.reference.v1","asset":a["asset"],"dimensions":a["dimensions"],
                 "views":views,"resolution":resolution,"texture_size":texture_size,
                 "surface":a.get("surface","block"),"alignment":a.get("alignment","none"),"conform":True,
                 "sockets":{}}
            _,r=build(job,refs,stage/a["asset"])
            r["provenance"]=p
            (stage/a["asset"]/"manifest.json").write_text(json.dumps(r,indent=2),encoding="utf-8")
            reports.append(r)
        report={**proposal,"schema":"chimster.board-kit.result.v1","modules":reports,
                "skipped":[r for r in proposal["assets"] if not r["ready"]],
                "status":"editable game-neutral candidates; review prior to native export"}
        (stage/"kit-manifest.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        stage.rename(root)
    return report

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("description",type=Path);p.add_argument("source",type=Path);p.add_argument("output",type=Path)
    p.add_argument("--mode",choices=("strict","symmetric","structural"),default="strict")
    a=p.parse_args();print(json.dumps(run(json.loads(a.description.read_text(encoding="utf-8")),a.source,a.output,a.mode),indent=2))
if __name__=="__main__":main()
