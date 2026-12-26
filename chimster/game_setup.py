"""Guided first-run game selection; never writes to a game installation."""
import os
import re
import json
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog

GAMES = {
    "newvegas": ("Fallout: New Vegas", "Fallout New Vegas", "FalloutNV.exe", "FalloutNV.esm"),
    "oblivion": ("Oblivion (classic)", "Oblivion", "Oblivion.exe", "Oblivion.esm"),
}

def valid_root(root, game):
    _, _, exe, master = GAMES[game]
    return (root / exe).is_file() and (root / "Data" / master).is_file()

def _steam_libraries(root):
    """Read Steam's modern and legacy libraryfolders.vdf path fields."""
    roots=[root]
    try:
        content=(root/"steamapps"/"libraryfolders.vdf").read_text(encoding="utf-8-sig",errors="replace")
    except OSError:return roots
    for key,value in re.findall(r'"([^"\\]*(?:\\.[^"\\]*)*)"\s*"([^"\\]*(?:\\.[^"\\]*)*)"',content):
        # Steam's VDF escapes Windows path separators as double backslashes.
        if key.casefold()=="path" or key.isdigit() and ("/" in value or "\\" in value):
            roots.append(Path(value.replace("\\\\","\\")))
    return roots

def _remembered(game, path=None):
    from .game_data_index import user_data
    settings=user_data()/"game-paths.json"
    try:values=json.loads(settings.read_text(encoding="utf-8"))
    except (OSError,ValueError):values={}
    if not isinstance(values,dict):values={}
    if path is not None:
        try:
            settings.parent.mkdir(parents=True,exist_ok=True)
            values[game]=str(path);settings.write_text(json.dumps(values,indent=2),encoding="utf-8")
        except OSError:pass
    value=values.get(game)
    return Path(value) if isinstance(value,str) else None

def discover(game):
    _, folder, _, _ = GAMES[game]
    candidates = []
    remembered=_remembered(game)
    if remembered is not None:candidates.append(remembered)
    steam_roots=[]
    for key in ("ProgramFiles(x86)", "ProgramFiles"):
        base = os.environ.get(key)
        if base:
            steam_roots.append(Path(base)/"Steam")
            candidates.append(Path(base)/"Bethesda Softworks"/folder)
    if os.name == "nt":
        import winreg
        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            for view in (winreg.KEY_WOW64_32KEY,winreg.KEY_WOW64_64KEY):
                try:
                    with winreg.OpenKey(hive,"SOFTWARE\\Valve\\Steam",0,winreg.KEY_READ|view) as key:
                        for name in ("SteamPath","InstallPath"):
                            try:steam_roots.append(Path(winreg.QueryValueEx(key,name)[0]))
                            except OSError:pass
                except OSError:pass
            for view in (winreg.KEY_WOW64_32KEY, winreg.KEY_WOW64_64KEY):
                try:
                    with winreg.OpenKey(hive, "SOFTWARE\\Bethesda Softworks\\" + folder, 0, winreg.KEY_READ | view) as key:
                        candidates.append(Path(winreg.QueryValueEx(key, "Installed Path")[0]))
                except OSError:
                    pass
    for steam in steam_roots:
        for library in _steam_libraries(steam):
            candidates.append(library/"steamapps"/"common"/folder)
    return next((p for p in candidates if valid_root(p, game)), None)

def mount_setup(parent, game, open_tool):
    panel = ttk.LabelFrame(parent, text="Start here — choose your game", padding=8)
    panel.pack(fill="x", pady=(0, 8))
    status = tk.StringVar()
    path = tk.StringVar()
    choice = tk.StringVar()
    names = {v[0]: k for k, v in GAMES.items()}
    row = ttk.Frame(panel)
    row.pack(fill="x")
    picker = ttk.Combobox(row, textvariable=choice, values=list(names), state="readonly", width=24)
    picker.pack(side="left")
    def scan():
        key = game.get()
        if key not in GAMES:
            choice.set("")
            path.set("")
            status.set("Use the top game selector for other supported games.")
            return
        choice.set(GAMES[key][0])
        found = discover(key)
        path.set(str(found) if found else "")
        status.set("Installation found. Create or open a project below." if found else "Not found in standard locations. Browse to the game folder.")
    def select(event=None):
        if choice.get() in names:
            game.set(names[choice.get()])
    def browse():
        key = game.get()
        if key not in GAMES:
            return
        folder = filedialog.askdirectory(title="Select folder containing the game executable")
        if folder:
            path.set(folder)
            if valid_root(Path(folder),key):_remembered(key,Path(folder))
            status.set("Installation found. Create or open a project below." if valid_root(Path(folder), key) else "Required executable or Data master missing.")
    picker.bind("<<ComboboxSelected>>", select)
    ttk.Button(row, text="Scan", command=scan).pack(side="left", padx=4)
    ttk.Button(row, text="Browse", command=browse).pack(side="left")
    ttk.Label(panel, textvariable=path, wraplength=650).pack(anchor="w")
    ttk.Label(panel, textvariable=status, wraplength=650).pack(anchor="w")
    ttk.Label(panel, text="Next: create/open a project, then choose a tool. Game files are not modified by setup.", wraplength=650).pack(anchor="w")
    def load_data():
        key = game.get()
        if key not in GAMES:
            return
        directory = Path(path.get()) / "Data" if path.get() else None
        from .data_browser import show_data
        show_data(parent, key, directory, open_tool)
    ttk.Button(row, text="Load game data / plugins", command=load_data).pack(side="left", padx=4)
    actions = ttk.Frame(panel)
    actions.pack(fill="x")
    for name in ("Native records", "Asset Forge", "Local wiki"):
        ttk.Button(actions, text=name, command=lambda n=name: open_tool(n)).pack(side="left", padx=(0,4))
    token = game.trace_add("write", lambda *_: scan())
    panel.bind("<Destroy>", lambda e: game.trace_remove("write", token) if e.widget is panel else None, add="+")
    scan()
