"""Portable reference material maps. No claim of inverse rendering."""
from math import isfinite
from PIL import Image, ImageFilter
from .textures import normal_map

def validate_settings(settings):
    for key,default,maximum in (("relief_strength",0,16),("roughness",.7,1),("metallic",0,1)):
        v=settings.get(key,default)
        if type(v) not in (int,float) or not isfinite(v) or not 0<=v<=maximum:
            raise ValueError("Invalid "+key)

def bake_maps(image,mask,settings):
    validate_settings(settings)
    if image.size!=mask.size:raise ValueError("Mask dimensions disagree")
    w,h=image.size
    if not 1<=w<=1024 or not 1<=h<=1024:raise ValueError("Invalid material dimensions")
    strength=settings.get("relief_strength",0)
    # Default is a flat normal. Luminance is an optional artistic height proxy.
    normal=Image.new("RGBA",(w,h),(128,128,255,255))
    if strength:
        height=image.convert("L").filter(ImageFilter.GaussianBlur(.8))
        raw=normal_map(w,h,height.tobytes(),strength=strength,convention="directx")
        generated=Image.frombytes("RGBA",(w,h),raw)
        # Do not infer relief at foreground/background boundaries.
        safe=mask.convert("L").filter(ImageFilter.MinFilter(5))
        normal.paste(generated,mask=safe)
    rough=round(255*settings.get("roughness",.7))
    metal=round(255*settings.get("metallic",0))
    return {"_n":normal,"_roughness":Image.new("RGB",(w,h),(rough,)*3),
            "_metallic":Image.new("RGB",(w,h),(metal,)*3)}
