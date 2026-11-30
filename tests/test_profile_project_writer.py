import json
import unittest
from importlib.resources import files
from unittest.mock import patch
from chimster.profile_project_writer import project_writer
from chimster.profile_registry import MANIFESTS, build_registry

class ProfileProjectWriterTests(unittest.TestCase):
    def test_explicit_native_writer_only(self):
        for game in MANIFESTS:
            if game == "new-vegas":
                self.assertEqual(project_writer(game).suffix, ".esp")
            else:
                with self.subTest(game=game), self.assertRaises(ValueError):
                    project_writer(game)
        self.assertIs(project_writer("newvegas"), project_writer("new-vegas"))
        with self.assertRaises(ValueError):
            project_writer("newvegas").operation("unknown")

    def test_existing_backends_and_arguments(self):
        writer = project_writer("newvegas")
        args = ({}, "Test.esp", [], object())
        with patch("chimster.record_project.export") as export:
            writer.operation("records")(*args, script_draft=True)
            export.assert_called_once_with(*args)
        with patch("chimster.fnv_quest.export") as export:
            writer.operation("quest")(*args, script_draft=True)
            export.assert_called_once_with(*args, script_draft=True)

    def test_invalid_writer_registration(self):
        root = files("chimster").joinpath("game_profiles")
        for name, key in (("03-fallout3.json", "fnv-formid-v1"),
                          ("04-new-vegas.json", "arbitrary-module")):
            data = json.loads(root.joinpath(name).read_text(encoding="utf-8"))
            data["project_writer"] = key
            with self.assertRaises(ValueError):
                build_registry([data])
