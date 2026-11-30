import importlib
import unittest

class NativePluginPackagesTests(unittest.TestCase):
    def test_nif_compatibility_imports_are_same_module(self):
        for name in ["modern_nif","nif_export","asset_nif_import","compatibility_nif","fnv_lod_nif","oblivion_lod_nif","nif_profile_specs","profile_nif","collision_materials"]:
            with self.subTest(module=name):
                legacy = importlib.import_module("chimster." + name)
                implementation = importlib.import_module("chimster.native_plugins.nif." + name)
                self.assertIs(legacy, implementation)
                self.assertTrue(implementation.__name__.startswith("chimster.native_plugins.nif."))
