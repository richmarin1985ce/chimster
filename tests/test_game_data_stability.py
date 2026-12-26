import hashlib
import os
from pathlib import Path
import sqlite3
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from chimster.header_index import read_header,scan
from chimster.plugin_session import resolve,esp_bytes
from chimster.game_data_index import build_index, page, signatures, inspect_record, create_override, create_overrides, configured_workers
from chimster.native_parser import parse,subrecords
from chimster.record_graph import Slots
from chimster.native_editor import NativeSession
from chimster.master_header_evidence import attach
from chimster.game_setup import discover

def fixture(path,masters=(),*,form=0x123,flags=0,signature=b"MISC"):
    # Original minimal TES4 fixture; .esm header patched separately.
    payload=struct.pack("<4sH",b"EDID",8)+b"Fixture\0"
    rec=struct.pack("<4sIII",signature,len(payload),flags,form)+bytes(8)+payload
    group=struct.pack("<4sI4si",b"GRUP",24+len(rec),signature,0)+bytes(8)+rec
    data=bytearray(esp_bytes("new-vegas",path.with_suffix(".esp"),masters,count=2)+group)
    if path.suffix.lower()==".esm":struct.pack_into("<I",data,8,1)
    path.write_bytes(data)
    return path

class GameDataStability(unittest.TestCase):
    def test_headers_cache_and_override_without_master_writes(self):
        with TemporaryDirectory() as d:
            root=Path(d);base=fixture(root/"FalloutNV.esm")
            dlc=fixture(root/"DLC.esm",[base],form=0x01000123)
            before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in (base,dlc)}
            with patch.object(Path,"read_bytes",side_effect=AssertionError("must not eagerly read file")):
                ordered=resolve("newvegas",root,[dlc.name])
                self.assertEqual(ordered,(base,dlc))
                db,hit=build_index("newvegas",ordered,database=root/"index.sqlite",workers=2)
                self.assertFalse(hit)
                self.assertTrue(build_index("newvegas",ordered,database=db)[1])
            self.assertEqual(signatures(db),[("MISC",2)])
            total,rows=page(db,"MISC",limit=1,offset=1)
            self.assertEqual(total,2)
            row=rows[0]
            self.assertEqual((row["origin"],row["local"]),("dlc.esm",0x123))
            self.assertEqual(inspect_record("new-vegas",db,row)["fields"][0]["preview"],"Fixture")
            dest=create_override("new-vegas",db,row,root/"Patch.esp")
            self.assertEqual(read_header("new-vegas",dest)[0],("FalloutNV.esm","DLC.esm"))
            _,entries=scan("new-vegas",dest)
            self.assertEqual(entries[0][0].origin,"dlc.esm")
            session=NativeSession("new-vegas",dest.read_bytes(),Slots(dest.name,[base.name,dlc.name]))
            attached,report=attach(session,root)
            self.assertTrue(report["complete_dependency_chain"])
            self.assertIn(entries[0][0],attached.types)
            for p,digest in before.items():self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),digest)
            _,all_rows=page(db,"MISC")
            merged=create_overrides("new-vegas",db,all_rows,root/"Combined.esp")
            self.assertEqual(read_header("new-vegas",merged)[0],("FalloutNV.esm","DLC.esm"))
            _,merged_rows=scan("new-vegas",merged)
            self.assertEqual({key.origin for key,_ in merged_rows},{"falloutnv.esm","dlc.esm"})
            with self.assertRaisesRegex(ValueError,"one source version"):
                create_overrides("new-vegas",db,[all_rows[0],all_rows[0]],root/"Invalid.esp")
            self.assertFalse((root/"Invalid.esp").exists())
            with self.assertRaises(FileExistsError):create_override("new-vegas",db,row,dest)
            dlc.write_bytes(dlc.read_bytes()+b"bad")
            with self.assertRaisesRegex(ValueError,"changed"):inspect_record("new-vegas",db,row)
    def test_global_dependency_order_and_bad_header(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            base=fixture(root/"FalloutNV.esm")
            a=fixture(root/"A.esm",[base],form=0x01000123)
            b=fixture(root/"B.esm",[base],form=0x01000234)
            plug=fixture(root/"Patch.esp",[base,b],form=0x02000123)
            os.utime(a,(100,100));os.utime(b,(200,200))
            self.assertEqual(resolve("new-vegas",root,[plug.name,a.name]),(base,a,b,plug))
            b.write_bytes(b"BAD")
            with self.assertRaisesRegex(ValueError,"Invalid plugin header"):resolve("new-vegas",root,[plug.name])
    def test_reader_setting_persisted(self):
        with TemporaryDirectory() as d,patch.dict(os.environ,{"LOCALAPPDATA":d}):
            self.assertEqual(configured_workers(3),3)
            self.assertEqual(configured_workers(),3)
            with self.assertRaises(ValueError):configured_workers(0)
    def test_nondefault_steam_library(self):
        with TemporaryDirectory() as d:
            root=Path(d);pf=root/"PF";steam=pf/"Steam";(steam/"steamapps").mkdir(parents=True)
            library=root/"Other drive";game=library/"steamapps"/"common"/"Fallout New Vegas"
            (game/"Data").mkdir(parents=True)
            (game/"FalloutNV.exe").touch();(game/"Data"/"FalloutNV.esm").touch()
            (steam/"steamapps"/"libraryfolders.vdf").write_text('"libraryfolders"\n{\n"1"\n{\n"path" "'+str(library)+'"\n}\n}')
            with patch.dict(os.environ,{"ProgramFiles":str(pf),"LOCALAPPDATA":str(root/"state")},clear=True):
                self.assertEqual(discover("newvegas"),game)
