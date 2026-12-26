"""Responsive plugin selection and paginated, read-only classic master browser."""
from pathlib import Path
import json
import logging
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from .plugin_session import resolve, create_esp
from .header_index import reader_workers,read_header
from .game_data_index import build_index, signatures, page, inspect_record, create_overrides, configured_workers
from .native_profiles import canonical_profile

def show_records(parent,game,database,open_tool,paths):
    window=tk.Toplevel(parent)
    window.title("Loaded game data — read-only")
    window.geometry("920x620")
    bar=ttk.Frame(window);bar.pack(fill="x",padx=8,pady=5)
    filters=["All records"]+[f"{sig} ({count:,})" for sig,count in signatures(database)]
    kind=tk.StringVar(value=filters[0])
    combo=ttk.Combobox(bar,textvariable=kind,values=filters,state="readonly",width=24);combo.pack(side="left")
    status=tk.StringVar();ttk.Label(bar,textvariable=status).pack(side="left",padx=8)
    content=ttk.Panedwindow(window,orient="vertical");content.pack(fill="both",expand=True,padx=8)
    left=ttk.Frame(content);right=ttk.Frame(content);content.add(left,weight=2);content.add(right,weight=1)
    grid=ttk.Treeview(left,columns=("file","id","origin","flags"),show="headings",selectmode="extended")
    for col,title,width in (("file","Source plugin",200),("id","Disk FormID",100),("origin","Persistent identity",225),("flags","Record type / state",150)):
        grid.heading(col,text=title);grid.column(col,width=width)
    scroll=ttk.Scrollbar(left,orient="vertical",command=grid.yview);grid.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y");grid.pack(fill="both",expand=True)
    detail=tk.Text(right,wrap="word",state="disabled");detail.pack(fill="both",expand=True)
    state={"offset":0,"rows":{},"count":0}
    def display(value):
        detail.configure(state="normal");detail.delete("1.0","end");detail.insert("end",value);detail.configure(state="disabled")
    def refresh():
        sig="" if kind.get()==filters[0] else kind.get().split(" ",1)[0]
        count,rows=page(database,sig,state["offset"])
        state["count"]=count;state["rows"].clear();grid.delete(*grid.get_children())
        for r in rows:
            origin=f'{r["origin"]}:{r["local"]:06X}' if r["origin"] else "Unresolved"
            item=grid.insert("","end",values=(Path(r["path"]).name,f'{r["form"]:08X}',origin,
                r["sig"]+(" / deleted" if r["flags"]&0x20 else "")))
            state["rows"][item]=r
        status.set(f'{state["offset"]+1 if rows else 0:,}–{state["offset"]+len(rows):,} of {count:,}')
        prev.configure(state="normal" if state["offset"] else "disabled")
        nxt.configure(state="normal" if state["offset"]+len(rows)<count else "disabled")
        display("Select a record to inspect its fields. Loaded sources are never edited.")
    def step(delta):
        state["offset"]=max(0,state["offset"]+delta);refresh()
    def select_filter(_=None):
        state["offset"]=0;refresh()
    def selected():
        return state["rows"].get(grid.selection()[0]) if grid.selection() else None
    def inspect(_=None):
        r=selected()
        if r is not None:
            try:display(json.dumps(inspect_record(game,database,r),indent=2,ensure_ascii=False))
            except Exception as exc:display(str(exc))
    def override():
        rows=[state["rows"][item] for item in grid.selection() if item in state["rows"]]
        if not rows:return
        dest=filedialog.asksaveasfilename(parent=window,initialdir=Path.home()/"Documents"/"Chimster",
            initialfile="ChimsterPatch.esp",defaultextension=".esp",filetypes=[("Plugin","*.esp")])
        if not dest:return
        try:
            plugin=create_overrides(game,database,rows,dest)
            controller=open_tool("Native records")
            if not callable(controller):raise ValueError("Native record editor unavailable; new plugin saved at "+str(plugin))
            controller(plugin,master_directory=Path(rows[0]["path"]).parent,loaded_plugins=paths)
        except Exception as exc:
            logging.exception("Override creation failed")
            messagebox.showerror("Create override ESP",str(exc),parent=window)
    prev=ttk.Button(bar,text="Previous",command=lambda:step(-250));prev.pack(side="right")
    nxt=ttk.Button(bar,text="Next",command=lambda:step(250));nxt.pack(side="right")
    ttk.Button(window,text="Copy selected records to new override ESP…",command=override).pack(anchor="e",padx=8,pady=5)
    combo.bind("<<ComboboxSelected>>",select_filter);grid.bind("<<TreeviewSelect>>",inspect)
    refresh()
    return window

def show_data(parent,game,directory,open_tool):
    dialog=tk.Toplevel(parent);dialog.title("Game Data — Plugins");dialog.geometry("760x505")
    root=tk.StringVar(value=str(directory or ""));status=tk.StringVar(value="Select the game data to load.")
    ttk.Label(dialog,text="Select masters and plugins; the default load is read-only. Create or select an ESP to edit.").pack(anchor="w")
    bar=ttk.Frame(dialog);bar.pack(fill="x")
    ttk.Entry(bar,textvariable=root).pack(side="left",fill="x",expand=True)
    grid=ttk.Treeview(dialog,columns=("type","size"),show="tree headings",selectmode="extended")
    grid.heading("#0",text="Plugin");grid.heading("type",text="Type");grid.heading("size",text="Bytes")
    grid.column("type",width=90);grid.column("size",width=130)
    grid.pack(fill="both",expand=True)
    paths={}
    active=tk.StringVar()
    ttk.Label(dialog,text="Active plugin (optional existing ESP)").pack(anchor="w")
    picker=ttk.Combobox(dialog,textvariable=active,state="readonly");picker.pack(fill="x")
    def selection_changed(event=None):
        names=[]
        for i in grid.selection():
            p=paths.get(i)
            if p is not None and p.suffix.lower()==".esp":
                try:
                    if not read_header(game,p)[1]&1:names.append(p.name)
                except (ValueError,OSError):pass
        picker.configure(values=["",*names])
        if active.get() not in names:active.set("")
    def refresh():
        grid.delete(*grid.get_children());paths.clear();active.set("")
        if not root.get():return
        try:
            for p in sorted(Path(root.get()).iterdir(),key=lambda p:(p.suffix.lower()!=".esm",p.name.casefold())):
                if p.is_file() and p.suffix.lower() in (".esm",".esp",".esl"):
                    item=grid.insert("","end",text=p.name,values=(p.suffix.upper()[1:],p.stat().st_size));paths[item]=p
            masters=[i for i,p in paths.items() if p.suffix.lower()==".esm"]
            grid.selection_set(*masters)
            selection_changed()
        except OSError as exc:messagebox.showerror("Game Data",str(exc),parent=dialog)
    def browse():
        p=filedialog.askdirectory(parent=dialog,title="Select game Data folder")
        if p:root.set(p);refresh()
    grid.bind("<<TreeviewSelect>>",selection_changed)
    controls=ttk.Frame(dialog);controls.pack(fill="x")
    ttk.Label(controls,text="Maximum reader workers").pack(side="left")
    workers=tk.StringVar(value=str(configured_workers()))
    ttk.Spinbox(controls,from_=1,to=32,textvariable=workers,width=4).pack(side="left",padx=4)
    ttk.Label(dialog,textvariable=status,wraplength=700).pack(anchor="w")
    buttons=[]
    def busy(value):
        for b in buttons:b.configure(state="disabled" if value else "normal")
    def load(mode):
        if not grid.selection():messagebox.showerror("Game Data","Select at least one plugin.",parent=dialog);return
        selected=[paths[i].name for i in grid.selection()];data_dir=Path(root.get());chosen=active.get()
        try:worker_count=configured_workers(int(workers.get()))
        except (ValueError,OSError) as exc:messagebox.showerror("Game Data",str(exc),parent=dialog);return
        if mode=="edit" and not chosen:
            messagebox.showerror("Game Data","Select an active ESP or choose Create new ESP.",parent=dialog);return
        dest=None
        if mode=="new":
            dest=filedialog.asksaveasfilename(parent=dialog,initialdir=Path.home()/"Documents"/"Chimster",initialfile="ChimsterPatch.esp",
                defaultextension=".esp",filetypes=[("Plugin","*.esp")])
            if not dest:return
        result=queue.Queue();busy(True);status.set("Resolving plugin headers and dependencies…")
        def worker():
            try:
                ordered=resolve(game,data_dir,selected)
                if mode=="browse":
                    db,hit=build_index(game,ordered,workers=worker_count,
                        progress=lambda i,n,p,c:result.put(("progress",f"Indexed {i}/{n}: {p} ({c:,} records)")))
                    result.put(("done",(ordered,db,hit)))
                else:
                    path=create_esp(game,dest,ordered) if dest else next(x for x in ordered if x.name==chosen)
                    result.put(("edit",(ordered,path)))
            except Exception as exc:
                logging.exception("Game data load failed")
                result.put(("error",str(exc)))
        def poll():
            if not dialog.winfo_exists():return
            try:key,value=result.get_nowait()
            except queue.Empty:dialog.after(100,poll);return
            if key=="progress":status.set(value);dialog.after(20,poll);return
            busy(False)
            try:
                if key=="error":raise ValueError(value)
                if key=="done":
                    ordered,db,hit=value
                    show_records(dialog.master,game,db,open_tool,ordered)
                    status.set("Loaded cached index." if hit else "Loaded successfully.")
                    dialog.destroy()
                else:
                    ordered,path=value
                    controller=open_tool("Native records")
                    if not callable(controller):raise ValueError("Native record editor unavailable")
                    if controller(path,master_directory=data_dir,loaded_plugins=ordered):dialog.destroy()
            except Exception as exc:
                status.set(str(exc));messagebox.showerror("Game Data",str(exc),parent=dialog)
        threading.Thread(target=worker,daemon=True).start();dialog.after(100,poll)
    ttk.Button(bar,text="Browse",command=browse).pack(side="left")
    ttk.Button(bar,text="Refresh",command=refresh).pack(side="left")
    for label,mode in (("Load selected game data","browse"),("Edit active ESP","edit"),("Create new active ESP…","new")):
        b=ttk.Button(controls,text=label,command=lambda m=mode:load(m));b.pack(side="right",padx=3);buttons.append(b)
    refresh()
    return dialog
