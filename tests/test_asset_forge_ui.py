"""Display-backed Asset Forge acceptance; required in the dedicated CI step."""
import os
import tkinter as tk
from tkinter import ttk
from unittest import TestCase
from unittest.mock import patch
from chimster.asset_ui import mount


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


class AssetForgeUITests(TestCase):
    def setUp(self):
        try:
            self.root=tk.Tk()
        except tk.TclError:
            if os.environ.get("CHIMSTER_REQUIRE_GUI")=="1":
                raise
            self.skipTest("Tk display unavailable")
        self.addCleanup(self.root.destroy)
        self.errors=[]
        self.root.report_callback_exception=lambda kind,value,tb:self.errors.append(str(value))
        self.root.geometry("640x480")
        self.root.tk.call("tk","scaling",1.4)
        self.game=tk.StringVar(self.root,value="newvegas")
        self.parent=ttk.Frame(self.root)
        self.parent.pack(fill="both",expand=True)
        self.editor=mount(self.parent,self.game)
        self.root.update()

    def show(self,name):
        self.editor["group"].set(name)
        self.editor["show_group"]()
        self.root.update()
        return self.editor["pages"][name]

    def test_all_buttons_accessible_at_small_size(self):
        labels=[]
        for name in self.editor["pages"]:
            page=self.show(name)
            self.assertTrue(page.vertical.winfo_viewable())
            self.assertTrue(page.horizontal.winfo_viewable())
            self.assertGreater(page.canvas.winfo_height(),40)
            self.assertGreater(page.canvas.winfo_width(),40)
            for widget in descendants(page.content):
                if not isinstance(widget,(ttk.Button,ttk.Checkbutton)):
                    continue
                page.reveal(widget)
                self.root.update_idletasks()
                self.assertTrue(widget.winfo_viewable(),widget.cget("text"))
                y=widget.winfo_rooty()-page.canvas.winfo_rooty()
                self.assertGreaterEqual(y,-1,widget.cget("text"))
                self.assertLessEqual(y+widget.winfo_height(),page.canvas.winfo_height()+2,widget.cget("text"))
                labels.append(widget.cget("text"))
        expected={"Generate from description","Generate preview","Import OBJ","Import NIF","Save new asset",
                  "Export NIF","Export GLB","Font Forge text asset","Move","Split edge","Delete faces",
                  "Planar UV","Edit/review boxes","Original outfit / weapon","Attach concept","Rest / pose",
                  "Save record proposal JSON","Armor / clothing (ARMO)","Container (CONT)"}
        self.assertTrue(expected<=set(labels),expected-set(labels))
        self.assertEqual(len(labels),len(set(labels)))
        self.assertFalse(self.errors,self.errors)

    def test_prompt_checkbox_actual_button_and_profile_switch(self):
        page=self.show("Create from text")
        def by_text(label):
            return next(w for w in descendants(page.content) if isinstance(w,(ttk.Button,ttk.Checkbutton)) and w.cget("text")==label)
        by_text("Weapon (WEAP)").invoke()
        by_text("Container (CONT)").invoke()
        self.assertFalse(self.editor["categories"]["WEAP"].get())
        self.assertTrue(self.editor["categories"]["CONT"].get())
        self.editor["prompt"].insert("1.0","A rusted metal crate with corner trim")
        with patch("chimster.asset_ui.messagebox.showerror") as error:
            by_text("Generate from description").invoke()
            self.root.update()
            error.assert_not_called()
        session=self.editor["session"]()
        self.assertEqual(session.prompt_plan["record_signature"],"CONT")
        self.assertEqual(session.prompt_plan["kind"],"crate")
        self.assertGreater(len(self.editor["canvas"].find_all()),3)
        self.game.set("skyrimse")
        self.root.update()
        self.assertEqual(self.editor["target"].get(),"skyrimse")
        self.assertFalse(self.editor["categories"])
        self.game.set("newvegas")
        self.root.update()
        self.assertIn("CONT",self.editor["categories"])
        self.assertFalse(self.errors,self.errors)

    def test_calipy_draft_handoff_keeps_mesh_and_requires_confirmation(self):
        page=self.show("Create from text")
        generate=next(w for w in descendants(page.content) if isinstance(w,ttk.Button)
                      and w.cget("text")=="Generate from description")
        self.assertTrue(self.editor["prepare_prompt"]("newvegas","bronze helmet"))
        generate.invoke()
        self.root.update()
        session=self.editor["session"]()
        self.assertIsNotNone(session)
        with patch("chimster.asset_ui.messagebox.askyesno",return_value=False):
            self.assertFalse(self.editor["prepare_prompt"]("oblivion","stone door"))
        self.assertEqual(self.editor["target"].get(),"newvegas")
        self.assertEqual(self.editor["prompt"].get("1.0","end-1c"),"bronze helmet")
        with patch("chimster.asset_ui.messagebox.askyesno",return_value=True):
            self.assertTrue(self.editor["prepare_prompt"]("oblivion","stone door"))
        self.assertIs(self.editor["session"](),session)
        self.assertEqual(self.editor["target"].get(),"oblivion")
        self.assertEqual(self.editor["group"].get(),"Create from text")
        self.assertEqual(self.editor["archetype"].get(),"Automatic")
        self.assertFalse(any(v.get() for v in self.editor["categories"].values()))
        self.assertFalse(self.errors,self.errors)
