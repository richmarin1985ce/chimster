"""Create a separate editable diffuse atlas bundle. Never overwrite source assets."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json,re
from PIL import Image
from .asset_project import load,save
from .asset_forge import Session
from .production_uv import unwrap
from .production_bake import bake
from .textures import mip_dds

def build(source,output,size=512,padding=4):
    source=Path(source).resolve()
    root=Path(output)
    if root.exists() or root.is_symlink():raise FileExistsError(root)
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,56}",source.stem):raise ValueError("Invalid asset name")
    if type(size) is not int or size not in (128,256,512,1024):raise ValueError("Invalid bake size")
    session=load(source);images={}
    for group in session.groups():
        mat=session.materials.get(group,{})
        if mat.get("cutout"):raise ValueError("Cutout alpha requires a separate alpha-aware baker")
        path=mat.get("diffuse","")
        if not path:raise ValueError("Every group needs a source diffuse texture")
        p=(source.parent/path.replace(chr(92),"/")).resolve()
        if not p.is_relative_to(source.parent) or not p.is_file() or p.stat().st_size>64*1024*1024:
            raise ValueError("Missing or unsafe diffuse texture")
        with Image.open(p) as im:
            if max(im.size)>4096:raise ValueError("Source texture exceeds budget")
            images[group]=im.convert("RGB")
    mesh,layout=unwrap(session.mesh,max(256,size),padding)
    # xatlas packing can have a rectangular extent. Output uses normalized UVs;
    # a square bake may change texel density but not geometric correspondence.
    image,report=bake(mesh,layout["source_uv"],images,size,padding)
    mesh.faces=[(t,"atlas_diffuse") for t,_ in mesh.faces]
    out=Session(mesh)
    asset=source.stem+"_atlas"
    root.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=root.parent) as tmp:
        stage=Path(tmp)/"atlas";stage.mkdir()
        rel="textures/reference/"+asset+"/diffuse.dds"
        tex=stage/rel;tex.parent.mkdir(parents=True)
        image.save(tex.with_suffix(".png"))
        tex.write_bytes(mip_dds(size,size,image.convert("RGBA").tobytes()))
        out.bind("atlas_diffuse",rel)
        save(out,stage/(asset+".casset"))
        report.update({"asset":asset,"backend":"xatlas","atlas_layout":[layout["atlas_width"],layout["atlas_height"]],
                       "source_triangles":layout["triangles"],"omitted_normal_bindings":[g for g,m in session.materials.items() if m.get("normal")],
                       "status":"diffuse-only candidate; source preserved; rebuild tangent normals and review mip bleed"})
        (stage/"manifest.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        root.mkdir()
        for item in stage.iterdir():item.rename(root/item.name)
    return out,report
