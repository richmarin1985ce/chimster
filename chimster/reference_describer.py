"""Reviewable semantic description of mixed-layout concept boards.

The descriptor is supplied by a human or external vision assistant; this
module validates and extracts it. It does not claim autonomous OCR or vision.
"""
from pathlib import Path
from hashlib import sha256
from math import isfinite
from tempfile import TemporaryDirectory
import json,re
from PIL import Image
from .reference_forge import MAX_PIXELS,VIEWS

def rect(value,w,h):
    if not isinstance(value,list) or len(value)!=4 or any(type(v) is not int for v in value):
        raise ValueError("Expected pixel rectangle")
    l,t,r,b=value
    if not 0<=l<r<=w or not 0<=t<b<=h:raise ValueError("Rectangle outside source")
    return tuple(value)

def inspect(spec,source):
    if spec.get("schema")!="chimster.kit-description.v1":raise ValueError("Unknown description schema")
    source=Path(source)
    if not source.is_file() or source.stat().st_size>32*1024*1024:raise ValueError("Invalid board file")
    digest=sha256(source.read_bytes()).hexdigest()
    with Image.open(source) as im:
        if im.format not in ("PNG","JPEG","BMP","WEBP") or im.width*im.height>MAX_PIXELS:raise ValueError("Unsupported board")
        w,h=im.size
    if spec.get("source_sha256")!=digest or spec.get("source_size")!=[w,h]:
        raise ValueError("Description does not match exact source image")
    assets=spec["assets"];sections=spec["sections"]
    if not isinstance(assets,list) or not 1<=len(assets)<=24 or not isinstance(sections,list) or not 1<=len(sections)<=32:
        raise ValueError("Description budget exceeded")
    for section in sections:rect(section["crop"],w,h)
    ids=set();reports=[]
    for asset in assets:
        name=asset["asset"]
        if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,55}",name) or name.casefold() in ids:
            raise ValueError("Invalid or duplicate asset ID")
        ids.add(name.casefold());views=asset.get("views",{})
        if not isinstance(views,dict) or set(views)-set(VIEWS)-{"side","perspective"}:raise ValueError("Unknown view")
        for view,entry in views.items():rect(entry["crop"],w,h)
        dims=asset.get("dimensions")
        if dims is not None and (not isinstance(dims,list) or len(dims)!=3 or any(type(v) not in (int,float) or not isfinite(v) or not 0<v<=10000 for v in dims)):
            raise ValueError("Invalid calibrated frame dimensions")
        missing=sorted({"front","right","top"}-set(views))
        ready=not missing and dims is not None and asset.get("calibration_reviewed") is True
        reports.append({"asset":name,"views":sorted(views),"missing_required":missing,
                        "dimensions_known":dims is not None,"ready":ready,
                        "warnings":(["Unspecified side orientation"] if "side" in views else [])+
                                   ([] if ready else ["Review orientation, masks and calibrated full-frame dimensions"])})
    return {"source_sha256":digest,"source_size":[w,h],"assets":reports,
            "ready_count":sum(r["ready"] for r in reports),"status":"review required before reconstruction"}

def extract(spec,source,output):
    report=inspect(spec,source);root=Path(output)
    if root.exists() or root.is_symlink():raise FileExistsError(root)
    root.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=root.parent) as tmp:
        stage=Path(tmp)/"board";stage.mkdir()
        with Image.open(source) as im:
            rgba=im.convert("RGBA")
            for a in spec["assets"]:
                for view,entry in a.get("views",{}).items():
                    rgba.crop(tuple(entry["crop"])).save(stage/(a["asset"]+"_"+view+".png"))
        (stage/"description.json").write_text(json.dumps(spec,indent=2),encoding="utf-8")
        (stage/"review.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        stage.rename(root)
    return report

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("description",type=Path);p.add_argument("source",type=Path);p.add_argument("output",type=Path)
    a=p.parse_args();print(json.dumps(extract(json.loads(a.description.read_text(encoding="utf-8")),a.source,a.output),indent=2))
if __name__=="__main__":main()
