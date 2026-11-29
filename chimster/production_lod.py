"""Conservative, non-destructive asset LOD ladder with explicit missed targets."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from math import isfinite
import json,re,shutil
from .asset_forge import Session
from .asset_project import load,save
from .reference_reduce import reduce_mesh
from .reference_quality import audit

def ladder(mesh,ratios=(.75,.5,.25),error_fraction=.02):
    if not isinstance(ratios,(tuple,list)) or not 1<=len(ratios)<=4 or any(type(v) not in (int,float) or not isfinite(v) or not .1<=v<1 for v in ratios):
        raise ValueError("Expected 1–4 reduction ratios")
    if any(a<=b for a,b in zip(ratios,ratios[1:])):raise ValueError("Ratios must decrease")
    if type(error_fraction) not in (int,float) or not isfinite(error_fraction) or not 0<error_fraction<=.1:
        raise ValueError("Invalid LOD error limit")
    results=[];previous=len(mesh.faces)
    # Each tier is derived from the original, not from an already simplified tier.
    # This prevents compounding the per-vertex displacement budget.
    for level,ratio in enumerate(ratios,1):
        candidate,report=reduce_mesh(mesh,ratio,error_fraction,rounds=24)
        count=len(candidate.faces)
        if count>=previous:
            report={**report,"status":"omitted: no improvement over preceding tier"}
            results.append((None,{"level":level,"requested_ratio":ratio,**report}));continue
        previous=count
        results.append((candidate,{"level":level,"requested_ratio":ratio,**report,
                                   "geometry_audit":audit(candidate),"review_required":True}))
    return results

def build(source,output,ratios=(.75,.5,.25),error_fraction=.02):
    source=Path(source).resolve();root=Path(output)
    if root.exists() or root.is_symlink():raise FileExistsError(root)
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,56}",source.stem):raise ValueError("Invalid asset name")
    original=load(source);tiers=ladder(original.mesh,ratios,error_fraction)
    root.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=root.parent) as temp:
        stage=Path(temp)/"lod";stage.mkdir()
        if any(m is not None for m,_ in tiers):
            paths={v[f].replace(chr(92),"/") for v in original.materials.values() for f in ("diffuse","normal") if v[f]}
            for name in sorted(paths):
                src=(source.parent/name).resolve()
                if not src.is_relative_to(source.parent) or not src.is_file() or src.stat().st_size>64*1024*1024:
                    raise ValueError("Missing or invalid material texture")
                dest=stage/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dest)
        reports=[]
        for candidate,r in tiers:
            row=dict(r)
            if candidate is not None:
                s=Session(candidate);s.materials=deepcopy(original.materials)
                filename=source.stem+"_lod"+str(r["level"])+".casset"
                save(s,stage/filename);row["file"]=filename
            reports.append(row)
        report={"schema":"chimster.production-lod.v1","source_triangles":len(original.mesh.faces),"tiers":reports,
                "status":"portable LOD candidates; native registration and visual review required",
                "collision":"not transferred to distant visual meshes"}
        (stage/"manifest.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        root.mkdir()
        for p in stage.iterdir():p.rename(root/p.name)
    return report
