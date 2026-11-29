import unittest
from unittest.mock import patch
from chimster.quest_studio_edit import editable_fields

class SkyrimQuestContextTests(unittest.TestCase):
    def test_context(self):
        parts=[(b"INDX",b"\x0a\0\0\0"),(b"QSDT",b"\0"),
               (b"CNAM",b"Journal\0"),(b"QOBJ",b"\x14\0"),
               (b"NNAM",b"Objective\0"),(b"ANAM",bytes(4)),
               (b"NNAM",b"Description\0")]
        for game in ("skyrim","skyrim-se"):
            report={"game":game,"localized":False}
            row={"signature":"QUST","deleted":False,"path":[1]}
            with patch("chimster.quest_studio_edit.parts_at",return_value=parts):
                fields=editable_fields(report,b"",row)
                self.assertEqual([(f["field"],f["label"]) for f in fields],
                                 [(1,"Stage 10 outcome flags"),(2,"Stage 10 log"),(4,"Objective 20 text")])
                self.assertEqual(fields[2]["occurrence"],0)
                report["localized"]=True
                self.assertEqual(editable_fields(report,b"",row),[])

    def test_invalid_stage_header(self):
        with patch("chimster.quest_studio_edit.parts_at",return_value=[
            (b"INDX",bytes(2)),(b"QSDT",bytes(1)),(b"CNAM",b"Log\0")]):
            self.assertEqual(editable_fields({"game":"skyrim","localized":False},
                b"",{"signature":"QUST","deleted":False,"path":[1]}),[])

    def test_invalid_literal_comparison_is_rejected_before_transaction(self):
        from chimster.quest_studio_edit import Session
        from types import SimpleNamespace
        session=Session.__new__(Session)
        session.game="skyrim-se"
        session.report={"sha256":"revision"}
        session.history=SimpleNamespace(data=b"")
        session.row=lambda key: {"path":[1]}
        session.fields=lambda key: [{"field":0,"tag":"CTDA","occurrence":0,"kind":"literal_comparison"}]
        with patch("chimster.quest_studio_edit.parts_at",return_value=[(b"CTDA",bytes(32))]), patch.object(session,"commit_fields") as commit:
            for value in ({"operator":[],"value":1}, {"operator":"eq","value":10**400}, {"operator":"eq","value":float("nan")}, {"operator":"eq","value":True}):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    session.edit("quest",0,value,"revision")
            commit.assert_not_called()

    def test_literal_comparison_preserves_unedited_bytes(self):
        import struct
        from types import SimpleNamespace
        from chimster.quest_studio_edit import Session
        session=Session.__new__(Session)
        session.game="skyrim-se"
        session.report={"sha256":"revision"}
        session.history=SimpleNamespace(data=b"")
        session.row=lambda key: {"path":[1]}
        session.fields=lambda key: [{"field":0,"tag":"CTDA","occurrence":0,"kind":"literal_comparison"}]
        old=bytes([0x11,1,2,3])+struct.pack("<f",1.0)+bytes(range(8,32))
        with patch("chimster.quest_studio_edit.parts_at",return_value=[(b"CTDA",old)]), patch.object(session,"commit_fields") as commit:
            session.edit("quest",0,{"operator":"ge","value":2.5},"revision")
            operation=commit.call_args.args[0][0]
            self.assertEqual(operation["expected"],old)
            self.assertEqual(operation["replacement"],bytes([0x71])+old[1:4]+struct.pack("<f",2.5)+old[8:])
            self.assertEqual(commit.call_args.args[1],"revision")
