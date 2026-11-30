"""Original Flagstaff motor court facade production asset.

Game-neutral metres, Z-up, procedural architecture and materials. This is a
first art pass, not a retail-verified playable building.
"""
from pathlib import Path
from math import sqrt
import json
from .flora import Mesh
from .asset_forge import Session
from .asset_project import save
from .production_material import build as material

# Explicit face orientation and hard UV seams for modular architecture.
def box(mesh,origin,size,group):
    x,y,z=origin;w,d,h=size
    if min(size)<=0:raise ValueError("Nonpositive box dimension")
    pts=[(x,y,z),(x+w,y,z),(x+w,y+d,z),(x,y+d,z),
         (x,y,z+h),(x+w,y,z+h),(x+w,y+d,z+h),(x,y+d,z+h)]
    for ids in ((3,2,1,0),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7)):
        mesh.add([pts[i] for i in ids],[(0,0),(1,0),(1,1),(0,1)],[(0,1,2),(0,2,3)],group)

def facade(include_door=True):
    m=Mesh()
    # Main wall segments around genuine door and window apertures.
    for x,z,w,h in ((0,0,.65,3),(1.8,0,.65,3),(4.4,0,1.6,3),
                    (.65,2.25,1.15,.75),(2.45,0,1.95,.95),(2.45,2.25,1.95,.75)):
        box(m,(x,0,z),(w,.32,h),"stucco")
    # Keep frame in the shell; the door can be supplied as a separate asset.
    for x in (.66,1.73):box(m,(x,-.045,.02),(.075,.12,2.25),"timber")
    box(m,(.66,-.045,2.18),(1.145,.12,.075),"timber")
    if include_door:
        box(m,(.73,.23,.05),(.99,.075,2.12),"timber")
        for z in (.25,1.22):
            box(m,(.84,.18,z),(.77,.04,.76),"paint")
        box(m,(1.53,.12,1.02),(.055,.08,.10),"steel")
    # Window: opaque dusty glass approximation, deeply set in opening.
    box(m,(2.50,.21,1.00),(1.85,.035,1.20),"glass")
    for x in (2.43,4.34,3.37):
        box(m,(x,-.035,.95),(.065,.12,1.30),"timber")
    for z in (.95,1.57,2.19):
        box(m,(2.43,-.035,z),(1.98,.12,.065),"timber")
    box(m,(2.38,-.15,.87),(2.1,.42,.08),"concrete")
    # Base course, parapet, exposed canopy beams, posts, fascia.
    for x,w in ((0,.65),(1.8,4.2)):
        box(m,(x,-.05,0),(w,.12,.18),"concrete")
    box(m,(-.08,-.10,2.86),(6.16,.52,.17),"concrete")
    box(m,(-.12,-1.35,2.60),(6.24,1.55,.10),"steel")
    box(m,(-.12,-1.39,2.53),(6.24,.10,.18),"paint")
    for x in (.12,1.9,3.9,5.78):
        box(m,(x,-1.30,0),(.11,.11,2.60),"steel")
        box(m,(x-.05,-1.35,0),(.21,.21,.11),"concrete")
        box(m,(x,-1.29,2.43),(.11,1.46,.13),"timber")
    # Side walls and separate roof slab turn facade into room shell.
    for x in (0,5.68):box(m,(x,.32,0),(.32,3.68,3),"stucco")
    box(m,(.32,3.68,0),(5.36,.32,3),"stucco")
    box(m,(-.06,-.04,3.0),(6.12,4.10,.12),"concrete")
    box(m,(-.12,-1.48,-.12),(6.24,5.60,.12),"concrete")
    # Original signage plaque and utility fixtures.
    box(m,(4.72,-.07,1.89),(.58,.08,.30),"paint")
    box(m,(4.78,-.14,2.40),(.22,.17,.14),"steel")
    box(m,(4.81,-.17,2.36),(.16,.12,.05),"glass")
    box(m,(5.1,-.09,.72),(.36,.13,.48),"steel")
    return m

MATERIALS={"stucco":("weathered_stucco",7,.95),
           "timber":("aged_timber",11,.8),"steel":("rusted_steel",19,.85),
           "concrete":("concrete",23,.8),
           "paint":("faded_teal",31,.7),"glass":("dusty_glass",37,.35)}

def run(output,size=256,helper=None):
    root=Path(output);root.mkdir(parents=True,exist_ok=False)
    s=Session(facade())
    for group,(preset,seed,weather) in MATERIALS.items():
        rel="textures/flagstaff/motor_court/"+group
        material(preset,root/rel,size,seed,weather,True)
        s.bind(group,rel+"/diffuse.dds",rel+"/normal.dds")
    asset=root/"motor_court_room.casset";save(s,asset)
    s.export_obj(root/"motor_court_room.obj")
    report={"schema":"chimster.motor-court-art.v1","asset":asset.name,"materials":list(MATERIALS),
            "texture_size":size,**s.mesh.stats(),"status":"first procedural art pass; native collision and runtime review outstanding"}
    if helper is not None:
        from .reference_native import package
        report["native"]=package(asset,root/"native","newvegas",64,helper=helper)
    (root/"manifest.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return report

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path);p.add_argument("--size",type=int,default=256);p.add_argument("--helper",type=Path)
    a=p.parse_args();print(json.dumps(run(a.output,a.size,a.helper),indent=2))
if __name__=="__main__":main()
