"""Conservative FNV dialogue authoring using native allocation and group layout."""
import struct
from dataclasses import replace as dc_replace
from .native_parser import parse,subrecords
from .native_serialization import serialize
from .native_payload_edit import replace
from .native_id_allocator import inspect,reserve
from .native_transactions import revision
from .quest_remap_schema import fields
from .fnv_patch import sub,record
from .fnv_world import group
from .fnv_quest import empty_script
from .quest_editor import check_id

def u32(n):return struct.pack("<I",n)
def text(value,limit):
    if not isinstance(value,str) or "\0" in value:raise ValueError("invalid dialogue text")
    raw=value.encode("cp1252")
    if len(raw)>limit:raise ValueError("dialogue text exceeds budget")
    return raw+b"\0"
def fid(node):return struct.unpack_from("<I",node.header,12)[0]
def group_kind(node,kind,label):
    return node.signature==b"GRUP" and node.header[8:12]==label and struct.unpack_from("<i",node.header,12)[0]==kind
def insert(profile,data,revision,*,quest,topic=None,editor_id=None,prompt=None,response,goodbye=False):
    from .native_transactions import revision as digest
    if profile!="new-vegas" or digest(data)!=revision:raise ValueError("unsupported or stale dialogue transaction")
    if type(goodbye) is not bool or type(quest) is not int or (topic is not None and type(topic) is not int):raise ValueError("invalid dialogue parameters")
    nodes=parse(profile,data)
    if not nodes or nodes[0].signature!=b"TES4" or struct.unpack_from("<I",nodes[0].header,8)[0]&0x80:raise ValueError("localized or invalid plugin")
    def flatten(items):
        for n in items:
            if n.signature==b"GRUP":yield from flatten(n.children)
            else:yield n
    all_records=list(flatten(nodes[1:]))
    matches=[n for n in all_records if fid(n)==quest and n.signature==b"QUST"]
    if len(matches)!=1 or struct.unpack_from("<I",matches[0].header,8)[0]&0x20:raise ValueError("quest missing or deleted")
    fields(b"QUST",list(subrecords(profile,matches[0])))
    groups=[i for i,n in enumerate(nodes) if group_kind(n,0,b"DIAL")]
    if len(groups)>1:raise ValueError("ambiguous dialogue group")
    creating=topic is None
    if creating:
        if not check_id(editor_id):raise ValueError("invalid topic editor ID")
        for n in all_records:
            if any(t==b"EDID" and v.rstrip(b"\0").lower()==editor_id.encode("ascii").lower() for t,v in subrecords(profile,n)):
                raise ValueError("duplicate editor ID")
        topic_type=0;previous=0
    else:
        if editor_id is not None or prompt is not None or not groups:raise ValueError("invalid response insertion parameters")
        parent=nodes[groups[0]]
        matches=[(i,n) for i,n in enumerate(parent.children) if n.signature==b"DIAL" and fid(n)==topic]
        if len(matches)!=1:raise ValueError("topic missing or ambiguous")
        i,n=matches[0];parts=list(subrecords(profile,n));fields(b"DIAL",parts);p=dict(parts)
        if struct.unpack_from("<I",n.header,8)[0]&0x20 or p[b"QSTI"]!=u32(quest):raise ValueError("invalid quest ownership")
        topic_type=p[b"DATA"][0]
        child_groups=[(j,g) for j,g in enumerate(parent.children) if group_kind(g,7,u32(topic))]
        if len(child_groups)!=1 or child_groups[0][0]!=i+1:raise ValueError("ambiguous or misplaced response group")
        _,child=child_groups[0];previous=0
        if len(child.children)>=255:raise ValueError("response count limit")
        for item in child.children:
            if item.signature!=b"INFO" or struct.unpack_from("<I",item.header,8)[0]&0x20:raise ValueError("unsupported response chain")
            parts=list(subrecords(profile,item));fields(b"INFO",parts);p=dict(parts)
            if p[b"QSTI"]!=u32(quest) or p[b"TPIC"]!=u32(topic) or p[b"PNAM"]!=u32(previous):raise ValueError("invalid previous response chain")
            previous=fid(item)
    candidate,ids=reserve(profile,data,2 if creating else 1,revision)
    if creating:topic,info=ids
    else:info=ids[0]
    body=sub(b"DATA",struct.pack("<BBH",topic_type,0,int(goodbye)))+sub(b"QSTI",u32(quest))+sub(b"TPIC",u32(topic))+sub(b"PNAM",u32(previous))
    body+=sub(b"TRDT",struct.pack("<Ii4xB3xIB3x",0,0,1,0,0))+sub(b"NAM1",text(response,1024))+sub(b"NAM2",b"\0")+empty_script()+sub(b"NEXT",b"")+empty_script()
    info_node=parse(profile,record(b"INFO",body,info))[0]
    fields(b"INFO",list(subrecords(profile,info_node)))
    nodes=list(parse(profile,candidate))
    if creating:
        body=sub(b"EDID",text(editor_id,64))+sub(b"QSTI",u32(quest))+sub(b"FULL",text(prompt,128))+sub(b"PNAM",struct.pack("<f",50.))+sub(b"DATA",b"\0\0")
        new=record(b"DIAL",body,topic)+group(7,topic,record(b"INFO",info_node.payload,info))
        children=parse(profile,new)
        if groups:
            g=nodes[groups[0]];nodes[groups[0]]=dc_replace(g,children=g.children+children)
        else:
            # Match the existing fixture writer's DIAL-before-QUST layout.
            pos=next((i for i,n in enumerate(nodes) if group_kind(n,0,b"QUST")),len(nodes))
            nodes.insert(pos,parse(profile,group(0,b"DIAL",new))[0])
        increment=3+int(not groups)
    else:
        g=nodes[groups[0]];children=list(g.children);j=child_groups[0][0];children[j]=dc_replace(children[j],children=children[j].children+(info_node,));nodes[groups[0]]=dc_replace(g,children=tuple(children));increment=1
    result=serialize(profile,tuple(nodes))
    hdr=inspect(profile,candidate);raw=hdr["raw"]
    result=replace(profile,result,(0,),b"HEDR",0,raw,raw[:4]+struct.pack("<I",hdr["count"]+increment)+raw[8:],digest(result))
    check=inspect(profile,result)
    if check["count"]!=check["actual_count"] or check["used"]!=hdr["used"]|set(ids):raise ValueError("native allocation verification failed")
    return result
