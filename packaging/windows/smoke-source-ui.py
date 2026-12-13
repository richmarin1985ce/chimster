"""Exercise the installed source preview (not the separately licensed frozen native bundle)."""
import pathlib
import sys
import tkinter as tk
from tkinter import ttk

import chimster
import glcontext
import moderngl
import panda3d.core
import PIL
import tkinterdnd2
from chimster import ui

app = pathlib.Path(sys.executable).resolve().parents[2]
assert pathlib.Path(chimster.__file__).resolve().is_relative_to(app), chimster.__file__
original_mainloop = tk.Misc.mainloop
checked = False
errors = []

def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)

def check_mainloop(window, *args, **kwargs):
    global checked
    window.report_callback_exception = lambda kind, value, tb: errors.append(str(value))
    def verify():
        global checked
        try:
            window.update_idletasks()
            assert window.winfo_viewable(), "Desktop window not visible"
            notebook = next(w for w in descendants(window) if isinstance(w, ttk.Notebook))
            names = {notebook.tab(tab, 'text') for tab in notebook.tabs()}
            required = {'Project', 'Core management', 'Worldspace browser', '3D viewport', 'Local wiki'}
            assert required <= names, names
            assert hasattr(window, 'drop_target_register'), "Drag-and-drop backend unavailable"
            for tab in notebook.tabs():
                notebook.select(tab)
                window.update_idletasks()
            checked = True
        except Exception as exc:
            errors.append(str(exc))
        finally:
            window.destroy()
    window.after(250, verify)
    return original_mainloop(window, *args, **kwargs)

tk.Misc.mainloop = check_mainloop
try:
    ui.launch(smoke_test=False)
finally:
    tk.Misc.mainloop = original_mainloop
assert checked and not errors, errors
print("Installed source preview desktop, tabs, drag-and-drop and rendering imports passed")
print("Native Nifly frozen helper is not distributed or tested by this source installer")
