"""Read-only plugin selection; native editor opens one explicit target."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from .plugin_session import resolve, create_esp
from .native_profiles import canonical_profile

def show_data(parent, game, directory, open_tool):
    dialog = tk.Toplevel(parent)
    dialog.title("Game Data — Plugins")
    dialog.geometry("680x460")
    root = tk.StringVar(value=str(directory or ""))
    ttk.Label(dialog, text="Select plugins (Ctrl/Shift for multiple), then choose the active ESP.").pack(anchor="w")
    bar = ttk.Frame(dialog)
    bar.pack(fill="x")
    ttk.Entry(bar, textvariable=root).pack(side="left", fill="x", expand=True)
    grid = ttk.Treeview(dialog, columns=("type", "size"), show="tree headings", selectmode="extended")
    grid.heading("#0", text="Plugin")
    grid.heading("type", text="Type")
    grid.heading("size", text="Bytes")
    grid.pack(fill="both", expand=True)
    paths = {}
    def refresh():
        grid.delete(*grid.get_children())
        paths.clear()
        if not root.get():
            return
        try:
            for p in sorted(Path(root.get()).iterdir(), key=lambda p: (p.suffix.lower() != ".esm", p.name.casefold())):
                if p.is_file() and p.suffix.lower() in (".esm", ".esp", ".esl"):
                    item = grid.insert("", "end", text=p.name, values=(p.suffix.upper()[1:], p.stat().st_size))
                    paths[item] = p
        except OSError as exc:
            messagebox.showerror("Game Data", str(exc), parent=dialog)
    def browse():
        p = filedialog.askdirectory(parent=dialog, title="Select game Data folder")
        if p:
            root.set(p)
            refresh()
    active = tk.StringVar()
    ttk.Label(dialog, text="Active plugin (existing ESP)").pack(anchor="w")
    picker = ttk.Combobox(dialog, textvariable=active, state="readonly")
    picker.pack(fill="x")
    def selection_changed(event=None):
        names = [paths[i].name for i in grid.selection() if paths[i].suffix.lower()==".esp"]
        picker.configure(values=names)
        if active.get() not in names: active.set(names[-1] if names else "")
    grid.bind("<<TreeviewSelect>>", selection_changed)
    def load(new=False):
        if not grid.selection():
            return
        selected = [paths[i].name for i in grid.selection()]
        if not new and not active.get():
            messagebox.showerror("Game Data", "Select an ESP as active, or create a new ESP.", parent=dialog)
            return
        try:
            ordered = resolve(game, root.get(), selected)
            if new:
                target = filedialog.asksaveasfilename(parent=dialog, defaultextension=".esp", filetypes=[("Plugin","*.esp")])
                if not target: return
                p = create_esp(game, target, ordered)
            else:
                p = next(x for x in ordered if x.name == active.get())
            controller = open_tool("Native records")
            if not callable(controller):
                raise ValueError("Native record editor unavailable")
            if controller(p, master_directory=Path(root.get()), loaded_plugins=ordered):
                dialog.destroy()
        except (OSError, ValueError, KeyError, TypeError) as exc:
            messagebox.showerror("Game Data", str(exc), parent=dialog)
    ttk.Button(bar, text="Browse", command=browse).pack(side="left")
    ttk.Button(bar, text="Refresh", command=refresh).pack(side="left")
    ttk.Button(dialog, text="Load selected / edit active ESP", command=load).pack(anchor="e")
    ttk.Button(dialog, text="Create new active ESP", command=lambda: load(True)).pack(anchor="e")
    ttk.Label(dialog, text="Dependencies load automatically. Only the active ESP is editable.").pack(anchor="w")

    refresh()
