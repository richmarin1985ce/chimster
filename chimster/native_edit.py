"""Bounded typed replacement; preserve untouched subrecord framing."""
import struct
import zlib
from .native_parser import subrecords, record_payload, subrecord_spans
from .native_catalog import references
from .native_profiles import PROFILES
from dataclasses import replace

def edit_reference(profile,node,slots,index,expected,target,record_types, offset=None):
    if PROFILES[profile].family=="TES3":
        raise ValueError("TES3 reference editing unsupported")
    sig=node.signature.decode("ascii")
    original=record_payload(profile,node)
    spans=list(subrecord_spans(profile,original))
    parts=[(tag,original[start:end]) for tag,_,start,end in spans]
    if type(index) is not int or not 0<=index<len(parts):
        raise ValueError("missing field")
    tag,raw=parts[index]
    edges,opaque=references(profile,sig,parts,slots,include_null=True)
    candidates=[(o,k) for i,o,t,k in edges if i==index and t==expected and (offset is None or o==offset)]
    if len(candidates)!=1 or index in opaque:
        raise ValueError("ambiguous, stale or unsupported reference")
    field_offset,kinds=candidates[0]
    if profile=="new-vegas" and sig=="CONT" and tag==b"CNTO" and target is None:
        raise ValueError("Container inventory requires a non-null item")
    if target is not None and (record_types.get(target) is None or
        kinds and record_types[target] not in kinds):
        raise ValueError("unresolved or wrong-type target")
    if target==expected:
        return node
    compressed=bool(struct.unpack_from("<I",node.header,8)[0]&0x40000)
    data=bytearray(original)
    _,_,start,end=spans[index]
    if not 0<=field_offset<=end-start-4:
        raise ValueError("reference offset outside field")
    struct.pack_into("<I",data,start+field_offset,slots.encode(target))
    payload=struct.pack("<I",len(data))+zlib.compress(data) if compressed else bytes(data)
    result=replace(node,payload=payload)
    list(subrecords(profile,result))
    return result

def semantic_fields(profile,node,slots):
    """Compare known references by origin; retain all other bytes."""
    parts=list(subrecords(profile,node))
    edges,opaque=references(profile,node.signature.decode("ascii"),parts,slots)
    normalized=[]
    for i,(tag,raw) in enumerate(parts):
        value=bytearray(raw)
        targets=[]
        for field,offset,target,_ in edges:
            if field==i:
                value[offset:offset+4]=bytes(4)
                targets.append((offset,target))
        normalized.append((tag,bytes(value),tuple(targets)))
    return tuple(normalized),tuple(opaque)
