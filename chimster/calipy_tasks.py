"""Non-modal task review for both Calipy presentation modes."""
import tkinter as tk
from pathlib import Path
import sqlite3
from tkinter import ttk, filedialog, messagebox
from queue import Queue, Empty
from threading import Thread
from .calipy_intelligence import Context, EmbeddedModel, TaskSession, PreferenceStore


class TaskDialog:
    def __init__(self, root, workspace, game, tool_names):
        self.root, self.workspace, self.game = root, workspace, game
        self.tool_names = tuple(tool_names)
        self.session = TaskSession(store=PreferenceStore(Path.home() / '.chimster' / 'calipy-preferences.sqlite3'))
        self.window = None
        self.busy = False
        self.proposal = None

    def context(self):
        notebook = self.workspace.notebook
        tab = notebook.select()
        return Context(self.game.get(), notebook.tab(tab, "text") if tab else "", self.tool_names)

    def open(self, initial=""):
        if self.window is None:
            self.build()
        self.window.deiconify()
        self.window.lift()
        if initial and not self.busy:
            self.entry.delete("1.0", "end")
            self.entry.insert("1.0", initial)
        self.entry.focus_set()

    def build(self):
        win = self.window = tk.Toplevel(self.root)
        win.title("Calipy — local task assistant")
        win.geometry("640x480")
        win.protocol("WM_DELETE_WINDOW", win.withdraw)
        panel = ttk.Frame(win, padding=8)
        panel.pack(fill="both", expand=True)
        self.model_status = tk.StringVar(master=win)
        ttk.Label(panel, textvariable=self.model_status, wraplength=580).pack(fill="x")
        self.model_button = ttk.Button(panel, text="Select installed GGUF", command=self.pick_model)
        self.model_button.pack(anchor="w")
        self.offline_button = ttk.Button(panel, text="Use offline commands", command=self.use_offline)
        self.offline_button.pack(anchor="w")
        self.test_button = ttk.Button(panel, text="Test local model", command=self.test_model)
        self.test_button.pack(anchor="w")
        self.refresh_model()
        log_frame = ttk.Frame(panel)
        log_frame.pack(fill="both", expand=True, pady=5)
        self.log = tk.Text(log_frame, height=9, wrap="word", state="disabled")
        scroll = ttk.Scrollbar(log_frame, command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True)
        self.entry = tk.Text(panel, height=3, wrap="word", undo=True)
        self.entry.pack(fill="x")
        bar = ttk.Frame(panel)
        bar.pack(fill="x", pady=4)
        self.plan_button = ttk.Button(bar, text="Plan task", command=self.plan)
        self.plan_button.pack(side="left")
        self.apply_button = ttk.Button(bar, text="Approve / open draft", command=self.apply, state="disabled")
        self.apply_button.pack(side="left", padx=4)
        self.remember_button = ttk.Button(bar, text="Remember as preference", command=self.remember)
        self.remember_button.pack(side="left")
        self.clear_button = ttk.Button(panel, text="Clear this game's saved preferences and session", command=self.clear)
        self.clear_button.pack(anchor="w")
        ttk.Label(panel, text="Only reviewed navigation and asset drafts are enabled. No native file writes.",
                  wraplength=580).pack(fill="x")

    def refresh_model(self):
        model = self.session.model
        self.model_status.set("GGUF selected: " + model.path.name + " (not loaded yet)"
                              if model.available() else
                              "Bundled GGUF unavailable — offline commands only. No download or network call.")

    def use_offline(self):
        self.session.model = EmbeddedModel(enabled=False)
        self.session.pending = self.proposal = None
        self.apply_button.configure(state="disabled")
        self.refresh_model()

    def test_model(self):
        if not self.session.model.available():
            self.append("Select an installed GGUF before testing.")
            return
        self.plan("Reply with a brief confirmation as an answer, without any operation.", test=True)

    def append(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def pick_model(self):
        path = filedialog.askopenfilename(parent=self.window, filetypes=[("Local GGUF model", "*.gguf")])
        if path:
            candidate = EmbeddedModel(path)
            if not candidate.available():
                messagebox.showerror("Calipy", "Choose an existing GGUF file", parent=self.window)
                return
            self.session.model = candidate
            self.session.pending = self.proposal = None
            self.apply_button.configure(state="disabled")
            self.refresh_model()

    def remember(self):
        try:
            self.session.remember(self.game.get(), self.entry.get("1.0", "end-1c"))
            self.append("Preference saved locally for this game.")
        except (ValueError, OSError, sqlite3.Error) as exc:
            self.append(str(exc))

    def clear(self):
        try:
            self.session.clear(self.game.get())
        except (OSError, sqlite3.Error) as exc:
            self.append(str(exc))
            return
        self.proposal = None
        self.apply_button.configure(state="disabled")
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def plan(self, request=None, test=False):
        if self.busy:
            return
        request = self.entry.get("1.0", "end-1c") if request is None else request
        context = self.context()
        self.proposal = None
        self.busy = True
        for button in (self.plan_button, self.apply_button, self.model_button,
                       self.remember_button, self.clear_button, self.offline_button, self.test_button):
            button.configure(state="disabled")
        self.append("You: " + request)
        result = Queue(maxsize=1)
        def work():
            try:
                result.put((self.session.propose(request, context), None))
            except Exception as exc:
                result.put((None, str(exc)))
        def poll():
            try:
                proposal, error = result.get_nowait()
            except Empty:
                self.root.after(100, poll)
                return
            self.busy = False
            for button in (self.plan_button, self.model_button, self.remember_button, self.clear_button, self.offline_button, self.test_button):
                button.configure(state="normal")
            if error:
                self.append("Local planner failed: " + error + ". Manual tools remain available.")
                return
            if test:
                self.session.pending = None
                self.append("Local inference returned a validated proposal. No action was enabled.")
                self.model_status.set("Local inference responded: " + self.session.model.path.name)
                return
            self.proposal = proposal
            self.append("Calipy [" + proposal.source + " / " + context.game + "]: " + proposal.message)
            if proposal.description:
                self.append("Draft: " + proposal.description)
            if proposal.action != "answer":
                self.apply_button.configure(state="normal")
        Thread(target=work, daemon=True).start()
        self.root.after(100, poll)

    def apply(self):
        try:
            self.session.approve(self.proposal, self.context(), self.dispatch)
        except (ValueError, RuntimeError) as exc:
            self.append(str(exc))
        finally:
            self.proposal = None
            self.apply_button.configure(state="disabled")

    def dispatch(self, proposal):
        controller = self.workspace.open(proposal.tool)
        if proposal.tool in self.workspace.failures:
            raise RuntimeError('Selected editor failed to mount')
        if proposal.action == "draft_asset":
            if not isinstance(controller, dict) or "prepare_prompt" not in controller:
                raise RuntimeError("Asset Forge did not mount")
            if not controller["prepare_prompt"](proposal.context.game, proposal.description):
                self.append("Draft cancelled; existing asset retained.")
                return
            self.append("Description opened in Asset Forge. Review the game and record type, then Generate.")
        else:
            self.append("Opened " + proposal.tool)
        self.window.withdraw()
