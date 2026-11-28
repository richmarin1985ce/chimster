"""Typed New Vegas CELL environmental overrides; fopdoc CELL layout.

Known subrecords only. Preserve unrelated data, record flags and source slots.
"""
import struct
from math import isfinite
from .record_graph import Identity
from .world_cell_regions import ORDER

LINKS={"image_space":(b"XCIM","IMGS"),"encounter_zone":(b"XEZN","ECZN"),
       "climate":(b"XCCM","CLMT"),"water":(b"XCWT","WATR"),
       "acoustic_space":(b"XCAS","ASPC"),"music":(b"XCMO","MUSC")}
FIELDS={"water_height":(b"XCLW","<f"),"lighting":(b"XCLL","<12B2f2i3f")}

def one(parts,tag,size):
    hits=[v for t,v in parts if t==tag]
    if not hits:return None
    if len(hits)!=1 or len(hits[0])!=size:
        raise ValueError("Unsupported or duplicate CELL field "+tag.decode("ascii"))
    return hits[0]

def decode(parts,slots):
    result={}
    data=one(parts,b"DATA",1)
    if data is not None:result["has_water"]=bool(data[0]&2)
    for name,(tag,kind) in LINKS.items():
        raw=one(parts,tag,4)
        if raw is not None:
            key=slots.decode(struct.unpack("<I",raw)[0])
            if key is not None:result[name]=(key.origin,key.local)
    for name,(tag,fmt) in FIELDS.items():
        raw=one(parts,tag,struct.calcsize(fmt))
        if raw is not None:
            values=struct.unpack(fmt,raw)
            if not all(isfinite(v) for v in values):raise ValueError("Nonfinite CELL field "+name)
            result[name]=values
    return result

def normalize(values,index):
    if not isinstance(values,dict):raise ValueError("Expected environmental field mapping")
    result={}
    for name,value in values.items():
        if name=="has_water":
            if type(value)!=bool:raise ValueError("has_water must be boolean")
            result[name]=value
        elif name in LINKS:
            if value is None:result[name]=None;continue
            if not isinstance(value,(tuple,list)) or len(value)!=2:raise ValueError("Expected plugin and local FormID")
            key=Identity(*value)
            if index.active.get(key,{}).get("signature")!=LINKS[name][1]:raise ValueError("Wrong or missing record for "+name)
            result[name]=(key.origin,key.local)
        elif name in FIELDS:
            if value is None:result[name]=None;continue
            if not isinstance(value,(list,tuple)) or any(type(v) not in (int,float) or not isfinite(v) for v in value):raise ValueError("Invalid "+name)
            fmt=FIELDS[name][1]
            try:parsed=struct.unpack(fmt,struct.pack(fmt,*value))
            except (struct.error,OverflowError) as exc:raise ValueError("Invalid "+name) from exc
            if not all(isfinite(v) for v in parsed):raise ValueError("Nonfinite "+name)
            if name=="water_height" and abs(parsed[0])>1e7:raise ValueError("Water height out of range")
            if name=="lighting" and (parsed[12]<0 or parsed[13]<parsed[12] or parsed[16]<0 or parsed[17]<0 or parsed[18]<0):
                raise ValueError("Invalid fog distances, fade or power")
            result[name]=parsed
        else:raise ValueError("Unsupported CELL environment field "+name)
    return result

def apply(parts,values,slots):
    parts=list(parts)
    decode(parts,slots)
    for name,value in values.items():
        if name=="has_water":
            tag=b"DATA";old=one(parts,tag,1)
            if old is None:raise ValueError("Missing CELL flags")
            raw=bytes([(old[0]&~2)|(2 if value else 0)])
        elif name in LINKS:
            tag=LINKS[name][0]
            raw=None if value is None else struct.pack("<I",slots.encode(Identity(*value)))
        else:
            tag,fmt=FIELDS[name]
            raw=None if value is None else struct.pack(fmt,*value)
        hits=[i for i,(t,_) in enumerate(parts) if t==tag]
        if hits:
            if raw is None:parts.pop(hits[0])
            else:parts[hits[0]]=(tag,raw)
        elif raw is not None:
            rank=ORDER.index(tag)
            pos=next((i for i,(t,_) in enumerate(parts) if t in ORDER and ORDER.index(t)>rank),len(parts))
            parts.insert(pos,(tag,raw))
    return parts
