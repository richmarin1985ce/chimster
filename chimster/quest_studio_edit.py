"""Staged native quest text and supported generated FNV stage flags.

Use the shared structural transaction history. No native script bytecode
rewrites, localized string-table edits, master remapping or revision-stamp
invention. Unchanged record/header bytes are retained by the payload editor.
"""
from pathlib import Path
import struct,math,json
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
    modern=game in ("skyrim","skyrim-se") and row["signature"]=="QUST"
    section=None;stage=None;objective=None;entry=False;alias=None
    if modern:allowed=dict(allowed) | {b"CNAM":("Stage log",4096),b"NNAM":("Objective",1024)}
    result=[];occurrences={}
    for i,(tag,raw) in enumerate(parts):
        occurrence=occurrences.get(tag,0);occurrences[tag]=occurrence+1
        if modern:
            if tag==b"INDX":
                section="stage";stage=int.from_bytes(raw[:2],"little") if len(raw)==4 else None;entry=False
            elif tag==b"QSDT":
                entry=section=="stage" and stage is not None and len(raw)==1
            elif tag==b"QOBJ":
                section="objective";objective=int.from_bytes(raw,"little") if len(raw)==2 else None
            elif tag in (b"ALST",b"ALLS"):
                section="alias";alias=int.from_bytes(raw,"little") if len(raw)==4 else None
            elif tag in (b"ANAM",b"ALED"):
                section="other";alias=None
            if tag==b"ALID":
                if section!="alias" or alias is None or i==0 or parts[i-1][0] not in (b"ALST",b"ALLS"):continue
                allowed=dict(allowed) | {b"ALID":("Alias name",128)}
            # Only literal float comparisons; preserve function and operands.
            if tag==b"CTDA" and len(raw)==32 and section in ("stage","objective","alias"):
                comparison=struct.unpack_from("<f",raw,4)[0]
                if raw[0]&0x04==0 and raw[0]&0xe0 in (0,32,64,96,128,160) and math.isfinite(comparison):
                    result.append({"field":i,"tag":"CTDA","occurrence":occurrence,"label":"Condition comparison","value":{"operator":{0:"eq",32:"ne",64:"gt",96:"ge",128:"lt",160:"le"}[raw[0]&0xe0],"value":comparison},"kind":"literal_comparison"})
            if tag==b"QSDT" and entry:
                result.append({"field":i,"tag":"QSDT","occurrence":occurrence,"label":f"Stage {stage} outcome flags","value":raw[0]&3,"kind":"stage_flags"})
            if tag==b"QSTA" and section=="objective" and objective is not None and len(raw)==8:
                aliases=[int.from_bytes(v,"little") for t,v in parts if t==b"ALST" and len(v)==4]
                current=int.from_bytes(raw[:4],"little")
                if current in aliases and len(aliases)==len(set(aliases)):
                    result.append({"field":i,"tag":"QSTA","occurrence":occurrence,"label":f"Objective {objective} target alias","value":current,"kind":"target_alias","choices":aliases})
            if tag==b"FNAM" and section=="objective" and objective is not None and len(raw)==4 and i>0 and parts[i-1][0]==b"QOBJ":
                result.append({"field":i,"tag":"FNAM","occurrence":occurrence,"label":f"Objective {objective} OR-with-previous flag","value":int.from_bytes(raw,"little")&1,"kind":"objective_flag"})
            if tag==b"CNAM" and not (section=="stage" and entry):continue
            if tag==b"NNAM" and not (section=="objective" and objective is not None):continue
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
        if modern and tag==b"CNAM":name=f"Stage {stage} log"
        if modern and tag==b"NNAM":name=f"Objective {objective} text"
        if modern and tag==b"ALID":name=f"Alias {alias} name"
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
    if game=="new-vegas" and row["signature"] in ("QUST","INFO"):
        from .quest_remap_schema import fields
        try:fields(row["signature"].encode(),parts)
        except (ValueError,UnicodeError,struct.error):pass
        else:
            occurrence=0
            for i,(tag,raw) in enumerate(parts):
                if tag!=b"CTDA":continue
                op,value,func,ref,param,run_on,run_ref=struct.unpack("<B3xfIIIII",raw)
                # Reserved bytes and operand identity are preserved, not editable.
                if func in (59,71,72):
                    val={"expected":bool(value)}
                    if func==59:val["stage"]=param
                else:val={"operator":{0:"eq",32:"ne",64:"gt",96:"ge",128:"lt",160:"le"}[op],"value":value}
                result.append({"field":i,"tag":"CTDA","occurrence":occurrence,"label":{59:"Stage done",71:"Faction member",72:"Actor identity",574:"Reputation"}[func],"value":val,"kind":"condition","function":func})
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
        if spec["kind"]=="literal_comparison":
            if isinstance(value,str):value=json.loads(value)
            operators={"eq":0,"ne":32,"gt":64,"ge":96,"lt":128,"le":160}
            if (not isinstance(value,dict) or set(value)!={"operator","value"}
                    or type(value["operator"]) is not str or value["operator"] not in operators):
                raise ValueError("invalid comparison operator")
            number=value["value"]
            # Bound integers before converting to float: arbitrary-size JSON
            # integers must fail validation, not raise OverflowError.
            if type(number) not in (int,float) or abs(number)>3.402823466e38 or not math.isfinite(number) or len(old)!=32:
                raise ValueError("invalid literal comparison")
            replacement=bytes([(old[0]&0x1f)|operators[value["operator"]]])+old[1:4]+struct.pack("<f",number)+old[8:]
        elif spec["kind"]=="target_alias":
            if isinstance(value,str) and value.isascii() and value.isdecimal() and len(value)<=10:value=int(value)
            if type(value) is not int or value not in spec["choices"] or len(old)!=8:
                raise ValueError("target must be an existing reference alias")
            replacement=struct.pack("<I",value)+old[4:]
        elif spec["kind"]=="objective_flag":
            if type(value) is str and value in ("0","1"):value=int(value)
            if type(value) is not int or value not in (0,1) or len(old)!=4:
                raise ValueError("invalid objective flag")
            replacement=struct.pack("<I",(int.from_bytes(old,"little")&~1)|value)
        elif spec["kind"]=="stage_flags":
            if type(value) is str and value in ("0","1","2","3"):value=int(value)
            if type(value) is not int or not 0<=value<=3 or len(old)!=1:
                raise ValueError("invalid stage outcome flags")
            replacement=bytes([(old[0]&~3)|value])
        elif spec["kind"]=="outcome":
            if value not in ("normal","complete","fail"):raise ValueError("invalid stage outcome")
            replacement=bytes([("normal","complete","fail").index(value)])
        elif spec["kind"]=="condition":
            if isinstance(value,str):value=json.loads(value)
            if not isinstance(value,dict):raise ValueError("expected condition object")
            op,comparison,func,ref,param,_,_=struct.unpack("<B3xfIIIII",old)
            replacement=bytearray(old)
            if func in (59,71,72):
                if set(value)!=({"expected","stage"} if func==59 else {"expected"}) or type(value["expected"]) is not bool:
                    raise ValueError("invalid boolean condition")
                struct.pack_into("<f",replacement,4,float(value["expected"]))
                if func==59:
                    # Only edit stage operands whose owning quest is indexed.
                    link=next((x for x in row["links"] if x["field"]==field and x["offset"]==12),None)
                    target=self.row(link["target"]) if link else None
                    if not target or target["deleted"] or target["signature"]!="QUST" or type(value["stage"]) is not int or value["stage"] not in target["stages"]:
                        raise ValueError("stage must exist on the referenced quest")
                    struct.pack_into("<I",replacement,16,value["stage"])
            else:
                operators={"eq":0,"ne":32,"gt":64,"ge":96,"lt":128,"le":160}
                if set(value)!={"operator","value"} or value["operator"] not in operators or type(value["value"]) not in (int,float) or not math.isfinite(value["value"]) or not 0<=value["value"]<=1:
                    raise ValueError("invalid reputation comparison")
                replacement[0]=operators[value["operator"]]
                struct.pack_into("<f",replacement,4,value["value"])
            replacement=bytes(replacement)
        else:
            if not isinstance(value,str) or "\0" in value:raise ValueError("invalid text")
            replacement=value.encode(spec["encoding"])
            if len(replacement)>spec["limit"]:raise ValueError("text exceeds native edit budget")
            if spec["nul"]:replacement+=b"\0"
        return self.commit_fields([{"kind":"replace","path":row["path"],"tag":tag,"occurrence":spec["occurrence"],"expected":old,"replacement":replacement}],expected_revision)
    def commit_fields(self,operations,expected_revision,added_links=None):
        before=self.report
        def validate(game,candidate):
            report=inspect_bytes(self.path.name,game,candidate)
            def identities(r):return [(v["key"],v["signature"],v["topic"],[(l["target"],l["expected"],l["resolution"],l["offset"]) for l in v["links"]],v["deleted"]) for v in r["records"]]
            old=identities(before);new=identities(report)
            if added_links:
                from collections import Counter
                owner,expected=added_links
                for previous,current in zip(old,new):
                    if previous[:3]!=current[:3] or previous[4:]!=current[4:]:raise ValueError("native identity changed")
                    normalize=lambda links:Counter((a,tuple(b),c,d) for a,b,c,d in links)
                    want=normalize(previous[3])
                    if previous[0]==owner:want.update(normalize(expected))
                    if normalize(current[3])!=want:raise ValueError("unexpected native link change")
                if len(old)!=len(new):raise ValueError("native identity count changed")
            elif old!=new:raise ValueError("quest identity or reference graph changed")
            if report["issues"]!=before["issues"]:raise ValueError("quest diagnostics changed")
        self.history.commit(operations,expected_revision,validate)
        return self.refresh()
    def add_stage(self,key,index,log,outcome,expected_revision):
        if type(index) is not int or not 0<=index<=255 or outcome not in ("normal","complete","fail"):
            raise ValueError("invalid stage number/outcome")
        from .fnv_quest import empty_script
        from .fnv_records import subs
        payload=[(b"INDX",struct.pack("<H",index)),(b"QSDT",bytes([("normal","complete","fail").index(outcome)])),(b"CNAM",self.new_text(log,4096)),*subs(empty_script())]
        return self.add_section(key,b"INDX",index,payload,expected_revision)
    def add_objective(self,key,index,text,expected_revision):
        if type(index) is not int or not 0<=index<=2147483647:raise ValueError("invalid objective number")
        return self.add_section(key,b"QOBJ",index,[(b"QOBJ",struct.pack("<I",index)),(b"NNAM",self.new_text(text,1024))],expected_revision)
    @staticmethod
    def new_text(value,limit):
        if not isinstance(value,str) or "\0" in value:raise ValueError("invalid text")
        raw=value.encode("cp1252")
        if len(raw)>limit:raise ValueError("text exceeds edit budget")
        return raw+b"\0"
    def add_section(self,key,tag,index,payload,expected_revision):
        if expected_revision!=self.report["sha256"]:raise ValueError("stale quest editor revision")
        row=self.row(key)
        if self.game!="new-vegas" or row["signature"]!="QUST" or row["deleted"] or self.report["localized"]:
            raise ValueError("creation currently requires a supported script-free New Vegas quest")
        from .quest_remap_schema import fields
        parts=parts_at(self.game,self.history.data,row["path"])
        fields(b"QUST",parts)
        ids=[int.from_bytes(raw,"little") for t,raw in parts if t==tag]
        if ids!=sorted(set(ids)) or index in ids:raise ValueError("ambiguous, unsorted or duplicate section number")
        if len(ids)>=256:raise ValueError("section count exceeds editor budget")
        position=next((i for i,(t,raw) in enumerate(parts) if (t==tag and int.from_bytes(raw,"little")>index) or (tag==b"INDX" and t==b"QOBJ")),len(parts))
        candidate=parts[:position]+payload+parts[position:]
        fields(b"QUST",candidate)
        # Insert adjacent subrecords through one structural transaction.
        # Occurrences are recalculated after each insertion.
        ops=[];working=list(parts)
        for new_tag,raw in payload:
            anchor=position-1
            old_tag,old=working[anchor]
            occurrence=sum(t==old_tag for t,_ in working[:anchor])
            ops.append({"kind":"insert","path":row["path"],"tag":old_tag,"occurrence":occurrence,"expected":old,"new_tag":new_tag,"value":raw,"after":True})
            working.insert(position,(new_tag,raw));position+=1
        return self.commit_fields(ops,expected_revision)
    def generated_parts(self,key,expected_revision):
        if expected_revision!=self.report["sha256"]:raise ValueError("stale quest editor revision")
        row=self.row(key)
        if self.game!="new-vegas" or row["deleted"] or self.report["localized"] or row["signature"] not in ("QUST","DIAL","INFO"):
            raise ValueError("requires supported script-free New Vegas record")
        from .quest_remap_schema import fields
        parts=parts_at(self.game,self.history.data,row["path"])
        fields(row["signature"].encode(),parts)
        return row,parts
    def native_target(self,key,kinds):
        from .record_graph import Slots
        from .native_identity import parse_token
        nodes=parse(self.game,self.history.data)
        header=list(subrecords(self.game,nodes[0]))
        slots=Slots(self.path.name,[v.rstrip(b"\0").decode("cp1252") for t,v in header if t==b"MAST"])
        _,identity=parse_token(key,self.game)
        fid=slots.encode(identity);matches=[]
        def walk(items):
            for node in items:
                if node.signature==b"GRUP":walk(node.children)
                elif node.signature!=b"TES4" and struct.unpack_from("<I",node.header,12)[0]==fid:
                    matches.append(node)
        walk(nodes)
        if len(matches)!=1 or matches[0].signature.decode() not in kinds or struct.unpack_from("<I",matches[0].header,8)[0]&0x20:
            raise ValueError("target must be a unique live record of the expected type in this plugin")
        return fid
    def insert_link(self,row,parts,position,tag,raw,target,kinds,offset,expected_revision):
        from .quest_remap_schema import fields
        fields(row["signature"].encode(),parts[:position]+[(tag,raw)]+parts[position:])
        anchor=position-1
        if anchor<0:raise ValueError("invalid insertion position")
        old_tag,old=parts[anchor]
        occurrence=sum(t==old_tag for t,_ in parts[:anchor])
        operation={"kind":"insert","path":row["path"],"tag":old_tag,"occurrence":occurrence,"expected":old,"new_tag":tag,"value":raw,"after":True}
        resolution="indexed" if any(r["key"]==target for r in self.report["records"]) else "outside-index"
        return self.commit_fields([operation],expected_revision,(row["key"],[(target,list(kinds),resolution,offset)]))
    def add_condition(self,key,scope,target,condition,expected_revision,stage=None):
        row,parts=self.generated_parts(key,expected_revision)
        if not isinstance(condition,dict):raise ValueError("condition must be an object")
        kind=condition.get("kind")
        kinds={"stage":("QUST",),"actor":("NPC_","CREA"),"faction":("FACT",),"reputation":("REPU",)}.get(kind)
        if kinds is None:raise ValueError("unsupported condition kind")
        fid=self.native_target(target,kinds)
        if kind=="stage":
            if set(condition)!={"kind","stage","expected"} or type(condition["expected"]) is not bool or type(condition["stage"]) is not int or condition["stage"] not in self.row(target)["stages"]:raise ValueError("invalid stage condition")
            op,value,func,param=0,float(condition["expected"]),59,condition["stage"]
        elif kind in ("actor","faction"):
            if set(condition)!={"kind","expected"} or type(condition["expected"]) is not bool:raise ValueError("invalid boolean condition")
            op,value,func,param=0,float(condition["expected"]),72 if kind=="actor" else 71,0
        else:
            operators={"eq":0,"ne":32,"gt":64,"ge":96,"lt":128,"le":160}
            if set(condition)!={"kind","operator","value","axis"} or condition["operator"] not in operators or condition["axis"] not in ("fame","infamy") or type(condition["value"]) not in (int,float) or not math.isfinite(condition["value"]) or not 0<=condition["value"]<=1:raise ValueError("invalid reputation condition")
            op,value,func,param=operators[condition["operator"]],condition["value"],574,int(condition["axis"]=="fame")
        if row["signature"]=="INFO" and scope=="response":
            pos=next(i for i,(t,_) in enumerate(parts) if t in (b"TCLT",b"TCLF",b"SCHR"))
        elif row["signature"]=="QUST" and scope=="quest":
            pos=next(i for i,(t,_) in enumerate(parts) if t==b"INDX")
        elif row["signature"]=="QUST" and scope=="stage":
            starts=[i for i,(t,v) in enumerate(parts) if t==b"INDX" and int.from_bytes(v,"little")==stage]
            if len(starts)!=1:raise ValueError("stage is missing or ambiguous")
            pos=next(i for i in range(starts[0]+1,len(parts)) if parts[i][0]==b"CNAM")
        else:raise ValueError("invalid condition scope")
        raw=struct.pack("<B3xfIIIII",op,value,func,fid,param,0,0)
        return self.insert_link(row,parts,pos,b"CTDA",raw,target,kinds,12,expected_revision)
    def add_objective_target(self,key,objective,target,ignore_locks,expected_revision):
        row,parts=self.generated_parts(key,expected_revision)
        if row["signature"]!="QUST" or type(objective) is not int or type(ignore_locks) is not bool:raise ValueError("invalid objective target")
        kinds=("REFR","ACHR","ACRE","PGRE","PMIS")
        fid=self.native_target(target,kinds)
        starts=[i for i,(t,v) in enumerate(parts) if t==b"QOBJ" and int.from_bytes(v,"little")==objective]
        if len(starts)!=1:raise ValueError("objective missing or ambiguous")
        start=starts[0];pos=next((i for i in range(start+1,len(parts)) if parts[i][0]==b"QOBJ"),len(parts))
        if any(t==b"QSTA" and struct.unpack_from("<I",v)[0]==fid for t,v in parts[start:pos]):raise ValueError("duplicate objective target")
        return self.insert_link(row,parts,pos,b"QSTA",struct.pack("<IB3x",fid,int(ignore_locks)),target,kinds,0,expected_revision)
    def add_dialogue_choice(self,key,target,expected_revision):
        row,parts=self.generated_parts(key,expected_revision)
        if row["signature"]!="INFO":raise ValueError("select a dialogue response")
        fid=self.native_target(target,("DIAL",))
        if any(t==b"TCLT" and struct.unpack("<I",v)[0]==fid for t,v in parts):raise ValueError("duplicate choice")
        info=dict(parts)
        if struct.unpack("<BBH",info[b"DATA"])[2]&1:raise ValueError("goodbye response cannot branch")
        if info[b"QSTI"]!=dict(parts_at(self.game,self.history.data,self.row(target)["path"]))[b"QSTI"]:raise ValueError("cross-quest choice is not supported")
        pos=next(i for i,(t,_) in enumerate(parts) if t in (b"TCLF",b"SCHR"))
        return self.insert_link(row,parts,pos,b"TCLT",struct.pack("<I",fid),target,("DIAL",),0,expected_revision)
    def create_dialogue(self,key,response,expected_revision,*,editor_id=None,prompt=None,goodbye=False):
        row,parts=self.generated_parts(key,expected_revision)
        if row["signature"]=="QUST":
            quest=self.native_target(key,("QUST",));topic=None
            if editor_id is None or prompt is None:raise ValueError("new topic needs an editor ID and prompt")
        elif row["signature"]=="DIAL":
            if editor_id is not None or prompt is not None:raise ValueError("select a quest to create a topic")
            topic=self.native_target(key,("DIAL",))
            quest_link=next((v for v in row["links"] if v["expected"]==["QUST"]),None)
            if not quest_link:raise ValueError("missing quest link")
            quest=self.native_target(quest_link["target"],("QUST",))
        else:raise ValueError("select a quest or topic")
        before=self.report
        def validate(game,candidate):
            after=inspect_bytes(self.path.name,game,candidate)
            old={r["key"]:r for r in before["records"]}
            new={r["key"]:r for r in after["records"]}
            if not old.keys()<=new.keys() or len(new)-len(old)!=(2 if topic is None else 1):raise ValueError("unexpected record creation")
            def stable(r):return {k:v for k,v in r.items() if k!="path"}
            if any(stable(r)!=stable(new[k]) for k,r in old.items()):raise ValueError("existing quest record changed")
            if after["issues"]!=before["issues"]:raise ValueError("new quest diagnostics")
        self.history.commit([{"kind":"quest_dialogue_create","quest":quest,"topic":topic,"editor_id":editor_id,"prompt":prompt,"response":response,"goodbye":goodbye}],expected_revision,validate)
        return self.refresh()
    def script_slots(self,key):
        from .quest_script_stage import slots
        row=self.row(key)
        if row["deleted"] or self.report["localized"]:raise ValueError("deleted or localized record")
        return slots(self.game,self.history.data,row["path"])
    def stage_script(self,key,slot,source,expected_revision):
        self.script_slots(key);row=self.row(key)
        self.history.commit([{"kind":"quest_script_stage","path":row["path"],"slot":slot,"source":source}],expected_revision)
        return self.refresh()
    def attach_scripts(self,donor,expected_revision):
        from .quest_script_stage import LIMIT
        path=Path(donor)
        if path.name!=self.path.name or path.is_symlink() or path.stat().st_size>LIMIT:raise ValueError("select a separate same-name compiled plugin")
        self.history.commit([{"kind":"quest_script_attach","plugin":self.path.name,"donor":path.read_bytes()}],expected_revision)
        return self.refresh()
    def undo(self):
        self.history.undo();return self.refresh()
    def redo(self):
        self.history.redo();return self.refresh()
    def export(self,directory,*,script_draft=False):
        from .quest_script_stage import uncompiled
        pending=uncompiled(self.game,self.history.data)
        if pending and not script_draft:raise ValueError("uncompiled result scripts: export an explicit draft, not a playable plugin")
        if digest(self.path)!=self.original:raise ValueError("original plugin changed; reopen before export")
        dest=Path(directory)/self.path.name
        if dest.resolve()==self.path:raise ValueError("choose separate staging directory")
        save(self.game,self.history.data,dest)
        return str(dest)
