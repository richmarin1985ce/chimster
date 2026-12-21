import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

from chimster.asset_recipe import create, RECIPE_EXAMPLE
from chimster.headless_nif import available, stage, load_settings
from chimster.project import Project


class HeadlessNifTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.obj = self.root / "source.obj"
        create(RECIPE_EXAMPLE).export_obj(self.obj)
        self.target = self.root / "new.nif"

    def test_availability_and_reject_unsafe_options(self):
        self.assertFalse(available("oblivion"))
        with patch("chimster.modern_nif.bundled_helper", side_effect=ValueError("missing")):
            self.assertFalse(available("newvegas"))
        with patch("chimster.asset_forge.Session.export_nif") as exporter:
            for game, settings in [
                ("newvegas", {"helper": "/tmp/evil.exe"}),
                ("newvegas", {"scale": True}),
                ("newvegas", {"scale": float("nan")}),
                ("newvegas", {"materials": {"missing": {}}}),
                ("newvegas", {"materials": {"body": {"diffuse": "../bad.dds"}}}),
                ("newvegas", {"materials": {"body": {"cutout": "yes"}}}),
                ("newvegas", {"materials": {"body": {"normal": "textures/test.dds"}}}),
                ("skyrimse", {"box_collision": True}),
                ("morrowind", {"materials": {"body": {"diffuse": "textures/test.dds", "normal": "textures/test_n.dds"}}}),
            ]:
                with self.subTest(game=game, settings=settings), self.assertRaises(ValueError):
                    stage(self.obj, self.target, game, settings)
            exporter.assert_not_called()
        self.assertFalse(self.target.exists())
        duplicate = self.root / "duplicate.json"
        duplicate.write_text('{"scale":1,"scale":2}')
        with self.assertRaisesRegex(ValueError, "duplicate"):
            load_settings(duplicate)

    def test_geometry_with_unrepresentable_attributes_rejected(self):
        self.obj.write_text(self.obj.read_text() + "v 0 0 0 1 0 0\n")
        with self.assertRaisesRegex(ValueError, "unsupported attributes"):
            stage(self.obj, self.target, "newvegas")

    def test_no_overwrite_or_partial_output(self):
        self.target.write_bytes(b"original")
        with patch("chimster.asset_forge.Session.export_nif") as exporter:
            with self.assertRaisesRegex(ValueError, "new NIF"):
                stage(self.obj, self.target, "newvegas")
            exporter.assert_not_called()
        self.assertEqual(self.target.read_bytes(), b"original")
        self.target.unlink()
        def broken(path, *args, **kwargs):
            path.write_bytes(b"partial")
            return {"triangles": -1}
        with patch("chimster.asset_forge.Session.export_nif", side_effect=broken):
            with self.assertRaisesRegex(ValueError, "triangle count"):
                stage(self.obj, self.target, "newvegas")
        self.assertFalse(self.target.exists())

    def test_production_stage_and_explicit_approval(self):
        from chimster.mcp_production import Production
        project = Project.create(self.root / "project", "Synthetic", "newvegas")
        project.add("source", "mesh", self.obj, 0)
        recovery = Mock()
        def export(mesh, game, path, helper, materials, scale, collision):
            self.assertEqual((game, helper, scale, collision), ("newvegas", None, 1, False))
            path.write_bytes(b"synthetic NIF")
            return {"triangles": len(mesh.faces), "output": str(path)}
        with patch("chimster.modern_nif.export", side_effect=export):
            read_only = Production(project, recovery, False)
            preview = read_only.preview("mesh-native-nif", "source", "native", 1)
            self.assertIsNone(preview["proposal_token"])
            self.assertEqual(project.read()["revision"], 1)
            writer = Production(project, recovery, True)
            preview = writer.preview("mesh-native-nif", "source", "native", 1)
            self.assertFalse(preview["summary"]["retail_verified"])
            self.assertNotIn("output", preview["summary"]["report"])
            result = writer.apply(preview["proposal_token"])
            self.assertEqual(result["outputs"][0]["sha256"], preview["outputs"][0]["sha256"])
            self.assertEqual(project.object("source").read_bytes(), self.obj.read_bytes())
            self.assertEqual(project.object("native").read_bytes(), b"synthetic NIF")
            self.assertTrue(project.verify()["valid"])
            with self.assertRaises(ValueError):
                writer.apply(preview["proposal_token"])

    def test_modern_backend_options_and_preview_gate(self):
        from chimster.mcp_bridge import Bridge
        project = Project.create(self.root / "project", "Synthetic", "newvegas")
        project.add("source", "mesh", self.obj, 0)
        settings = self.root / "settings.json"
        settings.write_text(json.dumps({"scale": 10, "box_collision": True,
            "materials": {"body": {"diffuse": "textures/chimster/body.dds"}}}))
        project.add("settings", "other", settings, 1)
        with patch("chimster.modern_nif.bundled_helper", return_value=self.root / "trusted.exe"):
            b = Bridge(project, allow_create=True)
            self.addCleanup(b.jobs.close)
            self.addCleanup(b.production_jobs.close)
            readonly = Bridge(project)
            self.addCleanup(readonly.jobs.close)
            self.addCleanup(readonly.production_jobs.close)
            self.assertIn("mesh-native-nif", b.production_operations)
            def export(mesh, game, path, helper, materials, scale, collision):
                self.assertEqual((game, helper, scale, collision), ("newvegas", None, 10, True))
                self.assertEqual(materials["body"]["diffuse"], r"textures\chimster\body.dds")
                path.write_bytes(b"synthetic NIF fixture")
                return {"triangles": len(mesh.faces), "output": str(path)}
            with patch("chimster.modern_nif.export", side_effect=export):
                preview = readonly.production_preview("mesh-native-nif", id="source", aux_id="settings", output_id="native", revision=2)
                self.assertIsNone(preview["proposal_token"])
                preview = b.production_preview("mesh-native-nif", id="source", aux_id="settings", output_id="native", revision=2)
                self.assertFalse(preview["summary"]["retail_verified"])
                self.assertFalse(preview["summary"]["texture_references_verified"])
                self.assertNotIn("output", preview["summary"]["report"])
                self.assertEqual(project.read()["revision"], 2)
                result = b.production.apply(preview["proposal_token"])
                self.assertEqual(result["outputs"][0]["sha256"], preview["outputs"][0]["sha256"])
                self.assertEqual(project.object("source").read_bytes(), self.obj.read_bytes())
                with self.assertRaisesRegex(ValueError, "already exists"):
                    b.production_preview("mesh-native-nif", id="source", output_id="native", revision=3)
            self.assertTrue(project.verify()["valid"])

    @unittest.skipUnless(importlib.util.find_spec("pyffi"), "optional legacy runtime")
    def test_legacy_real_workflow_and_receipts(self):
        from chimster.mcp_bridge import Bridge
        from chimster.workflow_graph import Graph, run
        p = Project.create(self.root / "project", "Synthetic", "morrowind")
        recipe = self.root / "recipe.json"
        recipe.write_text(json.dumps(RECIPE_EXAMPLE))
        p.add("recipe", "other", recipe, 0)
        with self.subTest("actual isolated legacy workflow"):
            b = Bridge(p, allow_create=True)
            self.addCleanup(b.jobs.close)
            self.addCleanup(b.production_jobs.close)
            plan = {"schema": 1, "inputs": {"recipe": p.read()["artifacts"]["recipe"]["sha256"]},
                    "steps": [{"id": "geometry", "operation": "mesh-create", "input": "recipe", "output": "obj"},
                              {"id": "native", "operation": "mesh-native-nif", "input": "obj", "output": "nif"}]}
            plan_path = self.root / "plan.json"
            plan_path.write_text(json.dumps(plan))
            p.add("plan", "other", plan_path, 1)
            digest = p.read()["artifacts"]["plan"]["sha256"]
            graph = Graph(p, "plan", b.production_operations)
            self.assertEqual(graph.order, ["geometry", "native"])
            result = run(p, "plan", b.production_operations, digest)
            self.assertEqual(result["state"], "completed")
            self.assertTrue(p.object("nif").read_bytes().startswith(b"NetImmerse File Format"))
            self.assertTrue(p.verify()["valid"])
            self.assertEqual(run(p, "plan", b.production_operations, digest)["commits"], [])
