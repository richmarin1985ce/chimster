"""Seeded, original periodic architectural material maps; no external art."""
from random import Random
from math import isfinite
from pathlib import Path
import json
from PIL import Image
from .textures import normal_map,mip_dds

PRESETS={
    "weathered_stucco":((181,161,130),(94,84,68),.85,0.,.25),
    "rusted_steel":((111,117,116),(122,65,35),.55,.85,.5),
    "aged_timber":((133,101,72),(72,54,38),.8,0.,.4),
    "concrete":((132,132,126),(77,79,73),.9,0.,.2),
    "faded_teal":((79,119,113),(111,80,58),.65,.15,.3),
    "dusty_glass":((57,70,66),(113,111,92),.35,0.,.05),
    "old_fabric":((147,132,106),(73,68,57),.93,0.,.12),
    "worn_linoleum":((132,111,82),(80,74,63),.75,0.,.15),
}

def maps(preset,size=512,seed=0,weather=.5):
    if preset not in PRESETS:raise ValueError("Unknown material preset")
    if type(size) is not int or size not in (128,256,512,1024):raise ValueError("Invalid material size")
    if type(seed) is not int or not 0<=seed<2**32:raise ValueError("Invalid material seed")
    if type(weather) not in (int,float) or not isfinite(weather) or not 0<=weather<=1:raise ValueError("Invalid weathering")
    base,damage,rough,metal,relief=PRESETS[preset]
    rng=Random(seed)
    def field(n):
        grid=[[rng.random() for _ in range(n)] for _ in range(n)]
        def sample(x,y):
            u,v=x*n/size,y*n/size
            a,b=int(u),int(v);s,t=u-a,v-b
            s=s*s*(3-2*s);t=t*t*(3-2*t)
            return (1-t)*((1-s)*grid[b%n][a%n]+s*grid[b%n][(a+1)%n])+t*((1-s)*grid[(b+1)%n][a%n]+s*grid[(b+1)%n][(a+1)%n])
        return sample
    coarse=field(8);fine=field(64);grain=field(128)
    diffuse=bytearray();height=bytearray();roughness=bytearray();metallic=bytearray();specular=bytearray()
    def clamp(v):return max(0,min(255,round(v)))
    for y in range(size):
        for x in range(size):
            c=coarse(x,y);f=fine(x,y);g=grain(x,y)
            wear=max(0,min(1,(c+.25*f-.68)*4*weather))
            if preset=="aged_timber":
                # Stretch fine structure along the grain, preserving periodicity.
                f=fine(x,y//16*16);g=grain(x,y//8*8)
            noise=16*(f-.5)+12*(g-.5)
            diffuse.extend(clamp((1-wear)*a+wear*b+noise) for a,b in zip(base,damage))
            height.append(clamp(128+relief*(85*(f-.5)+42*(g-.5)-65*wear)))
            roughness.append(clamp(255*min(1,rough+.2*wear+.06*(f-.5))))
            metallic.append(clamp(255*metal*(1-wear)))
            specular.append(clamp(255*(.04+.32*metal*(1-wear))))
    from .production_weather_detail import refine
    diffuse,height=refine(preset,size,seed,weather,diffuse,height)
    normal=normal_map(size,size,height,6.,wrap=True)
    return {"diffuse":Image.frombytes("RGB",(size,size),bytes(diffuse)),
            "height":Image.frombytes("L",(size,size),bytes(height)),
            "normal":Image.frombytes("RGBA",(size,size),normal),
            "roughness":Image.frombytes("L",(size,size),bytes(roughness)),
            "metallic":Image.frombytes("L",(size,size),bytes(metallic)),
            "specular":Image.frombytes("L",(size,size),bytes(specular))}

def build(preset,output,size=512,seed=0,weather=.5,legacy_specular_alpha=False):
    if type(legacy_specular_alpha) is not bool:raise ValueError("Invalid packing option")
    result=maps(preset,size,seed,weather)
    if legacy_specular_alpha:result["normal"].putalpha(result["specular"])
    root=Path(output);root.mkdir(parents=True,exist_ok=False)
    for name,im in result.items():
        im.save(root/(name+".png"))
        (root/(name+".dds")).write_bytes(mip_dds(size,size,im.convert("RGBA").tobytes(),normal=name=="normal"))
    report={"preset":preset,"size":size,"seed":seed,"weather":weather,"legacy_specular_alpha":legacy_specular_alpha,
            "maps":list(result),"status":"authored procedural material; no measured PBR or game shader validation",
            "warning":"Uncompressed DDS mipmaps; explicit game-specific packing required."}
    (root/"manifest.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return report
