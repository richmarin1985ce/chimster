"""Native quest studio: shared record selection and script-source handoff."""
import json,tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from .quest_studio_edit import Session

def mount(parent,game,open_script):
    state={"report":None,"path":None,"rows":[],"session":None}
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
    fields=ttk.Combobox(right,state="readonly");fields.pack(fill="x")
    selected_fields=[]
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
        selected_fields[:]=state["session"].fields(row["key"])
        fields["values"]=[f"{v['label']} / field {v['field']}" for v in selected_fields];fields.set("")
        if selected_fields:fields.current(0)
    tree.bind("<<TreeviewSelect>>",show)
    def open_plugin(dropped=None):
        path=dropped or filedialog.askopenfilename(filetypes=[("Plugins","*.esp *.esm *.esl")])
        if not path:return
        try:
            if state["session"] is not None and state["session"].report["sha256"]!=state["session"].original and not messagebox.askyesno("Discard staged edits?","Open another plugin and discard staged changes?",parent=parent):return
            session=Session(path,game.get());report=session.report
        except (OSError,ValueError,UnicodeError,KeyError) as exc:
            messagebox.showerror("Quest Studio",str(exc),parent=parent);return
        state.update(report=report,path=path,rows=report["records"],session=session)
        tree.delete(*tree.get_children())
        for i,row in enumerate(state["rows"]):tree.insert("","end",iid=str(i),text=row["name"],values=(row["signature"],))
        label.set(f"{report['plugin']} — {len(state['rows'])} records, {len(report['issues'])} diagnostics. Staged edits only.")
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
            if digest(state["path"])!=state["session"].original:raise ValueError("Plugin changed; reopen before editing source")
            open_script(binding["source"],state["report"]["game"],row["key"],binding["field"])
        except (OSError,ValueError) as exc:messagebox.showerror("Quest Studio",str(exc),parent=parent)
    def update_report(report):
        previous=selected()
        old_key=previous["key"] if previous else None
        state.update(report=report,rows=report["records"])
        tree.delete(*tree.get_children())
        for i,row in enumerate(state["rows"]):
            tree.insert("","end",iid=str(i),text=row["name"],values=(row["signature"],))
            if row["key"]==old_key:tree.selection_set(str(i));tree.see(str(i))
        show()
        label.set("Staged native revision "+report["sha256"][:12]+" — original plugin unchanged.")
    def edit_field():
        row=selected();i=fields.current()
        if row is None or i<0:return
        spec=selected_fields[i]
        prompt="normal, complete or fail" if spec["kind"]=="outcome" else spec["label"]
        value=simpledialog.askstring("Edit native field",prompt,initialvalue=json.dumps(spec["value"]) if spec["kind"]=="condition" else spec["value"],parent=parent)
        if value is None:return
        try:update_report(state["session"].edit(row["key"],spec["field"],value,state["report"]["sha256"]))
        except (ValueError,OSError,UnicodeError) as exc:messagebox.showerror("Quest edit",str(exc),parent=parent)
    def add_section(kind):
        row=selected()
        if row is None:return
        n=simpledialog.askinteger("New "+kind,"Native number",minvalue=0,maxvalue=255 if kind=="stage" else 2147483647,parent=parent)
        if n is None:return
        content=simpledialog.askstring("New "+kind,"Log text" if kind=="stage" else "Objective text",parent=parent)
        if content is None:return
        try:
            session=state["session"];rev=state["report"]["sha256"]
            if kind=="stage":
                outcome=simpledialog.askstring("Stage outcome","normal, complete or fail",initialvalue="normal",parent=parent)
                if outcome is None:return
                report=session.add_stage(row["key"],n,content,outcome,rev)
            else:report=session.add_objective(row["key"],n,content,rev)
            update_report(report)
        except (ValueError,OSError,UnicodeError) as exc:messagebox.showerror("Native quest section",str(exc),parent=parent)
    def add_link(kind):
        row=selected()
        if row is None:return
        examples={"condition":{"scope":"stage","stage":10,"target":"native identity token","condition":{"kind":"stage","stage":0,"expected":True}},"target":{"objective":10,"target":"native identity token","ignore_locks":False},"choice":{"target":"native identity token"}}
        raw=simpledialog.askstring("Add "+kind,"JSON parameters; use stable identity tokens from the record browser",initialvalue=json.dumps(examples[kind]),parent=parent)
        if raw is None:return
        try:
            args=json.loads(raw)
            if not isinstance(args,dict):raise ValueError("expected JSON object")
            session=state["session"];rev=state["report"]["sha256"]
            fn={"condition":session.add_condition,"target":session.add_objective_target,"choice":session.add_dialogue_choice}[kind]
            update_report(fn(row["key"],expected_revision=rev,**args))
        except (ValueError,KeyError,TypeError,OSError) as exc:messagebox.showerror("Quest link",str(exc),parent=parent)
    def new_dialogue():
        row=selected()
        if not row or row["signature"] not in ("QUST","DIAL"):
            label.set("Select a quest to create a topic or a topic to append a response.");return
        kwargs={}
        if row["signature"]=="QUST":
            kwargs["editor_id"]=simpledialog.askstring("New topic","Editor ID",parent=parent)
            if not kwargs["editor_id"]:return
            kwargs["prompt"]=simpledialog.askstring("New topic","Topic prompt",parent=parent)
            if kwargs["prompt"] is None:return
        response=simpledialog.askstring("New response","Response text",parent=parent)
        if response is None:return
        try:update_report(state["session"].create_dialogue(row["key"],response,state["report"]["sha256"],**kwargs))
        except (ValueError,OSError,UnicodeError) as exc:messagebox.showerror("Create dialogue",str(exc),parent=parent)
    def stage_script():
        row=selected()
        if row is None:return
        try:
            session=state["session"];slots=session.script_slots(row["key"])
            if not slots:raise ValueError("no result-script slots")
            slot=simpledialog.askinteger("Result script","Slot number (zero-based); "+str(len(slots))+" available",minvalue=0,maxvalue=len(slots)-1,parent=parent)
            if slot is None:return
            if not slots[slot]["editable"]:raise ValueError("compiled slot cannot be changed as source-only draft")
            path=filedialog.askopenfilename(title="Select source saved by Script editor",filetypes=[("Script source","*.txt *.gek *.geck"),("All files","*")])
            if not path:return
            from pathlib import Path
            source=Path(path)
            if source.stat().st_size>65535:raise ValueError("source exceeds native field budget")
            update_report(session.stage_script(row["key"],slot,source.read_text(encoding="utf-8-sig"),state["report"]["sha256"]))
        except (OSError,ValueError,UnicodeError) as exc:messagebox.showerror("Stage result script",str(exc),parent=parent)
    def attach_scripts():
        if not state["session"]:return
        path=filedialog.askopenfilename(title="Select separately compiled same-name plugin",filetypes=[("Plugin","*.esp *.esm")])
        if not path:return
        try:update_report(state["session"].attach_scripts(path,state["report"]["sha256"]))
        except (OSError,ValueError,UnicodeError) as exc:messagebox.showerror("Attach compiled scripts",str(exc),parent=parent)
    def history(action):
        if not state["session"]:return
        try:update_report(getattr(state["session"],action)())
        except ValueError as exc:messagebox.showerror("Quest history",str(exc),parent=parent)
    def export(script_draft=False):
        if not state["session"]:return
        folder=filedialog.askdirectory(title="Separate staging directory")
        if folder:
            try:label.set("Staged plugin: "+state["session"].export(folder,script_draft=script_draft))
            except (OSError,ValueError) as exc:messagebox.showerror("Quest export",str(exc),parent=parent)
    actions=ttk.Frame(parent);actions.pack(fill="x")
    for name,fn in (("Edit field",edit_field),("Add stage",lambda:add_section("stage")),("Add objective",lambda:add_section("objective")),("Undo",lambda:history("undo")),("Redo",lambda:history("redo")),("Export staged plugin",export)):
        ttk.Button(actions,text=name,command=fn).pack(side="left")
    linkbar=ttk.Frame(parent);linkbar.pack(fill="x")
    for name,kind in (("Add condition","condition"),("Add objective target","target"),("Add dialogue choice","choice")):
        ttk.Button(linkbar,text=name,command=lambda kind=kind:add_link(kind)).pack(side="left")
    ttk.Button(linkbar,text="New topic / response",command=new_dialogue).pack(side="left")
    scriptbar=ttk.Frame(parent);scriptbar.pack(fill="x")
    for name,fn in (("Stage result source",stage_script),("Export uncompiled draft",lambda:export(True)),("Attach compiled scripts",attach_scripts)):
        ttk.Button(scriptbar,text=name,command=fn).pack(side="left")
    ttk.Button(bar,text="Open plugin",command=open_plugin).pack(side="left")
    ttk.Button(bar,text="Related record",command=related).pack(side="left")
    ttk.Button(bar,text="Edit embedded source copy",command=edit).pack(side="left")
    from .drop_import import editor_drop
    editor_drop(parent,[((".esp",".esm",".esl"),open_plugin,False)],confirm=False)
