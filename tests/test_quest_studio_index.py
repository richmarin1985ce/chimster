import struct,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from chimster.quest_studio_index import inspect
from chimster.native_profiles import active_profiles,PROFILES

def rec(tag,body=b"",fid=0,header=24):
    return struct.pack("<4sIII",tag,len(body),0,fid)+bytes(header-16)+body
def sub(tag,body,tes3=False):
    return struct.pack("<4sI" if tes3 else "<4sH",tag,len(body))+body
class QuestStudioIndexTests(unittest.TestCase):
    def test_all_active_profiles(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"Example.esp"
            for game in active_profiles():
                with self.subTest(game=game):
                    h=PROFILES[game].record_header
                    if game=="morrowind":
                        data=rec(b"TES3",header=h)+rec(b"DIAL",sub(b"NAME",b"Topic\0",True),header=h)+rec(b"INFO",sub(b"INAM",b"1\0",True)+sub(b"NAME",b"Hello\0",True)+sub(b"BNAM",b"Journal Topic 10\0",True),header=h)
                    else:
                        data=rec(b"TES4",header=h)+rec(b"QUST",sub(b"EDID",b"Quest\0"),0x800,h)+rec(b"DIAL",sub(b"EDID",b"Topic\0"),0x801,h)
                    p.write_bytes(data);r=inspect(p,game)
                    self.assertEqual(len(r["records"]),2)
                    self.assertEqual(p.read_bytes(),data)
                    if game=="morrowind":
                        self.assertEqual(r["records"][1]["topic"],r["records"][0]["key"])
                        self.assertEqual(r["records"][1]["scripts"][0]["source"],"Journal Topic 10")
    def test_new_vegas_link_and_source(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"Example.esp"
            p.write_bytes(rec(b"TES4")+rec(b"QUST",sub(b"EDID",b"Quest\0")+sub(b"SCTX",b"SetStage Quest 10"),0x800)+rec(b"DIAL",sub(b"EDID",b"Topic\0")+sub(b"QSTI",struct.pack("<I",0x800)),0x801))
            r=inspect(p,"newvegas")
            self.assertEqual(r["records"][1]["links"][0]["target"],r["records"][0]["key"])
            self.assertEqual(r["records"][0]["scripts"][0]["source"],"SetStage Quest 10")
            self.assertEqual(r["records"][1]["links"][0]["resolution"],"indexed")
    def test_duplicate_identity(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"Example.esp";r=rec(b"QUST",sub(b"EDID",b"Quest\0"),0x800)
            p.write_bytes(rec(b"TES4")+r+r)
            with self.assertRaises(ValueError):inspect(p,"newvegas")

class QuestStudioEditTests(unittest.TestCase):
    def test_staged_edit_undo_redo(self):
        from chimster.quest_studio_edit import Session
        with TemporaryDirectory() as d:
            p=Path(d)/"Example.esp"
            raw=rec(b"TES4")+rec(b"QUST",sub(b"EDID",b"Quest\0")+sub(b"FULL",b"Old\0")+sub(b"ZZZZ",b"opaque"),0x800)
            p.write_bytes(raw)
            s=Session(p,"newvegas");key=s.report["records"][0]["key"]
            field=s.fields(key)[0]["field"];old=s.report["sha256"]
            s.edit(key,field,"New title",old)
            self.assertIn(b"New title\0",s.history.data);self.assertIn(b"opaque",s.history.data)
            self.assertEqual(p.read_bytes(),raw)
            with self.assertRaises(ValueError):s.edit(key,field,"stale",old)
            s.undo();self.assertEqual(s.history.data,raw)
            s.redo();out=Path(d)/"staging";out.mkdir()
            self.assertEqual(Path(s.export(out)).read_bytes(),s.history.data)
            with self.assertRaises(FileExistsError):s.export(out)
    def test_tes3_response_and_localized_gate(self):
        from chimster.quest_studio_edit import Session
        with TemporaryDirectory() as d:
            p=Path(d)/"Example.esp"
            p.write_bytes(rec(b"TES3",header=16)+rec(b"DIAL",sub(b"NAME",b"Topic\0",True),header=16)+rec(b"INFO",sub(b"INAM",b"1\0",True)+sub(b"NAME",b"Hello\0",True),header=16))
            s=Session(p,"morrowind");key=s.report["records"][1]["key"]
            s.edit(key,s.fields(key)[0]["field"],"Goodbye",s.report["sha256"])
            self.assertEqual(s.report["records"][1]["responses"][0]["value"],"Goodbye")
            hdr=bytearray(rec(b"TES4"));struct.pack_into("<I",hdr,8,0x80)
            p.write_bytes(bytes(hdr)+rec(b"QUST",sub(b"FULL",b"Old\0"),0x800))
            s=Session(p,"skyrim")
            self.assertEqual(s.fields(s.report["records"][0]["key"]),[])

    def test_generated_stage_objective_and_condition_transaction(self):
        from chimster.quest_studio_edit import Session,parts_at
        from chimster.fnv_quest import export
        with TemporaryDirectory() as d:
            p=Path(d)/"Quest.esp"
            export({"schema":1,"id":"Quest","title":"Quest","stages":[{"index":0,"log":"Start"},{"index":20,"log":"End","conditions":[{"stage":0,"done":True}]}],"objectives":[{"index":20,"text":"Finish"}],"topics":[{"id":"Talk","prompt":"Talk","responses":[{"text":"Hello","conditions":[{"stage":0,"done":True}]}]}]},p)
            raw=p.read_bytes();s=Session(p,"newvegas");q=next(r for r in s.report["records"] if r["signature"]=="QUST");key=q["key"]
            s.add_stage(key,10,"Middle","normal",s.report["sha256"])
            self.assertEqual(s.row(key)["stages"],[0,10,20])
            s.add_objective(key,10,"Continue",s.report["sha256"])
            parts=parts_at(s.game,s.history.data,s.row(key)["path"])
            self.assertEqual([int.from_bytes(v,"little") for t,v in parts if t==b"QOBJ"],[10,20])
            info=next(r for r in s.report["records"] if r["signature"]=="INFO")
            field=next(x for x in s.fields(info["key"]) if x["kind"]=="condition")
            old=s.report["sha256"]
            s.edit(info["key"],field["field"],{"expected":False,"stage":10},old)
            self.assertEqual(next(x for x in s.fields(info["key"]) if x["kind"]=="condition")["value"],{"expected":False,"stage":10})
            snapshot=s.history.data
            with self.assertRaises(ValueError):s.edit(info["key"],field["field"],{"expected":True,"stage":99},s.report["sha256"])
            with self.assertRaises(ValueError):s.add_stage(key,10,"Duplicate","normal",s.report["sha256"])
            self.assertEqual(s.history.data,snapshot)
            s.undo();s.undo();s.undo();self.assertEqual(s.history.data,raw)
            self.assertEqual(p.read_bytes(),raw)

    def test_insert_condition_and_choice(self):
        from chimster.quest_studio_edit import Session
        from chimster.fnv_quest import export
        with TemporaryDirectory() as d:
            p=Path(d)/"Quest.esp"
            export({"schema":1,"id":"Quest","title":"Quest","stages":[{"index":0,"log":"Start"},{"index":10,"log":"End"}],"topics":[{"id":"Talk","prompt":"Talk","responses":[{"text":"Hello"}]},{"id":"Leave","prompt":"Leave","responses":[{"text":"Bye","goodbye":True}]}]},p)
            raw=p.read_bytes();s=Session(p,"new-vegas")
            q=next(r for r in s.report["records"] if r["signature"]=="QUST")
            topic=next(r for r in s.report["records"] if r["signature"]=="DIAL" and r["name"]=="Leave")
            info=next(r for r in s.report["records"] if r["signature"]=="INFO" and r["topic"]!=topic["key"])
            s.add_condition(info["key"],"response",q["key"],{"kind":"stage","stage":0,"expected":True},s.report["sha256"])
            self.assertTrue(any(f["kind"]=="condition" for f in s.fields(info["key"])))
            s.add_dialogue_choice(info["key"],topic["key"],s.report["sha256"])
            self.assertTrue(any(l["target"]==topic["key"] for l in s.row(info["key"])["links"]))
            snapshot=s.history.data
            with self.assertRaises(ValueError):s.add_dialogue_choice(info["key"],topic["key"],s.report["sha256"])
            self.assertEqual(snapshot,s.history.data)
            s.undo();s.undo();self.assertEqual(raw,s.history.data)

    def test_native_topic_and_response_creation(self):
        from chimster.quest_studio_edit import Session,parts_at
        from chimster.fnv_quest import export
        from chimster.native_id_allocator import inspect as allocation
        with TemporaryDirectory() as d:
            p=Path(d)/"Quest.esp"
            export({"schema":1,"id":"Quest","title":"Quest","stages":[{"index":0,"log":"Start"}]},p)
            raw=p.read_bytes();s=Session(p,"new-vegas");key=s.report["records"][0]["key"]
            s.create_dialogue(key,"First",s.report["sha256"],editor_id="Talk",prompt="Talk")
            topic=next(r for r in s.report["records"] if r["signature"]=="DIAL")
            first=next(r for r in s.report["records"] if r["signature"]=="INFO")
            s.create_dialogue(topic["key"],"Second",s.report["sha256"],goodbye=True)
            infos=[r for r in s.report["records"] if r["signature"]=="INFO"]
            self.assertEqual([r["responses"][0]["value"] for r in infos],["First","Second"])
            self.assertTrue(any(v["target"]==first["key"] for v in infos[1]["links"]))
            a=allocation(s.game,s.history.data);self.assertEqual(a["count"],a["actual_count"])
            snapshot=s.history.data
            with self.assertRaises(ValueError):s.create_dialogue(key,"Duplicate",s.report["sha256"],editor_id="Talk",prompt="Talk")
            self.assertEqual(snapshot,s.history.data)
            s.undo();s.undo();self.assertEqual(raw,s.history.data)
            self.assertEqual(raw,p.read_bytes())

    def test_script_draft_export_and_undo(self):
        from chimster.quest_studio_edit import Session
        from chimster.fnv_quest import export
        from chimster.quest_script_stage import uncompiled
        with TemporaryDirectory() as d:
            p=Path(d)/"Quest.esp"
            export({"schema":1,"id":"Quest","title":"Quest","stages":[{"index":0,"log":"Start"}]},p)
            original=p.read_bytes();s=Session(p,"new-vegas");key=s.report["records"][0]["key"]
            self.assertTrue(s.script_slots(key)[0]["editable"])
            s.stage_script(key,0,"SetStage Quest 0",s.report["sha256"])
            self.assertEqual(len(uncompiled(s.game,s.history.data)),1)
            out=Path(d)/"draft";out.mkdir()
            with self.assertRaises(ValueError):s.export(out)
            self.assertTrue(Path(s.export(out,script_draft=True)).exists())
            s.undo();self.assertEqual(s.history.data,original)
            self.assertEqual(p.read_bytes(),original)
