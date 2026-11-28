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
