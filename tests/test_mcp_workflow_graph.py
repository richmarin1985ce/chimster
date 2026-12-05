import copy
import json
from pathlib import Path
import tempfile
import unittest
from chimster.asset_recipe import RECIPE_EXAMPLE
from chimster.mcp_bridge import Bridge
from chimster.project import Project
from chimster.workflow_graph import Graph,run

class GraphTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.p=Project.create(self.root/"project","Fixture","newvegas")
        self.b=Bridge(self.p,allow_create=True)
        self.addCleanup(self.b.jobs.close);self.addCleanup(self.b.production_jobs.close)
        recipe=self.add("recipe", RECIPE_EXAMPLE)
        self.plan={"schema":1,"inputs":{"recipe":recipe},"steps":[
            {"id":"render","operation":"mesh-preview","input":"simplified","output":"image"},
            {"id":"make","operation":"mesh-create","input":"recipe","output":"mesh"},
            {"id":"simplify","operation":"mesh-lod","input":"mesh","output":"simplified"}]}
    def add(self,key,data,replace=False):
        f=self.root/(key+".json");f.write_text(json.dumps(data))
        m=self.p.add(key,"other",f,self.p.read()["revision"],replace)
        return m["artifacts"][key]["sha256"]
    def graph(self):
        return Graph(self.p,"plan",self.b.production_operations)
    def test_restart_and_no_duplicate_production(self):
        digest=self.add("plan",self.plan)
        state=self.graph().status();self.assertEqual(state["next"],"make")
        result=run(self.p,"plan",self.b.production_operations,digest,1)
        self.assertEqual(result["next"],"simplify")
        self.assertEqual(self.p.read()["revision"],3) # output and receipt share one revision
        self.assertIn("workflow.plan.make",self.p.read()["artifacts"])
        result=run(self.p,"plan",self.b.production_operations,digest)
        self.assertEqual([s["step_id"] for s in result["commits"]],["simplify","render"])
        self.assertEqual(result["state"],"completed")
        self.assertTrue(self.p.verify()["valid"])
        self.assertEqual(run(self.p,"plan",self.b.production_operations,digest)["commits"],[])
    def test_mcp_read_only_and_atomic_receipt(self):
        digest=self.add("plan",self.plan)
        r=Bridge(self.p)
        self.addCleanup(r.jobs.close);self.addCleanup(r.production_jobs.close)
        status=r.workflow_status("plan")
        q=r.workflow_preview("plan",digest,status["revision"])
        self.assertIsNone(q["proposal_token"])
        self.assertNotIn("production_apply",r.registry)
        self.assertEqual(self.p.read()["revision"],2)
        q=self.b.workflow_preview("plan",digest,2)
        result=self.b.production.apply(q["proposal_token"])
        self.assertEqual({a["id"] for a in result["outputs"]},{"mesh","workflow.plan.make"})
        self.assertEqual(self.graph().status()["next"],"simplify")
        # Existing output without the matching receipt cannot be quietly reused.
        self.p.remove("workflow.plan.make",3)
        self.assertEqual(self.graph().status()["steps"][0]["state"],"blocked")
    def test_changed_inputs_and_stale_preview(self):
        digest=self.add("plan",self.plan)
        q=self.b.workflow_preview("plan",digest,2)
        self.add("recipe",{"schema":1,"parts":[]},replace=True)
        with self.assertRaises(ValueError):self.b.production.apply(q["proposal_token"])
        state=self.graph().status()
        self.assertEqual(state["state"],"blocked")
        with self.assertRaises(ValueError):run(self.p,"plan",self.b.production_operations,"0"*64)
    def test_cycle_missing_input_and_kind_mismatch(self):
        for change in ("cycle","input","kind","collision"):
            s=copy.deepcopy(self.plan)
            if change=="cycle":s["steps"][1]["depends_on"]=["render"]
            elif change=="input":s["steps"][1]["input"]="missing"
            elif change=="kind":s["steps"][2]["input"]="recipe"
            else:s["steps"][2]["output"]="MESH"
            self.add("plan",s,replace=change!="cycle")
            with self.subTest(change=change),self.assertRaises(ValueError):self.graph()
    def test_unavailable_adapter(self):
        self.add("plan",self.plan)
        status=Graph(self.p,"plan",{"mesh-lod","mesh-preview"}).status()
        self.assertEqual(status["state"],"blocked")
        self.assertEqual(status["steps"][0]["reason"],"production adapter unavailable")

    def test_independent_stage_and_corrupt_receipt(self):
        spec=copy.deepcopy(self.plan)
        spec["steps"].append({"id":"independent","operation":"mesh-create","input":"recipe","output":"othermesh"})
        digest=self.add("plan",spec)
        # The user may choose a ready stage other than the default.
        q=self.b.workflow_preview("plan",digest,2,"make")
        self.b.production.apply(q["proposal_token"])
        # The receipt is intentionally tampered via the public project API.
        self.add("workflow.plan.make",{"schema":1},replace=True)
        state=self.graph().status()
        by_id={r["id"]:r for r in state["steps"]}
        self.assertEqual(by_id["make"]["state"],"blocked")
        self.assertEqual(by_id["simplify"]["state"],"blocked")
        self.assertEqual(state["next"],"independent")
        result=run(self.p,"plan",self.b.production_operations,digest)
        self.assertEqual([r["step_id"] for r in result["commits"]],["independent"])
        self.assertEqual(result["state"],"blocked")
    def test_cli_requires_pinned_plan_and_explicit_execute(self):
        import subprocess,sys
        digest=self.add("plan",self.plan)
        cmd=[sys.executable,"-m","chimster","workflow"]
        r=subprocess.run(cmd+["status",str(self.p.root),"plan"],capture_output=True,text=True,check=True)
        self.assertEqual(json.loads(r.stdout)["next"],"make")
        r=subprocess.run(cmd+["run",str(self.p.root),"plan","--plan-sha",digest],capture_output=True)
        self.assertNotEqual(r.returncode,0)
        self.assertEqual(self.p.read()["revision"],2)
        r=subprocess.run(cmd+["run",str(self.p.root),"plan","--plan-sha",digest,"--execute","--max-steps","1"],capture_output=True,text=True,check=True)
        self.assertEqual(json.loads(r.stdout)["next"],"simplify")

    def test_validation_gate_blocks_dependents_but_saves_report(self):
        bad={"schema":1,"id":"Fixture","start":"A","nodes":[{"id":"A","text":"End"},{"id":"B","text":"Unreachable"}]}
        digest=self.add("quest",bad)
        spec=copy.deepcopy(self.plan)
        spec["inputs"]["quest"]=digest
        spec["steps"].append({"id":"validate","operation":"validate-quest","input":"quest","output":"quest-report"})
        spec["steps"][0]["depends_on"]=["validate"]
        plan_hash=self.add("plan",spec)
        result=run(self.p,"plan",self.b.production_operations,plan_hash)
        by_id={r["id"]:r for r in result["steps"]}
        self.assertEqual(by_id["validate"]["reason"],"validation gate failed")
        self.assertEqual(by_id["render"]["reason"],"dependency blocked")
        self.assertEqual(by_id["simplify"]["state"],"completed")
        self.assertFalse(json.loads(self.p.object("quest-report").read_text())["passed"])
        self.assertNotIn("image",self.p.read()["artifacts"])
        self.assertEqual(run(self.p,"plan",self.b.production_operations,plan_hash)["commits"],[])

    def test_native_build_to_world_validation(self):
        records={"schema":1,"records":[{"type":"GLOB","id":"One","fields":{"kind":"f","value":1}}]}
        f=self.root/"records.json";f.write_text(json.dumps(records))
        m=self.p.add("records","records",f,1)
        spec={"schema":1,"inputs":{"records":m["artifacts"]["records"]["sha256"]},
              "steps":[{"id":"check","operation":"validate-world","input":"plugin","output":"report"},
                       {"id":"build","operation":"native-build","input":"records","output":"plugin"}]}
        plan_hash=self.add("plan",spec)
        result=run(self.p,"plan",self.b.production_operations,plan_hash)
        self.assertEqual(result["state"],"completed")
        self.assertIn("plugin.ids",self.p.read()["artifacts"])
        self.assertTrue(json.loads(self.p.object("report").read_text())["passed"])
