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

    def test_additional_native_format_imports_are_same_module(self):
        for group, names in {"records":["native_serialization","native_payload_edit","native_save","native_quest_fields","native_conditions","native_items"],"localization":["compatibility_strings","compatibility_localization"],"interface":["dialogue_views"],"nif":["modern_lod_codec","fo4_collision"],"materials":["world_lod_materials"],"vegetation":["speedtree","speedtree_mesh"],"worldspace":["native_render_records","fnv_portal_fields"],"audio":["formats"]}.items():
            for name in names:
                with self.subTest(group=group, module=name):
                    legacy = importlib.import_module("chimster." + name)
                    implementation = importlib.import_module("chimster.native_plugins." + group + "." + name)
                    self.assertIs(legacy, implementation)

    def test_native_navigation_worldspace_imports_are_same_module(self):
        for group, names in {"navigation":["fnv_navi","fnv_navi_generate","fnv_navi_ownership","fnv_navi_reference","fnv_navi_variants","fnv_navmesh","fnv_navmesh_finalize","fnv_navmesh_review","fnv_navmesh_stage"],"worldspace":["fnv_world","fnv_interior","world_draft_native","world_lod_native","world_map_native"]}.items():
            for name in names:
                with self.subTest(group=group, module=name):
                    legacy = importlib.import_module("chimster." + name)
                    implementation = importlib.import_module("chimster.native_plugins." + group + "." + name)
                    self.assertIs(legacy, implementation)
