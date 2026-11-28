"""Bounded FNV CELL XCLR membership (fopdoc FalloutNV/Records/CELL).
Region polygons and per-cell membership are separate native data.
"""
import struct
from .record_graph import Identity

ORDER=tuple(b"EDID FULL DATA XCLC XCLL IMPF LTMP LNAM XCLW XNAM XCLR XCIM XCET XEZN XCCM XCWT XOWN XRNK XCAS XCMT XCMO".split())

def decode(parts,slots):
    hits=[raw for tag,raw in parts if tag==b"XCLR"]
    if not hits:return ()
    if len(hits)!=1 or len(hits[0])%4:
        raise ValueError("Malformed or duplicate XCLR")
    keys=[]
    for (raw,) in struct.iter_unpack("<I",hits[0]):
        key=slots.decode(raw)
        if key is None or key in keys:raise ValueError("Null or duplicate region FormID")
        keys.append(key)
    return tuple((k.origin,k.local) for k in keys)

def normalize(values,index,world):
    if not isinstance(values,(tuple,list)) or len(values)>1024:
        raise ValueError("Expected region identity list (maximum 1024)")
    keys=[]
    for value in values:
        if not isinstance(value,(tuple,list)) or len(value)!=2:
            raise ValueError("Expected plugin and local FormID")
        key=Identity(*value)
        row=index.active.get(key,{})
        spec=row.get("region_spec") or {}
        if row.get("signature")!="REGN" or tuple(spec.get("world") or ())!=(world.origin,world.local):
            raise ValueError("Region missing, unsupported, or belongs to a different world")
        if key in keys:raise ValueError("Duplicate region")
        keys.append(key)
    return tuple((k.origin,k.local) for k in keys)

def apply(parts,values,slots):
    parts=list(parts)
    # Refuse ambiguous source fields. Existing IDs are decoded using identical
    # source slots, guaranteed by the calling preservation path.
    decode(parts,slots)
    hits=[i for i,(tag,_) in enumerate(parts) if tag==b"XCLR"]
    raw=b"".join(struct.pack("<I",slots.encode(Identity(*key))) for key in values)
    if hits:
        if raw:parts[hits[0]]=(b"XCLR",raw)
        else:parts.pop(hits[0])
    elif raw:
        rank=ORDER.index(b"XCLR")
        pos=next((i for i,(tag,_) in enumerate(parts) if tag in ORDER and ORDER.index(tag)>rank),len(parts))
        parts.insert(pos,(b"XCLR",raw))
    return parts
