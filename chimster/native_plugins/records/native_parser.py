"""Read-only structural parser; preserves unknown payloads."""
from dataclasses import dataclass
import struct
import zlib
from ...native_profiles import PROFILES, canonical_profile
from ...profile_adapters import record_adapter

@dataclass(frozen=True)
class Node:
    signature: bytes
    header: bytes
    payload: bytes
    children: tuple = ()

def parse(profile, data, max_depth=64):
    p = PROFILES[canonical_profile(profile)]
    def walk(start, end, depth):
        if depth > max_depth:
            raise ValueError("group nesting limit")
        out = []
        while start < end:
            if end-start < p.record_header:
                raise ValueError("truncated header")
            sig, size = struct.unpack_from("<4sI", data, start)
            group = sig == b"GRUP" and p.group_header is not None
            h = p.group_header if group else p.record_header
            stop = start+size if group else start+h+size
            if stop < start+h or stop > end:
                raise ValueError("invalid record extent")
            header = bytes(data[start:start+h])
            payload = bytes(data[start+h:stop])
            children = walk(start+h, stop, depth+1) if group else ()
            out.append(Node(sig, header, payload, children))
            start = stop
        return tuple(out)
    return walk(0, len(data), 0)

def record_payload(profile, node, limit=64*1024*1024):
    """Return a bounded, validated uncompressed record payload."""
    adapter = record_adapter(profile)
    if node.signature == b"GRUP":
        raise ValueError("group is not a record")
    data = node.payload
    if adapter.compression_flag and struct.unpack_from("<I", node.header, 8)[0] & adapter.compression_flag:
        if len(data)<4:
            raise ValueError("truncated compressed record")
        expected = struct.unpack_from("<I", data)[0]
        if expected > limit:
            raise ValueError("decompression limit")
        dec = zlib.decompressobj()
        try:
            data = dec.decompress(data[4:], expected+1)
        except zlib.error as exc:
            raise ValueError("invalid compressed record") from exc
        if len(data)!=expected or not dec.eof or dec.unused_data or dec.unconsumed_tail:
            raise ValueError("invalid compressed record")
    if len(data)>limit:
        raise ValueError("payload limit")
    return data

def subrecord_spans(profile, data):
    """Yield (tag, frame start, payload start, end), including XXXX framing."""
    adapter = record_adapter(profile)
    pos=0
    extended=None
    frame=0
    h=adapter.subrecord_header_size
    while pos<len(data):
        if len(data)-pos<h:
            raise ValueError("truncated subrecord")
        if extended is None:
            frame=pos
        tag,size=struct.unpack_from(adapter.subrecord_header,data,pos)
        pos+=h
        if adapter.extended_size_marker is not None and tag==adapter.extended_size_marker:
            if extended is not None or size!=4 or pos+4>len(data):
                raise ValueError("invalid extended size")
            extended=struct.unpack_from("<I",data,pos)[0]
            pos+=4
            continue
        if extended is not None:
            size,extended=extended,None
        if pos+size>len(data):
            raise ValueError("truncated subrecord payload")
        yield tag,frame,pos,pos+size
        pos+=size
    if extended is not None:
        raise ValueError("dangling extended size")

def subrecords(profile, node, limit=64*1024*1024):
    data=record_payload(profile,node,limit)
    for tag,_,start,end in subrecord_spans(profile,data):
        yield tag,data[start:end]
