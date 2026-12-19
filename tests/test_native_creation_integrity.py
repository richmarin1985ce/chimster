"""Exercise native creation through the workbench's actual session API."""
import struct
import unittest
import zlib

from chimster.native_editor import NativeSession
from chimster.native_id_allocator import inspect
from chimster.native_inventory import decode
from chimster.record_graph import Slots


def sub(tag, payload):
    return struct.pack("<4sH",tag,len(payload))+payload


def session(profile="new-vegas", extra=b"", count=0):
    body=sub(b"HEDR",struct.pack("<fII",1.34,count,0x800))
    header=struct.pack("<4sIIIII",b"TES4",len(body),0,0,0,0)+body
    return NativeSession(profile,header+extra,Slots("Fixture.esp"))


def create(s,kind,edid,**kwargs):
    args=dict(editor_id=edid,bounds=[-1,-2,-3,1,2,3],model="fixture.nif")
    if kind!="static":args.update(name=edid,weight=1.5)
    if kind in ("misc","key"):args["value"]=3
    token=s.create_or_duplicate(s.revision,"native_"+kind,**args,**kwargs)
    return s.resolve_identity(token)


class NativeCreationIntegrity(unittest.TestCase):
    def test_creation_counts_and_casefold(self):
        for profile in ("fallout3","new-vegas"):
            with self.subTest(profile=profile):
                s=session(profile)
                path=create(s,"key","Café")
                s.apply_typed(s.revision,[(path,b"FULL",0,{"value":"Office key"})])
                before=s.data
                with self.assertRaisesRegex(ValueError,"Duplicate editor ID"):
                    create(s,"key","CAFÉ")
                self.assertEqual(s.data,before)
                token=s.create_or_duplicate(s.revision,"native_duplicate",path=path,new_id="Other")
                self.assertEqual(s.rows[s.resolve_identity(token)]["key"].local,0x801)
                info=inspect(profile,s.data)
                self.assertEqual((info["count"],info["actual_count"],info["next_id"]),(3,3,0x802))

    def test_inventory_and_retarget(self):
        s=session()
        created=create(s,"key","Key")
        key=s.rows[created]["key"]
        created=create(s,"static","Desk")
        obj=s.rows[created]["key"]
        created=create(s,"misc","Paper")
        item=s.rows[created]["key"]
        path=create(s,"container","Drawer",entries=[(key,1),(item,3)])
        field=s.reference_fields(path)[0]
        choices=s.reference_targets(path,field["index"],0)
        self.assertEqual({r["signature"] for r in choices},{"KEYM","MISC"})
        before=s.data
        for invalid in (None,obj):
            with self.assertRaises(ValueError):
                s.apply(s.revision,[(path,field["index"],key,invalid)])
            self.assertEqual(s.data,before)
        s.apply(s.revision,[(path,field["index"],key,item)])
        self.assertEqual(decode(s.rows[path]["parts"],s.slots),[(item,1),(item,3)])

    def test_reject_untrusted_inventory(self):
        s=session()
        created=create(s,"static","Desk")
        obj=s.rows[created]["key"]
        before=s.data
        for args in (dict(entries=[(obj,1)]),dict(entries=[(obj,1)],records={obj:{"signature":"MISC"}})):
            with self.assertRaises(ValueError):
                create(s,"container","Drawer",**args)
            self.assertEqual(s.data,before)

    def test_container_preserves_flags_and_rolls_back_invalid_batch(self):
        s=session()
        path=create(s,"container","Chest")
        old=sub(b"DATA",struct.pack("<Bf",0,1.5))
        s=s.reopen(s.data.replace(old,sub(b"DATA",struct.pack("<Bf",0xA1,1.5))))
        before=s.data
        for bad in (True,-1,float("nan"),float("inf")):
            with self.assertRaises(ValueError):
                s.apply_typed(s.revision,[(path,b"DATA",0,{"respawns":True}),(path,b"DATA",0,{"weight":bad})])
            self.assertEqual(s.data,before)
        s.apply_typed(s.revision,[(path,b"DATA",0,{"respawns":True,"weight":4})])
        self.assertEqual(dict(s.rows[path]["parts"])[b"DATA"],struct.pack("<Bf",0xA3,4))
        self.assertIn({"respawns":True,"weight":4.0},[f["value"] for f in s.typed_fields(path)])

    def test_duplicate_keeps_compression_unknown_framing_and_header(self):
        tail=struct.pack("<4sHI4sH",b"XXXX",4,3,b"ZZZZ",77)+b"abc"
        raw=sub(b"EDID",b"First\0")+tail
        body=struct.pack("<I",len(raw))+zlib.compress(raw,0)
        original=struct.pack("<4sIIIII",b"MISC",len(body),0x40000,0x800,17,23)+body
        group=struct.pack("<4sI4siII",b"GRUP",24+len(original),b"MISC",0,0,0)+original
        s=session(extra=group,count=2)
        token=s.create_or_duplicate(s.revision,"native_duplicate",path=(1,0),new_id="Second")
        clone=s.node(s.resolve_identity(token))
        self.assertEqual(clone.header[8:12],original[8:12])
        self.assertEqual(clone.header[16:],original[16:24])
        self.assertEqual(zlib.decompress(clone.payload[4:]),sub(b"EDID",b"Second\0")+tail)
        self.assertEqual(s.node((1,0)).payload,body)
