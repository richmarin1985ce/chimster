"""Public original synthetic motor court integration fixture for Flagstaff expansion mod.

Artwork is deterministic orthographic geometry-derived masks, not final concept art.
No retail game data or proprietary assets. Output is a review candidate only.
"""
from pathlib import Path
import json
from PIL import Image, ImageDraw
from .reference_forge import VIEWS
from .reference_kit import build_kit
from .reference_assembly import build as assemble
from .reference_native import package
from .fnv_world import build as world
from .worldspace import Terrain

# Each box occupies integer coordinates in a 32-unit calibrated image frame.
# Four different modules: wall, door-frame with opening, floor, and trim.
PARTS={
    "motor_court_wall":((3.2,.5,3.2),[(4,4,4,28,28,28)],(183,157,119)),
    "motor_court_door_frame":((1.6,.5,3.2),[(4,4,4,10,28,28),(22,4,4,28,28,28),(10,4,24,22,28,28)],(104,83,64)),
    "motor_court_floor":((2.4,2.4,.32),[(4,4,4,28,28,28)],(129,127,120)),
    "motor_court_trim":((2.4,.32,.4),[(4,4,4,28,28,28)],(83,96,97)),
}

def sheets(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    assets=[{"asset":name,"dimensions":list(dim),"cell":i}
            for i,(name,(dim,_,_)) in enumerate(PARTS.items())]
    for view,(axis,sign,a,sa,b,sb) in VIEWS.items():
        im=Image.new("RGBA",(128,128),(0,0,0,0));draw=ImageDraw.Draw(im)
        for i,(_,(_,boxes,color)) in enumerate(PARTS.items()):
            ox,oy=64*(i%2),64*(i//2)
            # Far-to-near box projection; all shapes are axis aligned.
            for box in sorted(boxes,key=lambda p:sign*p[axis]):
                l,h=box[a],box[a+3];bottom,top=box[b],box[b+3]
                if sa<0:l,h=32-h,32-l
                if sb<0:bottom,top=32-top,32-bottom
                draw.rectangle((ox+2*l,oy+2*(32-top),ox+2*h-1,oy+2*(32-bottom)-1),
                               fill=(*color,255))
        im.save(root/(view+".png"))
    job={"schema":"chimster.reference-kit.v1","grid":[2,2],"resolution":32,"texture_size":128,
         "sheets":{v:{"file":v+".png","background":"alpha"} for v in VIEWS},
         "conform":True,"alignment":"translate","seams":{"radius":2,"strength":.75},
         "sockets":{},"materials":{"roughness":.85,"metallic":0},"assets":assets}
    (root/"kit-job.json").write_text(json.dumps(job,indent=2),encoding="utf-8")
    return job

def run(root,helper=None):
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    src=root/"reference-sheets";job=sheets(src)
    reports=build_kit(job,src,root/"kit")
    # All four distinct assets are placed; two identical wall segments socket-snap.
    assets={n:f"kit/{n}/{n}.casset" for n in PARTS}
    rows=[{"id":"wall_a","asset":"motor_court_wall","position":[0,0,0]},
          {"id":"wall_b","asset":"motor_court_wall","attach":{"to":"wall_a","target_socket":"x_max","socket":"x_min"}},
          {"id":"door","asset":"motor_court_door_frame","position":[7,0,0]},
          {"id":"floor","asset":"motor_court_floor","position":[0,3,0]},
          {"id":"trim","asset":"motor_court_trim","position":[0,7,0]}]
    spec={"schema":"chimster.reference-assembly.v1","assets":assets,"instances":rows,
          "fnv":{"models":{n:"reference/"+n+".nif" for n in PARTS},
                 "metres_per_model_unit":1,"origin_m":[20,20,0],"game_units_per_model_unit":64}}
    scene,assembly=assemble(spec,root,root/"assembly")
    # Existing FNV experimental writer, matching the asset export scale.
    terrain=Terrain(tuple((0.,)*33 for _ in range(33)),spacing_m=2.,datum_m=0.)
    content=json.loads((root/"assembly"/"fnv-content.json").read_text())
    plugin=world(terrain,root/"MotorCourtFixture.esp",editor_id="RFMotorCourt",origin=(0,0),content=content)
    native={};compatibility={}
    if helper is not None:
        for name,rel in assets.items():
            native[name]=package(root/rel,root/"native"/name,"newvegas",64,helper=helper)
        # The same wall asset checks native geometry/material packaging in
        # other supported modern profiles. These are not cross-game world records.
        wall=root/assets["motor_court_wall"]
        for game in ("fallout3","skyrimse","fallout4"):
            compatibility[game]=package(wall,root/"compatibility"/game,game,64,helper=helper)
    result={"project":"flagstaff","kit":"motor_court","modules":reports,"assembly":assembly,
            "plugin_records":plugin["records"],"native_packages":native,"compatibility_packages":compatibility,
            "scope":"synthetic public production fixture; no collision, actual Last Resort layout or retail game validation"}
    (root/"fixture-report.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    return result

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path);p.add_argument("--helper",type=Path)
    a=p.parse_args();r=run(a.output,a.helper)
    print(json.dumps({"modules":len(r["modules"]),"instances":len(r["assembly"]["instances"]),
                      "records":r["plugin_records"],"native_packages":len(r["native_packages"]),"compatibility_profiles":list(r["compatibility_packages"])},indent=2))
if __name__=="__main__":main()
