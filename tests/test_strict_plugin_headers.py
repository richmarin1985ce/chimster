import struct
import tempfile
import unittest
from pathlib import Path
from chimster.core import inspect_plugin

def record(sig, data=b'', hs=24):
    return struct.pack('<4sI',sig,len(data))+bytes(hs-8)+data

class StrictPluginHeaders(unittest.TestCase):
    def scan(self, data, game='newvegas'):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'Test.esp'
            p.write_bytes(data)
            return inspect_plugin(p,game)

    def test_layouts(self):
        for game,magic,hs in [('morrowind',b'TES3',16),('oblivion',b'TES4',20),('newvegas',b'TES4',24),('starfield',b'TES4',24)]:
            with self.subTest(game=game):
                self.assertEqual(self.scan(record(magic,hs=hs),game)['record_counts'],{magic.decode():1})

    def test_duplicate_header(self):
        with self.assertRaises(ValueError):
            self.scan(record(b'TES4')*2)

    def test_invalid_signature(self):
        with self.assertRaises(ValueError):
            self.scan(record(b'TES4')+record(b'\x00ABC'))

    def test_dangling_extended_size(self):
        marker=struct.pack('<4sHI',b'XXXX',4,8)
        with self.assertRaises(ValueError):
            self.scan(record(b'TES4',marker))

    def test_extended_subrecord(self):
        marker=struct.pack('<4sHI',b'XXXX',4,8)
        sub=struct.pack('<4sH',b'UNKN',0)+b'12345678'
        self.assertEqual(self.scan(record(b'TES4',marker+sub))['record_counts'],{'TES4':1})

    def test_bundled_scanner_routes(self):
        from chimster.native_profiles import active_profiles, PROFILES
        from chimster.scanner_profiles import scanner_layout
        for game in active_profiles():
            with self.subTest(game=game):
                profile = PROFILES[game]
                magic = b'TES3' if profile.family == 'TES3' else b'TES4'
                self.assertEqual(scanner_layout(game), (magic.decode(), profile.record_header))
                self.assertEqual(self.scan(record(magic, hs=profile.record_header), game)['record_counts'], {magic.decode(): 1})
        for old, canonical in [('newvegas', 'new-vegas'), ('skyrimse', 'skyrim-se'), ('skyrimvr', 'skyrim-vr'), ('fallout4vr', 'fallout4-vr'), ('openmw', 'morrowind')]:
            self.assertEqual(scanner_layout(old), scanner_layout(canonical))

    def test_scanner_only_does_not_grant_authoring(self):
        from chimster.scanner_profiles import scanner_layout
        from chimster.compatibility_policy import require
        self.assertEqual(scanner_layout('starfield'), ('TES4', 24))
        self.assertEqual(scanner_layout('oblivionremastered'), ('TES4', 24))
        for game in ('starfield', 'oblivionremastered', 'unknown'):
            with self.assertRaises(ValueError):
                require(game, 'structural_read')
        with self.assertRaises(ValueError):
            scanner_layout('unknown')
