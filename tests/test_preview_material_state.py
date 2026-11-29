import unittest
from dataclasses import replace
from chimster.gpu_viewport import Material

class PreviewMaterialStateTests(unittest.TestCase):
    def test_legacy_defaults(self):
        m = Material().validate()
        self.assertEqual((m.two_sided,m.alpha_blend,m.depth_test,m.depth_write),
                         (True,False,True,True))

    def test_independent_states(self):
        m = Material(cutout=.5,alpha_blend=True,two_sided=False,
                     depth_test=True,depth_write=False)
        self.assertIs(m.validate(),m)

    def test_invalid_states(self):
        for field in ("two_sided","alpha_blend","depth_test","depth_write"):
            for value in (0,1,None,"false"):
                with self.subTest(field=field,value=value):
                    with self.assertRaises(ValueError):
                        replace(Material(),**{field:value}).validate()

    def test_manifest_states(self):
        import json,tempfile
        from pathlib import Path
        from chimster.gpu_viewport import load_materials
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/"materials.json"
            p.write_text(json.dumps({"glass":{"alpha_blend":True,"depth_write":False,"two_sided":False}}))
            m=load_materials(p)["glass"]
            self.assertTrue(m.alpha_blend)
            self.assertFalse(m.depth_write)
            self.assertFalse(m.two_sided)

    def test_fallback_rejects_unsupported_states_before_gpu_access(self):
        from chimster.gpu_viewport import Renderer
        renderer=Renderer.__new__(Renderer)
        for material in (Material(alpha_blend=True),Material(depth_test=False),Material(depth_write=False)):
            with self.assertRaisesRegex(ValueError,"require the Panda3D viewport"):
                renderer.render(None,None,32,32,{"test":material})

    def test_invalid_normal_orientation(self):
        for value in (0,1,None,"false"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                Material(directx=value).validate()

    def test_duplicate_manifest_keys(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from chimster.gpu_viewport import load_materials
        with TemporaryDirectory() as directory:
            p=Path(directory)/"materials.json"
            for value in ('{"glass":{},"glass":{}}','{"glass":{"depth_write":true,"depth_write":false}}'):
                p.write_text(value,encoding="utf-8")
                with self.assertRaisesRegex(ValueError,"duplicate material manifest key"):
                    load_materials(p)
