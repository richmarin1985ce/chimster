"""Staged native quest text and supported generated FNV stage flags.

Use the shared structural transaction history. No native script bytecode
rewrites, localized string-table edits, master remapping or revision-stamp
invention. Unchanged record/header bytes are retained by the payload editor.
"""
from pathlib import Path
from .quest_studio_index import inspect_bytes,LIMIT
from .native_parser import parse,subrecords
from .native_transactions import History,revision
from .native_save import save
from .project import digest

TEXT={
    "morrowind":{"INFO":{b"NAME":("Response",512)}},
    "oblivion":{"QUST":{b"FULL":("Quest title",512),b"CNAM":("Stage log",4096)},"DIAL":{b"FULL":("Topic",512)},"INFO":{b"NAM1":("Response",4096)}},
    "fallout3":{"QUST":{b"FULL":("Quest title",512),b"CNAM":("Stage log",4096),b"NNAM":("Objective",1024)},"DIAL":{b"FULL":("Topic",512)},"INFO":{b"NAM1":("Response",4096)}},
    "new-vegas":{"QUST":{b"FULL":("Quest title",128),b"CNAM":("Stage log",4096),b"NNAM":("Objective",1024)},"DIAL":{b"FULL":("Topic prompt",128)},"INFO":{b"NAM1":("Response",4096),b"NAM2":("Response notes",4096),b"RNAM":("Prompt override",128)}},
    "skyrim":{"QUST":{b"FULL":("Quest title",512)},"INFO":{b"NAM1":("Response",4096)}},
    "skyrim-se":{"QUST":{b"FULL":("Quest title",512)},"INFO":{b"NAM1":("Response",4096)}},
    "fallout4":{"QUST":{b"FULL":("Quest title",512)},"INFO":{b"NAM1":("Response",4096)}},
}
def parts_at(game,data,path):
    nodes=parse(game,data)
    for i in path:
        node=nodes[i];nodes=node.children
    return list(subrecords(game,node))
def editable_fields(report,data,row):
    if row["deleted"] or report["localized"]:return []
    game=report["game"];parts=parts_at(game,data,row["path"])
    allowed=TEXT.get(game,{}).get(row["signature"],{})
    result=[];occurrences={}
    for i,(tag,raw) in enumerate(parts):
        occurrence=occurrences.get(tag,0);occurrences[tag]=occurrence+1
        if tag not in allowed:continue
        # Classic game text may be CP1252; modern nonlocalized UTF-8 text
        # is intentionally restricted to ASCII until encoding is calibrated.
        nul=raw.endswith(b"\0")
        payload=raw[:-1] if nul else raw
        if b"\0" in payload or not nul and game!="morrowind":continue
        encoding="ascii" if game in ("skyrim","skyrim-se","fallout4") else "cp1252"
        try:value=payload.decode(encoding)
        except UnicodeError:continue
        name,limit=allowed[tag]
        if len(payload)>limit:continue
        result.append({"field":i,"tag":tag.decode(),"occurrence":occurrence,"label":name,"value":value,"encoding":encoding,"nul":nul,"limit":limit,"kind":"text"})
    if game=="new-vegas" and row["signature"]=="QUST":
        from .quest_remap_schema import fields
        try:fields(b"QUST",parts)
        except (ValueError,UnicodeError):pass
        else:
            stage=None;occurrence=0
            for i,(tag,raw) in enumerate(parts):
                if tag==b"INDX":stage=int.from_bytes(raw,"little")
                if tag==b"QSDT":
                    if stage is not None and raw in (b"\0",b"\1",b"\2"):
                        result.append({"field":i,"tag":"QSDT","occurrence":occurrence,"label":f"Stage {stage} outcome","value":{0:"normal",1:"complete",2:"fail"}[raw[0]],"kind":"outcome"})
                    occurrence+=1
    return result

class Session:
    def __init__(self,path,game):
        self.path=Path(path).resolve(strict=True)
        if self.path.stat().st_size>LIMIT:raise ValueError("plugin exceeds limit")
        raw=self.path.read_bytes()
        self.report=inspect_bytes(self.path.name,game,raw)
        self.game=self.report["game"];self.original=revision(raw)
        # Whole-plugin snapshots, bounded to avoid huge memory overhead.
        self.history=History(self.game,raw,limit=max(1,min(16,(128*1024*1024)//max(1,len(raw))-1)))
    def refresh(self):
        self.report=inspect_bytes(self.path.name,self.game,self.history.data)
        return self.report
    def row(self,key):
        matches=[r for r in self.report["records"] if r["key"]==key]
        if len(matches)!=1:raise ValueError("missing or ambiguous record")
        return matches[0]
    def fields(self,key):
        return editable_fields(self.report,self.history.data,self.row(key))
    def edit(self,key,field,value,expected_revision):
        if expected_revision!=self.report["sha256"]:raise ValueError("stale quest editor revision")
        row=self.row(key);matches=[f for f in self.fields(key) if f["field"]==field]
        if len(matches)!=1:raise ValueError("field not editable for this native format")
        spec=matches[0];tag=spec["tag"].encode("ascii")
        parts=parts_at(self.game,self.history.data,row["path"]);old=parts[field][1]
        if spec["kind"]=="outcome":
            if value not in ("normal","complete","fail"):raise ValueError("invalid stage outcome")
            replacement=bytes([("normal","complete","fail").index(value)])
        else:
            if not isinstance(value,str) or "\0" in value:raise ValueError("invalid text")
            replacement=value.encode(spec["encoding"])
            if len(replacement)>spec["limit"]:raise ValueError("text exceeds native edit budget")
            if spec["nul"]:replacement+=b"\0"
        before=self.report
        def validate(game,candidate):
            report=inspect_bytes(self.path.name,game,candidate)
            def identities(r):return [(v["key"],v["signature"],v["topic"],v["links"],v["deleted"]) for v in r["records"]]
            if identities(report)!=identities(before) or report["issues"]!=before["issues"]:raise ValueError("quest identity or reference graph changed")
        self.history.commit([{"kind":"replace","path":row["path"],"tag":tag,"occurrence":spec["occurrence"],"expected":old,"replacement":replacement}],expected_revision,validate)
        return self.refresh()
    def undo(self):
        self.history.undo();return self.refresh()
    def redo(self):
        self.history.redo();return self.refresh()
    def export(self,directory):
        if digest(self.path)!=self.original:raise ValueError("original plugin changed; reopen before export")
        dest=Path(directory)/self.path.name
        if dest.resolve()==self.path:raise ValueError("choose separate staging directory")
        save(self.game,self.history.data,dest)
        return str(dest)
