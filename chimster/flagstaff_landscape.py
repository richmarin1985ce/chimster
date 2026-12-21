"""Flagstaff evidence-driven landscape pass; independent of the provisional DEM preview.

Inputs: matching georeferenced DEM, remapped geology, land cover and RGB orthophoto
rasters. Class IDs are our own explicit crosswalk, not original USGS/NLCD codes.
Output is intermediate, not a native Fallout plugin.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
from random import Random
from .atlas import write_png

GEO = {1:"young_lava", 2:"black_scoria", 3:"red_scoria", 4:"weathered_basalt",
       5:"silicic_rock", 6:"sedimentary_rock", 7:"alluvium"}
COVER = {1:"barren", 2:"ponderosa", 3:"pinyon_juniper", 4:"mixed_conifer",
         5:"aspen", 6:"grassland", 7:"shrubland", 8:"developed", 9:"water"}
PALETTE = {"young_lava":(44,40,37), "black_scoria":(61,55,50),
           "red_scoria":(128,73,52), "weathered_basalt":(83,77,69),
           "silicic_rock":(151,137,119), "sedimentary_rock":(175,145,110),
           "alluvium":(150,127,95), "pine_duff":(91,78,55),
           "grass_soil":(144,131,91), "scrub_soil":(153,132,98),
           "developed":(126,119,110), "water":(66,83,86)}
# Relative occurrence weights per candidate point; provisional artistic controls.
FLORA = {"ponderosa":(("ponderosa_pine",.70),("bunchgrass",.18),("oak_scrub",.12)),
         "pinyon_juniper":(("pinyon_pine",.40),("juniper",.40),("rabbitbrush",.20)),
         "mixed_conifer":(("douglas_fir",.45),("ponderosa_pine",.35),("white_fir",.20)),
         "aspen":(("quaking_aspen",.85),("bunchgrass",.15)),
         "grassland":(("bunchgrass",.85),("rabbitbrush",.15)),
         "shrubland":(("rabbitbrush",.45),("sagebrush",.35),("bunchgrass",.20))}
DENSITY = {"ponderosa":.65,"pinyon_juniper":.35,"mixed_conifer":.75,
           "aspen":.65,"grassland":.55,"shrubland":.32}
VOLCANIC = {"young_lava","black_scoria","red_scoria"}

def classify(geology, cover, slope):
    if geology not in GEO or cover not in COVER or not math.isfinite(slope) or not 0<=slope<=90:
        raise ValueError("Invalid remapped geology, cover or slope")
    g,c=GEO[geology],COVER[cover]
    if c in ("developed","water"): return c,0.,0.
    if g in VOLCANIC:
        # Barren mapped flow cores are never populated by generic forest.
        # Observed vegetation on a flow is retained, but at lower density.
        return g,DENSITY.get(c,0.)*.12, .9 if g=="young_lava" else .45
    density=DENSITY.get(c,0.)*(.35 if slope>=30 else 1.)
    material=(g if c=="barren" or slope>=35 else
              "pine_duff" if c in ("ponderosa","mixed_conifer","aspen") else
              "grass_soil" if c=="grassland" else "scrub_soil")
    return material,density,.35 if material==g else .08

def choices(geology,cover,slope,seed,row,col):
    material,density,rock_density=classify(geology,cover,slope)
    rng=Random(f"{seed}:{row}:{col}")
    c=COVER[cover]
    species=None
    if rng.random()<density:
        options=FLORA[c]
        species=rng.choices([x[0] for x in options],[x[1] for x in options])[0]
    rock=None
    if rng.random()<rock_density:
        rock=GEO[geology]+"_rock"
    return material,species,rock

def file_hash(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1048576),b""): h.update(chunk)
    return h.hexdigest()

def build(dem,geology,cover,imagery,out,*,seed=66,stride=1):
    import numpy as np
    import rasterio
    from rasterio.enums import ColorInterp
    from collections import Counter
    if type(stride)!=int or stride<1: raise ValueError("Invalid placement stride")
    inputs={"dem":dem,"geology":geology,"cover":cover,"imagery":imagery}
    with rasterio.open(dem) as ds:
        shape=ds.shape; transform=ds.transform; crs=ds.crs
        if (crs is None or crs.to_epsg()!=32612 or transform.b or transform.d
                or transform.a<=0 or transform.e>=0 or min(shape)<3 or max(shape)>4096):
            raise ValueError("Require north-up UTM 12N DEM, 3–4096 samples per side")
        z=ds.read(1,masked=True)
    arrays={}
    for key in ("geology","cover","imagery"):
        with rasterio.open(inputs[key]) as ds:
            if ds.shape!=shape or ds.crs!=crs or not ds.transform.almost_equals(transform,precision=1e-6):
                raise ValueError("Input rasters must be aligned to DEM: "+key)
            if key=="imagery":
                if ds.count<3 or ds.colorinterp[:3]!=(ColorInterp.red,ColorInterp.green,ColorInterp.blue):
                    raise ValueError("Require explicit RGB imagery")
                data=ds.read([1,2,3],masked=True)
                if data.dtype!=np.uint8: raise ValueError("Require 8-bit RGB")
            else:
                if ds.count!=1: raise ValueError("Require single-band class raster")
                data=ds.read(1,masked=True)
                if not np.issubdtype(data.dtype,np.integer): raise ValueError("Require integer class IDs")
            if np.any(np.ma.getmaskarray(data)): raise ValueError("Missing source coverage: "+key)
            arrays[key]=np.asarray(data)
    if np.any(np.ma.getmaskarray(z)) or not np.all(np.isfinite(z)):
        raise ValueError("Missing or invalid elevation coverage")
    for key,valid in (("geology",GEO),("cover",COVER)):
        if not set(np.unique(arrays[key])).issubset(valid):
            raise ValueError("Unmapped source classes: "+key)
    z=np.asarray(z,dtype=float)
    dy,dx=np.gradient(z,abs(transform.e),transform.a)
    slope=np.degrees(np.arctan(np.hypot(dx,dy)))
    h,w=shape
    rgba=np.empty((h,w,4),dtype=np.uint8)
    materials=[];placements=[];counts=Counter()
    for y in range(h):
        row=[]
        for x in range(w):
            g=int(arrays["geology"][y,x]);c=int(arrays["cover"][y,x])
            material,plant,rock=choices(g,c,float(slope[y,x]),seed,y,x)
            row.append(material);counts[material]+=1
            rgba[y,x]=(*PALETTE[material],255)
            if y%stride or x%stride:continue
            for kind,asset in (("flora",plant),("rock",rock)):
                if not asset:continue
                east,north=transform*(x+.5,y+.5)
                placements.append({"id":f"{kind}_{y}_{x}","kind":kind,"asset":asset,
                  "easting":east,"northing":north,"elevation_m":float(z[y,x])})
        materials.append(row)
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    def dump(name,obj):
        (out/name).write_text(json.dumps(obj,sort_keys=True,allow_nan=False)+"\n",encoding="utf-8")
    write_png(out/"materials.png",w,h,rgba.tobytes())
    rgb=np.moveaxis(arrays["imagery"],0,-1)
    reference=np.concatenate([rgb,np.full((h,w,1),255,dtype=np.uint8)],axis=2)
    write_png(out/"orthophoto-reference.png",w,h,reference.tobytes())
    dump("materials.json",materials);dump("placements.json",placements)
    dump("manifest.json",{"status":"classified intermediate; not native assets or retail tested",
       "sources":{k:{"file":Path(p).name,"sha256":file_hash(p)} for k,p in inputs.items()},
       "crs":crs.to_string(),"transform":list(transform)[:6],"shape":list(shape),
       "seed":seed,"stride":stride,"material_counts":dict(counts),
       "placement_count":len(placements),"geology_crosswalk":GEO,"cover_crosswalk":COVER,
       "imagery_role":"aligned visual reference, not automated land-cover inference"})
    return dict(counts)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("dem","geology","cover","imagery","out"): p.add_argument(arg)
    p.add_argument("--seed",type=int,default=66);p.add_argument("--stride",type=int,default=1)
    a=p.parse_args(); print(build(a.dem,a.geology,a.cover,a.imagery,a.out,seed=a.seed,stride=a.stride))

if __name__=="__main__": main()
