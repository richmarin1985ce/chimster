import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from chimster.asset_prompt import (interpret, interpret_local, generate, rig_manifest,
                                   attachment, DETAILS, KINDS, validate_plan)
from chimster.asset_project import save, load
from chimster.flora import cross
from chimster.lod import validate_mesh


class PromptAssets(unittest.TestCase):
    def test_all_categories_and_determinism(self):
        for kind in KINDS:
            with self.subTest(kind=kind):
                p=interpret("ornate "+kind,"newvegas","Standard")
                a=generate(p);b=generate(p)
                self.assertEqual(a.mesh,b.mesh)
                self.assertEqual(validate_mesh(a.mesh)["triangles"],len(a.mesh.faces))

    def test_blade_geometry_has_detail_and_real_components(self):
        counts=[]
        for level in DETAILS:
            s=generate(interpret("ornate bronze sword with wrapped grip","skyrimse",level))
            counts.append(len(s.mesh.faces))
            # Guard spans across the blade, not along a detached vertical axis.
            guard={i for tri,mat in s.mesh.faces if mat=="guard_trim" for i in tri}
            self.assertLess(min(s.mesh.vertices[i][0] for i in guard),-.06)
            self.assertGreater(max(s.mesh.vertices[i][0] for i in guard),.06)
            self.assertTrue({"bronze_blade","leather_grip","guard_trim","pommel_trim","grip_wrap"}<=set(s.groups()))
            for tri,_ in s.mesh.faces:
                a,b,c=[s.mesh.vertices[i] for i in tri]
                self.assertGreater(sum(n*n for n in cross(tuple(y-x for x,y in zip(a,b)),tuple(y-x for x,y in zip(a,c)))),1e-24)
        self.assertEqual(counts,sorted(set(counts)))
        self.assertGreater(counts[2],4000)
        self.assertLess(counts[-1],24000)

    def test_equipment_role_and_target(self):
        sword=attachment(interpret("heavy greatsword","new-vegas"))
        self.assertEqual(sword["record_signature"],"WEAP")
        self.assertEqual(sword["weapon_grip"],"two_handed")
        self.assertEqual(sword["native_profile"]["helper_target"],"newvegas")
        shield=attachment(interpret("wooden shield","skyrim-se"))
        self.assertEqual(shield["record_signature"],"ARMO")
        self.assertEqual(shield["attachment_role"],"left_arm_shield")
        self.assertEqual(shield["native_profile"]["stream_version"],100)
        self.assertFalse(shield["native_attachment_verified"])
        self.assertEqual(attachment(interpret("tree","morrowind"))["attachment_role"],"world_static")
        self.assertFalse(attachment(interpret("sword","oblivion"))["native_export_supported"])

    def test_bounds_and_model_validation(self):
        for text in ("", "dragon", "sword and shield","x"*4001):
            with self.assertRaises(ValueError):interpret(text,"newvegas")
        with self.assertRaises(ValueError):interpret("sword","starfield")
        with patch("chimster.workflow_planner.request_local",return_value={"kind":"sword","style":"curved","material":"steel"}) as call:
            p=interpret_local("a curved sabre","newvegas","High","local-model")
            self.assertEqual(p["style"],"curved")
            self.assertEqual(call.call_args.args[0],"local-model")
        with patch("chimster.workflow_planner.request_local",return_value={"kind":"run_command","style":"plain","material":"steel"}):
            with self.assertRaises(ValueError):interpret_local("sword","newvegas","High","local-model")
        p=interpret("sword","newvegas")
        with self.assertRaises(ValueError):validate_plan({**p,"seed":True})

    def test_project_roundtrip_and_rig_staleness(self):
        original=generate(interpret("ornate sword","fallout3"))
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"sword.casset"
            save(original,path);restored=load(path)
            self.assertEqual(restored.prompt_plan,original.prompt_plan)
            self.assertFalse(rig_manifest(restored)["geometry_changed"])
            restored.transform(2)
            self.assertTrue(rig_manifest(restored)["geometry_changed"])
            second=Path(tmp)/"edited.casset";save(restored,second)
            self.assertTrue(rig_manifest(load(second))["geometry_changed"])
            restored.undo()
            self.assertFalse(rig_manifest(restored)["geometry_changed"])
            bad=json.loads(path.read_text());bad["prompt_plan"]["kind"]="unsupported"
            path.write_text(json.dumps(bad))
            with self.assertRaises(ValueError):load(path)


class RecordIntentTests(unittest.TestCase):
    def test_profile_checkbox_constraints(self):
        from chimster.native_plugins.records.asset_types import choices
        self.assertEqual(len(choices("newvegas")),10)
        self.assertFalse(choices("skyrimse"))
        for signature,(_,kind,_) in choices("newvegas").items():
            with self.subTest(signature=signature):
                plan=interpret("A detailed original asset","newvegas",kind=kind,signature=signature)
                self.assertEqual(attachment(plan)["record_signature"],signature)
                self.assertGreater(len(generate(plan).mesh.faces),0)
        with self.assertRaises(ValueError):
            interpret("helmet","newvegas",kind="helmet",signature="WEAP")
        with self.assertRaises(ValueError):
            interpret("crate","skyrimse",signature="CONT")
        with self.assertRaises(ValueError):
            validate_plan({**interpret("crate","newvegas"),"record_signature":"NPC_"})
        self.assertEqual(interpret("metal crate with wooden trim","newvegas",signature="CONT")["material"],"metal")
        with patch("chimster.workflow_planner.request_local",return_value={"kind":"sword","style":"plain","material":"steel"}):
            with self.assertRaises(ValueError):
                interpret_local("crate","newvegas","High","local-model",signature="CONT")

    def test_prompt_rig_concept_and_metadata_round_trip(self):
        from PIL import Image
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            image=root/"concept.png";Image.new("RGB",(16,16),(4,8,12)).save(image)
            asset=generate(interpret("heavy armored outfit","newvegas",kind="outfit",signature="ARMO"))
            asset.attach_concept(image)
            p=root/"outfit.casset";save(asset,p);loaded=load(p)
            self.assertEqual(json.loads(p.read_text())["schema"],4)
            self.assertEqual(loaded.concept,asset.concept)
            self.assertEqual(loaded.rig.data(),asset.rig.data())
            self.assertEqual(loaded.mesh.colors,asset.mesh.colors)
            self.assertEqual(loaded.prompt_plan,asset.prompt_plan)
            self.assertFalse(rig_manifest(loaded)["native_export_supported"])
            self.assertFalse(rig_manifest(loaded)["geometry_changed"])
            with self.assertRaises(ValueError):loaded.export_nif(root/"unsafe.nif","newvegas",1)
            self.assertFalse((root/"unsafe.nif").exists())
            loaded.export_glb(root/"portable.glb")
            self.assertTrue((root/"portable.glb").is_file())

    def test_local_model_discovery_uses_loopback(self):
        from chimster.asset_prompt import local_models
        with patch("http.client.HTTPConnection") as connect:
            conn=connect.return_value
            response=conn.getresponse.return_value
            response.status=200
            response.read.return_value=json.dumps({"models":[{"name":"gemma:2b"},{"name":"my-cloud:latest"},
                {"name":"fake/remote"},{"model":"qwen:3b"},{"name":"qwen:3b"},{}]}).encode()
            self.assertEqual(local_models(),("gemma:2b","qwen:3b"))
            connect.assert_called_once_with("127.0.0.1",11434,timeout=3)
            conn.request.assert_called_once_with("GET","/api/tags")
            conn.close.assert_called_once()
