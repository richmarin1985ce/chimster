"""Read-only recursive master type index; no automatic file modification."""
from .native_parser import parse, subrecords
from .record_graph import Slots
from .native_catalog import inspect_node
from .loadorder import plugin_name
import struct
import zlib

def index_masters(profile,directory,roots):
    roots=tuple(plugin_name(n) for n in roots)
    if len(set(roots))!=len(roots):raise ValueError("Duplicate master root")
    rank={n:i for i,n in enumerate(roots)}
    files={}
    for p in directory.iterdir():
        if p.is_file() and p.suffix.lower() in (".esm",".esp",".esl"):
            name=plugin_name(p.name)
            if name in files:raise ValueError("Ambiguous master filename: "+name)
            files[name]=p
    types={}
    records={}
    loaded=set()
    failed=set()
    origin_types={}
    active=set()
    issues=[]
    provenance={}
    ambiguous=set()
    # If any dependency chain is incomplete, its unseen records could override
    # even a successfully parsed master. Never advertise partial winners as
    # trusted reference targets.
    fatal={"cycle","missing-master","unreadable-master","master-order-conflict"}
    def visit(name,depth=0,root=None):
        if depth>254:raise ValueError("master nesting limit")
        name=plugin_name(name)
        if root is None:root=name
        if name in active:
            issues.append(("cycle",name));return
        if rank.get(name,-1)>rank[root]:
            issues.append(("master-order-conflict",root,name))
        if name in loaded or name in failed:return
        if name not in files:
            issues.append(("missing-master",name));failed.add(name);return
        active.add(name)
        try:
            nodes=parse(profile,files[name].read_bytes())
            if not nodes or nodes[0].signature!=b"TES4":
                raise ValueError("wrong header")
            masters=[raw.rstrip(b"\0").decode("cp1252") for tag,raw in subrecords(profile,nodes[0]) if tag==b"MAST"]
            slots=Slots(name,masters)
            for master in masters:visit(master,depth+1,root)
            if any(plugin_name(master) not in loaded for master in masters):
                raise ValueError("missing or invalid transitive dependency")
            local={}
            local_records={}
            local_ambiguous=set()
            local_origins={}
            def walk(records):
                for node in records:
                    if node.signature==b"GRUP":walk(node.children)
                    elif node.signature in (b"TES3",b"TES4"):
                        raise ValueError("Unexpected second plugin header")
                    else:
                        key=slots.decode(struct.unpack_from("<I",node.header,12)[0])
                        if key is None:raise ValueError("null record identity")
                        if key is not None:
                            if key in local:
                                issues.append(("duplicate-identity",name,str(key)))
                                local_ambiguous.add(key)
                            kind=node.signature.decode("ascii")
                            if key.origin==name:
                                local_origins[key]=kind
                            elif origin_types.get(key)!=kind:
                                issues.append(("missing-override-origin" if key not in origin_types else "override-type-conflict",name,str(key),kind))
                                local_ambiguous.add(key)
                            deleted=bool(struct.unpack_from("<I",node.header,8)[0]&0x20)
                            local[key]=None if deleted else kind
                            if deleted:local_records[key]=None
                            else:
                                try:local_records[key]=inspect_node(profile,node,slots)
                                except (ValueError,struct.error,zlib.error) as exc:
                                    local_records[key]={"edges":[],"opaque":[-1]}
                                    ambiguous.add(key)
                                    issues.append(("unreadable-record",name,str(key),str(exc)))
            walk(nodes[1:])
            ambiguous.update(local_ambiguous)
            origin_types.update(local_origins)
            for key,kind in local.items():
                provenance.setdefault(key,[]).append((name,kind))
            types.update(local)
            records.update(local_records)
            loaded.add(name)
        except (OSError,ValueError,struct.error,zlib.error) as exc:
            issues.append(("unreadable-master",name,str(exc)))
            failed.add(name)
        finally:active.remove(name)
    for name in roots:visit(name)
    complete=not any(issue[0] in fatal for issue in issues)
    trusted={k:v for k,v in types.items() if v is not None and k not in ambiguous} if complete else {}
    return trusted,{"loaded":sorted(loaded),"issues":issues,
                    "records":{k:records[k] for k in trusted},
                    "provenance":provenance,"ambiguous":sorted(ambiguous),
                    "complete_dependency_chain":complete}
