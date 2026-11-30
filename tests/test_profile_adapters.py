import struct
import unittest
import zlib
from chimster.native_parser import parse, subrecords
from chimster.profile_adapters import record_adapter, papyrus_target
from chimster.papyrus_build import family
from chimster.profile_registry import MANIFESTS

def record(signature, payload, size, flags=0):
    return struct.pack("<4sII", signature, len(payload), flags) + bytes(size-12) + payload

class ProfileAdapterTests(unittest.TestCase):
    def test_structural_layouts(self):
        for game, manifest in MANIFESTS.items():
            with self.subTest(game=game):
                adapter = record_adapter(game)
                payload = struct.pack(adapter.subrecord_header, b"UNKN", 3) + b"abc"
                node, = parse(game, record(b"TEST", payload, manifest["record_header"]))
                self.assertEqual(list(subrecords(game, node)), [(b"UNKN", b"abc")])
                self.assertEqual(node.payload, payload)

    def test_extended_and_compressed(self):
        payload = struct.pack("<4sHI", b"XXXX", 4, 3) + struct.pack("<4sH", b"UNKN", 0) + b"abc"
        packed = struct.pack("<I", len(payload)) + zlib.compress(payload)
        node, = parse("newvegas", record(b"TEST", packed, 24, 0x40000))
        self.assertEqual(list(subrecords("new-vegas", node)), [(b"UNKN", b"abc")])
        with self.assertRaises(ValueError):
            list(subrecords("new-vegas", node, limit=1))

    def test_compiler_aliases_and_fail_closed(self):
        for game in ("skyrim", "skyrimle", "skyrimse", "skyrim-se", "skyrimae", "skyrim-ae", "skyrimvr", "skyrim-vr"):
            self.assertEqual(family(game), ("skyrim", ">", 1))
        for game in ("fallout4", "fallout4vr", "fallout4-vr"):
            self.assertEqual(papyrus_target(game), ("fallout4", "<", 2))
        for game in ("morrowind", "newvegas", "oblivion-remastered", "starfield", None):
            with self.assertRaises(ValueError):
                family(game)
