"""In-memory structural transactions. No disk writes or semantic certification."""
import hashlib
from .native_parser import parse
from .native_payload_edit import replace,remove,insert_adjacent
from .native_typed_edit import edit

def revision(data):
    return hashlib.sha256(data).hexdigest()

def apply(profile,data,operations,expected_revision,validate=None):
    if revision(data)!=expected_revision:raise ValueError("Stale transaction")
    candidate=data
    for operation in operations:
        args=dict(operation)
        kind=args.pop("kind")
        fn={"replace":replace,"remove":remove,"insert":insert_adjacent,"typed":edit}.get(kind)
        if kind in ("quest_script_stage","quest_script_attach"):
            from .quest_script_stage import stage,attach_bytes
            candidate=(stage if kind=="quest_script_stage" else attach_bytes)(profile,candidate,revision(candidate),**args)
            continue
        if kind=="quest_dialogue_create":
            from .quest_dialogue_create import insert
            candidate=insert(profile,candidate,revision(candidate),**args)
            continue
        if kind=="ai_packages":
            if profile!="morrowind":raise ValueError("Unsupported AI package profile")
            from .tes3_ai_packages import manage
            candidate=manage(candidate,**args,revision=revision(candidate))
            continue
        if kind in ("native_misc","native_static","native_key","native_container"):
            from .native_templates import misc,static,key,container
            candidate={"native_misc":misc,"native_static":static,"native_key":key,"native_container":container}[kind](profile,candidate,revision(candidate),**args)
            continue
        if kind in ("native_create","native_duplicate"):
            from .native_create import insert,duplicate
            candidate=(insert if kind=="native_create" else duplicate)(profile,candidate,**args,revision=revision(candidate))
            continue
        if kind in ("create","duplicate"):
            if profile!="morrowind":raise ValueError("Unsupported creation profile")
            from .tes3_create import create
            from .tes3_duplicate import duplicate
            candidate=(create if kind=="create" else duplicate)(candidate,**args,revision=revision(candidate))
            continue
        if fn is None:raise ValueError("Unknown operation")
        key="revision"
        candidate=fn(profile,candidate,**args,**{key:revision(candidate)})
    parse(profile,candidate)
    if validate is not None:validate(profile,candidate)
    return candidate

class History:
    def __init__(self,profile,data,limit=32):
        if type(limit)!=int or not 1<=limit<=256:raise ValueError("Invalid history limit")
        parse(profile,data)
        self.profile=profile
        self.data=bytes(data)
        self.limit=limit
        self._undo=[]
        self._redo=[]
    def commit(self,operations,expected_revision,validate=None):
        candidate=apply(self.profile,self.data,operations,expected_revision,validate)
        if candidate!=self.data:
            self._undo.append(self.data)
            self._undo=self._undo[-self.limit:]
            self._redo.clear()
            self.data=candidate
        return self.data
    def undo(self):
        if not self._undo:raise ValueError("Nothing to undo")
        self._redo.append(self.data)
        self.data=self._undo.pop()
        return self.data
    def redo(self):
        if not self._redo:raise ValueError("Nothing to redo")
        self._undo.append(self.data)
        self.data=self._redo.pop()
        return self.data
