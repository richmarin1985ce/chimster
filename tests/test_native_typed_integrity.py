"""Original synthetic native records; no proprietary assets or retail claims."""
import hashlib
import struct
import unittest
import zlib

from chimster.native_parser import parse, subrecords
from chimster.native_payload_edit import replace
from chimster.native_typed_edit import edit, property_fields


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sub(tag, raw, tes3=False):
    return struct.pack("<4sI" if tes3 else "<4sH", tag, len(raw)) + raw


def record(tag, raw, *, width=24, fid=1, compressed=False):
    if width == 16:
        return struct.pack("<4sIII", tag, len(raw), 0, 0) + raw
    payload = struct.pack("<I", len(raw)) + zlib.compress(raw, 0) if compressed else raw
    return (struct.pack("<4sIIII", tag, len(payload), 0x40000 if compressed else 0,
                        fid, 0x12345678) + bytes(width - 20) + payload)


def group(raw):
    return struct.pack("<4sI4siII", b"GRUP", 24 + len(raw), b"MISC", 0, 17, 23) + raw


class RecordIntegrity(unittest.TestCase):
    def test_same_size_extended_field_retains_original_framing(self):
        # XXXX can carry a noncanonical short-size value that the parser ignores.
        original = struct.pack("<if", 5, 1.25)
        framing = struct.pack("<4sHI4sH", b"XXXX", 4, len(original), b"DATA", 99)
        prefix = sub(b"EDID", b"Fixture\0")
        tail = sub(b"ZZZZ", b"opaque")
        sibling = record(b"MISC", sub(b"EDID", b"Other\0"), fid=2)
        raw = prefix + framing + original + tail
        data = group(record(b"MISC", raw) + sibling)
        updated = edit("new-vegas", data, (0, 0), b"DATA", 0, {"value": 8}, digest(data))
        expected = group(record(b"MISC", prefix + framing + struct.pack("<if", 8, 1.25) + tail) + sibling)
        self.assertEqual(updated, expected)

    def test_noop_preserves_exact_compressed_stream_and_extended_framing(self):
        raw = struct.pack("<if", 5, 1.25)
        framing = struct.pack("<4sHI4sH", b"XXXX", 4, len(raw), b"DATA", 99)
        data = group(record(b"MISC", framing + raw + sub(b"ZZZZ", b"x"*1000), compressed=True))
        result = edit("new-vegas", data, (0, 0), b"DATA", 0, {"value": 5}, digest(data))
        self.assertEqual(data, result)
        with self.assertRaises(ValueError):
            replace("new-vegas", data, (0, 0), b"DATA", 0, b"stale", b"stale", digest(data))

    def test_expanding_field_preserves_sibling_and_fixups(self):
        header = record(b"TES4", b"", fid=0)
        sibling = record(b"MISC", sub(b"EDID", b"Sibling\0"), fid=2)
        raw = sub(b"FULL", b"A\0")+sub(b"ZZZZ", b"opaque")
        data = header+group(record(b"MISC", raw)+sibling)
        result = edit("skyrim-se", data, (1, 0), b"FULL", 0, {"value":"Longer"}, digest(data))
        self.assertEqual(result, header+group(record(b"MISC", sub(b"FULL", b"Longer\0")+
                                                     sub(b"ZZZZ", b"opaque"))+sibling))

    def test_fixed_properties_preserve_untouched_native_bits(self):
        # A signaling NaN is intentionally malformed, but editing another property
        # must never normalize its bits. Inspection omits the invalid field.
        for profile in ("fallout3","new-vegas","skyrim","skyrim-se","fallout4"):
            with self.subTest(profile=profile):
                raw = struct.pack("<II", 123, 0x7f800001)
                data = record(b"MISC", sub(b"DATA", raw))
                self.assertEqual(property_fields(profile, parse(profile, data)[0]), [])
                result = edit(profile, data, (0,), b"DATA", 0, {"value": 124}, digest(data))
                self.assertEqual(result, record(b"MISC", sub(b"DATA", struct.pack("<II",124,0x7f800001))))

    def test_duplicate_singletons_rejected_on_all_tes4_adapters(self):
        for profile,width,sig,raw in (
            ("oblivion",20,b"MISC",struct.pack("<If",1,1.0)),
            ("fallout3",24,b"BOOK",struct.pack("<Bbif",0,-1,1,1.0)),
            ("new-vegas",24,b"MISC",struct.pack("<if",1,1.0)),
            ("skyrim-se",24,b"MISC",struct.pack("<If",1,1.0)),
        ):
            with self.subTest(profile=profile):
                data = record(sig, sub(b"DATA",raw)*2, width=width)
                self.assertEqual(property_fields(profile,parse(profile,data)[0]),[])
                with self.assertRaisesRegex(ValueError,"Ambiguous"):
                    edit(profile,data,(0,),b"DATA",1,{"value":2},digest(data))

    def test_morrowind_flags_and_repeated_ai_properties_are_discoverable(self):
        original_flags = 0x80000000
        first = struct.pack("<fffB3s",1.,2.,3.,0,b"abc")
        second = struct.pack("<fffB3s",4.,5.,6.,0,b"def")
        parts = [(b"NAME",b"Test\0"),(b"FLAG",struct.pack("<I",original_flags)),
                 (b"AI_T",first),(b"ZZZZ",b"opaque"),(b"AI_T",second)]
        data = record(b"NPC_",b"".join(sub(k,v,True) for k,v in parts),width=16)
        row = property_fields("morrowind",parse("morrowind",data)[0])
        self.assertEqual([(r["tag"],r["occurrence"]) for r in row],[("FLAG",0),("AI_T",0),("AI_T",1)])
        self.assertFalse(row[0]["value"]["essential"])
        edited = edit("morrowind",data,(0,),b"FLAG",0,{"essential":True},digest(data))
        edited = edit("morrowind",edited,(0,),b"AI_T",1,{"x":9.},digest(edited))
        expected = list(parts)
        expected[1]=(b"FLAG",struct.pack("<I",original_flags|2))
        expected[-1]=(b"AI_T",struct.pack("<fffB3s",9.,5.,6.,0,b"def"))
        self.assertEqual(list(subrecords("morrowind",parse("morrowind",edited)[0])),expected)
        with self.assertRaises(ValueError):
            edit("morrowind",edited,(0,),b"FLAG",0,{"reserved":True},digest(edited))

    def test_morrowind_container_flags_retain_unknown_bits(self):
        raw = struct.pack("<I",0x40000001)
        data = record(b"CONT",sub(b"FLAG",raw,True),width=16)
        fields = property_fields("morrowind",parse("morrowind",data)[0])
        self.assertEqual(fields[0]["value"],{"organic":True,"respawn":False})
        changed = edit("morrowind",data,(0,),b"FLAG",0,{"respawn":True},digest(data))
        self.assertEqual(changed,record(b"CONT",sub(b"FLAG",struct.pack("<I",0x40000003),True),width=16))


    def test_container_flag_only_changes_requested_bit(self):
        raw = b"\x81" + struct.pack("<I", 0x7f800001)
        data = record(b"CONT", sub(b"DATA", raw))
        result = edit("new-vegas", data, (0,), b"DATA", 0, {"respawns": True}, digest(data))
        self.assertEqual(result, record(b"CONT", sub(b"DATA", b"\x83" + raw[1:])))
        for bad in ({"respawns": 1}, {"weight": float("inf")}, {"weight": -1}):
            with self.assertRaises(ValueError):
                edit("new-vegas", data, (0,), b"DATA", 0, bad, digest(data))

    def test_weapon_clip_size_preserves_every_other_byte(self):
        raw = struct.pack("<iiIhB", 50, 100, 0x7f800001, 22, 6)
        data = record(b"WEAP", sub(b"DATA", raw))
        result = edit("new-vegas", data, (0,), b"DATA", 0, {"clip_size": 10}, digest(data))
        self.assertEqual(result, data[:-1] + bytes([10]))


if __name__=="__main__":
    unittest.main()
