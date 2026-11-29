"""Package a reconstructed asset through Chimster's existing native exporters."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from math import isfinite
import json,re,shutil
from .asset_project import load
from .modern_nif import GAMES

def package(source,output,game,scale,legacy_diffuse_only=False,helper=None):
    source=Path(source).resolve();root=Path(output)
    if source.suffix.lower()!=".casset" or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",source.stem):
        raise ValueError("Expected named reference asset project")
    if game not in GAMES|{"morrowind","openmw"}:raise ValueError("Native exporter unavailable for target")
    if type(scale) not in (int,float) or not isfinite(scale) or not 0<scale<=100000:raise ValueError("Explicit native scale required")
    if type(legacy_diffuse_only) is not bool:raise ValueError("Invalid legacy option")
    if root.exists():raise FileExistsError(root)
    session=load(source);legacy=game in ("morrowind","openmw")
    omitted=[]
    if legacy:
        for group,mat in session.materials.items():
            if mat["normal"]:
                if not legacy_diffuse_only:raise ValueError("Legacy normal maps unsupported; explicitly approve diffuse-only export")
                omitted.append(mat["normal"]);mat["normal"]=""
    root.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=root.parent) as temp:
        stage=Path(temp)/"package";stage.mkdir()
        texture_paths=set()
        for mat in session.materials.values():
            for field in ("diffuse","normal"):
                if mat[field]:texture_paths.add(mat[field].replace(chr(92),"/"))
        for name in sorted(texture_paths):
            p=(source.parent/name).resolve()
            if not p.is_relative_to(source.parent) or not p.is_file() or p.stat().st_size>32*1024*1024:
                raise ValueError("Missing or invalid local material texture")
            q=stage/name;q.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,q)
        rel="meshes/reference/"+source.stem+".nif"
        nif=stage/rel;nif.parent.mkdir(parents=True)
        if legacy and helper is not None:raise ValueError("Legacy export does not use a modern helper")
        native=session.export_nif(nif,game,scale) if helper is None else session.export_nif(nif,game,scale,helper=helper)
        if not nif.is_file() or native.get("triangles")!=len(session.mesh.faces):
            raise ValueError("Native export did not return expected geometry")
        files={p.relative_to(stage).as_posix():sha256(p.read_bytes()).hexdigest() for p in sorted(stage.rglob("*")) if p.is_file()}
        report={"schema":"chimster.reference-native.v1","game":game,"scale":scale,"model":rel,
                "files":files,"omitted_legacy_normals":omitted,"triangles":len(session.mesh.faces),
                "collision":"not exported; separately author and validate",
                "status":"native exporter candidate; runtime and material review required"}
        (stage/"manifest.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        root.mkdir()
        for p in stage.iterdir():p.rename(root/p.name)
    return report

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("asset",type=Path);p.add_argument("output",type=Path)
    p.add_argument("game");p.add_argument("--scale",required=True,type=float)
    p.add_argument("--legacy-diffuse-only",action="store_true")
    p.add_argument("--helper",type=Path,help="Explicit trusted local native bridge for source checkout")
    a=p.parse_args();print(json.dumps(package(a.asset,a.output,a.game,a.scale,a.legacy_diffuse_only,a.helper),indent=2))
if __name__=="__main__":main()
