"""Staged FNV result scripts. Never fabricate compiled code or replace compiled slots."""
from pathlib import Path
from tempfile import TemporaryDirectory
from .native_parser import parse,subrecords
from .native_payload_edit import replace
from .native_transactions import revision
from .quest_compile import script_parts,attach
from .quest_studio_index import LIMIT

def slots(profile,data,path):
    if profile!="new-vegas":raise ValueError("only New Vegas result-script staging supported")
    if not path or any(type(i) is not int or i<0 for i in path):raise ValueError("invalid record path")
    nodes=parse(profile,data)
    for i in path:
        if i>=len(nodes):raise ValueError("record path not found")
        node=nodes[i];nodes=node.children
    if node.signature not in (b"QUST",b"INFO"):raise ValueError("select a quest or response")
    parts=list(subrecords(profile,node))
    _,collections=script_parts(parts)
    result=[]
    for i,c in enumerate(collections):
        if [t for t,_ in c[:3]]!=[b"SCHR",b"SCDA",b"SCTX"]:raise ValueError("unsupported script collection")
        header,bytecode,source=[v for _,v in c[:3]]
        if sum(t==b"SCTX" for t,_ in c)!=1:raise ValueError("ambiguous script source")
        editable=len(c)==3 and header==bytes(20) and not bytecode
        result.append({"slot":i,"editable":editable,"source":source.rstrip(b"\0").decode("cp1252"),"compiled":bool(bytecode)})
    return result
def stage(profile,data,expected_revision,*,path,slot,source):
    if revision(data)!=expected_revision:raise ValueError("stale script draft")
    choices=slots(profile,data,path)
    if type(slot) is not int or not 0<=slot<len(choices) or not choices[slot]["editable"]:raise ValueError("only empty or uncompiled result slots can be edited")
    if not isinstance(source,str) or "\0" in source:raise ValueError("invalid script source")
    raw=source.encode("ascii")
    if len(raw)>65535:raise ValueError("source exceeds native field budget")
    nodes=parse(profile,data)
    for i in path:
        node=nodes[i];nodes=node.children
    parts=list(subrecords(profile,node))
    _,collections=script_parts(parts)
    old=collections[slot][2][1]
    return replace(profile,data,path,b"SCTX",slot,old,raw,expected_revision)
def uncompiled(profile,data):
    if profile!="new-vegas":return []
    out=[]
    def walk(nodes,path=()):
        for i,n in enumerate(nodes):
            key=path+(i,)
            if n.signature==b"GRUP":walk(n.children,key)
            elif n.signature in (b"QUST",b"INFO"):
                parts=list(subrecords(profile,n))
                _,collections=script_parts(parts)
                for j,c in enumerate(collections):
                    source=next((v for t,v in c if t==b"SCTX"),b"")
                    code=next((v for t,v in c if t==b"SCDA"),b"")
                    if source.strip(b"\0\r\n \t") and not code:out.append((key,j))
    walk(parse(profile,data))
    return out
def attach_bytes(profile,data,expected_revision,*,plugin,donor):
    if profile!="new-vegas" or revision(data)!=expected_revision:raise ValueError("unsupported or stale compiled script attachment")
    if not isinstance(donor,bytes) or len(donor)>LIMIT:raise ValueError("invalid compiled donor")
    if not isinstance(plugin,str) or not plugin or any(c in plugin for c in "\\/:") or Path(plugin).suffix.lower() not in (".esp",".esm") or Path(plugin).name!=plugin:raise ValueError("invalid plugin name")
    if not uncompiled(profile,data):raise ValueError("no uncompiled result-script slots")
    with TemporaryDirectory() as d:
        root=Path(d)
        for name in ("draft","compiled","output"):(root/name).mkdir()
        a=root/"draft"/plugin;b=root/"compiled"/plugin;c=root/"output"/plugin
        a.write_bytes(data);b.write_bytes(donor)
        attach(a,b,c)
        result=c.read_bytes()
    if uncompiled(profile,result):raise ValueError("compiled donor left uncompiled scripts")
    return result
