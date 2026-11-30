import json
from pathlib import Path
import tempfile
import unittest
from chimster.video_reference import select_source,read_reference,configured_command

class VideoSourceTests(unittest.TestCase):
    def test_route(self):
        self.assertEqual(select_source("WALK.MOV"),"lingbot-map-v1")
        self.assertEqual(select_source("building.png"),"existing")
        with self.assertRaises(ValueError):
            configured_command({})
    def test_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            m={"backend":"lingbot-map-v1","status":"reconstructed","geometry_kind":"reconstruction_reference_not_game_ready","assets":["scene.glb"]}
            (root/"scene.glb").touch()
            (root/"workkit-reconstruction.json").write_text(json.dumps(m))
            self.assertEqual(read_reference(root),[root/"scene.glb"])
            m["assets"]=["../outside.glb"]
            (root/"workkit-reconstruction.json").write_text(json.dumps(m))
            with self.assertRaises(ValueError):read_reference(root)
