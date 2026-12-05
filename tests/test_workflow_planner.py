import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from chimster.workflow_planner import propose,request_local
from chimster.workflow_graph import Graph,plan_bytes
from chimster.project import Project
from chimster.asset_recipe import RECIPE_EXAMPLE

class PlannerTests(unittest.TestCase):
    def test_local_model_proposes_reviewable_pinned_graph(self):
        with tempfile.TemporaryDirectory() as d:
            p=Project.create(Path(d)/"project","Fixture","newvegas")
            source=Path(d)/"recipe.json";source.write_text(json.dumps(RECIPE_EXAMPLE))
            m=p.add("recipe","other",source,0)
            steps=[{"id":"make","operation":"mesh-create","input":"recipe","output":"mesh"},
                   {"id":"preview","operation":"mesh-preview","input":"mesh","output":"preview"}]
            with patch("chimster.workflow_planner.request_local",return_value={"steps":steps,"gaps":["Native export not available"]}) as local:
                q=propose(p,"plan",{"mesh-create","mesh-preview"},"local:latest","Create a preview",["recipe"])
            self.assertEqual(q["plan"]["inputs"],{"recipe":m["artifacts"]["recipe"]["sha256"]})
            self.assertEqual(q["preview"]["next"],"make")
            self.assertTrue(q["requires_review"]);self.assertFalse(q["executed"])
            self.assertEqual(p.read()["revision"],1)
            self.assertNotIn("mesh",p.read()["artifacts"])
            # Metadata only, not the artifact contents.
            prompt=json.loads(local.call_args.args[2]["messages"][1]["content"])
            self.assertEqual(set(prompt["selected_inputs"]["recipe"]),{"kind","filename","sha256"})
            f=Path(d)/"plan.json";f.write_bytes(plan_bytes(q["plan"]))
            p.add("plan","other",f,1)
            self.assertEqual(Graph(p,"plan",{"mesh-create","mesh-preview"}).plan_sha,q["plan_sha256"])

    def test_rejects_unknown_actions_and_invented_sources(self):
        with tempfile.TemporaryDirectory() as d:
            p=Project.create(Path(d)/"project","Fixture","newvegas")
            f=Path(d)/"source.json";f.write_text("{}")
            p.add("source","other",f,0)
            for step in ({"id":"bad","operation":"shell","input":"source","output":"asset"},
                         {"id":"bad","operation":"mesh-create","input":"invented","output":"asset"}):
                with patch("chimster.workflow_planner.request_local",return_value={"steps":[step],"gaps":[]}):
                    with self.assertRaises(ValueError):propose(p,"plan",{"mesh-create"},"local:latest","Brief",["source"])
            self.assertEqual(p.read()["revision"],1)
    def test_rejects_cloud_model_and_bad_port(self):
        for model,port in (("cloud",11434),("remote/model",11434),("local",0)):
            with self.assertRaises(ValueError):request_local(model,port,{})
