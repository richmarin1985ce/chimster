"""Native quest studio: shared record selection and script-source handoff."""
import json,tkinter as tk
from tkinter import ttk,filedialog,messagebox
from .quest_studio_index import inspect

def mount(parent,game,open_script):
    state={"report":None,"path":None,"rows":[]}
    bar=ttk.Frame(parent);bar.pack(fill="x")
    label=tk.StringVar(value="Open a local plugin to inspect related records and embedded sources.")
    ttk.Label(parent,textvariable=label,wraplength=780).pack(fill="x")
    pane=ttk.Panedwindow(parent,orient="horizontal");pane.pack(fill="both",expand=True)
    left=ttk.Frame(pane);pane.add(left,weight=1)
    tree=ttk.Treeview(left,columns=("kind",),show="tree headings")
    tree.heading("#0",text="Native identity / name");tree.heading("kind",text="Type")
    tree.column("kind",width=75,stretch=False);tree.pack(fill="both",expand=True)
    right=ttk.Frame(pane);pane.add(right,weight=2)
    details=tk.Text(right,wrap="word",state="disabled");details.pack(fill="both",expand=True)
    scripts=ttk.Combobox(right,state="readonly");scripts.pack(fill="x")
    def selected():
        selection=tree.selection()
        return state["rows"][int(selection[0])] if selection else None
    def show(_=None):
        row=selected()
        if not row:return
        details.configure(state="normal");details.delete("1.0","end")
        details.insert("1.0",json.dumps(row,indent=2,ensure_ascii=False));details.configure(state="disabled")
        scripts["values"]=[f"{s['kind']} / field {s['field']} / {s.get('name','')}" for s in row["scripts"]]
        scripts.set("")
        if row["scripts"]:scripts.current(0)
    tree.bind("<<TreeviewSelect>>",show)
    def open_plugin(dropped=None):
        path=dropped or filedialog.askopenfilename(filetypes=[("Plugins","*.esp *.esm *.esl")])
        if not path:return
        try:
            report=inspect(path,game.get())
        except (OSError,ValueError,UnicodeError,KeyError) as exc:
            messagebox.showerror("Quest Studio",str(exc),parent=parent);return
        state.update(report=report,path=path,rows=report["records"])
        tree.delete(*tree.get_children())
        for i,row in enumerate(state["rows"]):tree.insert("","end",iid=str(i),text=row["name"],values=(row["signature"],))
        label.set(f"{report['plugin']} — {len(state['rows'])} records, {len(report['issues'])} diagnostics. Read-only native index.")
    def related():
        row=selected()
        if not row:return
        targets={v["target"] for v in row["links"]}
        if row["topic"]:targets.add(row["topic"])
        choices=[i for i,v in enumerate(state["rows"]) if v["key"] in targets or v["topic"]==row["key"] or any(link["target"]==row["key"] for link in v["links"])]
        if not choices:label.set("No related record is present in this plugin index.");return
        # Cycle through local related records without interpreting runtime IDs.
        current=int(tree.selection()[0]);i=next((i for i in choices if i>current),choices[0])
        tree.selection_set(str(i));tree.see(str(i));show()
    def edit():
        row=selected();i=scripts.current()
        if row is None or i<0:return
        binding=row["scripts"][i]
        if binding["kind"]!="embedded-source":
            label.set("Compiled/Papyrus binding: open matching local source in Script editor; no source fabricated.");return
        from .project import digest
        try:
            if digest(state["path"])!=state["report"]["sha256"]:raise ValueError("Plugin changed; reopen before editing source")
            open_script(binding["source"],state["report"]["game"],row["key"],binding["field"])
        except (OSError,ValueError) as exc:messagebox.showerror("Quest Studio",str(exc),parent=parent)
    ttk.Button(bar,text="Open plugin",command=open_plugin).pack(side="left")
    ttk.Button(bar,text="Related record",command=related).pack(side="left")
    ttk.Button(bar,text="Edit embedded source copy",command=edit).pack(side="left")
    from .drop_import import editor_drop
    editor_drop(parent,[((".esp",".esm",".esl"),open_plugin,False)],confirm=False)
