"""A bounded desktop workbench: pinned views plus one reusable tool."""
import logging

PINNED = ("Project", "3D viewport")
EDITOR_GROUPS = {
    "Project": ("Project", "Core management", "Game compatibility", "Record projects", "Action planner"),
    "Records": ("Native records", "Record editor", "Plugin inspector", "Load order"),
    "World": ("Worldspace browser", "3D viewport", "Terrain editor", "Interior editor", "Navmesh editor", "Worldspace validator", "Landscape budget"),
    "Narrative": ("Quest editor", "Native Quest Studio", "Dialogue views", "Script editor", "Books & notes", "Localization"),
    "Assets": ("Asset Forge", "Texture Forge", "Font Forge", "Voice containers"),
    "Gameplay": ("Minigame editor",),
    "Tools": ("Tool registry", "Installed tools", "OpenMW bridge", "All development tools"),
    "Help": ("Local wiki",),
}


class Workspace:
    """Mount editors only on first use; hide rather than destroy on navigation."""

    def __init__(self, notebook, frame_factory, show_error, content_factory=lambda frame:frame):
        self.notebook = notebook
        self.frame_factory = frame_factory
        self.show_error = show_error
        self.content_factory = content_factory
        self.factories = {}
        self.frames = {}
        self.results = {}
        self.failures = {}
        self.attached = set()
        self.secondary = None

    def register(self, name, factory):
        if name in self.factories:
            raise ValueError(f"Duplicate workspace editor: {name}")
        self.factories[name] = factory

    def _frame(self, name):
        if name not in self.frames:
            self.frames[name] = self.frame_factory(name)
        return self.frames[name]

    def _attach(self, name):
        # Notebook.add restores a previously hidden tab without recreating it.
        self.notebook.add(self._frame(name), text=name)
        self.attached.add(name)

    def start(self):
        for name in PINNED:
            self._attach(name)
        self.open(PINNED[0])
        self.notebook.bind("<<NotebookTabChanged>>", self.on_selected, add="+")

    @property
    def mounted_names(self):
        return tuple(self.results)

    @property
    def visible_names(self):
        return tuple(self.notebook.tab(tab, "text") for tab in self.notebook.tabs()
                     if self.notebook.tab(tab, "state") != "hidden")

    def controller(self, name):
        return self.results.get(name)

    def ensure(self, name):
        if name not in self.factories:
            raise KeyError(name)
        if name not in self.results:
            frame = self._frame(name)
            # Cache even None (normal for editor mounts) and failures.
            self.results[name] = None
            try:
                self.results[name] = self.factories[name](self.content_factory(frame))
            except Exception as exc:
                self.failures[name] = str(exc)
                logging.getLogger(__name__).exception("Editor failed: %s", name)
                self.show_error(frame, name, exc)
        return self.results[name]

    def open(self, name):
        if name not in self.factories:
            raise KeyError(name)
        result = self.ensure(name)
        if name not in self.attached or name not in self.visible_names:
            self._attach(name)
        self.notebook.select(self.frames[name])
        if name not in PINNED:
            previous = self.secondary
            self.secondary = name
            if previous and previous != name:
                self.notebook.hide(self.frames[previous])
        return result

    def deactivate_tool(self):
        if self.secondary:
            self.notebook.select(self.frames[PINNED[0]])
            self.notebook.hide(self.frames[self.secondary])
            self.secondary = None

    def on_selected(self, _event=None):
        selected = self.notebook.select()
        for name, frame in self.frames.items():
            if str(frame) == str(selected):
                self.ensure(name)
                break
