"""Batch orthographic modular sheets through the same Reference Forge pipeline."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import re
from PIL import Image
from .reference_forge import build, VIEWS, MAX_PIXELS

def compile_jobs(spec, source_dir):
    if spec.get("schema")!="chimster.reference-kit.v1":raise ValueError("Unknown kit schema")
    assets=spec["assets"]
    if not isinstance(assets,list) or not 1<=len(assets)<=24:raise ValueError("Expected 1–24 modules")
    names=set()
    for a in assets:
        name=a["asset"]
        if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",name) or name.casefold() in names:
            raise ValueError("Invalid or duplicate module ID")
        names.add(name.casefold())
    grid=spec["grid"]
    if len(grid)!=2 or any(type(n) is not int or not 1<=n<=12 for n in grid):
        raise ValueError("Invalid sheet grid")
    cols,rows=grid
    if len(assets)>cols*rows:raise ValueError("Modules exceed grid")
    sheets=spec["sheets"]
    if not isinstance(sheets,dict) or set(sheets)-set(VIEWS) or (set(sheets)!={"front"} and not {"front","right","top"}<=set(sheets)):
        raise ValueError("Supply front, or front/right/top sheets")
    base=Path(source_dir).resolve()
    sizes={}
    for view,entry in sheets.items():
        path=(base/entry["file"]).resolve()
        if not path.is_relative_to(base) or not path.is_file() or path.stat().st_size>32*1024*1024:
            raise ValueError("Expected bounded local sheet")
        with Image.open(path) as im:
            w,h=im.size
            if w*h>MAX_PIXELS or w%cols or h%rows or min(w//cols,h//rows)<8:
                raise ValueError("Sheet must divide into equal cells of at least 8 pixels")
        sizes[view]=(w//cols,h//rows)
    seen=set(); jobs=[]
    for i,a in enumerate(assets):
        cell=a.get("cell",i)
        if type(cell) is not int or not 0<=cell<cols*rows or cell in seen:raise ValueError("Invalid or duplicate sheet cell")
        seen.add(cell);x,y=cell%cols,cell//cols
        views={}
        for view,entry in sheets.items():
            w,h=sizes[view]
            views[view]={**entry,"crop":[x*w,y*h,(x+1)*w,(y+1)*h]}
        jobs.append({"schema":"chimster.reference.v1","asset":a["asset"],"dimensions":a["dimensions"],
                     "views":views,"resolution":spec.get("resolution",32),
                     "surface":a.get("surface",spec.get("surface","block")),
                     "alignment":a.get("alignment",spec.get("alignment","none")),
                     "conform":a.get("conform",spec.get("conform",False)),
                     "reduction":a.get("reduction",spec.get("reduction")),
                     "seams":a.get("seams",spec.get("seams")),
                     "sockets":a.get("sockets",spec.get("sockets")),
                     "texture_size":spec.get("texture_size",256),
                     "materials":{**spec.get("materials",{}),**a.get("materials",{})}})
    return jobs

def build_kit(spec, source_dir, output):
    jobs=compile_jobs(spec,source_dir)
    root=Path(output)
    if root.exists():raise FileExistsError(root)
    root.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=root.parent) as temp:
        stage=Path(temp)/"kit";stage.mkdir()
        results=[]
        for job in jobs:
            _,report=build(job,source_dir,stage/job["asset"])
            results.append(report)
        (stage/"kit-manifest.json").write_text(json.dumps({"schema":"chimster.reference-kit.result.v1",
            "modules":results,"status":"approximate editable assets; native review required"},indent=2),encoding="utf-8")
        root.mkdir()
        for entry in stage.iterdir():entry.rename(root/entry.name)
    return results

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("job",type=Path);p.add_argument("output",type=Path)
    a=p.parse_args()
    print(json.dumps(build_kit(json.loads(a.job.read_text(encoding="utf-8")),a.job.parent,a.output),indent=2))
if __name__=="__main__":main()
