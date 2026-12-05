import copy
import json
import tempfile
import time
import unittest
from pathlib import Path
from chimster.asset_recipe import create, RECIPE_EXAMPLE
from chimster.mcp_bridge import Bridge
from chimster.project import Project

class HeadlessAssetTests(unittest.TestCase):
    def test_geometry_and_bounds(self):
        session=create(RECIPE_EXAMPLE)
        self.assertEqual(session.report()["triangles"],12+64)
        self.assertEqual(session.report()["materials"],["body","trim"])
        self.assertEqual(tuple(map(tuple,session.report()["bounds"])),((-1,1),(-.5,.5),(0,2)))
        self.assertEqual(session.mesh.vertices,create(RECIPE_EXAMPLE).mesh.vertices)

    def test_invalid(self):
        for key,value in [("size",[0,1,1]),("center",[float("nan"),0,0]),("material","../bad"),("yaw",True),("shape","unknown"),("sides",9)]:
            spec=copy.deepcopy(RECIPE_EXAMPLE);spec["parts"][0][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):create(spec)

    def test_headless_atomic_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Project.create(Path(tmp)/"project","Fixture","newvegas")
            b=Bridge(p,allow_create=True,allow_edit=True)
            self.addCleanup(b.jobs.close)
            plan=b.creation.preview("recipe","other","recipe.json",json.dumps(RECIPE_EXAMPLE),0)
            b.creation.apply(plan["proposal_token"])
            readonly=Bridge(p)
            self.addCleanup(readonly.jobs.close)
            self.assertIsNone(readonly.production_preview("mesh-create",id="recipe",output_id="asset",revision=1)["proposal_token"])
            self.assertNotIn("production_apply",readonly.registry)
            job=b.production_start("mesh-create",id="recipe",output_id="asset",revision=1)
            deadline=time.monotonic()+20
            while b.production_jobs.status(job["job_id"])["state"] in ("queued","running") and time.monotonic()<deadline:time.sleep(.05)
            self.assertEqual(b.production_jobs.status(job["job_id"])["state"],"completed")
            preview=b.production_jobs.collect(job["job_id"])
            self.assertEqual(p.read()["revision"],1)
            after=b.production.apply(preview["proposal_token"])
            self.assertEqual(after["outputs"][0]["sha256"],preview["outputs"][0]["sha256"])
            self.assertTrue(p.verify()["valid"])
            b.creation.recover("undo",2)
            self.assertNotIn("asset",p.read()["artifacts"])
            from chimster.headless_workflows import catalog
            asset=catalog(b)["workflows"][0]
            self.assertIn("mesh-create",asset["operations"])
            self.assertNotIn("mesh-create",asset["unavailable_operations"])
            self.assertIn("production_apply",catalog(readonly)["workflows"][0]["unavailable_tools"])
