import struct
import unittest
from types import SimpleNamespace
from chimster.record_graph import Identity, Slots
from chimster.world_cell_environment import apply, decode, normalize

class CellEnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.slots=Slots("patch.esp",["base.esm"])
        self.key=Identity("base.esm",0x800)
        self.index=SimpleNamespace(active={self.key:{"signature":"WATR"}})

    def test_preserve_unrelated_bytes_and_flags(self):
        parts=[(b"DATA",b"\xa1"),(b"XCLC",bytes(range(12))),(b"UNKN",b"opaque")]
        changes=normalize({"has_water":True,"water":["base.esm",0x800],"water_height":[12.25]},self.index)
        updated=apply(parts,changes,self.slots)
        self.assertEqual(dict(updated)[b"DATA"],b"\xa3")
        self.assertEqual(dict(updated)[b"XCLC"],bytes(range(12)))
        self.assertEqual(dict(updated)[b"UNKN"],b"opaque")
        self.assertEqual(dict(updated)[b"XCWT"],struct.pack("<I",0x800))
        self.assertEqual(decode(updated,self.slots),changes)
        cleared=apply(updated,{"water":None,"has_water":False},self.slots)
        self.assertNotIn(b"XCWT",dict(cleared))
        self.assertEqual(dict(cleared)[b"DATA"],b"\xa1")

    def test_wrong_type_and_ambiguous_source(self):
        with self.assertRaises(ValueError):
            normalize({"climate":["base.esm",0x800]},self.index)
        with self.assertRaises(ValueError):
            normalize({"water_height":[float("nan")]},self.index)
        with self.assertRaises(ValueError):
            apply([(b"DATA",b"\0"),(b"DATA",b"\0")],{"has_water":True},self.slots)
        with self.assertRaises(ValueError):
            apply([(b"DATA",b"\0"),(b"XCLW",b"bad")],{"has_water":True},self.slots)

if __name__=="__main__":
    unittest.main()
