"""Chimster-native showcase kit production: editable blockouts and measured sheets.

Uses the existing architecture and Asset Forge APIs; no external modeler.
The resulting pieces are provisional geometry, not textured or native NIFs.
"""
from pathlib import Path
from math import isfinite, cos, sin, pi
from html import escape
from tempfile import TemporaryDirectory
import argparse
import json
import re
from .architecture import Building, pieces, box_mesh
from .asset_forge import Session
from .asset_project import save
from .flora import Mesh

PROJECTS = ("flagstaff", "baltimore", "nautica", "coldharbour", "hunting", "pits")

# Draft silhouette details, in addition to the canonical floor/wall/roof pieces.
# Each extra is a reusable box module, not a baked architectural texture.
STYLES = {
    "pit_block": "buttress", "trade_house": "cornice", "ranch_shed": "posts", "motor_court": "canopy",
    "rowhouse": "cornice", "warehouse": "buttress", "utility_node": "plinth", "street_corner": "canopy",
    "boathouse": "posts", "cottage": "cornice", "beacon": "crown", "fish_shed": "posts",
    "ash_refuge": "buttress", "ledger_vault": "plinth", "chain_gate": "buttress", "warden_tower": "crown",
    "forest_lodge": "posts", "pack_den": "buttress", "watch_post": "crown",
    "quarantine_hall": "canopy", "assay_lab": "plinth", "pump_works": "posts", "rim_gate": "buttress",
}
def slug(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,79}", value):
        raise ValueError("Invalid kit or project ID")
    return value

def material(value):
    return slug(re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_"))

def layout(kit):
    key = slug(kit["id"])
    w, d, h = kit["dimensions_m"]
    if not all(type(v) in (float, int) and isfinite(v) and 0 <= v <= 100 for v in (w,d,h)) or min(w,d)<3:
        raise ValueError("Invalid kit dimensions")
    mats = [material(v) for v in kit["materials"]]
    if not mats:
        raise ValueError("Missing materials")
    def part(name, lo, hi, group=0):
        return (name, tuple(lo), tuple(hi), mats[group % len(mats)])
    if h == 0:
        if key != "trial_ring":
            raise ValueError("Unsupported zero-height architecture")
        # The canonical zero-height clearing remains open to the sky.
        result = [part("ground_tile", (0,0,-.2),(w,d,0),1)]
        for i in range(12):
            x=w/2+(w/2-1)*cos(i*pi/6); y=d/2+(d/2-1)*sin(i*pi/6)
            if i in (3,9): # two open approaches
                continue
            result.append(part(f"marker_{i:02}",(x-.3,y-.3,0),(x+.3,y+.3,1.6)))
        return result
    # Preserve canonical clearances: 1.2 m door, 2.3 m headroom.
    door = min(w-1.0, 3.0 if key in ("boathouse","warehouse","ranch_shed","motor_court") else 1.2)
    building = Building(width=w,depth=d,height=h,wall=.25,doorway=door,door_height=2.3)
    result = [part(name,lo,hi,1 if name=="roof" else 2 if name=="floor" else 0)
              for name,lo,hi in pieces(building)]
    style = STYLES[key]
    if style in ("buttress","posts"):
        for i,x in enumerate((.35,w-.8)):
            result.append(part(f"{style}_{i}",(x,-.45,0),(x+.45,0,min(h,3.5)),1))
    if style in ("cornice","crown"):
        result.append(part("upper_band",(-.15,-.15,h-.35),(w+.15,.05,h),1))
        result.append(part("rear_band",(-.15,d-.05,h-.35),(w+.15,d+.15,h),1))
    if style=="canopy":
        result.append(part("entry_canopy",(w/2-door/2-.3,-1.2,2.5),(w/2+door/2+.3,0,2.7),1))
    if style=="plinth":
        for i,x in enumerate((.15,w-.55)):
            result.append(part(f"corner_plinth_{i}",(x,-.3,0),(x+.4,0,.6),1))
    return result

def combined(parts):
    mesh=Mesh()
    for _,lo,hi,mat in parts:
        p=box_mesh(lo,hi,mat); i=len(mesh.vertices)
        mesh.vertices.extend(p.vertices); mesh.uv.extend(p.uv)
        mesh.faces.extend((tuple(i+j for j in t),m) for t,m in p.faces)
    return Session(mesh)

def sheet(kit, parts):
    # All views in each sheet use the same scale. Dashed hidden geometry is
    # intentionally omitted; this is a massing/part breakdown, not construction CAD.
    axes=((0,2,1,"FRONT",False),(0,2,1,"BACK",True),
          (1,2,0,"LEFT",False),(1,2,0,"RIGHT",True),(0,1,2,"TOP",True))
    lo=[min(p[1][k] for p in parts) for k in range(3)]
    hi=[max(p[2][k] for p in parts) for k in range(3)]
    scale=200/max(hi[k]-lo[k] for k in range(3))
    colors=("#a7b0b4","#b9a48e","#899e9c","#c1b8a6")
    palette={m:colors[i%len(colors)] for i,m in enumerate(sorted({p[3] for p in parts}))}
    height=620+28*((len(parts)+2)//3)
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="{height}" viewBox="0 0 900 {height}">',
         '<rect width="100%" height="100%" fill="#f5f3ee"/>',
         f'<text x="24" y="35" font-size="22">{escape(kit["title"])} — draft modular massing</text>',
         '<text x="24" y="58" font-size="12">CHIMSTER ASSET FORGE / metres / shared view scale / no texture or native collision verification</text>']
    def rect(x,y,w,h,mat):
        return f'<rect x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" fill="{palette[mat]}" stroke="#38434a" stroke-width="0.8"/>'
    for i,(a,b,depth,label,reverse) in enumerate(axes):
        x0=25+(i%3)*290; y0=85+(i//3)*245
        out.append(f'<text x="{x0}" y="{y0}" font-size="13">{label}</text>')
        # Near surfaces are drawn last, with mirrored back/right views.
        for _,p,q,mat in sorted(parts,key=lambda p:p[1][depth],reverse=not reverse):
            x=(hi[a]-q[a] if reverse and label!="TOP" else p[a]-lo[a])*scale
            y=(hi[b]-q[b])*scale
            out.append(rect(x0+x,y0+12+y,(q[a]-p[a])*scale,(q[b]-p[b])*scale,mat))
    out.append(f'<text x="24" y="592" font-size="14">PART REGISTER / scale {scale:.2f} px per metre</text>')
    for i,(name,p,q,mat) in enumerate(parts):
        x=24+i%3*290; y=620+i//3*28
        dims=" × ".join(f"{q[k]-p[k]:.2f}" for k in range(3))
        out.append(f'<text x="{x}" y="{y}" font-size="11">{escape(name)} / {dims} m / {escape(mat)}</text>')
    out.append("</svg>")
    return "\n".join(out)

def produce(spec, output, selected=None):
    if spec.get("schema")!="chimster.expansion-architecture.v1":
        raise ValueError("Unknown architecture specification")
    if selected is not None and selected not in PROJECTS:
        raise ValueError("Unknown showcase")
    root=Path(output)
    if root.exists():
        raise FileExistsError(root)
    root.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=root.parent) as temp:
        staging=Path(temp)/"output"; staging.mkdir()
        manifest=[]; seen=set()
        for project in spec["projects"]:
            name=slug(project["project"])
            if name not in PROJECTS or name in seen:
                raise ValueError("Unexpected or duplicate showcase")
            seen.add(name)
            if selected is not None and name!=selected:
                continue
            ids=set()
            for kit in project["kits"]:
                key=slug(kit["id"])
                if key in ids: raise ValueError("Duplicate kit")
                ids.add(key)
                parts=layout(kit); folder=staging/name/key; folder.mkdir(parents=True)
                combined_session=combined(parts)
                save(combined_session,folder/"assembly.casset")
                for part in parts:
                    label=slug(part[0])
                    _,p,q,m=part
                    # Individual module origin is local; assembly offset is in manifest.
                    s=Session(box_mesh((0,0,0),tuple(q[k]-p[k] for k in range(3)),m))
                    save(s,folder/(label+".casset"))
                (folder/"orthographic.svg").write_text(sheet(kit,parts),encoding="utf-8")
                record={"project":name,"kit":key,"units":"meters","status":"editable graybox; no native build",
                        "parts":[{"id":n,"origin":p,"max":q,"material":m} for n,p,q,m in parts],
                        "zones":kit["zones"],"assembly":"assembly.casset","sheet":"orthographic.svg"}
                (folder/"manifest.json").write_text(json.dumps(record,indent=2),encoding="utf-8")
                manifest.append({"project":name,"kit":key,"modules":len(parts)})
        if seen!=set(PROJECTS) or not manifest: raise ValueError("Incomplete showcase specification")
        (staging/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
        # Reserve the destination with mkdir; never replace a preexisting user folder.
        root.mkdir()
        try:
            for entry in staging.iterdir(): entry.rename(root/entry.name)
        except OSError:
            # Preserve evidence of a partial publish; caller must inspect it.
            raise
    return manifest

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--project",choices=PROJECTS)
    args=parser.parse_args()
    print(json.dumps(produce(json.loads(args.spec.read_text(encoding="utf-8")),args.output,args.project),indent=2))
if __name__=="__main__":
    main()
