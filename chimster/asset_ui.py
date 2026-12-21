"""Unified Asset Forge desktop workbench using existing model generators."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from . import rock_gen,flora,architecture
from .asset_forge import Session
from .scene import load_obj,Scene,Instance,Camera,frame,project
from .lod import bounds

def mount(parent, game_var=None):
    from .asset_scroll import ToolPage
    from . import asset_prompt
    from .native_plugins.records.asset_types import choices as record_choices
    sources={"Rock":(rock_gen.RockRecipe,rock_gen.generate),
             "Tree / shrub / grass":(flora.Recipe,flora.generate),
             "Modular building":(architecture.Building,lambda r:architecture.generate(r)[0])}
    state={"session":None,"camera":None,"yaw":35,"pitch":32,"zoom":1.0,"orbit":None};fields={}
    mode=tk.StringVar(value="vertex");selected=tk.StringVar(value="")
    gizmo_mode=tk.StringVar(value="select");show_collision=tk.BooleanVar(value=True)
    state.update(handles=[],drag=None,posed=False)
    # Keep the preview separate from the tool controls. Each group fits a
    # narrow window and has its own vertical/horizontal scrollbars.
    body=ttk.Panedwindow(parent,orient="horizontal")
    body.pack(fill="both",expand=True)
    sidebar=ttk.Frame(body,width=340)
    viewport=ttk.Frame(body)
    body.add(sidebar,weight=0)
    body.add(viewport,weight=1)
    group_names=("Create from text","Manual generators","Edit mesh","Materials & UV","Collision & rig","File & export")
    page_name=tk.StringVar(master=parent,value=group_names[0])
    ttk.Label(sidebar,text="Asset Forge tools").pack(anchor="w",padx=6)
    group_picker=ttk.Combobox(sidebar,state="readonly",textvariable=page_name,values=group_names,width=24)
    group_picker.pack(fill="x",padx=4,pady=(2,6))
    stack=ttk.Frame(sidebar);stack.pack(fill="both",expand=True)
    stack.columnconfigure(0,weight=1);stack.rowconfigure(0,weight=1)
    pages={name:ToolPage(stack) for name in group_names}
    def show_group(event=None):
        for name,page in pages.items():
            if name==page_name.get():page.grid(row=0,column=0,sticky="nsew")
            else:page.grid_remove()
    group_picker.bind("<<ComboboxSelected>>",show_group)
    show_group()
    create=pages[group_names[0]].content
    controls=pages[group_names[1]].content
    editbar=pages[group_names[2]].content
    more=pages[group_names[3]].content
    gbar=pages[group_names[4]].content
    files=pages[group_names[5]].content

    def button(container,label,fn):
        widget=ttk.Button(container,text=label,command=guard(fn))
        widget.pack(fill="x",pady=2)
        return widget

    target_game=tk.StringVar(master=parent,value="newvegas")
    def follow_game(*args):
        if game_var is not None:
            try:target_game.set(asset_prompt.target(game_var.get()))
            except ValueError:pass
    if game_var is not None:follow_game()
    ttk.Label(create,text="Target game").pack(anchor="w")
    target_picker=ttk.Combobox(create,textvariable=target_game,values=tuple(asset_prompt.FAMILIES),state="readonly",width=20)
    target_picker.pack(fill="x",pady=(0,6))
    ttk.Label(create,text="Describe your model").pack(anchor="w")
    prompt_frame=ttk.Frame(create);prompt_frame.pack(fill="x")
    prompt=tk.Text(prompt_frame,width=25,height=5,wrap="word",undo=True)
    prompt.pack(side="left",fill="x",expand=True)
    prompt_scroll=ttk.Scrollbar(prompt_frame,orient="vertical",command=prompt.yview)
    prompt_scroll.pack(side="right",fill="y")
    prompt.configure(yscrollcommand=prompt_scroll.set)
    ttk.Label(create,text="e.g. heavy steel mining helmet or metal crate",wraplength=260).pack(anchor="w",pady=(2,6))

    # The command is bound after the handlers have been defined.
    generate_button=ttk.Button(create,text="Generate from description")
    generate_button.pack(fill="x",pady=(3,8))
    ttk.Label(create,text="Game record type (choose one or auto)").pack(anchor="w")
    categories=ttk.Frame(create)
    categories.pack(fill="x")
    switches={}
    category_hint=tk.StringVar(master=parent)
    archetype=tk.StringVar(master=parent,value="Automatic")
    detail=tk.StringVar(master=parent,value="Standard")
    def get_signature():
        return next((code for code,var in switches.items() if var.get()),None)
    def update_archetypes():
        sig=get_signature()
        types=record_choices(target_game.get())
        allowed=types[sig][2] if sig in types else asset_prompt.KINDS
        kind_picker.configure(values=("Automatic",*allowed))
        if archetype.get() not in ("Automatic",*allowed):
            archetype.set("Automatic")
    def choose_category(code):
        active=switches[code].get()
        for key,var in switches.items():var.set(active and key==code)
        update_archetypes()
    def refresh_categories(*args):
        previous=get_signature()
        for widget in categories.winfo_children():widget.destroy()
        switches.clear()
        types=record_choices(target_game.get())
        for code,(label,_,_) in types.items():
            var=tk.BooleanVar(master=parent,value=code==previous)
            switches[code]=var
            ttk.Checkbutton(categories,text=f"{label} ({code})",variable=var,
                            command=lambda c=code:choose_category(c)).pack(anchor="w",fill="x")
        category_hint.set("No box checked: infer from description." if types else
                          "Portable geometry; native record selectors are currently defined for New Vegas.")
        update_archetypes()
        pages[group_names[0]].track(categories)

    ttk.Label(create,textvariable=category_hint,wraplength=260).pack(anchor="w",pady=3)
    ttk.Label(create,text="Model archetype").pack(anchor="w")
    kind_picker=ttk.Combobox(create,textvariable=archetype,state="readonly",width=20)
    kind_picker.pack(fill="x")
    ttk.Label(create,text="Detail").pack(anchor="w",pady=(5,0))
    ttk.Combobox(create,textvariable=detail,values=asset_prompt.DETAILS,state="readonly",width=20).pack(fill="x")
    ttk.Label(create,text="Optional local Ollama model tag (blank = offline)",wraplength=260).pack(anchor="w")
    model_tag=tk.StringVar(master=parent,value="")
    model_picker=ttk.Combobox(create,textvariable=model_tag,width=22)
    model_picker.pack(fill="x")
    detect_button=ttk.Button(create,text="Detect local AI models")
    detect_button.pack(fill="x",pady=2)
    ttk.Label(create,text="Original procedural preview; not a neural mesh generator.",wraplength=260).pack(anchor="w",pady=5)
    plan_text=tk.StringVar(master=parent,value="Generate a preview, then review or save your asset.")
    ttk.Label(create,textvariable=plan_text,wraplength=260).pack(fill="x",pady=4)
    target_game.trace_add("write",refresh_categories)
    refresh_categories()
    if game_var is not None:
        game_trace=game_var.trace_add("write",follow_game)
        def cleanup(event):
            if event.widget is parent:
                game_var.trace_remove("write",game_trace)
        parent.bind("<Destroy>",cleanup,add="+")

    source=tk.StringVar(master=parent,value="Rock")
    ttk.Label(controls,text="Model source").pack(anchor="w")
    selector=ttk.Combobox(controls,textvariable=source,values=list(sources),state="readonly",width=23)
    selector.pack(fill="x")
    params=ttk.Frame(controls);params.pack(fill="x",pady=5)
    def parameters(event=None):
        for child in params.winfo_children():child.destroy()
        fields.clear()
        recipe=sources[source.get()][0]()
        for i,(name,value) in enumerate(vars(recipe).items()):
            ttk.Label(params,text=name.capitalize()).grid(row=i,column=0,sticky="w",padx=(0,4))
            v=tk.StringVar(master=parent,value=str(value));fields[name]=v
            if name=="species":
                widget=ttk.Combobox(params,textvariable=v,values=["tree","shrub","grass"],state="readonly",width=12)
            else:widget=ttk.Entry(params,textvariable=v,width=12)
            widget.grid(row=i,column=1,sticky="ew",pady=2)
        params.columnconfigure(1,weight=1)
        pages[group_names[1]].track(params)
    selector.bind("<<ComboboxSelected>>",parameters);parameters()

    # Status is packed before the expanding canvas so it cannot disappear.
    status=tk.StringVar(master=parent,value="Generate a model or import a triangulated OBJ.")
    status_label=ttk.Label(viewport,textvariable=status,wraplength=320,padding=4)
    status_label.pack(side="bottom",fill="x")
    canvas=tk.Canvas(viewport,background="#202631",height=220,width=360)
    canvas.pack(fill="both",expand=True)
    canvas.create_text(12,12,anchor="nw",fill="#b7c2cf",text="Generate or import an asset to preview it.")
    viewport.bind("<Configure>",lambda e:status_label.configure(wraplength=max(180,e.width-12)),add="+")
    def session():
        if state["session"] is None:raise ValueError("Generate or import a model first")
        return state["session"]
    def draw(event=None):
        if state["session"] is None:return
        s=session();m=s.posed(preview_angles(s)) if state["posed"] else s.mesh;b=bounds(m);center=tuple((lo+hi)/2 for lo,hi in b)
        span=max(max(hi-lo for lo,hi in b),.001)
        w=max(canvas.winfo_width(),100);h=max(canvas.winfo_height(),100)
        camera=Camera(yaw=state["yaw"],pitch=state["pitch"],center=center,zoom=min(w,h)*.65/span*state["zoom"])
        state["camera"]=(camera,w,h)
        canvas.delete("all");state["handles"]=[]
        palette=asset_prompt.preview_colors(s.groups()) if s.prompt_plan and not m.colors else None
        for _,_,coords,color in frame(Scene({"mesh":m},[Instance("preview","mesh")]),camera,w,h,budget=6000,
                                      material_colors=palette):
            canvas.create_polygon(*coords,fill=color,outline="#25323d")
        if selected.get().strip() and not state["posed"]:
            try:
                ids=s.selection_vertices(mode.get(),indices())
                for i in sorted(ids)[:2000]:
                    x,y,_=project(m.vertices[i],camera,w,h)
                    canvas.create_oval(x-3,y-3,x+3,y+3,fill="#efc15d",outline="")
                if gizmo_mode.get()!="select":
                    from .asset_gizmo import pivot
                    p=pivot(m,ids);origin=project(p,camera,w,h)
                    for axis,color in enumerate(("#ec6c6c","#70d481","#77a8ff")):
                        unit=list(p);unit[axis]+=1
                        q=project(unit,camera,w,h);dx,dy=q[0]-origin[0],q[1]-origin[1]
                        length=(dx*dx+dy*dy)**.5
                        if length<1e-8:continue
                        end=(origin[0]+55*dx/length,origin[1]+55*dy/length)
                        canvas.create_line(*origin[:2],*end,fill=color,width=3,arrow="last")
                        canvas.create_text(*end,text="XYZ"[axis],fill=color,anchor="sw")
                        state["handles"].append((axis,origin[:2],end,(dx,dy)))
            except ValueError:pass
        if show_collision.get() and s.collision and not state["posed"]:
            for box in s.collision["boxes"]:
                lo,hi=box["min"],box["max"]
                pts=[project((x,y,z),camera,w,h) for z in (lo[2],hi[2]) for y in (lo[1],hi[1]) for x in (lo[0],hi[0])]
                for i in range(8):
                    for bit in (1,2,4):
                        j=i^bit
                        if i<j:canvas.create_line(*pts[i][:2],*pts[j][:2],fill="#ef8559" if s.collision_stale else "#79dfd5",dash=(4,3))
        status.set(f"{len(m.vertices)} vertices | {len(m.faces)} triangles | {len(s.groups())} material groups | {len(s.materials)} bindings | {len(s.rig.bones) if s.rig else 0} joints | {'posed' if state['posed'] else 'rest'} | {s.concept['name'] if s.concept else 'no concept'}")
    canvas.bind("<Configure>",draw)
    def replace(mesh):
        candidate=mesh if isinstance(mesh,Session) else Session(mesh)
        if state["session"] is not None and not messagebox.askyesno("Replace asset","Discard the current editing session?"):return
        state["session"]=candidate;state["posed"]=False;selected.set("");draw()
        p=candidate.prompt_plan
        if p:
            target_game.set(p["game"])
            for key,var in switches.items():var.set(key==p.get("record_signature"))
            update_archetypes();archetype.set(p["kind"]);detail.set(p["detail"])
            prompt.delete("1.0","end");prompt.insert("1.0",p["description"])
            manifest=asset_prompt.rig_manifest(candidate)
            plan_text.set(f'{p["kind"]} • {manifest["record_signature"]} • {p["material"]} • {p["detail"]}\n{manifest["remaining"]}' +
                          ("\nReusable original rig study; concept fitting is manual." if candidate.rig else ""))
        else:plan_text.set("Asset loaded without a prompt plan.")
        return True
    def detect_local_models():
        tags=asset_prompt.local_models()
        model_picker.configure(values=("",*tags))
        if tags:
            if not model_tag.get().strip():model_tag.set(tags[0])
            plan_text.set(f"Found {len(tags)} installed local models. Select a tag or clear it for offline generation.")
        else:
            plan_text.set("Ollama is running but no supported local models are installed.")
    def generate_prompt():
        description=prompt.get("1.0","end-1c")
        options={"kind":None if archetype.get()=="Automatic" else archetype.get(),"signature":get_signature()}
        tag=model_tag.get().strip()
        game=target_game.get();quality=detail.get()
        if not tag:
            replace(asset_prompt.generate(asset_prompt.interpret(description,game,quality,**options)))
            return
        # Keep Tk responsive while an explicitly selected loopback model works.
        from queue import Queue, Empty
        from threading import Thread
        result=Queue(maxsize=1)
        generate_button.configure(state="disabled")
        plan_text.set("Waiting for local model. You can continue viewing the current asset.")
        def worker():
            try:result.put((asset_prompt.generate(asset_prompt.interpret_local(description,game,quality,tag,**options)),None))
            except Exception as exc:result.put((None,str(exc)))
        def poll():
            try:candidate,error=result.get_nowait()
            except Empty:
                parent.after(100,poll);return
            generate_button.configure(state="normal")
            if error:
                plan_text.set("Local model failed. Clear its tag to use the offline generator.")
                messagebox.showerror("Local model",error,parent=parent)
            elif not replace(candidate):
                plan_text.set("Local generation cancelled; previous asset retained.")
        Thread(target=worker,daemon=True).start()
        parent.after(100,poll)
    def review_plan():
        import json
        manifest=asset_prompt.rig_manifest(session())
        win=tk.Toplevel(parent);win.title("Asset record / attachment proposal")
        win.geometry("560x420")
        ttk.Button(win,text="Close",command=win.destroy).pack(fill="x",side="bottom")
        panel=ttk.Frame(win);panel.pack(fill="both",expand=True)
        out=tk.Text(panel,wrap="word")
        scrollbar=ttk.Scrollbar(panel,orient="vertical",command=out.yview)
        out.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right",fill="y");out.pack(side="left",fill="both",expand=True)
        out.insert("1.0",json.dumps(manifest,indent=2));out.configure(state="disabled")
    def export_plan():
        import json
        from pathlib import Path
        manifest=asset_prompt.rig_manifest(session())
        path=filedialog.asksaveasfilename(defaultextension=".json",filetypes=[("Record / attachment proposal","*.json")])
        if path:
            with Path(path).open("x",encoding="utf-8") as f:json.dump(manifest,f,indent=2)
            status.set("Saved review-only record proposal: "+path)
    def generate():
        cls,fn=sources[source.get()]
        values={k:type(v)(fields[k].get()) for k,v in vars(cls()).items()}
        replace(fn(cls(**values)))
    def import_obj(dropped=None):
        path=dropped if dropped is not None else filedialog.askopenfilename(filetypes=[("Triangulated OBJ","*.obj")])
        if path:replace(load_obj(path))
    def import_nif(dropped=None):
        if not messagebox.askyesno("Import NIF","Import static geometry only? Original shaders, collision, metadata and animation will not be preserved."):return
        path=dropped if dropped is not None else filedialog.askopenfilename(filetypes=[("Native NIF","*.nif")])
        if not path:return
        from .asset_nif_import import import_modern
        replace(import_modern(path,None))
    def indices():
        return [int(x) for x in selected.get().replace(","," ").split()]
    def pick(event):
        if state["session"] is None or state["camera"] is None or state["posed"]:return
        s=session();m=s.mesh;cam,w,h=state["camera"]
        if len(m.faces)>6000 or len(m.vertices)>12000:
            status.set("Click selection is limited to small meshes; enter zero-based indices.");return
        pts=[project(p,cam,w,h) for p in m.vertices];x,y=event.x,event.y
        def dist(p):return (p[0]-x)**2+(p[1]-y)**2
        def segment(a,b):
            dx,dy=b[0]-a[0],b[1]-a[1];den=dx*dx+dy*dy
            t=max(0,min(1,((x-a[0])*dx+(y-a[1])*dy)/den)) if den else 0
            return dist((a[0]+t*dx,a[1]+t*dy))
        if mode.get()=="vertex":
            i=min(range(len(pts)),key=lambda i:(dist(pts[i]),-pts[i][2]))
            if dist(pts[i])>144:return
        elif mode.get()=="edge":
            edges=s.edges()
            i=min(range(len(edges)),key=lambda i:(segment(*(pts[v] for v in edges[i])),-sum(pts[v][2] for v in edges[i])))
            if segment(*(pts[v] for v in edges[i]))>144:return
        else:
            hits=[]
            for i,(t,_) in enumerate(m.faces):
                a,b,c=[pts[v] for v in t]
                def cross(p,q):return (q[0]-p[0])*(y-p[1])-(q[1]-p[1])*(x-p[0])
                vals=[cross(a,b),cross(b,c),cross(c,a)]
                area=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
                if abs(area)>1e-9 and (min(vals)>=0 or max(vals)<=0):hits.append((sum(p[2] for p in (a,b,c)),i))
            if not hits:return
            i=max(hits)[1]
        if event.state & 1:
            ids=set(indices());ids.symmetric_difference_update({i});selected.set(" ".join(map(str,sorted(ids))))
        else:selected.set(str(i))
        draw()
    def press(e):
        if state["posed"]:return
        if gizmo_mode.get()!="select":
            for axis,origin,end,pixels in state["handles"]:
                if (e.x-end[0])**2+(e.y-end[1])**2<=144:
                    op=gizmo_mode.get()
                    if op!="move":pixels=(end[0]-origin[0],end[1]-origin[1])
                    state["drag"]=(session(),mode.get(),indices(),op,axis,(e.x,e.y),pixels);return
        pick(e)
    def drag(e):
        if state["drag"] is not None:
            canvas.delete("gesture")
            start=state["drag"][5]
            canvas.create_line(*start,e.x,e.y,fill="#efc15d",width=2,tags="gesture")
    def release(e):
        data=state["drag"];state["drag"]=None
        canvas.delete("gesture")
        if data is None:return
        s,selection,ids,op,axis,start,pixels=data
        if s is not state["session"] or start==(e.x,e.y):return
        try:
            from .asset_gizmo import gesture
            s.gizmo(selection,ids,op,axis,gesture(op,start,(e.x,e.y),pixels));draw()
        except ValueError as exc:messagebox.showerror("Transform",str(exc))
    canvas.bind("<Button-1>",press);canvas.bind("<B1-Motion>",drag);canvas.bind("<ButtonRelease-1>",release)
    def add_box():
        s=session();name=simpledialog.askstring("Collision box","Unique box ID",initialvalue="box_"+str(len(s.collision["boxes"]) if s.collision else 0))
        if name is None:return
        mat=simpledialog.askstring("Collision material","FO3/FNV material name (e.g. stone, wood, metal)",initialvalue="stone")
        if mat is None:return
        pad=simpledialog.askfloat("Collision","Padding in mesh units",initialvalue=.01,minvalue=0)
        if pad is not None:s.add_collision_box(mode.get(),indices(),name,mat,pad);draw()
    def edit_collision():
        import json
        s=session();win=tk.Toplevel(parent);win.title("Compound collision recipe — review box bounds")
        txt=tk.Text(win,width=70,height=20);txt.pack(fill="both",expand=True)
        txt.insert("1.0",json.dumps(s.collision or {"kind":"compound_aabb","list_material":"stone","boxes":[]},indent=2))
        def apply():
            if s is not state["session"]:raise ValueError("Asset session changed")
            s.set_collision(json.loads(txt.get("1.0","end")));win.destroy();draw()
        ttk.Button(win,text="Validate and approve",command=guard(apply)).pack()
        def clear():
            if s is not state["session"]:raise ValueError("Asset session changed")
            if messagebox.askyesno("Collision","Remove all compound collision boxes?"):
                s.set_collision(None);win.destroy();draw()
        ttk.Button(win,text="Clear collision",command=guard(clear)).pack()

    def orbit_start(e):state["orbit"]=(e.x,e.y)
    def orbit(e):
        if state["orbit"] is None:return
        x,y=state["orbit"];state["orbit"]=(e.x,e.y)
        state["yaw"]=(state["yaw"]+(e.x-x)*.4)%360
        state["pitch"]=max(-85,min(85,state["pitch"]+(e.y-y)*.4));draw()
    def zoom(factor):
        state["zoom"]=max(.2,min(8,state["zoom"]*factor));draw()
    canvas.bind("<ButtonPress-3>",orbit_start);canvas.bind("<B3-Motion>",orbit)
    canvas.bind("<ButtonRelease-3>",lambda e:state.update(orbit=None))
    canvas.bind("<MouseWheel>",lambda e:zoom(1.15 if e.delta>0 else 1/1.15))
    canvas.bind("<Button-4>",lambda e:zoom(1.15));canvas.bind("<Button-5>",lambda e:zoom(1/1.15))
    def extrude():
        if mode.get()!="face":raise ValueError("Select faces")
        val=simpledialog.askstring("Extrude","XYZ extrusion vector",initialvalue="0 0 1")
        if val is not None:
            ids=session().extrude_faces(indices(),tuple(map(float,val.split())))
            selected.set(" ".join(map(str,ids)));draw()
    def weld():
        if mode.get()!="vertex":raise ValueError("Select vertices")
        val=simpledialog.askfloat("Weld","Maximum distance from lowest selected vertex; identical UV/material membership required",initialvalue=.001,minvalue=0,maxvalue=1e6)
        if val is not None and messagebox.askyesno("Weld","Merge selected vertices and remove collapsed triangles?"):
            session().weld_vertices(indices(),val);selected.set("");draw()
    def uv_project():
        if mode.get()!="face":raise ValueError("Select faces")
        val=simpledialog.askstring("Planar UV","Projection plane: XY, XZ, YZ",initialvalue="XY")
        if val is not None:session().project_uv(indices(),val.strip().upper());draw()
    def uv_transform():
        val=simpledialog.askstring("UV transform","U scale, V scale, U offset, V offset (space-separated)",initialvalue="1 1 0 0")
        if val is not None:
            a,b,c,d=map(float,val.split());session().transform_uv(mode.get(),indices(),(a,b),(c,d));draw()
    def uv_view():
        s=session();m=s.mesh;ids=set(indices());s.selection_vertices(mode.get(),ids)
        verts=s.selection_vertices(mode.get(),ids)
        win=tk.Toplevel(parent);win.title("UV layout (read-only preview)")
        cv=tk.Canvas(win,width=440,height=440,background="#202631");cv.pack()
        cv.create_rectangle(20,20,420,420,outline="#8293a1")
        def uv(i):
            u,v=m.uv[i];return 20+400*u,420-400*v
        step=max(1,(len(m.faces)+5999)//6000)
        for t,_ in m.faces[::step]:
            cv.create_polygon(*(a for i in t for a in uv(i)),fill="",outline="#efc15d" if set(t)<=verts else "#637889")
    def redo():
        session().redo();selected.set("");draw()
    def move_selected():
        vals=simpledialog.askstring("Move selection","X Y Z displacement",initialvalue="0 0 0")
        if vals is not None:session().move_selection(mode.get(),indices(),tuple(map(float,vals.split())));draw()
    def split_selected():
        ids=indices()
        if mode.get()!="edge" or len(ids)!=1:raise ValueError("Select one edge")
        session().split_edge(ids[0]);selected.set("");draw()
    def delete_selected():
        if mode.get()!="face":raise ValueError("Select faces")
        if messagebox.askyesno("Delete","Delete selected faces?"):
            session().delete_faces(indices());selected.set("");draw()
    def assign_selected():
        if mode.get()!="face":raise ValueError("Select faces")
        group=simpledialog.askstring("Assign material","Exact material group: "+", ".join(session().groups()))
        if group is not None:session().assign_faces(indices(),group);draw()
    def transform():
        s=session()
        scale=simpledialog.askfloat("Transform","Uniform scale",initialvalue=1,minvalue=.000001,maxvalue=100000)
        if scale is None:return
        yaw=simpledialog.askfloat("Transform","Z-axis rotation in degrees",initialvalue=0)
        if yaw is None:return
        ground=messagebox.askyesno("Transform","Move lowest vertex to Z=0?")
        s.transform(scale,yaw,ground);draw()
    def material():
        s=session()
        group=simpledialog.askstring("Material","Choose exact group: "+", ".join(s.groups()))
        if group is None:return
        if group not in s.groups():raise ValueError("Unknown material group")
        old=s.materials.get(group,{})
        diffuse=simpledialog.askstring("Material","Diffuse DDS path relative to game data (blank = none)",initialvalue=old.get("diffuse",""))
        if diffuse is None:return
        normal=simpledialog.askstring("Material","Normal DDS path (blank = none)",initialvalue=old.get("normal",""))
        if normal is None:return
        cut=messagebox.askyesno("Material","Enable alpha cutout?")
        s.bind(group,diffuse,normal,cut);draw()
    def simplify():
        s=session()
        cell=simpledialog.askfloat("LOD","Vertex clustering cell size in mesh units",minvalue=.000001)
        if cell is not None:s.simplify(cell);selected.set("");draw()
    def undo():
        session().undo();selected.set("");draw()
    def save_project():
        s=session();p=filedialog.asksaveasfilename(defaultextension=".casset",filetypes=[("Asset project","*.casset")])
        if p:
            from .asset_project import save
            save(s,p);status.set("Saved editable asset: "+p)
    def open_project(dropped=None):
        p=dropped if dropped is not None else filedialog.askopenfilename(filetypes=[("Asset project","*.casset")])
        if p:
            from .asset_project import load
            replace(load(p))
    def export_obj():
        s=session();path=filedialog.asksaveasfilename(defaultextension=".obj",filetypes=[("Wavefront OBJ","*.obj")])
        if path:s.export_obj(path);status.set("Exported intermediate geometry: "+path)
    def export_nif():
        s=session()
        if s.rig:raise ValueError("Native skinned NIF is not supported. Export GLB.")
        default=(s.prompt_plan or {}).get("game",target_game.get())
        game=simpledialog.askstring("Native export","Target: morrowind, openmw, fallout3, newvegas, skyrim, skyrimse, skyrimvr, fallout4, fallout4vr",
                                    initialvalue=default)
        if game is None:return
        game=game.strip().lower()
        from .modern_nif import GAMES
        if game not in GAMES|{"morrowind","openmw"}:raise ValueError("Unsupported native target")
        if s.prompt_plan and game!=s.prompt_plan["game"] and not messagebox.askyesno("Change export target",
                "This differs from the saved record proposal. Export geometry only for the new target?"):return
        scale=simpledialog.askfloat("Native export","Mesh-to-game unit scale",minvalue=.000001,maxvalue=100000,initialvalue=1)
        if scale is None:return
        helper=None
        compound=game in {"fallout3","newvegas"} and s.collision is not None and messagebox.askyesno("Collision","Export authored compound collision boxes?")
        box=not compound and game in {"fallout3","newvegas"} and messagebox.askyesno("Collision","Include experimental solid bounding-box collision? Not suitable for walkable interiors.")
        path=filedialog.asksaveasfilename(defaultextension=".nif",filetypes=[("Native NIF","*.nif")])
        if path:
            report=s.export_nif(path,game,scale,helper,box,compound)
            status.set(str(report.get("status","Native export completed; runtime unverified")))
    def preview_angles(s):
        from .asset_legion import POSE
        return {b.name:POSE.get(b.name,0) for b in s.rig.bones} if s.rig else {}
    def toggle_pose():
        s=session()
        if not s.rig:raise ValueError("Open a rigged asset first")
        state["posed"]=not state["posed"];selected.set("");draw()
    def concept_view():
        from io import BytesIO
        from PIL import Image,ImageTk
        from .asset_concept import decode
        s=session()
        if not s.concept:raise ValueError("Attach a concept image first")
        with Image.open(BytesIO(decode(s.concept))) as im:
            im.thumbnail((920,680))
            win=tk.Toplevel(parent);win.title(s.concept["name"])
            picture=ImageTk.PhotoImage(im)
            label=ttk.Label(win,image=picture);label.image=picture;label.pack()
        ttk.Label(win,text="Reference only — mesh geometry is authored separately.").pack()
    def attach_concept():
        s=session()
        path=filedialog.askopenfilename(filetypes=[("Concept art","*.png *.jpg *.jpeg")])
        if path:s.attach_concept(path);draw();concept_view()
    def legion_sample():
        from .asset_legion import NAMES,sample
        choice=simpledialog.askstring("Original concept studies","Choose: "+", ".join(NAMES))
        if choice is None:return
        choice=next((n for n in NAMES if n.casefold()==choice.strip().casefold()),choice)
        replace(sample(choice,with_weapon=True))
    def export_glb():
        s=session()
        path=filedialog.asksaveasfilename(defaultextension=".glb",filetypes=[("Portable skinned GLB","*.glb")])
        if path:s.export_glb(path,preview_angles(s) if s.rig else None);status.set("Exported portable GLB: "+path)
    def guard(fn):
        def run():
            try:fn()
            except (ValueError,OSError,OverflowError,RuntimeError,ImportError,KeyError) as e:messagebox.showerror("Asset Forge",str(e))
        return run
    # Named groups replace fixed horizontal toolbars. Every command is reachable
    # by keyboard and via a scroll bar even at 640x480 or high display scaling.
    generate_button.configure(command=guard(generate_prompt))
    detect_button.configure(command=guard(detect_local_models))
    button(create,"Review record / attachment plan",review_plan)
    button(controls,"Generate preview",generate)
    ttk.Label(editbar,text="Selection (zero-based)").pack(anchor="w")
    pickmode=ttk.Combobox(editbar,textvariable=mode,values=["vertex","edge","face"],state="readonly",width=14)
    pickmode.pack(fill="x")
    pickmode.bind("<<ComboboxSelected>>",lambda e:(selected.set(""),draw()))
    entry=ttk.Entry(editbar,textvariable=selected,width=20)
    entry.pack(fill="x");entry.bind("<Return>",draw)
    ttk.Label(editbar,text="Shift-click multi-select; right-drag orbit; wheel zoom",wraplength=260).pack(anchor="w",pady=4)
    for label,fn in (("Move",move_selected),("Split edge",split_selected),("Delete faces",delete_selected),
                     ("Assign faces",assign_selected),("Extrude",extrude),("Weld",weld),
                     ("Transform",transform),("Simplify LOD",simplify),("Undo",undo),("Redo",redo)):
        button(editbar,label,fn)
    ttk.Label(editbar,text="Gizmo").pack(anchor="w",pady=(4,0))
    g=ttk.Combobox(editbar,textvariable=gizmo_mode,values=["select","move","rotate","scale"],state="readonly",width=14)
    g.pack(fill="x");g.bind("<<ComboboxSelected>>",draw)
    for label,fn in (("Material binding",material),("Planar UV",uv_project),("UV transform",uv_transform),("UV view",uv_view)):
        button(more,label,fn)
    ttk.Checkbutton(gbar,text="Collision overlay",variable=show_collision,command=draw).pack(anchor="w")
    for label,fn in (("Box from selection",add_box),("Edit/review boxes",edit_collision),
                     ("Original outfit / weapon",legion_sample),("Attach concept",attach_concept),
                     ("View concept",concept_view),("Rest / pose",toggle_pose)):
        button(gbar,label,fn)
    for label,fn in (("Open asset",open_project),("Save new asset",save_project),("Import OBJ",import_obj),
                     ("Import NIF",import_nif),("Export OBJ",export_obj),("Export NIF",export_nif),
                     ("Export GLB",export_glb),("Save record proposal JSON",export_plan)):
        button(files,label,fn)
    from .font_picker import text_asset_dialog
    button(files,"Font Forge text asset",lambda:text_asset_dialog(parent))
    from .drop_import import editor_drop
    editor_drop(files,[([".obj"],import_obj,False),([".nif"],import_nif,False),([".casset"],open_project,False)],target=canvas)
    for page in pages.values():page.track(page.content)
    def prepare_prompt(game, description):
        """Approved Calipy handoff; preserve the current mesh and prevent silent text replacement."""
        game = asset_prompt.target(game)
        if not isinstance(description, str) or not 1 <= len(description.strip()) <= 4000:
            raise ValueError("Invalid asset description")
        existing = prompt.get("1.0", "end-1c").strip()
        if existing and existing != description.strip() and not messagebox.askyesno(
                "Replace draft description?", "Keep the current mesh, but replace its draft description?",
                parent=parent):
            return False
        target_game.set(game)
        for var in switches.values():var.set(False)
        archetype.set("Automatic")
        update_archetypes()
        prompt.delete("1.0", "end");prompt.insert("1.0", description)
        page_name.set(group_names[0]);show_group()
        pages[group_names[0]].canvas.yview_moveto(0)
        plan_text.set("Calipy draft ready. Review options and Generate; no files have been written.")
        return True

    # Controller is deliberately small; GUI smoke tests exercise real buttons.
    return {"pages":pages,"group":page_name,"show_group":show_group,
            "prepare_prompt":prepare_prompt,"prompt":prompt,"target":target_game,"archetype":archetype,"categories":switches,
            "session":lambda:state["session"],"canvas":canvas,"status":status}
