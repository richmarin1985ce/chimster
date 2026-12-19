"""Plan reference remaps without guessing opaque field contents."""
from .native_catalog import references
import struct
from hashlib import sha256

def fingerprint(parts):
    digest=sha256()
    for tag,raw in parts:
        digest.update(struct.pack("<Q",len(tag)))
        digest.update(tag)
        digest.update(struct.pack("<Q",len(raw)))
        digest.update(raw)
    return digest.hexdigest()

def plan(profile,signature,parts,source,destination):
    changes=[]
    blockers=[]
    parts=list(parts)
    snapshot=fingerprint(parts)
    if source is None or destination is None:
        return {"changes":[],"blockers":[(-1,b"","plugin-relative slots required")],"applicable":False,"snapshot":snapshot}
    if source.names[-1]!=destination.names[-1]:
        return {"changes":[],"blockers":[(-1,b"","plugin identity changed")],"applicable":False,"snapshot":snapshot}
    try:
        edges,opaque=references(profile,signature,parts,source)
    except (ValueError, KeyError, struct.error) as exc:
        return {"changes":[],"blockers":[(-1,b"",str(exc))],"applicable":False,"snapshot":snapshot}
    if source.names!=destination.names:
        blockers.extend((i,parts[i][0],"opaque") for i in opaque)
    for i,offset,target,_ in edges:
        tag,raw=parts[i]
        old=struct.unpack_from("<I",raw,offset)[0]
        try:
            new=destination.encode(target)
        except ValueError as exc:
            blockers.append((i,tag,str(exc)))
            continue
        if old!=new:
            changes.append((i,offset,old,new))
    return {"changes":changes,"blockers":blockers,"applicable":not blockers,"snapshot":snapshot,
            "profile":profile,"signature":signature,"source":source.names,"destination":destination.names}

def apply(parts,proposal,*,source=None,destination=None):
    """Recompute offsets and target values before applying a preview to field bytes."""
    from .record_graph import Slots
    if not proposal["applicable"] or proposal["blockers"]:
        raise ValueError("unsafe remap")
    out=list(parts)
    if proposal.get("snapshot")!=fingerprint(out):
        raise ValueError("stale remap: source fields changed")
    try:
        before,after=proposal["source"],proposal["destination"]
        original=Slots(before[-1],before[:-1])
        target=Slots(after[-1],after[:-1])
        if ((source is not None and source.names!=original.names) or
                (destination is not None and destination.names!=target.names)):
            raise ValueError("stale remap: master order changed")
        verified=plan(proposal["profile"],proposal["signature"],out,original,target)
    except (KeyError,IndexError,TypeError) as exc:
        raise ValueError("invalid remap context") from exc
    if not verified["applicable"] or verified["changes"]!=proposal.get("changes"):
        raise ValueError("remap changes disagree with reference schema")
    for i,offset,old,new in verified["changes"]:
        tag,raw=out[i]
        if struct.unpack_from("<I",raw,offset)[0]!=old:
            raise ValueError("stale remap")
        value=bytearray(raw)
        struct.pack_into("<I",value,offset,new)
        out[i]=(tag,bytes(value))
    return out
