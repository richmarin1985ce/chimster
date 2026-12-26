"""Classic TES4 header-only index; payloads are accessed by offset on demand."""
import mmap
import struct
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from dataclasses import dataclass
import os
from .native_profiles import canonical_profile, PROFILES
from .record_graph import Slots
from .native_parser import Node, subrecords

@dataclass(frozen=True, slots=True)
class Header:
    signature: bytes
    form_id: int
    flags: int
    offset: int
    size: int
    groups: tuple

def _profile(profile, *, scan_records=False):
    p=PROFILES[canonical_profile(profile)]
    if p.group_header is None or (scan_records and p.light_runtime):
        raise ValueError("Only classic full-slot TES4 formats supported")
    return p

def read_header(profile, path):
    """Read only the initial TES4 record, not the groups or record bodies."""
    p=_profile(profile)
    with Path(path).open("rb") as f:
        header=f.read(p.record_header)
        if len(header)!=p.record_header or header[:4]!=b"TES4":
            raise ValueError("Invalid plugin header: "+str(path))
        size,flags=struct.unpack_from("<II",header,4)
        if size>64*1024*1024 or size>os.fstat(f.fileno()).st_size-p.record_header:
            raise ValueError("Invalid plugin header extent: "+str(path))
        payload=f.read(size)
        if len(payload)!=size:raise ValueError("Truncated plugin header")
    masters=tuple(raw.rstrip(b"\0").decode("cp1252") for tag,raw in
                  subrecords(p.name,Node(b"TES4",header,payload)) if tag==b"MAST")
    Slots(Path(path).name,masters)
    return masters,flags,p.record_header+size

def scan(profile, path):
    p=_profile(profile,scan_records=True)
    masters,_,end=read_header(profile,path)
    rh,gh=p.record_header,p.group_header
    slots=Slots(Path(path).name,masters)
    with Path(path).open("rb") as file, mmap.mmap(file.fileno(),0,access=mmap.ACCESS_READ) as data:
        if end>len(data):raise ValueError("Truncated plugin header")
        rows=[]
        def walk(pos,limit,groups):
            if len(groups)>64:raise ValueError("Excessive group depth")
            while pos<limit:
                if pos+8>limit:raise ValueError("Truncated record")
                sig,n=struct.unpack_from("<4sI",data,pos)
                if sig==b"GRUP":
                    if n<gh or pos+n>limit:raise ValueError("Invalid group size")
                    label,kind=struct.unpack_from("<4si",data,pos+8)
                    walk(pos+gh,pos+n,groups+((kind,label),))
                    pos+=n
                else:
                    if pos+rh+n>limit:raise ValueError("Truncated record payload")
                    if sig in (b"TES3",b"TES4"):raise ValueError("Unexpected second plugin header")
                    flags,form=struct.unpack_from("<II",data,pos+8)
                    # Unresolved IDs stay visible in the browser but never become trusted identities.
                    try:key=slots.decode(form)
                    except ValueError:key=None
                    rows.append((key,Header(sig,form,flags,pos,n,groups)))
                    pos+=rh+n
        walk(end,len(data),())
    return masters,tuple(rows)

def reader_workers(value=None):
    if value is None:return max(1,min(8,os.cpu_count() or 1))
    if type(value) is not int or not 1<=value<=32:raise ValueError("Reader workers must be 1–32")
    return value

def parallel_scan(profile,paths,workers=None):
    """Ordered results with bounded parallel per-file readers."""
    paths=tuple(Path(p) for p in paths)
    with ThreadPoolExecutor(max_workers=reader_workers(workers)) as pool:
        # Each batch bounds peak header memory, and consumption preserves load order.
        width=reader_workers(workers)
        for start in range(0,len(paths),width):
            batch=paths[start:start+width]
            futures=[pool.submit(scan,profile,p) for p in batch]
            for path,future in zip(batch,futures):
                try:yield path,future.result()
                except Exception as exc:raise ValueError(f"{path.name}: {exc}") from exc

class HeaderIndex:
    def __init__(self, profile, paths, workers=None):
        self.paths=tuple(Path(p) for p in paths)
        self.history={}
        self.winners={}
        for path,(_,rows) in parallel_scan(profile,self.paths,workers):
            for key,header in rows:
                if key is None:continue
                entry=(path,header)
                self.history.setdefault(key,[]).append(entry)
                if header.flags & 0x20:self.winners.pop(key,None)
                else:self.winners[key]=entry
