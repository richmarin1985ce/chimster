import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from chimster.material_synthesis import MAP_NAMES, MapSettings, synthesize
from chimster.mcp_bridge import Bridge
from chimster.project import Project
from chimster.workflow_graph import Graph, run


class MaterialSynthesisTests(unittest.TestCase):
    def test_flat_and_authored_metallicity(self):
        image = Image.new("RGB", (3, 5), (128, 128, 128))
        maps = synthesize(image, MapSettings(metallic=.25, tileable=True))
        self.assertEqual(set(maps), set(MAP_NAMES))
        self.assertTrue(all(m.size == image.size for m in maps.values()))
        self.assertEqual(set(maps["normal"].getdata()), {(128, 128, 255)})
        self.assertEqual(set(maps["metallic"].getdata()), {64})
        self.assertEqual(set(maps["occlusion"].getdata()), {255})
        self.assertEqual(set(maps["light_candidate"].getdata()), {0})

    def test_deterministic_gradient_and_options(self):
        image = Image.new("RGB", (8, 8))
        image.putdata([(0, 0, y * 36) for y in range(8) for x in range(8)])
        a = synthesize(image)
        b = synthesize(image)
        self.assertEqual([a[k].tobytes() for k in MAP_NAMES],
                         [b[k].tobytes() for k in MAP_NAMES])
        c = synthesize(image, MapSettings(invert_height=True))
        self.assertNotEqual(a["normal"].tobytes(), c["normal"].tobytes())
        self.assertGreater(a["normal"].getpixel((3, 3))[1], 128)
        for settings in [MapSettings(radius=0), MapSettings(strength=float("nan")),
                         MapSettings(metallic=2), MapSettings(tileable=1)]:
            with self.assertRaises(ValueError):
                synthesize(image, settings)
        with self.assertRaises(ValueError):
            synthesize(Image.new("RGB", (1025, 2)))

    def test_graph_atomic_outputs_and_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = Project.create(root/"project", "Synthetic", "newvegas")
            source = root/"diffuse.png"
            Image.new("RGB", (8, 8), (240, 240, 240)).save(source)
            p.add("diffuse", "texture", source, 0)
            settings = root/"settings.json"
            settings.write_text(json.dumps({"metallic": .5}))
            p.add("settings", "other", settings, 1)
            b = Bridge(p, allow_create=True, allow_edit=True)
            self.addCleanup(b.jobs.close)
            self.addCleanup(b.production_jobs.close)
            self.assertIn("texture-synthesize", b.production_operations)
            inputs = {k: p.read()["artifacts"][k]["sha256"] for k in ("diffuse", "settings")}
            spec = {"schema": 1, "inputs": inputs, "steps": [
                {"id": "maps", "operation": "texture-synthesize", "input": "diffuse",
                 "aux_id": "settings", "output": "pbr"}]}
            plan = root/"plan.json"
            plan.write_text(json.dumps(spec))
            m = p.add("plan", "other", plan, 2)
            digest = m["artifacts"]["plan"]["sha256"]
            r = Bridge(p)
            self.addCleanup(r.jobs.close)
            self.addCleanup(r.production_jobs.close)
            preview = r.workflow_preview("plan", digest, 3)
            self.assertIsNone(preview["proposal_token"])
            self.assertEqual(p.read()["revision"], 3)
            result = run(p, "plan", b.production_operations, digest)
            self.assertEqual(result["state"], "completed")
            self.assertEqual(p.read()["revision"], 4)
            for name in MAP_NAMES:
                self.assertIn("pbr."+name, p.read()["artifacts"])
            with Image.open(p.object("pbr.metallic")) as im:
                self.assertEqual(im.getpixel((0,0)), 128)
            self.assertTrue(p.verify()["valid"])
            self.assertEqual(run(p, "plan", b.production_operations, digest)["commits"], [])
            bad = json.loads(json.dumps(spec))
            bad["steps"][0]["aux_id"] = "diffuse"
            with self.assertRaises(ValueError):
                Graph(p, "badplan", b.production_operations, candidate=bad)
