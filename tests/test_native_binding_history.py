"""Reopen staged native revisions against the selected master chain."""
from pathlib import Path
import struct
import tempfile
import unittest

from chimster.native_editor import NativeSession
from chimster.native_remap_plan import plan, apply
from chimster.record_graph import Slots, Identity


def field(tag, raw):
    return struct.pack("<4sH", tag, len(raw))+raw


def record(sig, fid, raw=b"", flags=0):
    return struct.pack("<4sIIIII",sig,len(raw),flags,fid,0,0)+raw


def plugin(masters, *records):
    header=b"".join(field(b"MAST",m.encode()+b"\0")+field(b"DATA",bytes(8)) for m in masters)
    return record(b"TES4",0,header)+b"".join(records)


class BindingHistory(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory=Path(tmp.name)
        self.slots=Slots("Patch.esp",["Base.esm"])
        self.key=Identity("Base.esm",1)
        self.data=plugin(["Base.esm"],
                         record(b"MISC",1,field(b"FULL",b"Source\0")),
                         record(b"MISC",0x1000002,field(b"FULL",b"Local\0")),
                         record(b"FLST",0x1000003,field(b"LNAM",struct.pack("<I",1))))

    def session(self):
        return NativeSession("skyrim-se",self.data,self.slots).with_masters(self.directory)[0]

    def test_missing_origin_stays_blocked_across_edit_and_history(self):
        s=self.session()
        s.apply_typed(s.revision,[((2,),b"FULL",0,{"value":"Changed"})])
        for version in (s,s.reopen(self.data),s.reopen(self.data).reopen(s.data)):
            self.assertNotIn(self.key,version.types)
            self.assertIn(("unverified-override",(1,),self.key),version.validate())
            self.assertEqual(version.typed_fields((1,)),[])
            self.assertFalse(version.review(version.rows[(3,)]["key"])["complete"])
            self.assertFalse(version.reference_targets((3,),0,0,"base.esm"))
            before=version.data
            with self.assertRaises(ValueError):
                version.apply_typed(version.revision,[((1,),b"FULL",0,{"value":"Wrong"})])
            with self.assertRaisesRegex(ValueError,"Cannot duplicate"):
                version.create_or_duplicate(version.revision,"native_duplicate",path=(1,),new_id="Copy")
            self.assertEqual(version.data,before)

    def test_verified_override_can_be_edited_after_reload(self):
        s=self.session()
        (self.directory/"Base.esm").write_bytes(plugin([],record(b"MISC",1)))
        s,report=s.with_masters(self.directory)
        self.assertTrue(report["complete_dependency_chain"])
        s.apply_typed(s.revision,[((1,),b"FULL",0,{"value":"Updated"})])
        self.assertEqual(s.typed_fields((1,))[0]["value"],"Updated")
        self.assertEqual(s.types[self.key],"MISC")

    def test_deleted_and_corrupt_origins_cannot_be_reintroduced(self):
        for source in (record(b"MISC",1,flags=32),record(b"MISC",1,b"\x10\0\0\0broken",0x40000),
                       record(b"TES4",0),record(b"MISC",1)+record(b"MISC",1)):
            with self.subTest(source=source):
                (self.directory/"Base.esm").write_bytes(plugin([],source))
                self.assertNotIn(self.key,self.session().types)

    def test_deletion_does_not_erase_original_signature(self):
        from chimster.native_master_index import index_masters
        names=["Base.esm","Delete.esm","Change.esm"]
        for name,masters,sig,flags in zip(names,[[],names[:1],names[:2]],[b"MISC",b"MISC",b"RACE"],[0,32,0]):
            (self.directory/name).write_bytes(plugin(masters,record(sig,1,flags=flags)))
        types,report=index_masters("skyrim-se",self.directory,names)
        self.assertNotIn(self.key,types)
        self.assertTrue(any(i[0]=="override-type-conflict" for i in report["issues"]))

    def test_orphan_override_does_not_establish_a_new_origin(self):
        from chimster.native_master_index import index_masters
        (self.directory/"Base.esm").write_bytes(plugin([]))
        (self.directory/"Other.esm").write_bytes(plugin(["Base.esm"],record(b"MISC",1)))
        types,report=index_masters("skyrim-se",self.directory,["Base.esm","Other.esm"])
        self.assertNotIn(self.key,types)
        self.assertTrue(any(i[0]=="missing-override-origin" for i in report["issues"]))

    def test_second_header_rejected_even_inside_a_group(self):
        header=record(b"TES4",0)
        group=struct.pack("<4sI4siII",b"GRUP",24+len(header),b"MISC",0,0,0)
        with self.assertRaisesRegex(ValueError,"second plugin header"):
            self.session().reopen(self.data+group+header)

    def test_slot_reordering_rejected_on_reopen(self):
        s=self.session()
        with self.assertRaisesRegex(ValueError,"Master slots"):
            s.reopen(self.data.replace(b"Base.esm",b"Else.esm"))
        self.assertEqual(s.data,self.data)

    def test_remap_revalidates_context_and_actual_offsets(self):
        before=Slots("Patch.esp",["Base.esm","Else.esm"])
        after=Slots("Patch.esp",["Else.esm","Base.esm"])
        parts=[(b"CNTO",struct.pack("<Ii",1,17))]
        proposal=plan("skyrim-se","CONT",parts,before,after)
        result=apply(parts,proposal,source=before,destination=after)
        self.assertEqual(result,[(b"CNTO",struct.pack("<Ii",0x1000001,17))])
        with self.assertRaises(ValueError):
            apply(parts,proposal,source=after,destination=before)
        for edits in ([],[(0,4,17,5)],[(0,0,1,99)]):
            with self.assertRaises(ValueError):
                apply(parts,dict(proposal,changes=edits))
        self.assertFalse(plan("skyrim-se","CONT",parts,before,Slots("Other.esp"))["applicable"])
