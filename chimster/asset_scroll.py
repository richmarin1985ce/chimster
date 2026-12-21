"""Independently scrollable Asset Forge tool pages; viewport wheel remains zoom."""
import tkinter as tk
from tkinter import ttk


class ToolPage(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, highlightthickness=0, width=300, height=200,
                                takefocus=False)
        self.vertical = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.horizontal = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=self.vertical.set, xscrollcommand=self.horizontal.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.vertical.grid(row=0, column=1, sticky="ns")
        self.horizontal.grid(row=1, column=0, sticky="ew")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.content = ttk.Frame(self.canvas, padding=8)
        self.item = self.canvas.create_window((0, 0), window=self.content, anchor="nw")
        self.content.bind("<Configure>", self._layout, add="+")
        self.canvas.bind("<Configure>", self._layout, add="+")
        self.track(self.canvas)
        self.track(self.content)

    def _layout(self, event=None):
        width = max(self.canvas.winfo_width(), self.content.winfo_reqwidth())
        self.canvas.itemconfigure(self.item, width=width)
        self.canvas.configure(scrollregion=self.canvas.bbox(self.item))

    def _wheel(self, event):
        # The multiline description has its own scroll bar and normal text navigation.
        if isinstance(event.widget, tk.Text):
            return None
        num = getattr(event, "num", None)
        delta = getattr(event, "delta", 0)
        direction = -1 if num == 4 or delta > 0 else 1 if num == 5 or delta < 0 else 0
        if direction:
            if event.state & 1:
                self.canvas.xview_scroll(direction * 3, "units")
            else:
                self.canvas.yview_scroll(direction * 3, "units")
            return "break"

    def reveal(self, widget):
        if not widget.winfo_exists() or not self.winfo_ismapped():
            return
        self.update_idletasks()
        bbox = self.canvas.bbox(self.item)
        if not bbox:
            return
        x = widget.winfo_rootx() - self.content.winfo_rootx()
        y = widget.winfo_rooty() - self.content.winfo_rooty()
        for start, size, extent, visible, current, move in (
            (x,widget.winfo_width(),bbox[2],self.canvas.winfo_width(),self.canvas.canvasx(0),self.canvas.xview_moveto),
            (y,widget.winfo_height(),bbox[3],self.canvas.winfo_height(),self.canvas.canvasy(0),self.canvas.yview_moveto),
        ):
            if extent <= visible:
                continue
            if start < current:
                move(max(0, start - 4) / extent)
            elif start + size > current + visible:
                move(max(0, min(start, start + size - visible + 4)) / extent)

    def track(self, widget):
        """Bind only these descendants, never bind_all; safe for other editors."""
        if not getattr(widget, "_asset_scroll_tracked", False):
            widget._asset_scroll_tracked = True
            for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                widget.bind(event, self._wheel, add="+")
            if widget not in (self.canvas,self.content):
                widget.bind("<FocusIn>", lambda e: self.after_idle(self.reveal, e.widget), add="+")
        for child in widget.winfo_children():
            self.track(child)
