"""Header-only index; payloads are accessed by offset on demand."""
import mmap
import struct
from pathlib import Path
from dataclasses import dataclass
from .native_profiles import canonical_profile, PROFILES
from .record_graph import Slots

@dataclass(frozen=True, slots=True)
class Header:
    signature: bytes
    form_id: int
    flags: int
    offset: int
    size: int
    groups: tuple

def scan(profile, path):
    profile = PROFILES[canonical_profile(profile)]
    if profile.family != "TES4" or profile.light_runtime:
        raise ValueError("Only classic full-slot TES4 formats supported")
    rh, gh = profile.record_header, profile.group_header
    with Path(path).open("rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data:
        if len(data)<rh or data[:4]!=b"TES4":
            raise ValueError("Invalid plugin header")
        end = rh + struct.unpack_from("<I",data,4)[0]
        if end>len(data): raise ValueError("Truncated plugin header")
        masters=[]
        pos=rh
        while pos<end:
            if pos+6>end: raise ValueError("Truncated header subrecord")
            tag,n=struct.unpack_from("<4sH",data,pos)
            pos+=6
            if pos+n>end: raise ValueError("Truncated header payload")
            if tag==b"MAST": masters.append(data[pos:pos+n].rstrip(bytes(1)).decode("cp1252"))
            pos+=n
        slots=Slots(Path(path).name,masters)
        rows=[]
        def walk(pos,limit,groups):
            if len(groups)>64: raise ValueError("Excessive group depth")
            while pos<limit:
                if pos+8>limit: raise ValueError("Truncated record")
                sig,n=struct.unpack_from("<4sI",data,pos)
                if sig==b"GRUP":
                    if n<gh or pos+n>limit: raise ValueError("Invalid group size")
                    label,kind=struct.unpack_from("<4si",data,pos+8)
                    walk(pos+gh,pos+n,groups+((kind,label),))
                    pos+=n
                else:
                    if pos+rh+n>limit: raise ValueError("Truncated record payload")
                    flags,form=struct.unpack_from("<II",data,pos+8)
                    rows.append((slots.decode(form),Header(sig,form,flags,pos,n,groups)))
                    pos+=rh+n
        walk(end,len(data),())
        return tuple(masters),tuple(rows)

class HeaderIndex:
    def __init__(self, profile, paths):
        self.paths=tuple(Path(p) for p in paths)
        self.history={}
        self.winners={}
        for path in self.paths:
            _,rows=scan(profile,path)
            for key,header in rows:
                if key is None: continue
                entry=(path,header)
                self.history.setdefault(key,[]).append(entry)
                if header.flags & 0x20: self.winners.pop(key,None)
                else: self.winners[key]=entry
