import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from chimster.calipy_intelligence import Context, EmbeddedModel, PreferenceStore, TaskSession, validate


class CalipyIntelligenceTests(unittest.TestCase):
    def setUp(self):
        self.ctx = Context("newvegas", "Project", ("Asset Forge", "Project", "Record editor"))
        self.session = TaskSession(EmbeddedModel(enabled=False))

    def test_offline_draft_requires_approval_and_bound_context(self):
        p = self.session.propose("draft asset: bronze helmet", self.ctx)
        self.assertEqual((p.action, p.description), ("draft_asset", "bronze helmet"))
        dispatch = Mock()
        dispatch.assert_not_called()
        with self.assertRaises(ValueError):
            self.session.approve(p, Context("oblivion", "Project", self.ctx.tools), dispatch)
        dispatch.assert_not_called()
        p = self.session.propose('draft asset: bronze helmet', self.ctx)
        self.session.approve(p, self.ctx, dispatch)
        dispatch.assert_called_once_with(p)
        with self.assertRaises(ValueError):
            self.session.approve(p, self.ctx, dispatch)

    def test_closed_action_catalog(self):
        valid = dict(action="open_tool", tool="Asset Forge", description="", message="Open")
        self.assertEqual(validate(valid, self.ctx, "test").tool, "Asset Forge")
        for changes in ({"action":"shell"}, {"tool":"cmd.exe"}, {"description":"unexpected"},
                        {"message":None}, {"file":"game.esp"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate({**valid, **changes}, self.ctx, "test")

    def test_model_response_is_inert_and_has_game_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            gguf = Path(tmp) / "model.gguf"
            gguf.touch()
            engine = Mock()
            engine.create_chat_completion.return_value = {
                "choices":[{"message":{"content":
                    '{"action":"draft_asset","tool":"Asset Forge","description":"steel helmet","message":"Draft"}'}}]}
            factory = Mock(return_value=engine)
            session = TaskSession(EmbeddedModel(gguf, factory))
            session.remember("newvegas", "Rusty metal")
            session.remember("oblivion", "Separate preference")
            p = session.propose("make a helmet", self.ctx)
            self.assertEqual(p.source, "local GGUF")
            payload = engine.create_chat_completion.call_args.kwargs["messages"][1]["content"]
            self.assertIn("Rusty metal", payload)
            self.assertIn("newvegas", payload)
            self.assertNotIn("Separate preference", payload)
            self.assertEqual(factory.call_count, 1)
            session.propose("again", self.ctx)
            self.assertEqual(factory.call_count, 1)

    def test_preferences_persistent_bounded_and_game_scoped(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "memory.sqlite"
            session = TaskSession(EmbeddedModel(enabled=False), PreferenceStore(path))
            for i in range(14):
                session.remember("newvegas", f"preference {i}")
            session.remember("oblivion", "another game")
            store = PreferenceStore(path)
            self.assertEqual(store.load("newvegas"), [f"preference {i}" for i in range(2,14)])
            self.assertEqual(store.load("oblivion"), ["another game"])
            session.clear("newvegas")
            self.assertEqual(store.load("newvegas"), [])
            self.assertEqual(store.load("oblivion"), ["another game"])

    def test_replacing_proposal_prevents_replay(self):
        p = self.session.propose("open Project", self.ctx)
        self.session.propose("open Record editor", self.ctx)
        with self.assertRaises(ValueError):
            self.session.approve(p, self.ctx, Mock())

    def test_no_installed_model_does_not_try_factory(self):
        factory = Mock()
        with tempfile.TemporaryDirectory() as tmp:
            session = TaskSession(EmbeddedModel(Path(tmp)/"missing.gguf", factory))
            p = session.propose("explain something", self.ctx)
            self.assertEqual(p.source, "offline commands")
            self.assertEqual(p.action, "answer")
            factory.assert_not_called()
