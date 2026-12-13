"""Reach every editor action on smaller displays without intercepting canvas zoom."""
import re
import tkinter as tk
from tkinter import ttk


def bounded_size(width, height, screen_width, screen_height):
    return max(1,min(width,screen_width-32)),max(1,min(height,screen_height-96))


def content_size(request_width, request_height, viewport_width, viewport_height):
    return max(request_width,viewport_width,1),max(request_height,viewport_height,1)


class ScrollContent:
    def __init__(self, parent):
        self.canvas=tk.Canvas(parent,highlightthickness=0,borderwidth=0)
        self.ybar=ttk.Scrollbar(parent,orient="vertical",command=self.canvas.yview)
        self.xbar=ttk.Scrollbar(parent,orient="horizontal",command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=self.ybar.set,xscrollcommand=self.xbar.set)
        self.ybar.pack(side="right",fill="y")
        self.xbar.pack(side="bottom",fill="x")
        self.canvas.pack(side="left",fill="both",expand=True)
        self.body=ttk.Frame(self.canvas)
        self.body._chimster_scroll=self
        self.item=self.canvas.create_window(0,0,window=self.body,anchor="nw")
        self.canvas.bind("<Configure>",self.resize,add="+")
        self.body.bind("<Configure>",self.resize,add="+")
        self.canvas.bind("<MouseWheel>",lambda e:self.canvas.yview_scroll(-1 if e.delta>0 else 1,"units"))
        self.canvas.bind("<Shift-MouseWheel>",lambda e:self.canvas.xview_scroll(-1 if e.delta>0 else 1,"units"))
        self.canvas.bind("<Button-4>",lambda e:self.canvas.yview_scroll(-1,"units"))
        self.canvas.bind("<Button-5>",lambda e:self.canvas.yview_scroll(1,"units"))
        root=parent._root()
        if not getattr(root,"_chimster_scroll_focus",False):
            root.bind_all("<FocusIn>",_reveal_focused,add="+")
            root._chimster_scroll_focus=True

    def resize(self,event=None):
        if not self.canvas.winfo_exists():return
        w,h=content_size(self.body.winfo_reqwidth(),self.body.winfo_reqheight(),
                         self.canvas.winfo_width(),self.canvas.winfo_height())
        if (int(float(self.canvas.itemcget(self.item,"width"))),int(float(self.canvas.itemcget(self.item,"height"))))!=(w,h):
            self.canvas.itemconfigure(self.item,width=w,height=h)
        self.canvas.configure(scrollregion=(0,0,w,h))

    def reveal(self,widget):
        if not self.canvas.winfo_viewable() or not widget.winfo_viewable():return
        x=widget.winfo_rootx()-self.body.winfo_rootx()
        y=widget.winfo_rooty()-self.body.winfo_rooty()
        for pos,size,extent,visible,offset,move in (
            (x,widget.winfo_width(),self.body.winfo_width(),self.canvas.winfo_width(),self.canvas.canvasx(0),self.canvas.xview_moveto),
            (y,widget.winfo_height(),self.body.winfo_height(),self.canvas.winfo_height(),self.canvas.canvasy(0),self.canvas.yview_moveto)):
            if pos<offset:move(max(0,pos-4)/max(1,extent))
            elif pos+size>offset+visible:move(max(0,min(pos,pos+size-visible+4))/max(1,extent))


def _reveal_focused(event):
    widget=event.widget
    current=widget
    while current is not None:
        owner=getattr(current,"_chimster_scroll",None)
        if owner:
            try:owner.reveal(widget)
            except tk.TclError:pass
            break
        current=getattr(current,"master",None)


def editor_content(parent):
    return ScrollContent(parent).body


class ScrollDialog(tk.Toplevel):
    """A bounded real toplevel; existing title, protocol and transient APIs stay intact."""
    def __init__(self,parent):
        super().__init__(parent)
        self.body=editor_content(self)
        self.geometry("900x640")

    def geometry(self,newGeometry=None):
        if newGeometry:
            match=re.fullmatch(r"(\d+)x(\d+)([+-]\d+[+-]\d+)?",newGeometry)
            if match:
                w,h=bounded_size(int(match[1]),int(match[2]),self.winfo_screenwidth(),self.winfo_screenheight())
                newGeometry=f"{w}x{h}"+(match[3] or "")
        return super().geometry(newGeometry)


def scroll_dialog(parent):
    win=ScrollDialog(parent)
    return win,win.body
