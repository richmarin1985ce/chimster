"""Bounded production adapters, never write the game directory."""
import hashlib
import json
import secrets
import tempfile
from pathlib import Path
from .project import Project,identifier,read_json,digest

LIMIT=16*1024*1024

class Production:
    def __init__(self,project,recovery,enabled=False):
        self.project=project
        self.recovery=recovery
        self.enabled=enabled
        self.pending=None
        self.audio_tools={}

    def preview(self,operation,id,output_id,revision,master_ids=(),aux_id=None,edits_json=None):
        self.pending=None
        identifier(output_id)
        m=self.project.read()
        if m["revision"]!=revision:raise ValueError("stale revision")
        outputs=[]
        def new_key(key):
            identifier(key)
            if any(k.casefold()==key.casefold() for k in m["artifacts"]):
                raise ValueError("output already exists")
        new_key(output_id)
        def source(key,kind=None,limit=LIMIT):
            a=m["artifacts"][identifier(key)]
            if a["size"]>limit or (kind and a["kind"]!=kind):raise ValueError("invalid input artifact")
            return a,self.project._object(a)
        if edits_json is not None and operation!="mesh-model":raise ValueError("unexpected modeling edits")
        if operation!="native-build" and master_ids:raise ValueError("unexpected masters")
        if operation not in ("fuz","texture-material","lip-preview","native-lip") and aux_id is not None:raise ValueError("unexpected auxiliary input")
        with tempfile.TemporaryDirectory(prefix="chimster-production-") as d:
            root=Path(d)
            name="generated-"+output_id
            if operation=="native-build":
                from .project_build import build
                from .mcp_operations import named_plugin
                if m["game"]!="newvegas":raise ValueError("FNV build only")
                new_key(output_id+".ids")
                a,p=source(id,limit=1024*1024)
                if a["kind"] not in ("records","quest"):raise ValueError("expected records or quest JSON")
                if len(master_ids)>4 or len(set(k.casefold() for k in master_ids))!=len(master_ids):
                    raise ValueError("invalid master list")
                if sum(m["artifacts"][identifier(k)]["size"] for k in master_ids)>32*1024*1024:
                    raise ValueError("master size limit")
                # Build in a disposable independent project, then extract exact outputs.
                scratch=Project.create(root/"scratch","Staging","newvegas")
                data=root/"source.json";data.write_bytes(p.read_bytes())
                scratch.add("source",a["kind"],data,0)
                staged=root/"masters";staged.mkdir()
                keys=[]
                for i,k in enumerate(master_ids):
                    source(k,"plugin")
                    q=named_plugin(self.project,k,m,staged)
                    key="master"+str(i)
                    scratch.add(key,"plugin",q,scratch.read()["revision"])
                    keys.append(key)
                if output_id.casefold() in {"source",*(k.casefold() for k in keys)}:raise ValueError("reserved staging ID")
                report=build(scratch,a["kind"],"source",output_id,name+".esp",scratch.read()["revision"],keys,False)
                for key in (output_id,output_id+".ids"):
                    meta=scratch.read()["artifacts"][key]
                    outputs.append((key,meta["kind"],meta["filename"],scratch.object(key).read_bytes()))
                summary={"kind":a["kind"],"requires_game_testing":True,"script_draft":False}
            elif operation=="navmesh":
                from .navmesh import generate
                _,p=source(id,limit=512*1024)
                spec=read_json(p,512*1024)
                report=generate(spec)
                raw=json.dumps(report,allow_nan=False,separators=(",",":")).encode()
                outputs.append((output_id,"other",name+".navmesh.json",raw))
                summary={"vertices":len(report["vertices"]),"triangles":len(report["triangles"]),
                         "scope":report["scope"],"native_registration":False}
            elif operation=="font":
                from .font_forge import create
                _,p=source(id,limit=256*1024)
                spec=read_json(p,256*1024)
                if set(spec)!={"family","glyphs"} or not isinstance(spec["glyphs"],dict) or len(spec["glyphs"])>512:
                    raise ValueError("invalid glyph specification")
                glyphs={int(k):v for k,v in spec["glyphs"].items()}
                if len(glyphs)!=len(spec["glyphs"]):raise ValueError("duplicate codepoint")
                target=root/(name+".ttf")
                summary=create(spec["family"],glyphs,target)
                outputs.append((output_id,"other",target.name,target.read_bytes()))
            elif operation in ("audio-normalize","audio-decode","audio-encode","lip-preview","native-lip"):
                from .mcp_audio import normalize_pcm,lip_preview
                from .audio import wav_info,xwma_info,convert
                a,p=source(id,"audio",8*1024*1024)
                ext=Path(a["filename"]).suffix.lower()
                if operation=="audio-normalize":
                    if ext!=".wav":raise ValueError("PCM WAV required")
                    raw=normalize_pcm(p.read_bytes())
                    outputs.append((output_id,"audio",name+".wav",raw))
                    summary=wav_info(raw)
                else:
                    expected=".xwm" if operation=="audio-decode" else ".wav"
                    if ext!=expected or operation not in self.audio_tools:raise ValueError("unsupported input or host backend unavailable")
                    src=root/("input"+ext);src.write_bytes(p.read_bytes())
                    if operation=="native-lip":
                        from .audio import native_lip
                        game={"skyrim":"Skyrim","skyrimse":"Skyrim","fallout4":"Fallout4"}.get(m["game"])
                        if not game or aux_id is None:raise ValueError("supported game and transcript required")
                        _,q=source(aux_id,limit=16384)
                        transcript=q.read_text(encoding="utf-8")
                        tool,fonix=self.audio_tools[operation]
                        target=root/(name+".lip")
                        native_lip(src,target,tool,Path(fonix),game,transcript)
                        summary={"format":"backend-generated native LIP","game":game,"requires_game_testing":True}
                        kind="audio"
                    elif operation=="lip-preview":
                        transcript=None
                        if aux_id is not None:
                            _,q=source(aux_id,limit=16384)
                            transcript=q.read_text(encoding="utf-8")
                        target=root/(name+".cues.json")
                        lip_preview(src,target,self.audio_tools[operation],transcript)
                        summary={"format":"Rhubarb mouth cues","native_lip":False}
                        kind="other"
                    else:
                        target=root/(name+(".xwm" if operation=="audio-encode" else ".wav"))
                        convert(src,target,self.audio_tools[operation],operation.split("-")[1])
                        summary=(xwma_info if operation=="audio-encode" else wav_info)(target.read_bytes())
                        kind="audio"
                    outputs.append((output_id,kind,target.name,target.read_bytes()))
            elif operation=="fuz":
                from .audio import pack_fuz,xwma_info
                a,p=source(id,"audio")
                if Path(a["filename"]).suffix.lower()!=".xwm":raise ValueError("XWM input required")
                raw=p.read_bytes()
                lip=b""
                if aux_id is not None:
                    b,q=source(aux_id,limit=1024*1024)
                    if Path(b["filename"]).suffix.lower()!=".lip":raise ValueError("LIP input required")
                    lip=q.read_bytes()
                summary={**xwma_info(raw),"lip_bytes":len(lip),"lip_validated":False}
                outputs.append((output_id,"audio",name+".fuz",pack_fuz(raw,lip)))
            elif operation=="reference-depth":
                from .reference_depth import build as build_depth
                from zipfile import ZipFile, ZIP_DEFLATED
                _,p=source(id,limit=128*1024)
                spec=read_json(p,128*1024)
                if not isinstance(spec,dict) or spec.get("schema")!="chimster.reference-depth.v1":
                    raise ValueError("Expected calibrated depth artifact job")
                if "rgb" in spec or "depth" in spec:raise ValueError("Use artifact IDs, not paths")
                staged=root/"inputs";staged.mkdir()
                for field in ("rgb","depth"):
                    a,q=source(spec.pop(field+"_artifact_id"),"texture",4*1024*1024)
                    ext=Path(a["filename"]).suffix.lower()
                    if ext not in (".png",".tiff",".tif"):raise ValueError("Expected PNG or TIFF depth frame")
                    filename=field+ext
                    (staged/filename).write_bytes(q.read_bytes());spec[field]=filename
                target=root/"depth"
                _,summary=build_depth(spec,staged,target)
                archive=root/(name+".zip")
                with ZipFile(archive,"x",compression=ZIP_DEFLATED) as z:
                    for item in sorted(target.rglob("*")):
                        if item.is_file():z.write(item,item.relative_to(target).as_posix())
                if archive.stat().st_size>LIMIT:raise ValueError("Reference depth package size limit")
                outputs.append((output_id,"package",archive.name,archive.read_bytes()))
                summary={"triangles":summary["triangles"],"open_surface":True,"depth_inferred":False,
                         "scope":"calibrated RGB-D visible surface; no native export"}
            elif operation=="reference-reconstruct":
                from .reference_forge import build as reconstruct_reference
                from zipfile import ZipFile, ZIP_DEFLATED
                _,p=source(id,limit=128*1024)
                spec=read_json(p,128*1024)
                if spec.get("schema")!="chimster.reference.v1" or not isinstance(spec.get("views"),dict):
                    raise ValueError("Expected reference job with artifact IDs")
                if not 1<=len(spec["views"])<=6:raise ValueError("Reference view budget")
                if type(spec.get("texture_size",256)) is not int or spec.get("texture_size",256)>512:
                    raise ValueError("AI reference texture size limit")
                spec["texture_size"]=spec.get("texture_size",256)
                total=0;staged=root/"inputs";staged.mkdir()
                for i,(view,entry) in enumerate(spec["views"].items()):
                    if not isinstance(entry,dict) or "file" in entry:raise ValueError("Artifact IDs required, not paths")
                    a,q=source(entry.pop("artifact_id"),"texture",4*1024*1024)
                    total+=a["size"]
                    if total>12*1024*1024:raise ValueError("Reference image budget")
                    ext=Path(a["filename"]).suffix.lower()
                    if ext not in (".png",".jpg",".jpeg",".webp"):raise ValueError("Unsupported reference image")
                    filename=str(i)+ext
                    (staged/filename).write_bytes(q.read_bytes());entry["file"]=filename
                target=root/"reference"
                _,summary=reconstruct_reference(spec,staged,target)
                # Archive is a portable local artifact, never installed or extracted here.
                archive=root/(name+".zip")
                with ZipFile(archive,"x",compression=ZIP_DEFLATED) as z:
                    for item in sorted(target.rglob("*")):
                        if item.is_file():z.write(item,item.relative_to(target).as_posix())
                if archive.stat().st_size>LIMIT:raise ValueError("Reference package size limit")
                outputs.append((output_id,"package",archive.name,archive.read_bytes()))
                summary={"triangles":summary["triangles"],"geometry_audit":summary["geometry_audit"],
                         "scope":"editable reference bundle; no native export or automatic installation"}
            elif operation=="texture-material":
                from PIL import Image
                from .textures import build_material
                _,p=source(id,"texture")
                _,q=source(aux_id,"texture")
                for image in (p,q):
                    with Image.open(image) as im:
                        if max(im.size)>1024 or min(im.size)<1:raise ValueError("image dimension limit")
                target=root/"maps"
                summary=build_material(p,q,target)
                summary.pop("output",None)
                for suffix in ("n","s"):
                    for ext in ("png","dds"):
                        key=output_id+"."+suffix+"."+ext
                        new_key(key)
                        outputs.append((key,"texture",name+"_"+suffix+"."+ext,(target/("material_"+suffix+"."+ext)).read_bytes()))
            elif operation=="mesh-model":
                from .scene import load_obj
                from .asset_forge import Session
                from .mcp_modeling import apply_edits
                a,p=source(id,"mesh",8*1024*1024)
                if Path(a["filename"]).suffix.lower()!=".obj" or not isinstance(edits_json,str) or len(edits_json)>65536:
                    raise ValueError("OBJ and bounded modeling edits required")
                session=Session(load_obj(p));before=session.report()
                count=apply_edits(session,edits_json)
                target=root/(name+".obj");session.export_obj(target)
                Session(load_obj(target))
                outputs.append((output_id,"mesh",target.name,target.read_bytes()))
                summary={"before":before,"after":session.report(),"edits":count,"native_export":False}
            elif operation=="scene-render":
                from .scene import Scene,Camera,transformed
                from .gpu_viewport import Renderer,Settings
                from .atlas import write_png
                from math import sqrt,tan,radians
                _,p=source(id,"scene",8*1024*1024)
                scene=Scene.load(p)
                triangles=sum(len(scene.assets[i.asset].faces) for i in scene.instances)
                vertices=sum(len(scene.assets[i.asset].vertices) for i in scene.instances)
                if not scene.instances or not 1<=triangles<=250000 or vertices>500000:
                    raise ValueError("scene rendering budget")
                # Fit every transformed object using a conservative bounding sphere.
                lo=[float("inf")]*3;hi=[float("-inf")]*3
                for instance in scene.instances:
                    for v in transformed(scene.assets[instance.asset],instance):
                        for k in range(3):
                            lo[k]=min(lo[k],v[k]);hi[k]=max(hi[k],v[k])
                center=tuple((a+b)/2 for a,b in zip(lo,hi))
                radius=max(.01,sqrt(sum((b-a)**2 for a,b in zip(lo,hi)))/2)
                width,height=960,540
                distance=radius*(1+1.2/tan(radians(22.5)))
                if distance+radius>9000000:raise ValueError("scene extent exceeds camera range")
                settings=Settings(near=max(.001,distance-radius*1.1),far=max(1.,distance+radius*2),
                                  cull=False,lod_distances=(1e7,2e7,3e7))
                camera=Camera(center=center,zoom=height/(2*tan(radians(22.5))*distance))
                if camera.zoom<.001:raise ValueError("scene too large for camera zoom")
                renderer=Renderer()
                try:
                    pixels,report=renderer.render(scene,camera,width,height,settings=settings)
                finally:
                    renderer.close()
                target=root/(name+".png");write_png(target,width,height,pixels)
                outputs.append((output_id,"texture",target.name,target.read_bytes()))
                summary={"width":width,"height":height,"instances":len(scene.instances),"triangles":triangles,
                         "renderer":report,"scope":"full portable scene with default materials; no game engine or live viewport capture"}
            elif operation in ("mesh-lod","mesh-preview"):
                from .scene import load_obj
                from .asset_forge import Session
                a,p=source(id,"mesh",8*1024*1024)
                if Path(a["filename"]).suffix.lower()!=".obj":raise ValueError("OBJ required")
                s=Session(load_obj(p))
                if operation=="mesh-lod":
                    from .lod import bounds
                    before=s.report()
                    span=max(b-a for a,b in bounds(s.mesh))
                    if span<=0:raise ValueError("degenerate mesh")
                    s.simplify(span/32)
                    target=root/(name+".obj");s.export_obj(target)
                    Session(load_obj(target))
                    outputs.append((output_id,"mesh",target.name,target.read_bytes()))
                    summary={"before":before,"after":s.report(),"native_export":False}
                else:
                    from .lod import bake
                    from .atlas import write_png
                    if len(s.mesh.faces)>2000:raise ValueError("preview triangle budget")
                    rgba,summary=bake(s.mesh,size=128)
                    target=root/(name+".png");write_png(target,128,128,rgba)
                    outputs.append((output_id,"texture",target.name,target.read_bytes()))
                    summary["scope"]="flat-color orthographic mesh preview; not full scene rendering"
            else:raise ValueError("unsupported production operation")
        if sum(len(r[3]) for r in outputs)>LIMIT:raise ValueError("output size limit")
        if self.project.read()["revision"]!=revision:raise ValueError("project changed while staging")
        token=secrets.token_urlsafe(24) if self.enabled else None
        if token:self.pending=(token,revision,outputs)
        return {"operation":operation,"revision":revision,"summary":summary,"apply_enabled":self.enabled,
                "proposal_token":token,"outputs":[{"id":k,"kind":kind,"filename":n,"size":len(raw),
                   "sha256":hashlib.sha256(raw).hexdigest()} for k,kind,n,raw in outputs]}

    def apply(self,token):
        if not self.enabled or self.pending is None or not token.isascii() or not secrets.compare_digest(token,self.pending[0]):
            raise ValueError("invalid production proposal")
        _,revision,outputs=self.pending
        self.pending=None
        with tempfile.TemporaryDirectory(prefix="chimster-production-apply-") as d:
            changes=[]
            for key,kind,name,raw in outputs:
                p=Path(d)/name;p.write_bytes(raw)
                changes.append({"op":"add","id":key,"kind":kind,"source":str(p),"replace":False})
            after=self.project.batch(changes,revision)
        self.recovery.pending=None
        self.recovery.record_commit(revision,after["revision"])
        return {"revision":after["revision"],"outputs":[{"id":k,**after["artifacts"][k]} for k,_,_,_ in outputs],
                "undo_target_revision":revision}
