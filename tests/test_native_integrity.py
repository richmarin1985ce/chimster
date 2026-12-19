"""Synthetic native data-integrity checks; no retail game assets."""
import hashlib
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
import zlib

from chimster.record_graph import Graph, Identity, Slots, remap_fields
from chimster.schema_reference import inspect
from chimster.native_parser import parse, subrecords, record_payload, subrecord_spans
from chimster.native_payload_edit import replace
from chimster.native_edit import edit_reference
from chimster.native_editor import NativeSession
from chimster.native_master_index import index_masters
from chimster.fnv_bindings import Bindings
from chimster.master_remap import reorder
from chimster.native_save import save
from chimster.native_profiles import PROFILES, active_profiles


def revision(raw):
    return hashlib.sha256(raw).hexdigest()


def field(tag, raw):
    return struct.pack("<4sH", tag, len(raw)) + raw


def xfield(tag, raw, short=0x1234):
    return struct.pack("<4sHI4sH", b"XXXX", 4, len(raw), tag, short) + raw


def record(sig, raw=b"", form=0, flags=0, profile="new-vegas"):
    layout=PROFILES[profile]
    if layout.family=="TES3":
        return struct.pack("<4sIII",sig,len(raw),0x01020304,flags)+raw
    return struct.pack("<4sIIII",sig,len(raw),flags,form,0x12345678)+bytes(layout.record_header-20)+raw


def group(sig, raw):
    return struct.pack("<4sI4sIII",b"GRUP",24+len(raw),sig,0,0x87654321,0x13572468)+raw


def plugin(records=(), masters=(), header_extra=b""):
    raw=field(b"HEDR",struct.pack("<fII",1.34,len(records)*2,0x900))+field(b"CNAM",b"Tester\0")
    for name in masters:
        raw+=xfield(b"MAST",name.encode("ascii")+b"\0")+xfield(b"DATA",b"\x01\x02\x03\x04\x05\x06\x07\x08")
    return record(b"TES4",raw+header_extra)+b"".join(group(sig,body) for sig,body in records)


class IntegrityTests(unittest.TestCase):
    def test_partial_ammo_inspection_and_remap_preserve_both_links(self):
        source=Slots("P.esp",["A.esm","B.esm"]);dest=Slots("P.esp",["B.esm","A.esm"])
        raw=struct.pack("<IIfIf",7,0x800,1.5,0x01000801,2.5)
        parts=[(b"DAT2",raw)]
        edges,opaque=inspect("AMMO",parts+[(b"ZZZZ",b"x")],source)
        self.assertEqual([e.offset for e in edges],[4,12])
        self.assertEqual(opaque,(1,))
        updated=remap_fields("AMMO",iter(parts),source,dest)
        self.assertEqual(updated[0][1],struct.pack("<IIfIf",7,0x01000800,1.5,0x801,2.5))
        self.assertEqual(remap_fields("AMMO",updated,dest,source),parts)
        owner=Identity("P.esp",0x900)
        a,b=Identity("A.esm",0x800),Identity("B.esm",0x801)
        graph=Graph({owner:{"signature":"AMMO"},a:{"signature":"PROJ"},b:{"signature":"MISC"}})
        graph.add(owner,"AMMO",parts,source);graph.add(a,"PROJ",[],source);graph.add(b,"MISC",[],source)
        self.assertFalse(graph.deletion_review(b)["safe"])
        self.assertEqual(graph.deletion_review(b)["incoming"],[(owner,0)])

    def test_partial_alchemy_nulls_and_types(self):
        slots=Slots("P.esp")
        raw=struct.pack("<iB3xIfI",1,0,0,0.,2)
        edges,opaque=inspect("ALCH",[(b"ENIT",raw)],slots,include_null=True)
        self.assertEqual(opaque,())
        self.assertEqual([(e.offset,e.target,e.expected_types) for e in edges],
                         [(8,None,("SPEL",)),(16,Identity("P.esp",2),("SOUN",))])

    def test_noop_and_same_width_framing_across_all_active_profiles(self):
        for profile in active_profiles():
            with self.subTest(profile=profile):
                tes3=PROFILES[profile].family=="TES3"
                raw=(struct.pack("<4sI",b"TEST",3)+b"abc") if tes3 else xfield(b"TEST",b"abc")
                tail=(struct.pack("<4sI",b"ZZZZ",1)+b"z") if tes3 else field(b"ZZZZ",b"z")
                for compress in (False,) if tes3 else (False,True):
                    body=raw+tail
                    original=record(b"MISC",struct.pack("<I",len(body))+zlib.compress(body,0) if compress else body,
                                    1,0x40000 if compress else 0,profile)
                    self.assertEqual(replace(profile,original,(0,),b"TEST",0,b"abc",b"abc",revision(original)),original)
                    changed=replace(profile,original,(0,),b"TEST",0,b"abc",b"XYZ",revision(original))
                    self.assertEqual(record_payload(profile,parse(profile,changed)[0]),raw[:-3]+b"XYZ"+tail)
                    self.assertEqual(parse(profile,changed)[0].header[8:],parse(profile,original)[0].header[8:])

    def test_invalid_compression_is_a_structural_error(self):
        for malformed in (b"x",struct.pack("<I",4)+b"not-zlib",
                          struct.pack("<I",3)+zlib.compress(b"abcd"),
                          struct.pack("<I",4)+zlib.compress(b"abcd")+b"tail"):
            node=parse("new-vegas",record(b"MISC",malformed,1,0x40000))[0]
            with self.assertRaises(ValueError):list(subrecords("new-vegas",node))

    def test_noop_reference_retains_compressed_stream_and_deleted_target_rejected(self):
        raw=xfield(b"LNAM",struct.pack("<I",2))
        node=parse("new-vegas",record(b"FLST",struct.pack("<I",len(raw))+zlib.compress(raw,0),1,0x40000))[0]
        slots=Slots("P.esp");target=Identity("P.esp",2)
        self.assertIs(edit_reference("new-vegas",node,slots,0,target,target,{target:"STAT"}),node)
        with self.assertRaises(ValueError):
            edit_reference("new-vegas",node,slots,0,target,target,{target:None})

    def test_deleted_or_ambiguous_identity_is_not_complete(self):
        slots=Slots("P.esp");target=Identity("P.esp",2)
        base=record(b"TES4")+record(b"FLST",field(b"LNAM",struct.pack("<I",2)),1)
        for tail in (record(b"STAT",b"",2,0x20),record(b"STAT",b"",2)+record(b"STAT",b"",2)):
            session=NativeSession("new-vegas",base+tail,slots)
            result=session.review(Identity("P.esp",1))
            self.assertIn(target,result["unindexed"])
            self.assertFalse(result["complete"])
        ext=Identity("A.esm",2)
        with self.assertRaisesRegex(ValueError,"Master slots"):
            session=NativeSession("new-vegas",record(b"TES4")+record(b"MISC",b"",2),Slots("P.esp",["A.esm"]),{ext:"STAT"})
        session=NativeSession("new-vegas",record(b"TES4",field(b"MAST",b"A.esm\0"))+record(b"MISC",b"",2),Slots("P.esp",["A.esm"]),{ext:"STAT"})
        self.assertNotIn(ext,session.types)
        self.assertTrue(any(i[0]=="override-type-conflict" for i in session.validate()))

    def test_dependency_index_excludes_unloaded_and_conflicting_origins(self):
        with TemporaryDirectory() as d:
            root=Path(d);a=root/"A.esm";b=root/"B.esm";c=root/"C.esm"
            a.write_bytes(plugin([(b"STAT",record(b"STAT",b"",0x800))]))
            b.write_bytes(plugin([(b"MISC",record(b"MISC",b"",0x800))],["A.esm"]))
            c.write_bytes(plugin([(b"STAT",record(b"STAT",b"",0x01000800))],["Missing.esm"]))
            types,report=index_masters("new-vegas",root,["A.esm","B.esm","C.esm"])
            self.assertNotIn(Identity("A.esm",0x800),types)
            self.assertNotIn(Identity("C.esm",0x800),types)
            self.assertNotIn("c.esm",report["loaded"])
            self.assertIn(Identity("A.esm",0x800),report["ambiguous"])
            with self.assertRaises(ValueError):Bindings([a,b],root/"P.esp")

    def test_duplicate_provider_and_master_cycles(self):
        with TemporaryDirectory() as d:
            root=Path(d);a=root/"A.esm";b=root/"B.esm"
            a.write_bytes(plugin([(b"STAT",record(b"STAT",b"",0x800)*2)]))
            with self.assertRaises(ValueError):Bindings([a],root/"P.esp")
            types,report=index_masters("new-vegas",root,["A.esm"])
            self.assertNotIn(Identity("A.esm",0x800),types)
            a.write_bytes(plugin([],["B.esm"]))
            b.write_bytes(plugin([],["A.esm"]))
            types,report=index_masters("new-vegas",root,["A.esm","B.esm"])
            self.assertEqual(types,{})
            self.assertEqual(report["loaded"],[])
            self.assertTrue(any(i[0]=="cycle" for i in report["issues"]))

    def test_master_reorder_preserves_frames_metadata_and_unmodified_compression(self):
        with TemporaryDirectory() as d:
            root=Path(d);a=root/"A.esm";b=root/"B.esm";p=root/"P.esp"
            glob=xfield(b"EDID",b"Const\0")+field(b"FNAM",b"f")+xfield(b"FLTV",struct.pack("<f",1.0))
            a.write_bytes(plugin([(b"GLOB",record(b"GLOB",glob,0x800))]))
            b.write_bytes(plugin([(b"GLOB",record(b"GLOB",glob,0x800))]))
            payload=struct.pack("<I",len(glob))+zlib.compress(glob,0)
            list_raw=xfield(b"EDID",b"List\0")+xfield(b"LNAM",struct.pack("<I",0x800))
            src=plugin([(b"GLOB",record(b"GLOB",payload,0x02000800,0x40000)),
                        (b"FLST",record(b"FLST",list_raw,0x02000801))],["A.esm","B.esm"])
            p.write_bytes(src)
            outdir=root/"out";outdir.mkdir();dest=outdir/p.name
            report=reorder(p,dest,[b,a])
            self.assertEqual(report["changed_embedded_references"],1)
            before,after=parse("new-vegas",src),parse("new-vegas",dest.read_bytes())
            raw1,raw2=before[0].payload,after[0].payload
            spans=list(subrecord_spans("new-vegas",raw1))
            frames=[raw1[s:e] for _,s,_,e in spans]
            self.assertEqual(raw2,b"".join(frames[:2]+frames[4:6]+frames[2:4]))
            self.assertEqual(after[1].children[0].payload,payload)
            self.assertEqual(after[2].children[0].payload,list_raw[:-4]+struct.pack("<I",0x01000800))

    def test_native_save_checks_header_and_refuses_corrupt_or_existing_outputs(self):
        with TemporaryDirectory() as d:
            root=Path(d);out=root/"P.esp";header=record(b"TES4")
            for bad in (record(b"TES3"), header+header,header+group(b"STAT",header),
                        header+record(b"MISC",b"corrupt",1,0x40000)):
                with self.assertRaises(ValueError):save("new-vegas",bad,out)
                self.assertFalse(out.exists())
            save("new-vegas",header,out)
            with self.assertRaises(FileExistsError):save("new-vegas",header,out)
            with self.assertRaises(ValueError):save("new-vegas",header,out,expected_disk_revision="wrong")
            self.assertEqual(out.read_bytes(),header)
