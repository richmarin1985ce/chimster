"""Persistent, read-only classic plugin browser cache. Retail files are never written."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import struct
from .header_index import parallel_scan,reader_workers
from .native_profiles import PROFILES, canonical_profile
from .native_parser import Node, subrecords

def user_data():
    return Path(os.getenv("LOCALAPPDATA") or Path.home()/".local"/"share")/"Chimster"

def configured_workers(value=None):
    settings=user_data()/"data-index-settings.json"
    if value is not None:
        count=reader_workers(value)
        from .project import atomic_json
        settings.parent.mkdir(parents=True,exist_ok=True)
        atomic_json(settings,{"max_reader_workers":count})
        return count
    try:
        return reader_workers(json.loads(settings.read_text(encoding="utf-8"))["max_reader_workers"])
    except (OSError,ValueError,TypeError,KeyError):
        return reader_workers()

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
    with closing(sqlite3.connect(database,timeout=30)) as db, db:
        db.execute("PRAGMA journal_mode=WAL")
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
    with closing(sqlite3.connect(database)) as db, db:
        return db.execute("SELECT sig,count(*) FROM headers GROUP BY sig ORDER BY sig").fetchall()

def page(database, signature="", offset=0, limit=250):
    if not 0<=offset or not 1<=limit<=1000:raise ValueError("Invalid page")
    where=" WHERE sig=?" if signature else ""
    args=(signature,) if signature else ()
    with closing(sqlite3.connect(database)) as db, db:
        db.row_factory=sqlite3.Row
        db.execute("BEGIN")
        manifest=json.loads(db.execute("SELECT manifest FROM metadata").fetchone()[0])
        fingerprints={v[0]:tuple(v[1:]) for v in manifest[1]}
        count=db.execute("SELECT count(*) FROM headers"+where,args).fetchone()[0]
        rows=db.execute("SELECT * FROM headers"+where+" ORDER BY plugin,offset LIMIT ? OFFSET ?",(*args,limit,offset))
        return count,[{**dict(r),"fingerprint":fingerprints[r["path"]]} for r in rows]

def inspect_record(profile,database,row):
    p=PROFILES[canonical_profile(profile)]
    path=Path(row["path"])
    with closing(sqlite3.connect(database)) as db, db:
        manifest=json.loads(db.execute("SELECT manifest FROM metadata").fetchone()[0])
    expected=next((tuple(v[1:]) for v in manifest[1] if v[0]==str(path)),None)
    if expected!=row.get("fingerprint") or expected!=fingerprint(path):
        raise ValueError("Plugin changed after indexing; reload game data")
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
    return create_overrides(profile,database,[row],destination)

def create_overrides(profile,database,rows,destination):
    """Copy standalone record overrides with a common, exact master-slot prefix.

    Never reassign a raw FormID in opaque or compressed data. Each selected
    source's complete slot table must be an exact prefix of the new ESP's
    masters; otherwise fail without writing. Nested groups are unsupported.
    """
    from .header_index import read_header
    from .plugin_session import esp_bytes,resolve
    from .native_save import save
    from .record_graph import Slots
    p=PROFILES[canonical_profile(profile)]
    if p.name not in ("new-vegas","oblivion"):raise ValueError("Override creation is not supported for this profile")
    rows=tuple(rows)
    if not rows:raise ValueError("Select at least one record")
    candidates=[]
    identities=set()
    grouped={}
    for row in rows:
        path=Path(row["path"])
        if row["flags"]&0x20:raise ValueError("Deleted records cannot be copied")
        groups=json.loads(row["groups"])
        if len(groups)!=1 or groups[0]!=[0,row["sig"].encode("ascii").hex()] or row["sig"] in ("CELL","WRLD","DIAL"):
            raise ValueError("Only standalone top-level records can be copied in this preview; nested/world/dialogue groups are not yet supported")
        inspect_record(profile,database,row)
        masters,_,_=read_header(profile,path)
        names=(*masters,path.name)
        resolved={x.name.casefold():x for x in resolve(profile,path.parent,[path.name])}
        if set(resolved)!=set(n.casefold() for n in names):
            raise ValueError("Source does not explicitly contain all transitive master slots")
        key=Slots(path.name,masters).decode(row["form"])
        if key is None or key.origin!=row["origin"] or key.local!=row["local"]:raise ValueError("Invalid source identity")
        if key in identities:raise ValueError("Select only one source version per persistent record identity")
        identities.add(key)
        ordered=tuple(resolved[n.casefold()] for n in names)
        candidates.append(ordered)
        with path.open("rb") as f:
            f.seek(row["offset"])
            record=f.read(p.record_header+row["size"])
        inspect_record(profile,database,row)
        if len(record)!=p.record_header+row["size"]:raise ValueError("Truncated record")
        grouped.setdefault(record[:4],[]).append(record)
    master_paths=max(candidates,key=len)
    if any(master_paths[:len(candidate)]!=candidate for candidate in candidates):
        raise ValueError("Selected sources use different master-slot tables; copy separately to avoid altering unknown references")
    dest=Path(destination)
    if dest.name.casefold() in {x.name.casefold() for x in master_paths}:raise ValueError("Choose a distinct new ESP name")
    groups=[]
    for signature,records in grouped.items():
        payload=b"".join(records)
        groups.append(struct.pack("<4sI4si",b"GRUP",p.group_header+len(payload),signature,0)+bytes(p.group_header-16)+payload)
    save(p.name,esp_bytes(p.name,dest,master_paths,count=len(rows)+len(groups))+b"".join(groups),dest)
    return dest
