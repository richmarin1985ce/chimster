import json
import unittest
from importlib.resources import files

from chimster.native_profiles import PROFILES, active_profiles, canonical_profile
from chimster.compatibility_policy import capabilities
from chimster.profile_registry import MANIFESTS, build_registry

class ProfileRegistryTests(unittest.TestCase):
    def manifest(self, name):
        return json.loads(next(p for p in files("chimster").joinpath("game_profiles").iterdir()
                               if p.name.endswith("-" + name + ".json")).read_text(encoding="utf-8"))

    def test_packaged_profiles_and_legacy_aliases(self):
        self.assertEqual(set(active_profiles()), {"morrowind", "oblivion", "fallout3", "new-vegas", "skyrim", "skyrim-se", "skyrim-vr", "fallout4", "fallout4-vr"})
        self.assertEqual(set(PROFILES), set(MANIFESTS))
        self.assertEqual(canonical_profile(" SkyrimAE "), "skyrim-se")
        self.assertEqual(canonical_profile("newvegas"), "new-vegas")
        self.assertFalse(any(capabilities("oblivionremastered").values()))
        self.assertFalse(capabilities("fallout4-vr")["runtime_identity"])
        self.assertTrue(capabilities("fallout4-vr")["archive_pair_packaging"])
        self.assertTrue(capabilities("newvegas")["typed_reference_schema"])
        self.assertFalse(capabilities("skyrim")["typed_reference_schema"])
        copy = capabilities("new-vegas")
        copy["retail_verified"] = True
        self.assertFalse(capabilities("new-vegas")["retail_verified"])

    def test_duplicate_names_and_aliases_fail_closed(self):
        a, b = self.manifest("new-vegas"), self.manifest("fallout3")
        b["aliases"] = ["newvegas"]
        with self.assertRaises(ValueError):
            build_registry([a, b])
        with self.assertRaises(ValueError):
            build_registry([a, a])

    def test_unknown_api_and_unsafe_claims_fail_closed(self):
        for key, value in (("api_version", 2), ("record_header", 32), ("schema_revision", "unknown")):
            m = self.manifest("new-vegas")
            m[key] = value
            with self.assertRaises(ValueError):
                build_registry([m])
        m = self.manifest("fallout4-vr")
        m["capabilities"]["runtime_identity"] = True
        with self.assertRaises(ValueError):
            build_registry([m])
        m = self.manifest("oblivion-remastered")
        m["capabilities"]["structural_read"] = True
        with self.assertRaises(ValueError):
            build_registry([m])
        with self.assertRaises(ValueError):
            build_registry([])
