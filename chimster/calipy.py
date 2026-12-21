"""Calipy: the original caliper presentation for Chimster’s local assistant."""
import math
import tkinter as tk
from .calipy_help import LocalHelp

TIPS = {
    "Project": ("It looks like you're starting a mod. Want to set up a project first?", "A tidy project is a measurable improvement."),
    "Worldspace browser": ("It looks like you're exploring a worldspace. Check the selected cell before editing.", "I can measure distances, not your ambition."),
    "Navmesh editor": ("It looks like you're making somewhere to walk. Review generated navigation before finalizing.", "Even I have trouble finding the shortest path."),
    "Script editor": ("It looks like you're writing a script. Select the correct game and compiler before compiling.", "Have you tried measuring twice and compiling once?"),
    "Native records": ("It looks like you're editing records. Check the target plugin and record identity.", "I'm a caliper, not a load-order manager."),
    "Quest editor": ("It looks like you're making a quest. Check stages and conditions before exporting.", "I have a quest for you: finish your quest."),
    "3D viewport": ("It looks like you're working in 3D. Check your selection before transforming it.", "Finally, something with dimensions."),
    "Texture Forge": ("It looks like you're preparing textures. Check the target format and dimensions.", "Pixels are just very small things to measure."),
    "Local wiki": ("It looks like you're reading the manual. Excellent. My work here is done.", "I promise not to measure the length of every article."),
}
GENERAL = ("It looks like you're making a mod. Measure twice, save often.",
           "I'm Calipy. Plan a task or ask about the local manual.",
           "Need actual help? Try Help > Local wiki.",
           "I measure twice before proposing changes.")


def tip_for(tab, index=0):
    lines = TIPS.get(tab, GENERAL)
    return lines[index % len(lines)]


def clamp_position(x, y, width, height, overlay_width, overlay_height):
    return (max(0, min(x, max(0, width-overlay_width))),
            max(0, min(y, max(0, height-overlay_height))))


class Calipy:
    """A child overlay, never a global or always-on-top desktop window."""
    def __init__(self, root, tabs, menu):
        self.root, self.tabs = root, tabs
        self.help_engine = self.open_wiki = None
        self.wiki_loader = None
        self.task_dialog = None
        self.mode = 'character'
        self.guides = ()
        self.guide_index = self.card_index = 0
        self.guide_active = False
        self.enabled = tk.BooleanVar(master=root, value=False)
        self.frame = tk.Frame(root, bg="#313942", bd=0)
        self.bubble = tk.Frame(self.frame, bg="#fff7ce", bd=1, relief="solid")
        self.message = tk.Label(self.bubble, bg="#fff7ce", fg="#171717",
                                wraplength=280, justify="left", padx=6, pady=5)
        self.message.pack(fill="x")
        controls = tk.Frame(self.bubble, bg="#fff7ce")
        controls.pack(fill="x")
        tk.Button(controls, text="Another tip", command=self.next_tip,
                  relief="flat", bg="#fff7ce", takefocus=True).pack(side="left")
        tk.Button(controls, text="Dismiss", command=self.dismiss,
                  relief="flat", bg="#fff7ce", takefocus=True).pack(side="right")
        self.askbar = tk.Frame(self.bubble, bg="#fff7ce")
        self.askbar.pack(fill="x")
        self.question = tk.Entry(self.askbar, width=26)
        self.question.pack(side="left", fill="x", expand=True)
        self.question.bind("<Return>", lambda _: self.plan_task())
        tk.Button(self.askbar, text="Plan", command=self.plan_task).pack(side="right")
        tk.Button(self.askbar, text="Manual", command=self.ask).pack(side="right")
        self.guidebar = tk.Frame(self.bubble, bg="#fff7ce")
        for label, action in (("Back", lambda: self.move_card(-1)),
                              ("Next", lambda: self.move_card(1)),
                              ("Other topic", self.other_topic),
                              ("Wiki", self.show_wiki)):
            tk.Button(self.guidebar, text=label, command=action,
                      relief="flat", bg="#fff7ce").pack(side="left")
        self.canvas = tk.Canvas(self.frame, width=112, height=132,
                                bg="#313942", highlightthickness=0,
                                cursor="hand2", takefocus=True)
        self.canvas.pack()
        self.popup = tk.Menu(self.canvas, tearoff=False)
        self.popup.add_command(label="Plan task", command=self.plan_task)
        self.popup.add_command(label="Ask manual", command=self.ask_prompt)
        self.popup.add_command(label="Text box mode", command=lambda: self.set_mode("text"))
        self.popup.add_command(label="Hide Calipy", command=self.hide)
        self.canvas.bind("<ButtonPress-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        self.canvas.bind("<Button-3>", self.context_menu)
        self.canvas.bind("<Return>", lambda _: self.next_tip())
        self.canvas.bind("<space>", lambda _: self.next_tip())
        menu.add_checkbutton(label="Show Calipy", variable=self.enabled,
                             command=self.toggle)
        menu.add_command(label="Calipy character", command=lambda: self.set_mode("character"))
        menu.add_command(label="Calipy text box", command=lambda: self.set_mode("text"))
        menu.add_command(label="Calipy task assistant", command=self.plan_task)
        root.bind("<Configure>", self.resized, add="+")
        tabs.bind("<<NotebookTabChanged>>", self.tab_changed, add="+")
        self.x = self.y = 0
        self.positioned = False
        self.anchor = None
        self.moved = False
        self.timer = self.speech_timer = None
        self.tick = self.index = 0
        self.talking = False
        self.frame.bind("<Configure>", lambda _: self.place(), add="+")
        self.draw()

    def plan_task(self):
        if self.task_dialog is None:
            self.ask()
        else:
            self.task_dialog.open(self.question.get().strip())

    def set_mode(self, mode):
        if mode not in ("character", "text"):
            raise ValueError("Unknown Calipy presentation")
        self.mode = mode
        if mode == "text":
            self.canvas.pack_forget()
        else:
            self.canvas.pack()
        self.show()
        self.say("Calipy — describe a task or ask the manual.", persistent=True)

    def attach_wiki(self, wiki, open_page):
        self.help_engine = LocalHelp(wiki)
        self.open_wiki = open_page

    def ask_prompt(self):
        self.guide_active = True
        self.guides = ()
        self.say("What are we working on? Ask me about the manual.", persistent=True)
        self.question.focus_set()

    def ask(self):
        question = self.question.get().strip() or self.current_tab()
        self.guide_active = True
        self.guides = ()
        if self.help_engine is None and self.wiki_loader is not None:
            try:
                self.wiki_loader()
            except (OSError, ValueError, ImportError):
                pass
        if self.help_engine is None:
            self.say("My manual is missing. Try Help > Local wiki.", persistent=True)
            return
        try:
            self.guides = self.help_engine.find(question, self.current_tab())
        except (OSError, ValueError):
            self.say("I couldn't read that part of the manual.", persistent=True)
            return
        self.guide_index = self.card_index = 0
        if not self.guides:
            self.say("Hmm. I can't find that in my manual. Try a tool name.", persistent=True)
            return
        self.render_card()

    def render_card(self):
        guide = self.guides[self.guide_index]
        self.guide_active = True
        title = guide.title
        if guide.section and guide.section != title:
            title += " / " + guide.section
        prefix = "Found it! " if self.card_index == 0 else "Here we go. "
        line = (prefix + title + "\n" + str(self.card_index+1) + "/" +
                str(len(guide.cards)) + "\n" + guide.cards[self.card_index])
        self.say(line, persistent=True)
        self.guidebar.pack(fill="x")

    def move_card(self, delta):
        if self.guides and self.guide_active:
            guide = self.guides[self.guide_index]
            self.card_index = max(0, min(self.card_index+delta, len(guide.cards)-1))
            self.render_card()

    def other_topic(self):
        if self.guides and self.guide_active:
            self.guide_index = (self.guide_index+1) % len(self.guides)
            self.card_index = 0
            self.render_card()

    def show_wiki(self):
        if self.guides and self.guide_active and self.open_wiki:
            self.open_wiki(self.guides[self.guide_index].page)

    def context_menu(self, event):
        try:
            self.popup.tk_popup(event.x_root, event.y_root)
        finally:
            self.popup.grab_release()

    def current_tab(self):
        selection = self.tabs.select()
        return self.tabs.tab(selection, "text") if selection else ""

    def toggle(self):
        if self.enabled.get():
            self.show()
        else:
            self.hide()

    def show(self):
        if self.timer is not None:
            return
        self.enabled.set(True)
        if not self.positioned:
            self.x = self.root.winfo_width() - 250
            self.y = self.root.winfo_height() - 245
            self.positioned = True
        self.say("Hi! I'm Calipy. It looks like you're making a mod. Ask me about the manual!", persistent=True)
        self.animate()

    def hide(self):
        self.enabled.set(False)
        for name in ("timer", "speech_timer"):
            job = getattr(self, name)
            if job is not None:
                self.root.after_cancel(job)
                setattr(self, name, None)
        self.talking = False
        self.guide_active = False
        self.guides = ()
        self.guidebar.pack_forget()
        self.anchor = None
        self.bubble.pack_forget()
        self.frame.place_forget()

    def place(self):
        if not self.enabled.get():
            return
        self.x, self.y = clamp_position(
            self.x, self.y, self.root.winfo_width(), self.root.winfo_height(),
            self.frame.winfo_reqwidth(), self.frame.winfo_reqheight())
        self.frame.place(x=self.x, y=self.y)
        self.frame.lift()

    def resized(self, event):
        if event.widget is self.root and self.enabled.get():
            self.place()

    def press(self, event):
        self.anchor = (event.x_root, event.y_root, self.x, self.y)
        self.moved = False

    def drag(self, event):
        if self.anchor is None:
            return
        sx, sy, x, y = self.anchor
        dx, dy = event.x_root-sx, event.y_root-sy
        if abs(dx)+abs(dy) >= 4:
            self.moved = True
        if self.moved:
            self.x, self.y = x+dx, y+dy
            self.place()

    def release(self, event):
        if self.anchor is not None and not self.moved:
            self.next_tip()
        self.anchor = None

    def tab_changed(self, _event):
        if self.enabled.get() and not self.guide_active:
            self.index = 0
            self.say(tip_for(self.current_tab()), persistent=True)

    def next_tip(self):
        if self.enabled.get():
            if self.guide_active and self.guides:
                self.move_card(1)
                return
            self.guide_active = False
            self.index += 1
            self.say(tip_for(self.current_tab(), self.index), persistent=True)

    def say(self, line, persistent=False):
        if not self.enabled.get():
            return
        if self.speech_timer is not None:
            self.root.after_cancel(self.speech_timer)
            self.speech_timer = None
        self.guidebar.pack_forget()
        self.message.configure(text=line)
        if self.mode == "character":
            self.bubble.pack(before=self.canvas, fill="x")
        else:
            self.bubble.pack(fill="x")
        self.talking = True
        self.place()
        if not persistent:
            self.speech_timer = self.root.after(9000, self.dismiss)

    def dismiss(self):
        if self.speech_timer is not None:
            self.root.after_cancel(self.speech_timer)
            self.speech_timer = None
        self.talking = False
        self.guide_active = False
        self.guides = ()
        self.guidebar.pack_forget()
        if self.mode == "text":
            self.say("Calipy — ready for another task.", persistent=True)
        else:
            self.bubble.pack_forget()
            self.place()

    def animate(self):
        if not self.enabled.get():
            self.timer = None
            return
        self.tick += 1
        if self.mode == "character":
            self.draw()
        self.timer = self.root.after(120, self.animate)

    def draw(self):
        c = self.canvas
        c.delete("all")
        phase = self.tick
        bob = round(3*math.sin(phase/4))
        slide = round(4*math.sin(phase/5)) if self.talking else 0
        # Original antique hinged measuring caliper, aged iron and bronze hardware.
        # The part geometry is authored here; no game mesh or texture is bundled.
        def line(coords, color, width):
            pts = [v+(bob if i%2 else 0) for i,v in enumerate(coords)]
            c.create_line(*pts, fill=color, width=width, capstyle="round",
                          joinstyle="round", smooth=True)
        c.create_oval(19, 119, 93, 129, fill="#222830", outline="")
        for sign in (-1, 1):
            points = [56,22,56+sign*15,43,56+sign*(31+slide),77,
                      56+sign*(25+slide),100,56+sign*7,112]
            for color,width in (("#36393d",13),("#8c8a80",9),("#c1bfb2",3)):
                line(points,color,width)
            for y in (52,60,68):
                x=56+sign*(20+(y-52)*.55)
                line([x-2,y,x+2,y+2],"#5e5d54",1)
        c.create_oval(44,10+bob,68,34+bob,fill="#8f7958",outline="#423d34",width=2)
        c.create_oval(50,16+bob,62,28+bob,fill="#c0a879",outline="#62543d")
        c.create_line(53,19+bob,59,25+bob,fill="#62543d",width=2)
        blink = phase % 43 in (40,41)
        for x in (46,66):
            if blink:
                line([x-7,38,x+7,38],"#181c20",3)
            else:
                c.create_oval(x-9,26+bob,x+9,47+bob,
                              fill="#f0e9d9",outline="#242a30",width=2)
                pupil = round(2*math.sin(phase/7))
                c.create_oval(x-3+pupil,34+bob,x+4+pupil,42+bob,
                              fill="#17191d",outline="")
            line([x-7,23,x+6,21],"#36342f",2)
        if self.talking and phase%4<2:
            c.create_oval(50,49+bob,62,59+bob,fill="#25272a",outline="")
        else:
            c.create_arc(48,44+bob,64,59+bob,start=205,extent=130,
                         style="arc",outline="#25272a",width=2)
