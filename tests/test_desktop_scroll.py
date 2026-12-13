import ast
from pathlib import Path
import tkinter as tk
from tkinter import ttk
import unittest
from chimster.desktop_scroll import bounded_size, content_size, editor_content, scroll_dialog


class DesktopScroll(unittest.TestCase):
    def test_screen_and_content_sizes(self):
        self.assertEqual(bounded_size(1180,760,1024,600),(992,504))
        self.assertEqual(content_size(1300,800,700,500),(1300,800))
        self.assertEqual(content_size(120,120,700,500),(700,500))

    def test_app_dialogs_use_scroll_container(self):
        for src in (Path(__file__).resolve().parents[1]/"chimster").glob("*.py"):
            if src.name=="desktop_scroll.py":continue
            tree=ast.parse(src.read_text(encoding="utf-8"))
            for n in ast.walk(tree):
                if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute):
                    self.assertFalse(n.func.attr=="Toplevel" and isinstance(n.func.value,ast.Name) and n.func.value.id=="tk",str(src))

    def test_real_small_window_has_reachable_actions(self):
        try:root=tk.Tk()
        except tk.TclError:self.skipTest("Tk display unavailable")
        try:
            root.geometry("500x300");body=editor_content(root)
            ttk.Label(body,text="wide",width=160).pack()
            for i in range(35):ttk.Label(body,text=str(i)).pack()
            last=ttk.Button(body,text="Bottom action");last.pack(anchor="e")
            root.update()
            scroll=body._chimster_scroll
            self.assertLess(scroll.canvas.xview()[1],1)
            self.assertLess(scroll.canvas.yview()[1],1)
            scroll.reveal(last);root.update()
            self.assertGreater(scroll.canvas.yview()[0],0)
            self.assertGreater(scroll.canvas.xview()[0],0)
            win,inner=scroll_dialog(root);ttk.Button(inner,text="Dialog action").pack()
            root.update()
            self.assertIsInstance(win,tk.Toplevel)
            self.assertLessEqual(win.winfo_width(),root.winfo_screenwidth())
            win.destroy()
        finally:root.destroy()
