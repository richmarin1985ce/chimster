"""Discover separated assets on reference sheets without a predefined grid.

Conservative whitespace segmentation. Ambiguous or touching objects require
explicit crop rectangles; never infer missing physical dimensions.
"""
from pathlib import Path
from math import isfinite
from PIL import Image,ImageChops
from .reference_forge import VIEWS,MAX_PIXELS

def mask_sheet(path,tolerance=32):
    if type(tolerance) is not int or not 0<=tolerance<=100:raise ValueError("Invalid tolerance")
    with Image.open(path) as im:
        if im.format not in ("PNG","JPEG","BMP","WEBP") or im.width*im.height>MAX_PIXELS:
            raise ValueError("Unsupported or oversized sheet")
        rgba=im.convert("RGBA")
    alpha=rgba.getchannel("A")
    if alpha.getextrema()[0]<128:
        return alpha.point(lambda v:255 if v>=128 else 0)
    rgb=rgba.convert("RGB");w,h=rgb.size
    corners=[rgb.getpixel(p) for p in ((0,0),(w-1,0),(0,h-1),(w-1,h-1))]
    bg=tuple(sorted(c[k] for c in corners)[1] for k in range(3))
    if any(max(abs(a-b) for a,b in zip(c,bg))>tolerance for c in corners):
        raise ValueError("Nonuniform sheet background; supply explicit crops or alpha")
    r,g,b=ImageChops.difference(rgb,Image.new("RGB",rgb.size,bg)).split()
    return ImageChops.lighter(ImageChops.lighter(r,g),b).point(lambda v:255 if v>tolerance else 0)

def spans(values,gap):
    result=[];start=None;last=None
    for i,v in enumerate(values):
        if not v:continue
        if start is None:start=i
        elif i-last>gap:
            result.append((start,last+1));start=i
        last=i
    if start is not None:result.append((start,last+1))
    return result

def discover(path,tolerance=32,gap=8,padding=4):
    if type(gap) is not int or not 2<=gap<=128 or type(padding) is not int or not 2<=padding<=64:
        raise ValueError("Invalid segmentation parameters")
    m=mask_sheet(path,tolerance);w,h=m.size
    if m.getbbox() is None:raise ValueError("Empty reference sheet")
    # Explicit row bands, then column bands. Disconnected parts without a
    # sufficiently large gap stay together. Text labels are not understood.
    row_values=m.resize((1,h),Image.Resampling.BOX).getdata()
    rows=spans(row_values,gap);result=[]
    for top,bottom in rows:
        band=m.crop((0,top,w,bottom))
        cols=spans(band.resize((w,1),Image.Resampling.BOX).getdata(),gap)
        row=[]
        for left,right in cols:
            bbox=m.crop((left,top,right,bottom)).getbbox()
            if bbox is None:continue
            l,t,r,b=bbox;l+=left;r+=left;t+=top;b+=top
            if min(r-l,b-t)<8:raise ValueError("Tiny region or label detected; review sheet")
            if l<padding or t<padding or r+padding>w or b+padding>h:
                raise ValueError("Asset touches sheet boundary")
            crop=(l-padding,t-padding,r+padding,b+padding)
            if any(max(crop[0],q[0])<min(crop[2],q[2]) and max(crop[1],q[1])<min(crop[3],q[3]) for q in result+row):
                raise ValueError("Ambiguous padded regions")
            row.append(crop)
        result.extend(row)
    if not 1<=len(result)<=24:raise ValueError("Expected 1–24 separated assets")
    return result

def extract(spec,source_dir,output):
    """Save detected crops and a review manifest; match by row-major order only."""
    if spec.get("schema")!="chimster.reference-discovery.v1":raise ValueError("Unknown discovery schema")
    sheets=spec["sheets"];assets=spec["assets"]
    if not isinstance(sheets,dict) or set(sheets)-set(VIEWS) or not {"front","right","top"}<=set(sheets):
        raise ValueError("Supply at least front/right/top sheets")
    if not isinstance(assets,list) or not 1<=len(assets)<=24:raise ValueError("Expected asset list")
    import re,json
    names=set()
    for a in assets:
        name=a["asset"];dims=a["dimensions"]
        if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,55}",name) or name.casefold() in names:
            raise ValueError("Invalid or repeated asset ID")
        if len(dims)!=3 or any(type(v) not in (int,float) or not isfinite(v) or not 0<v<=10000 for v in dims):
            raise ValueError("Explicit physical frame dimensions required")
        names.add(name.casefold())
    base=Path(source_dir).resolve();detected={};paths={}
    for view,filename in sheets.items():
        p=(base/filename).resolve()
        if not p.is_relative_to(base) or not p.is_file() or p.stat().st_size>32*1024*1024:
            raise ValueError("Expected bounded local sheet")
        crops=discover(p,spec.get("tolerance",32),spec.get("gap",8),spec.get("padding",4))
        if len(crops)!=len(assets):raise ValueError(view+" region count differs from asset list; review crops")
        detected[view]=crops;paths[view]=p
    root=Path(output);root.mkdir(parents=True,exist_ok=False)
    jobs=[]
    for i,a in enumerate(assets):
        views={}
        for view,p in paths.items():
            name=a["asset"]+"_"+view+".png"
            with Image.open(p) as im:im.convert("RGBA").crop(detected[view][i]).save(root/name)
            views[view]={"file":name,"background":"auto","tolerance":spec.get("tolerance",32)}
        jobs.append({"schema":"chimster.reference.v1","asset":a["asset"],"dimensions":a["dimensions"],
                     "views":views,"resolution":spec.get("resolution",32),"texture_size":spec.get("texture_size",256),
                     "alignment":"translate","conform":True})
    report={"schema":"chimster.reference-discovery.result.v1","jobs":jobs,"crops":detected,
            "status":"review required: order and calibrated frame dimensions must be verified before reconstruction"}
    (root/"discovery.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return report
