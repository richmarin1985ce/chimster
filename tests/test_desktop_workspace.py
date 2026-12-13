"""Regression tests for lazy editor creation and stateful navigation."""
import ast
from pathlib import Path
import unittest

from chimster.desktop_workspace import EDITOR_GROUPS, PINNED, Workspace


class FakeNotebook:
    def __init__(self):
        self.items = {}
        self.selection = ""
        self.handler = None

    def add(self, frame, *, text):
        self.items[str(frame)] = {"text": text, "state": "normal"}

    def select(self, frame=None):
        if frame is None:
            return self.selection
        self.selection = str(frame)

    def hide(self, frame):
        self.items[str(frame)]["state"] = "hidden"

    def tabs(self):
        return tuple(self.items)

    def tab(self, frame, key):
        return self.items[str(frame)][key]

    def bind(self, event, handler, add):
        self.handler = handler


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.notebook = FakeNotebook()
        self.created = []
        self.mounted = []
        self.errors = []
        def frame(name):
            self.created.append(name)
            return name
        self.work = Workspace(self.notebook, frame, lambda *args: self.errors.append(args))
        for name in (*PINNED, "Quest editor", "Script editor", "Local wiki"):
            def mount(frame, name=name):
                self.mounted.append(name)
                return {"draft": ""}
            self.work.register(name, mount)
        self.work.start()

    def test_only_project_mounts_at_startup(self):
        self.assertEqual(self.created, list(PINNED))
        self.assertEqual(self.mounted, ["Project"])
        self.assertEqual(self.work.visible_names, PINNED)
        self.notebook.select("3D viewport")
        self.notebook.handler()
        self.assertEqual(self.mounted, list(PINNED))

    def test_one_secondary_and_retained_draft(self):
        quest = self.work.open("Quest editor")
        quest["draft"] = "unsaved"
        self.work.open("Script editor")
        self.assertEqual(self.work.visible_names, (*PINNED, "Script editor"))
        self.assertIs(self.work.open("Quest editor"), quest)
        self.assertEqual(quest["draft"], "unsaved")
        self.work.deactivate_tool()
        self.assertEqual(self.work.visible_names, PINNED)
        self.assertEqual(self.notebook.select(), "Project")
        self.assertIs(self.work.open("Quest editor"), quest)
        self.assertEqual(self.mounted.count("Quest editor"), 1)

    def test_ensure_does_not_change_selected_tab(self):
        self.work.open("Quest editor")
        script = self.work.ensure("Script editor")
        self.assertEqual(self.notebook.select(), "Quest editor")
        self.assertNotIn("Script editor", self.work.visible_names)
        self.assertIs(self.work.open("Script editor"), script)

    def test_failure_is_isolated_and_cached(self):
        def broken(frame):
            raise RuntimeError("missing dependency")
        self.work.register("Broken", broken)
        with self.assertLogs("chimster.desktop_workspace", "ERROR"):
            self.assertIsNone(self.work.open("Broken"))
        self.assertEqual(self.work.failures, {"Broken": "missing dependency"})
        self.work.open("Broken")
        self.assertEqual(len(self.errors), 1)
        self.assertIsNotNone(self.work.open("Quest editor"))

    def test_menu_matches_editor_registry(self):
        source = Path(__file__).resolve().parents[1] / "chimster" / "ui.py"
        tree = ast.parse(source.read_text(encoding="utf-8"))
        names = [node.args[0].value for node in ast.walk(tree)
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                 and isinstance(node.func.value, ast.Name)
                 and node.func.value.id == "workspace" and node.func.attr == "register"]
        menu = [name for group in EDITOR_GROUPS.values() for name in group]
        self.assertCountEqual(names, menu)
        self.assertEqual(len(names), len(set(names)))
