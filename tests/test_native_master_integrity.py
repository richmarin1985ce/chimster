"""Synthetic on-disk master graphs and conflict-safe native editing."""
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest

from chimster.native_editor import NativeSession
from chimster.native_master_index import index_masters
from chimster.record_graph import Identity, Slots


def sub(tag,value):
    return struct.pack("<4sH",tag,len(value))+value


def record(sig,body,fid=0,flags=0):
    return struct.pack("<4sIIIII",sig,len(body),flags,fid,0,0)+body


def plugin(masters=(),records=()):
    header=b"".join(sub(b"MAST",name.encode("ascii")+b"\0")+sub(b"DATA",bytes(8)) for name in masters)
    return record(b"TES4",header)+b"".join(records)


def named(sig,fid,name=b"Fixture\0",flags=0):
    return record(sig,sub(b"EDID",name),fid,flags)


class MasterIntegrity(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory=Path(self.tmp.name)

    def put(self,name,masters=(),records=()):
        (self.directory/name).write_bytes(plugin(masters,records))

    def index(self,roots):
        return index_masters("skyrim-se",self.directory,roots)

    def test_incomplete_graph_never_offers_partial_winners(self):
        self.put("Base.esm",records=[named(b"RACE",1)])
        self.put("Patch.esm",["Missing.esm"],[named(b"RACE",0x01000002)])
        types,report=self.index(["Base.esm","Patch.esm"])
        self.assertEqual(types,{})
        self.assertEqual(report["records"],{})
        self.assertFalse(report["complete_dependency_chain"])
        self.assertIn(("missing-master","missing.esm"),report["issues"])

    def test_cycle_and_explicit_root_order_are_not_silently_repaired(self):
        self.put("A.esm",["B.esm"],[named(b"RACE",0x01000001)])
        self.put("B.esm",["A.esm"],[named(b"RACE",0x01000001)])
        types,report=self.index(["A.esm"])
        self.assertEqual(types,{})
        self.assertTrue(any(i[0]=="cycle" for i in report["issues"]))
        self.put("B.esm",records=[named(b"RACE",1)])
        types,report=self.index(["A.esm","B.esm"])
        self.assertEqual(types,{})
        self.assertIn(("master-order-conflict","a.esm","b.esm"),report["issues"])

    def test_valid_master_order_resolves_override_and_deleted_winner(self):
        self.put("Base.esm",records=[named(b"RACE",1),named(b"RACE",2)])
        self.put("Patch.esm",["Base.esm"],[named(b"RACE",1,b"Override\0"),named(b"RACE",2,flags=0x20)])
        types,report=self.index(["Base.esm","Patch.esm"])
        one,two=Identity("base.esm",1),Identity("base.esm",2)
        self.assertTrue(report["complete_dependency_chain"])
        self.assertEqual(types,{one:"RACE"})
        self.assertEqual(report["records"][one]["parts"],[(b"EDID",b"Override\0")])
        self.assertNotIn(two,report["records"])

    def test_unreadable_record_is_not_a_bindable_target(self):
        malformed=record(b"RACE",b"bad",1)
        self.put("Base.esm",records=[malformed,named(b"RACE",2)])
        types,report=self.index(["Base.esm"])
        self.assertEqual(types,{Identity("base.esm",2):"RACE"})
        self.assertIn(Identity("base.esm",1),report["ambiguous"])
        self.assertTrue(any(i[0]=="unreadable-record" for i in report["issues"]))

    def test_conflicting_local_override_is_inspectable_but_not_editable(self):
        target=Identity("base.esm",1)
        data=plugin(["Base.esm"],[
            named(b"RACE",1),
            record(b"NPC_",sub(b"RNAM",struct.pack("<I",1)),0x01000002)])
        s=NativeSession("skyrim-se",data,Slots("Mod.esp",["Base.esm"]),{target:"MISC"})
        self.assertIn(target,s.paths)
        self.assertNotIn(target,s.types)
        self.assertTrue(any(i[0]=="override-type-conflict" for i in s.validate()))
        self.assertEqual(s.reference_targets((2,),0,0),[])
        with self.assertRaises(ValueError):
            s.apply(s.revision,[((2,),0,target,target,0)])
        self.assertEqual(s.data,data)


if __name__=="__main__":
    unittest.main()
