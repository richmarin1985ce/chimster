"""Shared read-only quest, dialogue and script index for active games.

Plugin-relative identities only. Never interpret unknown fields as references.
TES3 INFO IDs are topic-scoped, not TES4 FormIDs. Source edits are staged separately.
"""
import hashlib,struct
from pathlib import Path
from .native_profiles import canonical_profile,active_profiles,PROFILES,Tes3Key
from .native_parser import parse,subrecords
from .record_graph import Slots
from .native_identity import token
from .native_quests import LINKS
from .native_quest_fields import stages,response_text

LIMIT=128*1024*1024
KINDS={b"QUST",b"DIAL",b"INFO",b"SCPT",b"DLBR",b"SCEN"}
PAPYRUS={"skyrim":"skyrim","skyrim-se":"skyrimse","skyrim-vr":"skyrimvr"}
def text(raw):
    if raw.endswith(b"\0"):raw=raw[:-1]
    if b"\0" in raw:raise ValueError("embedded NUL in text")
    return raw.decode("cp1252")
def first(parts,tag):
    values=[raw for k,raw in parts if k==tag]
    if len(values)>1:raise ValueError("ambiguous "+tag.decode("ascii"))
    return values[0] if values else None
def inspect(path,game):
    p=Path(path)
    game=canonical_profile(game)
    if game not in active_profiles():raise ValueError("deferred game")
    if p.is_symlink() or not p.is_file() or p.stat().st_size>LIMIT:raise ValueError("invalid or oversized plugin")
    data=p.read_bytes()
    if len(data)>LIMIT:raise ValueError("plugin exceeds limit")
    result=inspect_bytes(p.name,game,data)
    if p.read_bytes()!=data:raise ValueError("plugin changed during inspection")
    return result

def inspect_bytes(plugin,game,data):
    game=canonical_profile(game)
    if game not in active_profiles() or not isinstance(data,bytes) or len(data)>LIMIT:raise ValueError("unsupported profile or plugin size")
    nodes=parse(game,data)
    tes3=PROFILES[game].family=="TES3"
    if not nodes or nodes[0].signature!=(b"TES3" if tes3 else b"TES4"):raise ValueError("wrong plugin family")
    header=list(subrecords(game,nodes[0]))
    slots=None if tes3 else Slots(plugin,[text(raw) for k,raw in header if k==b"MAST"])
    localized=not tes3 and bool(struct.unpack_from("<I",nodes[0].header,8)[0]&0x80)
    rows=[];issues=[];seen=set()
    def add(row):
        if row["key"] in seen:raise ValueError("ambiguous duplicate quest/script identity")
        seen.add(row["key"]);rows.append(row)
    def source(row,parts):
        for i,(tag,raw) in enumerate(parts):
            if tag==b"SCTX" and raw.strip(b"\0\r\n "):
                try:value=text(raw)
                except (ValueError,UnicodeError):issues.append({"key":row["key"],"message":"opaque script source"});continue
                row["scripts"].append({"field":i,"kind":"embedded-source","source":value})
            elif tag==b"VMAD":
                if game not in PAPYRUS:
                    row["scripts"].append({"field":i,"kind":"opaque-vmad"});continue
                from .vmad import parse as vmad
                try:info=vmad(raw,PAPYRUS[game])
                except (ValueError,UnicodeError,struct.error):
                    row["scripts"].append({"field":i,"kind":"opaque-vmad"});continue
                for script in info["scripts"]:
                    row["scripts"].append({"field":i,"kind":"papyrus-binding","name":script["name"],"properties":len(script["properties"]),"opaque_tail_bytes":info["opaque_tail_bytes"]})
    if tes3:
        topic=None
        for position,node in enumerate(nodes[1:],1):
            sig=node.signature
            if sig not in {b"DIAL",b"INFO",b"SCPT"}:topic=None;continue
            parts=list(subrecords(game,node));kind=sig.decode()
            if sig==b"DIAL":
                raw=first(parts,b"NAME")
                if raw is None:raise ValueError("missing TES3 topic name")
                name=text(raw);key=token(game,Tes3Key("DIAL",name));topic=key
            elif sig==b"INFO":
                raw=first(parts,b"INAM")
                if topic is None or raw is None:raise ValueError("TES3 INFO without topic/identity")
                name=text(raw)
                if not name:raise ValueError("empty TES3 INFO identity")
                # Topic-qualified key; not a generic TES3 named-record token.
                import json
                key=json.dumps([1,game,"topic-info",topic,name.casefold()],separators=(",",":"))
            else:
                topic=None;raw=first(parts,b"SCHD")
                if raw is None or len(raw)<32:raise ValueError("missing TES3 script header")
                name=text(raw[:32].split(b"\0",1)[0]);key=token(game,Tes3Key("SCPT",name))
            row={"key":key,"signature":kind,"name":name,"topic":topic if sig==b"INFO" else None,"links":[],"scripts":[],"stages":[],"responses":[]}
            if sig==b"INFO":
                for i,(tag,raw) in enumerate(parts):
                    if tag==b"NAME":row["responses"].append({"field":i,"kind":"text","value":text(raw)})
                    if tag==b"BNAM" and raw.strip(b"\0\r\n "):row["scripts"].append({"field":i,"kind":"embedded-source","source":text(raw)})
            row.update(path=[position],deleted=bool(struct.unpack_from("<I",node.header,12)[0]&0x20 or any(k==b"DELE" for k,v in parts)))
            source(row,parts);add(row)
    else:
        def walk(items,topic=None,prefix=(),start=0):
            for position,node in enumerate(items,start):
                path=prefix+(position,)
                sig=node.signature
                if sig==b"GRUP":
                    role=struct.unpack_from("<i",node.header,12)[0]
                    owner=topic
                    if role==7:
                        identity=slots.decode(struct.unpack_from("<I",node.header,8)[0])
                        if identity is None:raise ValueError("null topic owner")
                        owner=token(game,identity)
                    yield from walk(node.children,owner,path)
                elif sig in KINDS:
                    identity=slots.decode(struct.unpack_from("<I",node.header,12)[0])
                    if identity is None:raise ValueError("null quest record identity")
                    parts=list(subrecords(game,node));kind=sig.decode();raw=first(parts,b"EDID")
                    row={"key":token(game,identity),"signature":kind,"name":text(raw) if raw else f"{identity.origin}:{identity.local:06X}","topic":topic if sig==b"INFO" else None,"links":[],"scripts":[],"stages":[],"responses":[]}
                    # Explicit catalog only. VR field offsets and FO4 VMAD remain opaque.
                    fields=[]
                    if game=="new-vegas" and sig in {b"QUST",b"DIAL",b"INFO"}:
                        from .quest_remap_schema import fields as exact
                        try:fields=list(exact(sig,parts))
                        except (ValueError,UnicodeError,struct.error):pass
                    if not fields:
                        fields=[(i,0,(LINKS[game][kind,tag],)) for i,(tag,raw) in enumerate(parts) if (kind,tag) in LINKS.get(game,{}) and len(raw)==4]
                    for i,off,expected in fields:
                        target=slots.decode(struct.unpack_from("<I",parts[i][1],off)[0])
                        if target is not None:row["links"].append({"field":i,"offset":off,"target":token(game,target),"expected":list(expected)})
                    if sig==b"QUST" and game in LINKS:row["stages"]=[v["index"] for v in stages(game,parts)]
                    if sig==b"INFO":
                        row["responses"]=[{"field":i,"kind":k,"value":v if k!="opaque" else v.hex()} for i,k,v in response_text(parts,localized)]
                    row.update(path=list(path),deleted=bool(struct.unpack_from("<I",node.header,8)[0]&0x20))
                    source(row,parts);yield row
        for row in walk(nodes[1:],start=1):add(row)
    by_key={r["key"]:r for r in rows}
    for row in rows:
        for link in row["links"]:
            target=by_key.get(link["target"])
            if target is None:link["resolution"]="outside-index"
            elif link["expected"] and target["signature"] not in link["expected"]:
                link["resolution"]="wrong-type";issues.append({"key":row["key"],"message":"wrong native reference type"})
            else:link["resolution"]="indexed"
        if row["signature"]=="INFO" and row["topic"] not in by_key:
            issues.append({"key":row["key"],"message":"topic owner outside index or missing"})
    return {"game":game,"plugin":plugin,"sha256":hashlib.sha256(data).hexdigest(),"localized":localized,"records":rows,"issues":issues,"scope":"read-only partial native index; outside-index links are not certified missing; no runtime validation"}
