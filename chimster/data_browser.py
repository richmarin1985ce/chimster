"""Read-only plugin selection; native editor opens one explicit target."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from .native_parser import parse, subrecords
from .native_profiles import canonical_profile

def show_data(parent, game, directory, open_tool):
    dialog = tk.Toplevel(parent)
    dialog.title("Game Data — Plugins")
    dialog.geometry("680x460")
    root = tk.StringVar(value=str(directory or ""))
    ttk.Label(dialog, text="Choose a Data folder, then select a plugin to inspect or stage edits.").pack(anchor="w")
    bar = ttk.Frame(dialog)
    bar.pack(fill="x")
    ttk.Entry(bar, textvariable=root).pack(side="left", fill="x", expand=True)
    grid = ttk.Treeview(dialog, columns=("type", "size"), show="tree headings", selectmode="browse")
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
    def load():
        if not grid.selection():
            return
        p = paths[grid.selection()[0]]
        try:
            controller = open_tool("Native records")
            if not callable(controller):
                raise ValueError("Native record editor unavailable")
            if controller(p):
                dialog.destroy()
        except (OSError, ValueError, KeyError, TypeError) as exc:
            messagebox.showerror("Game Data", str(exc), parent=dialog)
    ttk.Button(bar, text="Browse", command=browse).pack(side="left")
    ttk.Button(bar, text="Refresh", command=refresh).pack(side="left")
    ttk.Button(dialog, text="Open selected plugin", command=load).pack(anchor="e")
    ttk.Label(dialog, text="Original files are not overwritten. Multi-plugin editing is not yet supported.").pack(anchor="w")
    grid.bind("<Double-1>", lambda e: load())
    refresh()
