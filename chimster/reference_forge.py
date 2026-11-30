"""Bounded orthographic visual-hull reconstruction for Asset Forge.

No game formats or network inference in the reconstruction core.
Coordinates: X width, Y depth, Z height; image top = positive vertical axis.
"""
from math import ceil, isfinite
from pathlib import Path
from hashlib import sha256
import json
from PIL import Image, ImageChops
from .flora import Mesh, cross

# (normal axis, outward sign, horizontal axis, horizontal sign, vertical axis, vertical sign)
VIEWS = {
    "front": (1,-1,0,1,2,1), "back": (1,1,0,-1,2,1),
    "right": (0,1,1,1,2,1), "left": (0,-1,1,-1,2,1),
    "top": (2,1,0,1,1,1), "bottom": (2,-1,0,1,1,-1),
}
MAX_PIXELS=16_777_216

def read_reference(path, background="alpha", tolerance=24, crop=None):
    """Return calibrated RGB and binary foreground mask, no auto-cropping."""
    if background not in ("alpha","corner","auto") or type(tolerance) is not int or not 0<=tolerance<=100:
        raise ValueError("Invalid background or tolerance")
    with Image.open(path) as image:
        if image.format not in ("PNG","JPEG","WEBP","BMP") or image.width*image.height>MAX_PIXELS:
            raise ValueError("Use a bounded PNG, JPEG, BMP or WebP reference")
        rgba=image.convert("RGBA")
    if crop is not None:
        if len(crop)!=4 or any(type(v) is not int for v in crop):
            raise ValueError("Crop must be four integer pixel coordinates")
        l,t,r,b=crop
        if not (0<=l<r<=rgba.width and 0<=t<b<=rgba.height):
            raise ValueError("Crop outside image")
        rgba=rgba.crop(crop)
    rgb=rgba.convert("RGB")
    if background=="auto":
        background="alpha" if rgba.getchannel("A").getextrema()[0]<128 else "corner"
    if background=="alpha":
        mask=rgba.getchannel("A").point(lambda x:255 if x>=128 else 0)
    else:
        w,h=rgb.size
        corners=[rgb.getpixel(p) for p in ((0,0),(w-1,0),(0,h-1),(w-1,h-1))]
        color=corners[0]
        if any(max(abs(a-b) for a,b in zip(color,c))>tolerance for c in corners):
            raise ValueError("Background corners disagree; use an explicit alpha mask")
        dif=ImageChops.difference(rgb,Image.new("RGB",rgb.size,color))
        r,g,b=dif.split()
        mask=ImageChops.lighter(ImageChops.lighter(r,g),b).point(lambda x:255 if x>tolerance else 0)
        mask=ImageChops.multiply(mask,rgba.getchannel("A")).point(lambda x:255 if x>=128 else 0)
    if mask.getbbox() is None or mask.getextrema()==(255,255):
        raise ValueError("Reference needs foreground and background; include calibrated padding")
    return rgb,mask

def uv_for(name, p, dimensions):
    _,_,a,sa,b,sb=VIEWS[name]
    u=max(0.,min(1.,p[a]/dimensions[a]));v=max(0.,min(1.,p[b]/dimensions[b]))
    return (u if sa>0 else 1-u,v if sb>0 else 1-v)

def reconstruct(references, dimensions, resolution=32, surface="block"):
    # Preserve the original sharp modular block mode by default.
    """Intersect foreground silhouettes and extract outward, merged voxel faces.

    Dimensions describe the complete calibrated image frame (including padding).
    A lone front view is a deliberate constant-depth extrusion, not inferred 3D.
    """
    if len(dimensions)!=3 or not all(type(v) in (int,float) and isfinite(v) and 0<v<=10000 for v in dimensions):
        raise ValueError("Specify three positive frame dimensions")
    if type(resolution) is not int or not 8<=resolution<=48:
        raise ValueError("Resolution must be 8–48")
    if surface not in ("block","interpolated"):raise ValueError("Invalid surface mode")
    names=set(references)
    if names-set(VIEWS) or (names!={"front"} and not {"front","right","top"}<=names):
        raise ValueError("Use front only (extrusion), or at least front/right/top")
    counts=tuple(max(1,ceil(resolution*d/max(dimensions))) for d in dimensions)
    step=tuple(d/n for d,n in zip(dimensions,counts))
    masks={}
    for name,(_,mask) in references.items():
        _,_,a,sa,b,sb=VIEWS[name]
        small=mask.resize((counts[a],counts[b]),Image.Resampling.NEAREST)
        masks[name]=small.load()
    def pixel(name, cell):
        _,_,a,sa,b,sb=VIEWS[name]
        return (cell[a] if sa>0 else counts[a]-1-cell[a],
                counts[b]-1-cell[b] if sb>0 else cell[b])
    solid={(x,y,z) for x in range(counts[0]) for y in range(counts[1]) for z in range(counts[2])
           if all(masks[name][pixel(name,(x,y,z))] for name in names)}
    if not solid:raise ValueError("Silhouettes have no common volume; check alignment and dimensions")
    coverage={}
    for name in sorted(names):
        projected={pixel(name,p) for p in solid}
        _,_,a,_,b,_=VIEWS[name]
        target={(x,y) for x in range(counts[a]) for y in range(counts[b]) if masks[name][x,y]}
        coverage[name]=round(len(projected & target)/len(projected | target),4)
    if surface=="interpolated":
        from .reference_surface import extract
        mesh=extract(solid,counts,step,VIEWS,uv_for,names,dimensions)
        return mesh,{"method":"front extrusion" if len(names)==1 else "orthographic visual hull",
                     "surface":surface,"grid":counts,"occupied_voxels":len(solid),"silhouette_iou":coverage,
                     "unobserved_views":sorted(set(VIEWS)-names),**mesh.stats()}
    mesh=Mesh()
    for name,(axis,sign,a,_,b,_) in VIEWS.items():
        for plane in range(counts[axis]):
            exposed=set()
            for u in range(counts[a]):
                for v in range(counts[b]):
                    cell=[0,0,0];cell[axis]=plane;cell[a]=u;cell[b]=v
                    neighbor=cell.copy();neighbor[axis]+=sign
                    if tuple(cell) in solid and tuple(neighbor) not in solid:exposed.add((u,v))
            # Greedy rectangles eliminate most coplanar voxel quads.
            while exposed:
                u,v=min(exposed);du=1;dv=1
                while (u+du,v) in exposed:du+=1
                while all((i,v+dv) in exposed for i in range(u,u+du)):dv+=1
                exposed.difference_update((i,j) for i in range(u,u+du) for j in range(v,v+dv))
                vertices=[]
                for i,j in ((u,v),(u+du,v),(u+du,v+dv),(u,v+dv)):
                    p=[0.,0.,0.];p[axis]=(plane+(sign>0))*step[axis];p[a]=i*step[a];p[b]=j*step[b]
                    vertices.append(tuple(p))
                q,r,s=vertices[:3]
                normal=cross(tuple(y-x for x,y in zip(q,r)),tuple(y-x for x,y in zip(q,s)))
                if normal[axis]*sign<0:vertices.reverse()
                group="ref_"+name if name in names else "ref_unobserved"
                mesh.add(vertices,[uv_for(name,p,dimensions) for p in vertices],[(0,1,2),(0,2,3)],group)
                if len(mesh.vertices)>60000:raise ValueError("Geometry budget exceeded; reduce resolution")
    return mesh,{"method":"front extrusion" if len(names)==1 else "orthographic visual hull",
                 "surface":surface,"grid":counts,"occupied_voxels":len(solid),"silhouette_iou":coverage,
                 "unobserved_views":sorted(set(VIEWS)-names),**mesh.stats()}

def texture(rgb, mask, size=512):
    """Project supplied colors; outside the mask is neutral, not hallucinated."""
    if size not in (128,256,512,1024):raise ValueError("Invalid texture size")
    base=Image.new("RGB",rgb.size,(128,128,128))
    base.paste(rgb,mask=mask)
    return base.resize((size,size),Image.Resampling.LANCZOS)

def build(spec, source_dir, output):
    """Create an editable .casset and source-color textures from a local job."""
    from .asset_forge import Session
    from .asset_project import save
    from tempfile import TemporaryDirectory
    if spec.get("schema")!="chimster.reference.v1":raise ValueError("Unknown reference schema")
    asset=spec["asset"]
    import re
    if not isinstance(asset,str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}",asset):
        raise ValueError("Invalid asset ID")
    size=spec.get("texture_size",512)
    if type(size) is not int or size not in (128,256,512,1024):raise ValueError("Invalid texture size")
    if not isinstance(spec.get("views"),dict) or not 1<=len(spec["views"])<=6:raise ValueError("Expected one to six views")
    base=Path(source_dir).resolve(); refs={}; hashes={}
    for name,entry in spec["views"].items():
        if name not in VIEWS:raise ValueError("Unknown view")
        path=(base/entry["file"]).resolve()
        if not path.is_relative_to(base) or not path.is_file() or path.stat().st_size>32*1024*1024:
            raise ValueError("Expected bounded local reference file")
        refs[name]=read_reference(path,entry.get("background","alpha"),entry.get("tolerance",24),entry.get("crop"))
        hashes[name]=sha256(path.read_bytes()).hexdigest()
    alignment=spec.get("alignment","none")
    if alignment not in ("none","translate"):raise ValueError("Invalid alignment mode")
    alignment_report={"method":"none"}
    if alignment=="translate":
        from .reference_alignment import register
        refs,alignment_report=register(refs,VIEWS)
    settings=spec.get("materials",{})
    if not isinstance(settings,dict) or set(settings)-{"relief_strength","roughness","metallic"}:raise ValueError("Invalid material settings")
    from .reference_materials import validate_settings, bake_maps
    validate_settings(settings)
    mesh,report=reconstruct(refs,spec["dimensions"],spec.get("resolution",32),spec.get("surface","block"))
    conform=spec.get("conform",False)
    if type(conform) is not bool:raise ValueError("Invalid conform option")
    if conform:
        from .reference_conform import conform as conform_mesh
        mesh,report["conform"]=conform_mesh(mesh)
        report.update(mesh.stats())
    reduction=spec.get("reduction")
    if reduction is not None:
        if not isinstance(reduction,dict) or set(reduction)-{"ratio","error_fraction"}:
            raise ValueError("Invalid reduction settings")
        from .reference_reduce import reduce_mesh
        mesh,report["reduction"]=reduce_mesh(mesh,**reduction)
        report.update(mesh.stats())
    from .reference_quality import audit
    report["geometry_audit"]=audit(mesh)
    report["alignment"]=alignment_report
    socket_settings=spec.get("sockets")
    if socket_settings is not None:
        if not isinstance(socket_settings,dict) or set(socket_settings)-{"min_coverage"}:
            raise ValueError("Invalid socket settings")
        from .reference_sockets import propose
        report["socket_candidates"]=propose(mesh,**socket_settings)
    seam_settings=spec.get("seams")
    if seam_settings is not None and (not isinstance(seam_settings,dict) or set(seam_settings)-{"radius","strength"}):
        raise ValueError("Invalid seam settings")
    s=Session(mesh); root=Path(output)
    if root.exists():raise FileExistsError(root)
    root.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=root.parent) as tmp:
        stage=Path(tmp)/"asset";stage.mkdir()
        tex=stage/"textures"/"reference"/asset;tex.mkdir(parents=True)
        images={};masks={}
        for group in s.groups():
            name=group[4:]
            images[group]=texture(*refs[name],size=size) if name in refs else Image.new("RGB",(size,size),(128,128,128))
            masks[group]=refs[name][1].resize((size,size),Image.Resampling.NEAREST) if name in refs else Image.new("L",(size,size),0)
        if seam_settings is not None:
            from .reference_seams import blend
            observed={g:im for g,im in images.items() if g[4:] in refs}
            blended,report["texture_seams"]=blend(mesh,observed,masks,**seam_settings)
            images.update(blended)
        for group in s.groups():
            name=group[4:]
            image=images[group];mask=masks[group]
            image.save(tex/(name+".png"))
            image.save(tex/(name+".dds"))
            maps=bake_maps(image,mask,settings)
            for suffix,map_image in maps.items():
                map_image.save(tex/(name+suffix+".png"))
                map_image.save(tex/(name+suffix+".dds"))
            s.bind(group,f"textures/reference/{asset}/{name}.dds",
                   f"textures/reference/{asset}/{name}_n.dds")
        save(s,stage/(asset+".casset"))
        # Neutral OBJ/MTL output with relative PNGs for other engines.
        obj=stage/(asset+".obj");s.export_obj(obj)
        obj.write_text("mtllib "+asset+".mtl\n"+obj.read_text(encoding="utf-8"),encoding="utf-8")
        (stage/(asset+".mtl")).write_text("".join(
            f"newmtl {g}\nKd 1 1 1\nmap_Kd textures/reference/{asset}/{g[4:]}.png\n\n" for g in s.groups()),encoding="utf-8")
        report.update({"asset":asset,"input_sha256":hashes,"calibration":spec,
                       "status":"editable approximate geometry; projected color, not de-lit albedo",
                       "material_settings":settings,"material_maps":"normal (DirectX convention), roughness and metallic; approximate/author-controlled",
                       "warnings":["Occluded cavities and hidden surfaces cannot be inferred from silhouettes.",
                                   "Review alignment, stair-step geometry, UV seams, lighting, topology and collision before export.",
                                   "Normal maps use optional luminance-based relief, not measured geometry. Roughness and metallic are authored constants.",
                                   "No native NIF or retail validation."]})
        (stage/"manifest.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        root.mkdir()
        for entry in stage.iterdir():entry.rename(root/entry.name)
    return s,report

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("job",type=Path);p.add_argument("output",type=Path)
    args=p.parse_args()
    _,report=build(json.loads(args.job.read_text(encoding="utf-8")),args.job.parent,args.output)
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
