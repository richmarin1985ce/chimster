"""Original expansion concept-sheet production briefs, derived from canonical kit IDs."""
from pathlib import Path
import json
from math import isfinite

STYLES={
 "flagstaff":"2281 high-desert caravan and roadside salvage architecture; sun-bleached stucco, timber, stone, repaired sheet metal",
 "baltimore":"weathered Mid-Atlantic industrial and rowhouse architecture; original post-apocalyptic salvage detailing",
 "nautica":"salt-weathered coastal island architecture; shingle, timber, masonry and marine fixtures",
 "coldharbour":"surreal dark stone, ash-covered surfaces and forged iron; original oppressive ruin architecture",
 "hunting":"forest hunting culture; rough timber, stone, roots and thatch; ritual wilderness",
 "pits":"mineral excavation and quarantine architecture; salt stone, obsidian, bronze and industrial fittings",
}

def briefs(catalog):
    if catalog.get("schema")!="chimster.expansion-architecture.v1":raise ValueError("Unknown architecture catalog")
    projects=catalog["projects"]
    if {p["project"] for p in projects}!=set(STYLES) or len(projects)!=6:
        raise ValueError("Expected six canonical expansion projects")
    result=[]
    for p in projects:
        project=p["project"]
        for kit in p["kits"]:
            w,d,h=kit["dimensions_m"]
            if any(not isfinite(v) or v<0 for v in (w,d,h)):raise ValueError("Invalid kit dimensions")
            # Do not reconstruct an entire building as an opaque solid; start with modular parts.
            if h==0:
                modules=[("marker",.6,.6,1.5),("boundary_stone",1.2,.8,.6),
                         ("ground_tile",2,2,.15),("entrance_post",.5,.5,2.2)]
            else:
                modules=[("wall",min(3,w),.35,min(3,h)),("door_frame",1.4,.45,min(2.8,h)),
                         ("floor",2,2,.2),("trim",2,.25,.3)]
            assets=[{"asset":kit["id"]+"_"+n,"dimensions":[round(a*1.25,3) for a in (x,y,z)],
                     "surface":"block","alignment":"translate","sockets":{}} for n,x,y,z in modules]
            job={"schema":"chimster.reference-kit.v1","grid":[2,2],"resolution":32,"texture_size":256,
                 "sheets":{v:{"file":v+".png","background":"alpha"} for v in ("front","right","top","back","left","bottom")},
                 "assets":assets}
            result.append({"project":project,"kit":kit["id"],"title":kit["title"],"style":STYLES[project],
                           "materials":kit["materials"],"zones":kit["zones"],"modules":[{"id":a["asset"],"nominal_size_m":list(m[1:])} for a,m in zip(assets,modules)],
                           "reference_job":job,
                           "art_instructions":"Create six separate transparent 2x2 orthographic sheets, consistent module ordering and dimensions; straight-on, no labels or shadows. Keep the object within 80% of its calibrated frame. Preserve openings, materials and asymmetries across views. Use original designs only; no copied game textures.",
                           "status":"artwork and playable review pending; dimensions are proposed production defaults"})
    return result

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("catalog",type=Path);p.add_argument("output",type=Path)
    a=p.parse_args();items=briefs(json.loads(a.catalog.read_text(encoding="utf-8")))
    a.output.mkdir(parents=True,exist_ok=False)
    for item in items:
        dest=a.output/item["project"]/item["kit"];dest.mkdir(parents=True)
        for name,data in (("art-brief.json",item),("kit-job.json",item["reference_job"])):
            (dest/name).write_text(json.dumps(data,indent=2),encoding="utf-8")
    print(json.dumps({"kits":len(items),"modules":sum(len(i["modules"]) for i in items),"status":"briefs only; artwork not generated"}))
if __name__=="__main__":main()
