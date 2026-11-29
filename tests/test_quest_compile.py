import unittest,struct
from pathlib import Path
from tempfile import TemporaryDirectory
from chimster.fnv_quest import export
from chimster.quest_compile import checked,attach
from chimster.fnv_records import scan,HEADER,subs
from chimster.fnv_patch import sub
class CompileTests(unittest.TestCase):
    def test_attach(self):
        spec={"schema":1,"id":"Quest","title":"Quest","stages":[{"index":0,"log":"Start","actions":[{"op":"stage","index":10}]},{"index":10,"log":"Done","complete":True}]}
        with TemporaryDirectory() as d:
            p=Path(d)/"Quest.esp";a=Path(d)/"donor";b=Path(d)/"out";a.mkdir();b.mkdir()
            with self.assertRaises(ValueError):export(spec,p)
            self.assertEqual(export(spec,p,script_draft=True)["uncompiled_scripts"],1)
            raw=p.read_bytes();r=scan(p)["records"][0];i=r["offset"];_,n,*_=HEADER.unpack_from(raw,i);parts=list(subs(raw[i+24:i+24+n]))
            # Synthetic opaque bytes test transport only, not valid GECK bytecode.
            code=b"fixture";source=b"SetStage Quest 10\n"
            h=struct.pack("<4xIIIHH",0,len(code),0,0,1)
            pos=next(k for k,(tag,v) in enumerate(parts) if tag==b"SCHR")
            parts[pos:pos+3]=[(b"SCHR",h),(b"SCDA",code),(b"SCTX",source)]
            body=b"".join(sub(k,v) for k,v in parts);header=raw[i:i+24];delta=len(body)-n
            g=i-24;group=raw[g:g+24]
            donor=raw[:g]+group[:4]+struct.pack("<I",struct.unpack_from("<I",group,4)[0]+delta)+group[8:]+header[:4]+struct.pack("<I",len(body))+header[8:]+body+raw[i+24+n:]
            q=a/p.name;q.write_bytes(donor)
            self.assertEqual(attach(p,q,b/p.name)["attached_scripts"],1)
            self.assertEqual(p.read_bytes(),raw)
            with self.assertRaises(ValueError):checked([(b"SCHR",h),(b"SCDA",code),(b"SCTX",b"wrong")],source)

    def test_native_script_selector_guards(self):
        from chimster.quest_script_stage import slots,attach_bytes
        from chimster.native_transactions import revision
        def record(body):
            return struct.pack("<4sIIIII",b"QUST",len(body),0,1,0,0)+body
        raw=record(sub(b"SCHR",bytes(20))+sub(b"SCDA",b"")+sub(b"SCTX",b"")+sub(b"SCTX",b""))
        for path in ([],[-1],[True],[1],[0,0],[0]):
            with self.subTest(path=path),self.assertRaises(ValueError):
                slots("new-vegas",raw,path)
        for name in ("../Quest.esp","..\\\\Quest.esp","C:Quest.esp","Quest.txt",""):
            with self.subTest(name=name),self.assertRaisesRegex(ValueError,"invalid plugin name"):
                attach_bytes("new-vegas",raw,revision(raw),plugin=name,donor=b"")

    def test_compiled_collection_rejects_duplicate_fields(self):
        code=b"fixture";source=b"SetStage Quest 10"
        header=struct.pack("<4xIIIHH",0,len(code),0,0,1)
        valid=[(b"SCHR",header),(b"SCDA",code),(b"SCTX",source)]
        self.assertEqual(checked(valid,source),valid)
        for field in valid:
            with self.subTest(field=field[0]),self.assertRaisesRegex(ValueError,"unexpected compiled script field"):
                checked(valid+[field],source)
