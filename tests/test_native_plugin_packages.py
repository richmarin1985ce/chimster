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

    def test_archive_compatibility_imports_are_same_module(self):
        for name in ["ba2_general","ba2_hash","ba2_split","ba2_texture","ba2_texture_writer","ba2_writer","classic_bsa","classic_bsa_hash","classic_bsa_writer","tes3_bsa","tes3_bsa_writer","archive_packaging","archive_reader","compatibility_archives"]:
            with self.subTest(module=name):
                legacy = importlib.import_module("chimster." + name)
                implementation = importlib.import_module("chimster.native_plugins.archives." + name)
                self.assertIs(legacy, implementation)

    def test_record_and_script_compatibility_imports_are_same_module(self):
        for group, names in {"records":["fnv_patch","fnv_records","record_editor","record_schema","gameplay_records","template_records","native_parser","tes3"],"scripts":["vmad","vmad_plugin","pex_decompile","papyrus_runtime","quest_scripts","papyrus_build"]}.items():
            for name in names:
                with self.subTest(group=group, module=name):
                    legacy = importlib.import_module("chimster." + name)
                    implementation = importlib.import_module("chimster.native_plugins." + group + "." + name)
                    self.assertIs(legacy, implementation)
