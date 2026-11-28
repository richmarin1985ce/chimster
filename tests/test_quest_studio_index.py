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
