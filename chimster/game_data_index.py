"""Persistent, read-only classic plugin browser cache. Retail files are never written."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import struct
from .header_index import parallel_scan
from .native_profiles import PROFILES, canonical_profile
from .native_parser import Node, subrecords

def user_data():
    return Path(os.getenv("LOCALAPPDATA") or Path.home()/".local"/"share")/"Chimster"

def fingerprint(path):
    s=Path(path).stat()
    return (s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def cache_path(profile, paths):
    key=json.dumps([canonical_profile(profile),[str(Path(p).resolve()) for p in paths]])
    return user_data()/"indexes"/("headers-v1-"+hashlib.sha256(key.encode()).hexdigest()+".sqlite3")

def build_index(profile, paths, *, database=None, workers=None, progress=lambda *_:None):
    paths=tuple(Path(p).resolve(strict=True) for p in paths)
    if not paths:raise ValueError("Select at least one plugin")
    profile=canonical_profile(profile)
    database=Path(database or cache_path(profile,paths))
    database.parent.mkdir(parents=True,exist_ok=True)
    original=[fingerprint(p) for p in paths]
    manifest=json.dumps([profile,[[str(p),*f] for p,f in zip(paths,original)]])
    with sqlite3.connect(database,timeout=30) as db:
        db.execute("CREATE TABLE IF NOT EXISTS metadata (manifest TEXT NOT NULL)")
        db.execute("""CREATE TABLE IF NOT EXISTS headers (
            plugin INTEGER, path TEXT, sig TEXT, form INTEGER, origin TEXT, local INTEGER,
            flags INTEGER, offset INTEGER, size INTEGER, groups TEXT,
            PRIMARY KEY(plugin,offset))""")
        db.execute("CREATE INDEX IF NOT EXISTS header_signature ON headers(sig,plugin,offset)")
        db.commit()
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT manifest FROM metadata").fetchone()==(manifest,):
            return database,True
        db.execute("DELETE FROM metadata")
        db.execute("DELETE FROM headers")
        for i,(p,(_,rows)) in enumerate(parallel_scan(profile,paths,workers)):
            db.executemany("INSERT INTO headers VALUES (?,?,?,?,?,?,?,?,?,?)",(
                (i,str(p),h.signature.decode("ascii",errors="replace"),h.form_id,
                 key.origin if key else None,key.local if key else None,h.flags,h.offset,h.size,
                 json.dumps([(k,v.hex()) for k,v in h.groups])) for key,h in rows))
            progress(i+1,len(paths),p.name,len(rows))
        if [fingerprint(p) for p in paths]!=original:
            raise ValueError("A plugin changed during indexing; retry")
        db.execute("INSERT INTO metadata VALUES (?)",(manifest,))
    return database,False

def signatures(database):
    with sqlite3.connect(database) as db:
        return db.execute("SELECT sig,count(*) FROM headers GROUP BY sig ORDER BY sig").fetchall()

def page(database, signature="", offset=0, limit=250):
    if not 0<=offset or not 1<=limit<=1000:raise ValueError("Invalid page")
    where=" WHERE sig=?" if signature else ""
    args=(signature,) if signature else ()
    with sqlite3.connect(database) as db:
        db.row_factory=sqlite3.Row
        count=db.execute("SELECT count(*) FROM headers"+where,args).fetchone()[0]
        rows=db.execute("SELECT * FROM headers"+where+" ORDER BY plugin,offset LIMIT ? OFFSET ?",(*args,limit,offset))
        return count,[dict(r) for r in rows]

def inspect_record(profile,database,row):
    p=PROFILES[canonical_profile(profile)]
    path=Path(row["path"])
    with sqlite3.connect(database) as db:
        manifest=json.loads(db.execute("SELECT manifest FROM metadata").fetchone()[0])
    expected=next((tuple(v[1:]) for v in manifest[1] if v[0]==str(path)),None)
    if expected!=fingerprint(path):raise ValueError("Plugin changed after indexing; reload game data")
    with path.open("rb") as f:
        f.seek(row["offset"]);header=f.read(p.record_header)
        if len(header)!=p.record_header or struct.unpack_from("<III",header,4)!=(row["size"],row["flags"],row["form"]):
            raise ValueError("Record header changed; reload game data")
        if row["size"]>64*1024*1024:raise ValueError("Record exceeds inspection limit")
        payload=f.read(row["size"])
    if len(payload)!=row["size"] or expected!=fingerprint(path):raise ValueError("Plugin changed while reading")
    node=Node(header[:4],header,payload)
    fields=[]
    for tag,raw in subrecords(p.name,node):
        label=tag.decode("ascii",errors="replace")
        value=raw.rstrip(b"\0").decode("cp1252",errors="replace") if tag in (b"EDID",b"FULL") else raw[:64].hex(" ")
        fields.append(dict(tag=label,bytes=len(raw),preview=value))
        if len(fields)>=250:break
    return {"plugin":str(path),"signature":row["sig"],"disk_form_id":f'{row["form"]:08X}',
            "origin":row["origin"],"local_id":row["local"],"deleted":bool(row["flags"]&0x20),
            "groups":json.loads(row["groups"]),"offset":row["offset"],"fields":fields}

def create_override(profile,database,row,destination):
    """Copy a top-level source record into a new ESP, preserving disk-local slots.

    The source's exact master list followed by its own name is the destination's
    master list. Thus existing raw FormIDs (even opaque fields) remain unchanged.
    Nested groups require semantic group reconstruction and are not yet supported.
    """
    from .header_index import read_header
    from .plugin_session import esp_bytes,resolve
    from .native_save import save
    from .record_graph import Slots
    p=PROFILES[canonical_profile(profile)]
    if p.name not in ("new-vegas","oblivion"):raise ValueError("Override creation is not supported for this profile")
    path=Path(row["path"])
    if row["flags"]&0x20:raise ValueError("Deleted records cannot be copied")
    groups=json.loads(row["groups"])
    if len(groups)!=1 or groups[0]!=[0,row["sig"].encode("ascii").hex()] or row["sig"] in ("CELL","WRLD","DIAL"):
        raise ValueError("Only standalone top-level records can be copied in this preview; nested/world/dialogue groups are not yet supported")
    inspect_record(profile,database,row)  # checks change detection and payload framing
    masters,_,_=read_header(profile,path)
    names=(*masters,path.name)
    resolved={x.name.casefold():x for x in resolve(profile,path.parent,[path.name])}
    if set(resolved)!=set(n.casefold() for n in names):
        raise ValueError("Source does not explicitly contain all transitive master slots")
    ordered=[resolved[n.casefold()] for n in names]
    key=Slots(path.name,masters).decode(row["form"])
    if key is None or key.origin!=row["origin"] or key.local!=row["local"]:raise ValueError("Invalid source identity")
    dest=Path(destination)
    if dest.name.casefold() in resolved:raise ValueError("Choose a distinct new ESP name")
    with path.open("rb") as f:
        f.seek(row["offset"])
        record=f.read(p.record_header+row["size"])
    # Recheck after reading; do not use stale bytes or silently remap references.
    inspect_record(profile,database,row)
    if len(record)!=p.record_header+row["size"]:raise ValueError("Truncated record")
    group=struct.pack("<4sI4si",b"GRUP",p.group_header+len(record),record[:4],0)+bytes(p.group_header-16)+record
    save(p.name,esp_bytes(p.name,dest,ordered,count=2)+group,dest)
    return dest
