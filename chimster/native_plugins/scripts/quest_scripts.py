"""GECK result-script source generation. Does not fabricate compiled bytecode."""
from ...quest_editor import check_id
from pathlib import Path
import json
def plan(spec):
    q=spec["id"]
    if not check_id(q):raise ValueError("invalid quest ID")
    stage_rows=spec["stages"];objective_rows=spec.get("objectives",[])
    stage_ids=[s["index"] for s in stage_rows];objective_ids=[o["index"] for o in objective_rows]
    if any(type(i) is not int or not 0<=i<=255 for i in stage_ids) or any(type(i) is not int or not 0<=i<=2147483647 for i in objective_ids):raise ValueError("invalid stage or objective")
    stages=set(stage_ids);objectives=set(objective_ids)
    if len(stages)!=len(stage_ids) or len(objectives)!=len(objective_ids):raise ValueError("duplicate stage or objective")
    def script(actions):
        if not isinstance(actions,list) or len(actions)>64:raise ValueError("invalid actions")
        lines=[]
        for a in actions:
            if not isinstance(a,dict) or "op" not in a:raise ValueError("invalid action")
            op=a["op"]
            if op=="stage" and set(a)=={"op","index"} and type(a["index"]) is int and a["index"] in stages:lines.append(f"SetStage {q} {a['index']}")
            elif op in ("display","complete") and set(a)=={"op","index","value"} and type(a["index"]) is int and a["index"] in objectives and type(a["value"]) is bool:
                cmd="SetObjectiveDisplayed" if op=="display" else "SetObjectiveCompleted"
                lines.append(f"{cmd} {q} {a['index']} {int(a['value'])}")
            elif op in ("start","stop") and set(a)=={"op"}:lines.append(("StartQuest" if op=="start" else "StopQuest")+" "+q)
            else:raise ValueError("unsupported action or missing target")
        return "\n".join(lines)+("\n" if lines else "")
    # Validate before constructing graph edges; malformed actions must never enter the graph.
    for s in stage_rows:script(s.get("actions",[]))
    # Detect indirect recursive SetStage chains in stage result scripts.
    from collections import deque
    edges={s["index"]:{a["index"] for a in s.get("actions",[]) if a.get("op")=="stage" and "index" in a and a["index"] in stages} for s in spec["stages"]}
    incoming={i:0 for i in edges}
    for targets in edges.values():
        for i in targets:incoming[i]+=1
    queue=deque(i for i,n in incoming.items() if n==0);seen=0
    while queue:
        i=queue.popleft();seen+=1
        for j in edges[i]:
            incoming[j]-=1
            if not incoming[j]:queue.append(j)
    if seen!=len(edges):raise ValueError("recursive stage action chain")
    result=[]
    for s in spec["stages"]:
        if s.get("actions"):
            if any(a.get("op")=="stage" and a.get("index")==s["index"] for a in s["actions"]):raise ValueError("self-recursive stage action")
            result.append({"slot":f"stage_{s['index']}","source":script(s["actions"])})
    for t in spec.get("topics",[]):
        if not check_id(t["id"]):raise ValueError("invalid topic")
        for i,r in enumerate(t["responses"]):
            for phase in ("begin","end"):
                if r.get(phase):result.append({"slot":f"{t['id']}_{i+1}_{phase}","source":script(r[phase])})
    if len({r["slot"].casefold() for r in result})!=len(result):raise ValueError("duplicate script slot")
    return {"quest":q,"scripts":result,"compiled":False,"scope":"GECK result script source only; compile in editor against the actual plugin"}
def export(spec,folder):
    report=plan(spec);p=Path(folder);p.mkdir(parents=True,exist_ok=False)
    for r in report["scripts"]:(p/(r["slot"]+".txt")).write_text(r["source"],encoding="ascii")
    (p/"manifest.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return report
