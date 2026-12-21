"""Versioned standalone Asset Forge project; portable geometry and material bindings."""
import json
from pathlib import Path
from .flora import Mesh
from .asset_forge import Session
from .modern_nif import texture_path

MAX_BYTES=64*1024*1024

def save(session,path):
    p=Path(path)
    if p.suffix.lower()!=".casset":raise ValueError("Expected .casset project")
    m=session.mesh
    project={"schema":2,"collision":session.collision,"collision_stale":session.collision_stale,
             "vertices":m.vertices,"uv":m.uv,"faces":m.faces,"materials":session.materials}
    if m.colors or session.rig or session.concept:
        project.update(schema=3,colors=m.colors,rig=session.rig.data() if session.rig else None,concept=session.concept)
    if session.prompt_plan is not None:
        from .asset_prompt import validate_plan
        import re
        if not isinstance(session.prompt_geometry_sha,str) or not re.fullmatch(r"[0-9a-f]{64}",session.prompt_geometry_sha):
            raise ValueError("Invalid generated geometry digest")
        # Schema 4 composes prompt provenance with existing schema-3 rig/concept/colors.
        project.update(schema=4,colors=m.colors,rig=session.rig.data() if session.rig else None,
                       concept=session.concept,prompt_plan=validate_plan(session.prompt_plan),
                       prompt_geometry_sha=session.prompt_geometry_sha)
    data=json.dumps(project,allow_nan=False,separators=(",",":")).encode("utf-8")
    if len(data)>MAX_BYTES:raise ValueError("Project exceeds size limit")
    with p.open("xb") as f:
        try:f.write(data)
        except OSError:
            f.close();p.unlink(missing_ok=True);raise

def load(path):
    p=Path(path)
    if p.suffix.lower()!=".casset" or not p.is_file() or p.stat().st_size>MAX_BYTES:raise ValueError("Expected bounded .casset project")
    try:
        d=json.loads(p.read_text(encoding="utf-8"))
        base={"schema","vertices","uv","faces","materials"}
        schemas={1:base,2:base|{"collision","collision_stale"},
                 3:base|{"collision","collision_stale","colors","rig","concept"},
                 4:base|{"collision","collision_stale","colors","rig","concept","prompt_plan","prompt_geometry_sha"}}
        if not isinstance(d,dict) or type(d.get("schema")) is not int or d["schema"] not in schemas or set(d)!=schemas[d["schema"]]:
            raise ValueError("Unsupported project schema")
        if not all(isinstance(d[k],list) for k in ("vertices","uv","faces")) or max(len(d[k]) for k in ("vertices","uv","faces"))>300000:
            raise ValueError("Invalid mesh arrays")
        if not isinstance(d.get("colors",[]),list) or len(d.get("colors",[]))>300000:raise ValueError("Invalid color array")
        if any(type(i) is not int for t,_ in d["faces"] for i in t):raise ValueError("Invalid index type")
        m=Mesh([tuple(v) for v in d["vertices"]],[tuple(v) for v in d["uv"]],[(tuple(t),mat) for t,mat in d["faces"]],[tuple(c) for c in d.get("colors",[])])
        s=Session(m);materials=d["materials"]
        if not isinstance(materials,dict) or set(materials)-set(s.groups()):raise ValueError("Unknown material bindings")
        for k,v in materials.items():
            if not isinstance(v,dict) or set(v)!={"diffuse","normal","cutout"} or type(v["cutout"]) is not bool or any(not isinstance(v[x],str) for x in ("diffuse","normal")):
                raise ValueError("Invalid material binding")
            s.materials[k]={"diffuse":texture_path(v["diffuse"]),"normal":texture_path(v["normal"]),"cutout":v["cutout"]}
        if d["schema"]>=2:
            from .collision_materials import validate
            if type(d["collision_stale"]) is not bool or (d["collision"] is None and d["collision_stale"]):raise ValueError("Invalid collision state")
            if d["collision"] is not None:validate(d["collision"],"newvegas")
            s.collision=d["collision"];s.collision_stale=d["collision_stale"]
        if d["schema"]>=3:
            if d["rig"] is not None:
                from .asset_rig import Rig
                s.set_rig(Rig.from_data(d["rig"],len(m.vertices)))
            if d["concept"] is not None:
                from .asset_concept import decode
                decode(d["concept"]);s.concept=d["concept"]
        if d["schema"]==4:
            import re
            from .asset_prompt import validate_plan
            s.prompt_plan=validate_plan(d["prompt_plan"])
            digest=d["prompt_geometry_sha"]
            if not isinstance(digest,str) or not re.fullmatch(r"[0-9a-f]{64}",digest):
                raise ValueError("Invalid generated geometry digest")
            s.prompt_geometry_sha=digest
        return s
    except (TypeError,KeyError,OverflowError) as e:raise ValueError("Malformed asset project") from e
