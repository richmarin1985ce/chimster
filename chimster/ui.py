"""Local desktop shell; no network or external executables."""
import json, tkinter as tk
from tkinter import ttk, filedialog, messagebox
from .core import PROFILES, catalog, inspect_plugin, plan
from .desktop_workspace import EDITOR_GROUPS, Workspace
from .desktop_scroll import editor_content, bounded_size

def launch(smoke_test=False):
 from .drop_import import root as desktop_root, editor_drop
 root=desktop_root(); root.title('Chimster'); root.geometry('%dx%d' % bounded_size(1180,760,root.winfo_screenwidth(),root.winfo_screenheight()))
 root.configure(bg='#20252c'); style=ttk.Style(root); style.theme_use('clam')
 top=ttk.Frame(root,padding=(12,8)); top.pack(fill='x')
 ttk.Label(top,text='Chimster',font=('TkDefaultFont',16,'bold')).pack(side='left',padx=(0,18))
 game=tk.StringVar(value='newvegas')
 ttk.Combobox(top,textvariable=game,values=list(PROFILES),state='readonly',width=15).pack(side='right')
 ttk.Label(top,text='Game').pack(side='right',padx=(12,6))
 tabs=ttk.Notebook(root); tabs.pack(fill='both',expand=True,padx=12,pady=(0,8))
 menu=tk.Menu(root);root.configure(menu=menu)
 def show_error(frame,name,exc):
  for child in frame.winfo_children():child.destroy()
  ttk.Label(frame,text=f'{name} could not open',font=('TkDefaultFont',14,'bold')).pack(anchor='w')
  ttk.Label(frame,text=str(exc),wraplength=680).pack(anchor='w',pady=6)
  ttk.Label(frame,text='Other tools remain available. Restart Chimster after resolving the error.').pack(anchor='w')
 workspace=Workspace(tabs,lambda name:ttk.Frame(tabs,padding=8),show_error,editor_content)
 menus={}
 for label,names in EDITOR_GROUPS.items():
  submenu=tk.Menu(menu,tearoff=False);menu.add_cascade(label=label,menu=submenu)
  for name in names:
   submenu.add_command(label=name,command=lambda n=name:workspace.open(n))
   menus[name]=submenu
 view=tk.Menu(menu,tearoff=False);menu.add_cascade(label='View',menu=view)
 view.add_command(label='Hide active tool',command=workspace.deactivate_tool)
 tool_names=tuple(sorted(name for names in EDITOR_GROUPS.values() for name in names))
 tool_query=tk.StringVar()
 picker=ttk.Combobox(top,textvariable=tool_query,values=tool_names,width=24)
 def open_picked(event=None):
  value=tool_query.get().strip().casefold()
  matches=[name for name in tool_names if value and value in name.casefold()]
  exact=next((name for name in matches if name.casefold()==value),None)
  if exact or len(matches)==1:
   workspace.open(exact or matches[0]);tool_query.set('');picker.configure(values=tool_names)
  else:picker.configure(values=matches or tool_names)
 def filter_tools(event):
  if event.keysym not in ('Return','Up','Down','Escape','Tab'):
   picker.configure(values=[n for n in tool_names if tool_query.get().strip().casefold() in n.casefold()])
 ttk.Label(top,text='Open tool').pack(side='left',padx=(0,6))
 picker.pack(side='left',fill='x',expand=True)
 ttk.Button(top,text='Open',command=open_picked).pack(side='left',padx=(6,0))
 picker.bind('<<ComboboxSelected>>',open_picked);picker.bind('<Return>',open_picked)
 picker.bind('<KeyRelease>',filter_tools)
 def focus_picker(event=None):
  picker.focus_set();picker.selection_range(0,'end');return 'break'
 root.bind('<Control-k>',focus_picker)
 from .calipy import Calipy
 calipy=Calipy(root,tabs,menus['Local wiki'])
 wiki_state={}
 def get_wiki():
  if 'wiki' not in wiki_state:
   from .wiki import Wiki
   wiki_state['wiki']=Wiki()
   def calipy_open_page(key):
    open_page=workspace.open('Local wiki')
    if open_page:open_page(key)
   calipy.attach_wiki(wiki_state['wiki'],calipy_open_page)
  return wiki_state['wiki']
 calipy.wiki_loader=get_wiki
 def close_app():
  try:
   if 'wiki' in wiki_state:wiki_state['wiki'].close()
  finally:root.destroy()
 root.protocol('WM_DELETE_WINDOW',close_app)
 def output(frame):
  t=tk.Text(frame,wrap='word',bg='#1c2229',fg='#d6dce0',insertbackground='white'); t.pack(fill='both',expand=True,pady=8); return t
 def show(t,obj):
  t.delete('1.0','end'); t.insert('1.0',json.dumps(obj,indent=2,ensure_ascii=False))
 def build_project(f):
  from .project_ui import mount as mount_project
  def viewport_control(action):
   controller=workspace.open('3D viewport')
   if controller is None:return None
   if action=="viewport-state":return controller.snapshot()
   controller.camera_command(action)
  mount_project(f,game,viewport_control)
 workspace.register('Project',build_project)
 def build_core_management(f):
  from .core_ui import mount as mount_core
  mount_core(f)
 workspace.register('Core management',build_core_management)
 def build_game_compatibility(f):
  from .compatibility_ui import mount as mount_compatibility
  mount_compatibility(f,game)
 workspace.register('Game compatibility',build_game_compatibility)
 def build_script_editor(f):
  from .script_ui import mount as mount_scripts
  return mount_scripts(f,game)
 workspace.register('Script editor',build_script_editor)
 def build_tool_registry(f):
  bar=ttk.Frame(f); bar.pack(fill='x'); out=output(f)
  def refresh(): show(out,[x for x in catalog() if '*' in x['games'] or game.get() in x['games']])
  ttk.Button(bar,text='Refresh for selected game',command=refresh).pack(side='left'); game.trace_add('write',lambda *_:refresh()); refresh()
 workspace.register('Tool registry',build_tool_registry)
 def build_plugin_inspector(f):
  bar=ttk.Frame(f); bar.pack(fill='x'); io=output(f)
  def inspect(dropped=None):
   file=dropped if dropped is not None else filedialog.askopenfilename(filetypes=[('Bethesda plugins','*.esp *.esm *.esl *.omwaddon *.omwgame'),('All files','*')]);
   if file:
    try: show(io,inspect_plugin(file,game.get()))
    except (OSError,ValueError) as e: messagebox.showerror('Inspection failed',str(e))
  ttk.Button(bar,text='Open plugin (read only)',command=inspect).pack(side='left')
  editor_drop(f,[((".esp",".esm",".esl",".omwaddon",".omwgame"),inspect,False)],confirm=False,target=io)
 workspace.register('Plugin inspector',build_plugin_inspector)
 def build_landscape_budget(f):
  bar=ttk.Frame(f);bar.pack(fill='x'); budget_out=output(f)
  def inspect_budget(dropped=None):
   from .texture_budget import scan_land
   path=dropped if dropped is not None else filedialog.askopenfilename(filetypes=[('Plugins','*.esp *.esm')])
   if path:
    try:
     r=scan_land(path,game.get())
     show(budget_out,r)
    except (OSError,ValueError) as e:messagebox.showerror('Landscape budget',str(e))
  ttk.Button(bar,text='Inspect quadrant allocations (read only)',command=inspect_budget).pack(side='left')
  editor_drop(f,[((".esp",".esm"),inspect_budget,False)],confirm=False,target=budget_out)
 workspace.register('Landscape budget',build_landscape_budget)
 def build_record_editor(f):
  rb=ttk.Frame(f);rb.pack(fill='x')
  rp=tk.StringVar();ro=tk.StringVar();ri=tk.StringVar(value='0x800');rf=tk.StringVar(value='FULL');rv=tk.StringVar()
  def record_source(dropped=None):
   p=dropped if dropped is not None else filedialog.askopenfilename(filetypes=[('Plugins','*.esp *.esm')])
   if p:
    from pathlib import Path
    rp.set(p);ro.set(Path(p).name)
  ttk.Button(rb,text='Source plugin',command=record_source).pack(side='left')
  ttk.Entry(rb,textvariable=rp).pack(side='left',fill='x',expand=True)
  fields=ttk.Frame(f);fields.pack(fill='x')
  for label,var in [('Origin',ro),('Local ID',ri),('Field',rf),('New value (JSON)',rv)]:
   ttk.Label(fields,text=label).pack(side='left');ttk.Entry(fields,textvariable=var,width=16).pack(side='left')
  actions=ttk.Frame(f);actions.pack(fill='x');record_out=output(f);record_state={}
  def read_record():
   from .record_editor import inspect
   try:
    r=inspect(rp.get(),ro.get(),int(ri.get(),0));record_state.clear()
    record_state.update(path=rp.get(),origin=ro.get(),id=int(ri.get(),0),hash=r['payload_sha256'])
    show(record_out,r)
   except (OSError,ValueError,KeyError) as e:messagebox.showerror('Record editor',str(e))
  def edit_record():
   from .record_editor import edit_typed
   from pathlib import Path
   try:
    if not record_state or (rp.get(),ro.get(),int(ri.get(),0))!=(record_state['path'],record_state['origin'],record_state['id']):raise ValueError('Inspect the current record first')
    d=filedialog.askdirectory(title='Choose staging directory (same plugin name, no overwrite)')
    if d:show(record_out,edit_typed(rp.get(),Path(d)/Path(rp.get()).name,ro.get(),int(ri.get(),0),rf.get(),json.loads(rv.get()),record_state['hash']))
   except (OSError,ValueError,KeyError) as e:messagebox.showerror('Record editor',str(e))
  ttk.Button(actions,text='Inspect record',command=read_record).pack(side='left')
  ttk.Button(actions,text='Save staged typed edit',command=edit_record).pack(side='left')
  editor_drop(f,[((".esp",".esm"),record_source,False)])
 workspace.register('Record editor',build_record_editor)
 def build_native_records(f):
  from .native_ui import mount as mount_native
  mount_native(f,game)
 workspace.register('Native records',build_native_records)
 def build_record_projects(f):
  from .record_project_ui import mount as record_project_mount
  record_project_mount(f)
 workspace.register('Record projects',build_record_projects)
 def build_action_planner(f):
  ttk.Label(f,text='Describe a mod task. Template-based proposal; no AI backend connected.').pack(anchor='w'); entry=ttk.Entry(f); entry.pack(fill='x',pady=5); bar=ttk.Frame(f); bar.pack(fill='x'); po=output(f)
  def propose():
   try: show(po,plan(game.get(),entry.get()))
   except ValueError as e: messagebox.showerror('Planning failed',str(e))
  ttk.Button(bar,text='Create proposal',command=propose).pack(side='left')
 workspace.register('Action planner',build_action_planner)
 def build_openmw_bridge(f):
  ttk.Label(f,text='Use installed OpenMW tools. Editor uses its existing profile.').pack(anchor='w')
  bar=ttk.Frame(f); bar.pack(fill='x'); oo=output(f)
  from .openmw import discover, Profile, launch_game, launch_editor
  def choose_profile(run=False):
   file=filedialog.askopenfilename(filetypes=[('OpenMW profile JSON','*.json')])
   if not file: return
   try:
    profile=Profile.load(file)
    args=profile.engine_args()
    if run and messagebox.askyesno('Launch OpenMW','Launch with the selected test workspace and load order?'):
     show(oo,{'pid':launch_game(profile).pid,'arguments':args})
    else: show(oo,{'arguments':args})
   except (OSError,ValueError,KeyError,TypeError) as e: messagebox.showerror('OpenMW profile error',str(e))
  def editor():
   if not messagebox.askyesno('OpenMW-CS','Editor uses its existing configuration. Confirm that its data-local directory is your intended workspace. Continue?'): return
   try: show(oo,{'pid':launch_editor().pid,'profile':'installed editor default'})
   except (OSError,ValueError) as e: messagebox.showerror('Editor launch failed',str(e))
  ttk.Button(bar,text='Detect tools',command=lambda:show(oo,discover())).pack(side='left')
  ttk.Button(bar,text='Preview profile',command=choose_profile).pack(side='left')
  ttk.Button(bar,text='Launch game',command=lambda:choose_profile(True)).pack(side='left')
  ttk.Button(bar,text='Launch editor',command=editor).pack(side='left')
 workspace.register('OpenMW bridge',build_openmw_bridge)
 def build_texture_forge(f):
  ttk.Label(f,text='Generate normal/specular maps from explicit masks, or a six-face DDS cubemap.').pack(anchor='w')
  bar=ttk.Frame(f);bar.pack(fill='x')
  strength=tk.DoubleVar(value=4.0);convention=tk.StringVar(value='directx');wrap=tk.BooleanVar(value=False);alpha=tk.BooleanVar(value=False);face=tk.IntVar(value=128)
  ttk.Label(bar,text='Strength').pack(side='left');ttk.Entry(bar,textvariable=strength,width=6).pack(side='left')
  ttk.Combobox(bar,textvariable=convention,values=['directx','opengl'],state='readonly',width=10).pack(side='left')
  ttk.Checkbutton(bar,text='Tile edges',variable=wrap).pack(side='left');ttk.Checkbutton(bar,text='Specular in alpha',variable=alpha).pack(side='left')
  ttk.Label(bar,text='Cube size').pack(side='left');ttk.Combobox(bar,textvariable=face,values=[64,128,256,512],state='readonly',width=5).pack(side='left')
  bar=ttk.Frame(f);bar.pack(fill='x');to=output(f)
  def material():
   from .textures import build_material
   h=filedialog.askopenfilename(title='Select height image')
   if not h:return
   m=filedialog.askopenfilename(title='Select specular mask')
   if not m:return
   parent=filedialog.askdirectory(title='Choose parent for new texture-material directory')
   if not parent:return
   try:
    from pathlib import Path
    show(to,build_material(h,m,Path(parent)/'texture-material',strength.get(),convention.get(),wrap.get(),alpha.get()))
   except (OSError,ValueError,ImportError,tk.TclError) as e:messagebox.showerror('Texture generation failed',str(e))
  def cube():
   from .textures import build_cube
   source=filedialog.askopenfilename(title='Select 2:1 panorama')
   if not source:return
   parent=filedialog.askdirectory(title='Choose parent for new texture-cube directory')
   if not parent:return
   try:
    from pathlib import Path
    show(to,build_cube(source,Path(parent)/'texture-cube',face.get()))
   except (OSError,ValueError,ImportError,tk.TclError) as e:messagebox.showerror('Cubemap generation failed',str(e))
  def archive_texture(dropped=None):
   from .archive_reader import read
   from tkinter import simpledialog
   from pathlib import Path
   source=dropped if dropped is not None else filedialog.askopenfilename(filetypes=[('Archives','*.bsa *.ba2')])
   if not source:return
   name=simpledialog.askstring('Texture member','Relative DDS member path')
   if not name:return
   try:
    if not name.lower().endswith('.dds'):raise ValueError('Select a DDS texture')
    data=read(source,name)
    if not data.startswith(b'DDS '):raise ValueError('Member is not DDS')
    target=filedialog.asksaveasfilename(defaultextension='.dds',initialfile=Path(name.replace(chr(92),'/')).name)
    if target:
     with open(target,'xb') as stream:stream.write(data)
     messagebox.showinfo('Texture Forge','Texture imported to local workspace. Select it as an input in Texture Forge.')
   except (OSError,ValueError,KeyError) as e:messagebox.showerror('Texture import failed',str(e))
  ttk.Button(bar,text='Import archived DDS',command=archive_texture).pack(side='left')
  ttk.Button(bar,text='Generate material maps',command=material).pack(side='left')
  ttk.Button(bar,text='Generate cubemap',command=cube).pack(side='left')
  editor_drop(f,[((".bsa",".ba2"),archive_texture,False)])
 workspace.register('Texture Forge',build_texture_forge)
 def build_load_order(f):
  ttk.Label(f,text='Scan a JSON load-order profile, without altering installed plugins.').pack(anchor='w')
  bar=ttk.Frame(f);bar.pack(fill='x');lo=output(f)
  def scan_order(dropped=None):
   path=dropped if dropped is not None else filedialog.askopenfilename(title='Select profile JSON',filetypes=[('JSON','*.json')])
   if not path:return
   try:
    from pathlib import Path
    from .loadorder import HeaderCache,scan_profile
    p=Path(path).resolve();c=json.loads(p.read_text(encoding='utf-8'));cache=HeaderCache(p.parent/'.chimster-header-cache.sqlite')
    try:show(lo,scan_profile(c['game'],[p.parent/d for d in c['data_dirs']],c['plugins'],cache,c.get('after',[])))
    finally:cache.close()
   except (OSError,ValueError,KeyError,TypeError) as e:messagebox.showerror('Profile scan failed',str(e))
  ttk.Button(bar,text='Scan profile',command=scan_order).pack(side='left')
  editor_drop(f,[((".json",),scan_order,False)],confirm=False)
 workspace.register('Load order',build_load_order)
 def build_installed_tools(f):
  bar=ttk.Frame(f);bar.pack(fill='x');det=output(f)
  from .tooling import discover_tools
  ttk.Button(bar,text='Detect executables',command=lambda:show(det,discover_tools())).pack(side='left')
 workspace.register('Installed tools',build_installed_tools)
 def build_3d_viewport(f):
  from .viewport import mount
  return mount(f)
 workspace.register('3D viewport',build_3d_viewport)
 def build_worldspace_browser(f):
  from .world_browser_ui import mount as mount_world_browser
  def open_cell_preview(scene,report,focus=None,on_select=None,on_stream=None):
   controller=workspace.ensure('3D viewport')
   if controller is None or not controller(scene,report,focus,on_select,on_stream):return False
   workspace.open('3D viewport')
   return True
  def drop_position(x,y):
   controller=workspace.controller('3D viewport')
   return controller.drop_position(x,y) if controller else None
  mount_world_browser(f,game,open_cell_preview,drop_position)
 workspace.register('Worldspace browser',build_worldspace_browser)
 def build_worldspace_validator(f):
  ttk.Label(f,text='Add copied plugins in active load order, masters first. Read-only.').pack(anchor='w')
  pathlist=tk.Listbox(f,height=6);pathlist.pack(fill='x')
  bar=ttk.Frame(f);bar.pack(fill='x');wo=output(f)
  def add_world_plugins():
   for p in filedialog.askopenfilenames(filetypes=[('Plugins','*.esm *.esp')]):
    if p not in pathlist.get(0,'end'):pathlist.insert('end',p)
  def move_world_plugin(delta):
   if not pathlist.curselection():return
   i=pathlist.curselection()[0];j=i+delta
   if 0<=j<pathlist.size():
    value=pathlist.get(i);pathlist.delete(i);pathlist.insert(j,value);pathlist.selection_set(j)
  def check_world():
   from .world_validator import validate
   try:show(wo,validate(pathlist.get(0,'end')))
   except (OSError,ValueError,TypeError) as e:messagebox.showerror('Worldspace validator',str(e))
  ttk.Button(bar,text='Add plugins',command=add_world_plugins).pack(side='left')
  ttk.Button(bar,text='Up',command=lambda:move_world_plugin(-1)).pack(side='left')
  ttk.Button(bar,text='Down',command=lambda:move_world_plugin(1)).pack(side='left')
  ttk.Button(bar,text='Clear',command=lambda:pathlist.delete(0,'end')).pack(side='left')
  ttk.Button(bar,text='Validate',command=check_world).pack(side='left')
  def drop_world(paths):
   for p in paths:
    if p not in pathlist.get(0,'end'):pathlist.insert('end',p)
  editor_drop(f,[((".esp",".esm"),drop_world,True)],confirm=False,target=pathlist)
 workspace.register('Worldspace validator',build_worldspace_validator)
 def build_asset_forge(f):
  from .asset_ui import mount as mount_assets
  return mount_assets(f,game)
 workspace.register('Asset Forge',build_asset_forge)
 def build_font_forge(f):
  from .font_ui import mount as mount_fonts
  mount_fonts(f)
 workspace.register('Font Forge',build_font_forge)
 def build_terrain_editor(f):
  from .terrain_ui import mount as mount_terrain
  mount_terrain(f)
 workspace.register('Terrain editor',build_terrain_editor)
 def build_interior_editor(f):
  from .interior_ui import mount as mount_interior
  mount_interior(f)
 workspace.register('Interior editor',build_interior_editor)
 def build_navmesh_editor(f):
  from .navmesh_ui import mount as mount_navmesh
  mount_navmesh(f)
 workspace.register('Navmesh editor',build_navmesh_editor)
 def build_books_notes(f):
  from .book_ui import mount as mount_books
  mount_books(f)
 workspace.register('Books & notes',build_books_notes)
 def build_dialogue_views(f):
  from .dialogue_view_ui import mount as mount_dialogue_views
  mount_dialogue_views(f)
 workspace.register('Dialogue views',build_dialogue_views)
 def build_quest_editor(f):
  from .quest_ui import mount as mount_quests
  mount_quests(f)
 workspace.register('Quest editor',build_quest_editor)
 def build_native_quest_studio(f):
  from .quest_studio_ui import mount as mount_quest_studio
  def open_quest_source(source,profile,key,field):
   controller=workspace.ensure('Script editor')
   if controller and controller(source,profile,key,field):workspace.open('Script editor')
  mount_quest_studio(f,game,open_quest_source)
 workspace.register('Native Quest Studio',build_native_quest_studio)
 def build_minigame_editor(f):
  from .minigame_ui import mount as mount_minigames
  mount_minigames(f)
 workspace.register('Minigame editor',build_minigame_editor)
 def build_localization(f):
  from .localization_ui import mount as mount_localization
  mount_localization(f)
 workspace.register('Localization',build_localization)
 def build_voice_containers(f):
  from .audio_ui import mount as mount_audio
  mount_audio(f)
 workspace.register('Voice containers',build_voice_containers)
 def build_all_development_tools(f):
  from .workbench_tools import mount as mount_tools
  mount_tools(f)
 workspace.register('All development tools',build_all_development_tools)
 def build_local_wiki(f):
  ttk.Label(f,text='Bundled documentation — no hosting or internet required.').pack(anchor='w')
  wiki=get_wiki()
  query=tk.StringVar();bar=ttk.Frame(f);bar.pack(fill='x')
  search_entry=ttk.Entry(bar,textvariable=query);search_entry.pack(side='left',fill='x',expand=True)
  pane=ttk.Panedwindow(f,orient='horizontal');pane.pack(fill='both',expand=True,pady=6)
  left=ttk.Frame(pane);right=ttk.Frame(pane);pane.add(left,weight=1);pane.add(right,weight=3)
  pages=tk.Listbox(left,exportselection=False,width=34);pages.pack(side='left',fill='both',expand=True)
  sb=ttk.Scrollbar(left,command=pages.yview);sb.pack(side='right',fill='y');pages.configure(yscrollcommand=sb.set)
  body=tk.Text(right,wrap='word',bg='#1c2229',fg='#d6dce0',state='disabled');body.pack(side='left',fill='both',expand=True)
  sb2=ttk.Scrollbar(right,command=body.yview);sb2.pack(side='right',fill='y');body.configure(yscrollcommand=sb2.set)
  from .wiki_render import blocks,spans,resolve
  visible=[];history=[];current=[None];known={p['id'] for p in wiki.pages()}
  for tag,options in {'h1':{'font':('TkDefaultFont',19,'bold'),'spacing3':8},'h2':{'font':('TkDefaultFont',16,'bold'),'spacing3':6},'heading':{'font':('TkDefaultFont',13,'bold')},'code':{'font':('TkFixedFont',10),'background':'#303943'},'bold':{'font':('TkDefaultFont',11,'bold')},'italic':{'font':('TkDefaultFont',11,'italic')},'quote':{'lmargin1':18,'lmargin2':18,'foreground':'#aebbc7'}}.items():body.tag_configure(tag,**options)
  def open_page(key,remember=True):
   if key not in known:return
   if remember and current[0] and current[0]!=key:history.append(current[0])
   current[0]=key;page=wiki.read(key)
   body.configure(state='normal');body.delete('1.0','end')
   for tag in body.tag_names():
    if tag.startswith('local_link_'):body.tag_delete(tag)
   count=0
   for kind,line in blocks(page['body']):
    tag=kind if kind in ('h1','h2','code','quote') else 'heading' if kind.startswith('h') else ''
    if kind=='bullet':body.insert('end','• ')
    if kind=='code':body.insert('end',line+'\n',('code',));continue
    for style,value,target in spans(line):
     tags=[tag] if tag else []
     if style in ('code','bold','italic'):tags.append(style)
     if style=='link':
      destination=resolve(key,target,known)
      if destination:
       count+=1;link='local_link_'+str(count);tags.append(link)
       body.tag_configure(link,foreground='#89bbef',underline=True)
       body.tag_bind(link,'<Button-1>',lambda e,d=destination:open_page(d))
     body.insert('end',value,tuple(tags))
    body.insert('end','\n',tuple([tag] if tag else []))
   body.configure(state='disabled');body.see('1.0')
  def display_page(event=None):
   if pages.curselection():open_page(visible[pages.curselection()[0]])
  def back_page():
   if history:open_page(history.pop(),False)
  def refresh_wiki():
   titles={p['id']:p['title'] for p in wiki.pages()}
   ids=[r['id'] for r in wiki.search(query.get(),30)] if query.get().strip() else list(titles)
   visible[:]=ids;pages.delete(0,'end')
   for key in ids:pages.insert('end',titles.get(key,key))
   if ids:pages.selection_set(0);display_page()
   else:
    body.configure(state='normal');body.delete('1.0','end');body.insert('1.0','No matching pages.');body.configure(state='disabled')
  ttk.Button(bar,text='Search',command=refresh_wiki).pack(side='left')
  ttk.Button(bar,text='Back',command=back_page).pack(side='left')
  ttk.Button(bar,text='All pages',command=lambda:(query.set(''),refresh_wiki())).pack(side='left')
  search_entry.bind('<Return>',lambda e:refresh_wiki())
  pages.bind('<<ListboxSelect>>',display_page);refresh_wiki()
  return open_page
 workspace.register('Local wiki',build_local_wiki)
 errors=[]
 if smoke_test:
  def callback_error(kind,value,tb):
   errors.append(str(value))
  root.report_callback_exception=callback_error
 workspace.start()
 if smoke_test:
  import moderngl, glcontext, panda3d.core, PIL, tkinterdnd2
  from .modern_nif import bundled_smoke
  bundled_smoke()
  def verify_desktop():
   try:
    root.update_idletasks()
    assert root.title()=='Chimster' and root.winfo_viewable()
    assert workspace.visible_names==('Project','3D viewport'), workspace.visible_names
    assert workspace.mounted_names==('Project',), workspace.mounted_names
    assert 'wiki' not in wiki_state
    assert hasattr(root,'drop_target_register')
    assert set(workspace.factories)==set(tool_names)
    # Selecting the pinned placeholder should initialize it only now.
    tabs.select(workspace.frames['3D viewport']);workspace.on_selected()
    assert '3D viewport' in workspace.mounted_names
    root.geometry('800x500')
    for name in tool_names:
     workspace.open(name);root.update_idletasks()
     assert len(workspace.visible_names)<=3, workspace.visible_names
     frame=workspace.frames[name]
     canvas=next(child for child in frame.winfo_children() if isinstance(child,tk.Canvas))
     region=tuple(map(float,canvas.cget('scrollregion').split()))
     assert len(region)==4 and region[2]>=canvas.winfo_width() and region[3]>=canvas.winfo_height(),name
    forge=workspace.open('Asset Forge')
    assert forge and forge['session']() is None
    forge['generate_description']()
    import time
    deadline=time.monotonic()+10
    while forge['busy']() and time.monotonic()<deadline:
     root.update();time.sleep(.02)
    generated=forge['session']()
    assert generated and generated.prompt_plan['kind']=='sword' and len(generated.mesh.faces)>4000
    from .desktop_scroll import scroll_dialog
    dialog,body=scroll_dialog(root)
    for i in range(40):ttk.Label(body,text=str(i)).pack()
    last=ttk.Button(body,text='Bottom action');last.pack()
    root.update_idletasks();body._chimster_scroll.reveal(last);root.update_idletasks()
    assert body._chimster_scroll.canvas.yview()[0]>0
    dialog.destroy()
    first=workspace.frames['Quest editor']
    workspace.open('Quest editor');workspace.deactivate_tool()
    assert workspace.visible_names==('Project','3D viewport')
    workspace.open('Quest editor')
    assert first is workspace.frames['Quest editor']
    assert len(workspace.mounted_names)==len(tool_names)
    assert not workspace.failures, workspace.failures
    assert wiki_state['wiki'].pages()
    if errors:raise RuntimeError('; '.join(errors))
   except Exception as exc:errors.append(repr(exc))
   finally:close_app()
  root.after(250,verify_desktop)
  root.mainloop()
  if errors:raise RuntimeError('Desktop smoke failed: '+'; '.join(errors))
  print('Desktop smoke passed: lazy workbench, editor reuse, wiki, drag-drop and rendering imports')
 else:
  root.mainloop()
