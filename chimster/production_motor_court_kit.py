"""Second original motor court art pass: reusable room, door and furnishing kit."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import json
from .flora import Mesh
from .asset_forge import Session
from .asset_project import save
from .production_motor_court import facade,box,MATERIALS
from .production_material import build as material
from .textures import mip_dds
from .scene import Scene,Instance

def room():
    m=facade(include_door=False)
    # Repeated canopy ribs and roof edge flashing.
    for i in range(27):
        box(m,(-.06+i*.23,-1.34,2.70),(.035,1.53,.025),"steel")
    for i in range(20):
        box(m,(-.03+i*.30,-.02,3.12),(.042,4.04,.032),"steel")
    box(m,(-.07,4.02,3.08),(6.14,.08,.09),"steel")
    return m

def door():
    # Origin at hinge edge, floor height; separate native door record needed.
    m=Mesh()
    box(m,(0,0,0),(.99,.075,2.12),"timber")
    for z in (.20,1.17):
        box(m,(.11,-.05,z),(.77,.04,.76),"paint")
    box(m,(.80,-.11,.97),(.055,.08,.10),"steel")
    return m

def bed():
    m=Mesh()
    for x in (0,1.28):
        for y in (0,1.87):box(m,(x,y,0),(.09,.09,.35),"steel")
    box(m,(0,0,.30),(1.37,1.96,.13),"timber")
    box(m,(.035,.035,.43),(1.30,1.89,.22),"fabric")
    box(m,(.035,.04,.65),(1.30,1.18,.045),"paint")
    box(m,(.17,1.43,.65),(1.01,.35,.12),"fabric")
    box(m,(0,1.86,.35),(1.37,.10,.64),"timber")
    return m

def nightstand():
    m=Mesh()
    for x in (0,.48):
        for y in (0,.37):box(m,(x,y,0),(.06,.06,.13),"timber")
    box(m,(0,0,.12),(.54,.43,.48),"timber")
    box(m,(-.025,-.025,.60),(.59,.48,.045),"timber")
    for z in (.18,.40):
        box(m,(.035,-.025,z),(.47,.035,.17),"paint")
        box(m,(.22,-.06,z+.075),(.10,.04,.025),"steel")
    return m

def dresser():
    m=Mesh()
    box(m,(0,0,0),(1.08,.48,.82),"timber")
    box(m,(-.02,-.02,.82),(1.12,.52,.055),"timber")
    for i in range(3):
        z=.08+i*.23
        box(m,(.035,-.025,z),(1.01,.04,.19),"paint")
        for x in (.23,.77):box(m,(x,-.06,z+.08),(.10,.04,.025),"steel")
    return m

def sign():
    m=Mesh()
    for x in (.12,1.62):
        box(m,(x,0,0),(.12,.12,2.85),"steel")
        box(m,(x-.08,-.08,0),(.28,.28,.18),"concrete")
    box(m,(0,-.04,2.10),(1.86,.18,.90),"steel")
    # Front-facing display is a distinct material with correct text orientation.
    m.add([(.04,-.041,2.14),(1.82,-.041,2.14),(1.82,-.041,2.96),(.04,-.041,2.96)],
          [(0,0),(1,0),(1,1),(0,1)],[(0,1,2),(0,2,3)],"signface")
    return m

def sign_texture(root,size):
    target=root/"textures/flagstaff/motor_court/signface";target.mkdir(parents=True)
    im=Image.new("RGB",(size,size),(70,103,96));d=ImageDraw.Draw(im)
    inset=max(2,size//32);d.rectangle((inset,inset,size-1-inset,size-1-inset),outline=(209,191,146),width=max(1,size//64))
    for label,y,scale in (("LAST RESORT",.28,.77),("MOTOR COURT",.65,.62)):
        font=ImageFont.load_default()
        l,t,r,b=font.getbbox(label)
        glyph=Image.new("L",(r-l,b-t),0)
        ImageDraw.Draw(glyph).text((-l,-t),label,font=font,fill=255)
        width=round(size*scale);height=max(1,round(width*glyph.height/glyph.width))
        glyph=glyph.resize((width,height),Image.Resampling.NEAREST)
        im.paste((226,210,165),((size-width)//2,round(size*y)-height//2),glyph)
    im.save(target/"diffuse.png")
    (target/"diffuse.dds").write_bytes(mip_dds(size,size,im.convert("RGBA").tobytes()))

def run(output,size=256,helper=None):
    root=Path(output);root.mkdir(parents=True,exist_ok=False)
    presets={**MATERIALS,"fabric":("old_fabric",41,.6)}
    for group,(preset,seed,weather) in presets.items():
        material(preset,root/"textures"/"flagstaff"/"motor_court"/group,size,seed,weather,True)
    sign_texture(root,size)
    meshes={"room_shell":room(),"room_door":door(),"bed":bed(),
            "nightstand":nightstand(),"dresser":dresser(),"roadside_sign":sign()}
    assets={}
    for name,mesh in meshes.items():
        s=Session(mesh)
        for group in s.groups():
            rel="textures/flagstaff/motor_court/"+group
            s.bind(group,rel+"/diffuse.dds","" if group=="signface" else rel+"/normal.dds")
        path=root/(name+".casset");save(s,path)
        s.export_obj(root/(name+".obj"))
        assets[name]={"file":path.name,**mesh.stats(),"native_model":None}
        if helper is not None:
            from .reference_native import package
            assets[name]["native_model"]=package(path,root/"native"/name,"newvegas",64,helper=helper)["model"]
    instances=[Instance("room","room_shell"),Instance("door","room_door",.73,.23,.05),
               Instance("bed","bed",3.75,1.48,0),Instance("nightstand","nightstand",3.10,3.02,0),
               Instance("dresser","dresser",.52,2.72,0),Instance("sign","roadside_sign",-2.5,-.8,0)]
    Scene(meshes,instances).save(root/"assembly.json")
    report={"schema":"chimster.motor-court-kit.v2","assets":assets,
            "texture_size":size,"instances":[vars(i) for i in instances],
            "triangles":sum(len(m.faces) for m in meshes.values()),
            "status":"first detailed modular art candidates; native door record, collisions, interior gameplay and runtime validation pending"}
    (root/"manifest.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return report

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path);p.add_argument("--size",type=int,default=256);p.add_argument("--helper",type=Path)
    a=p.parse_args();print(json.dumps(run(a.output,a.size,a.helper),indent=2))
if __name__=="__main__":main()
