"""Conservative header evidence for interactive classic ESP editing.

These types are verified structurally, but master payload references are not
indexed here. NativeSession dependency reviews remain incomplete for them.
"""
from .plugin_session import resolve
from .header_index import parallel_scan
from .native_editor import NativeSession

def attach(session,directory):
    roots=session.slots.names[:-1]
    paths=resolve(session.profile,directory,roots)
    rank={name:i for i,name in enumerate(roots)}
    types={};origins={};ambiguous=set();issues=[]
    from .game_data_index import configured_workers
    for p,(masters,rows) in parallel_scan(session.profile,paths,configured_workers()):
        name=p.name.casefold();seen=set()
        for master in masters:
            if name in rank and master.casefold() in rank and rank[master.casefold()]>rank[name]:
                raise ValueError("Master order conflict: "+name+" depends on "+master)
        for key,h in rows:
            if key is None:continue
            if key in seen:ambiguous.add(key)
            seen.add(key)
            kind=h.signature.decode("ascii",errors="replace")
            if key.origin==name:origins[key]=kind
            elif origins.get(key)!=kind:ambiguous.add(key)
            if h.flags&0x20:types.pop(key,None)
            else:types[key]=kind
    for key in ambiguous:types.pop(key,None)
    result=NativeSession(session.profile,session.data,session.slots,types,masters_indexed=True)
    return result,{"loaded":[p.name for p in paths],"complete_dependency_chain":True,
        "issues":issues,"ambiguous_header_identities":len(ambiguous),
        "coverage":"header types only; master payload references not indexed"}
