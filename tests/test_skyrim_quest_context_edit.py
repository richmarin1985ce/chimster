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
