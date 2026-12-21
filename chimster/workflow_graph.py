"""Project-local dependency graphs with atomic, content-addressed stage receipts.

The plan is inert JSON, never executable code. Every step calls a registered
Chimster production adapter and publishes through its existing proposal gate.
"""
import hashlib
import json
import re
import time
from .project import identifier, read_json
from .mcp_production_jobs import OPERATIONS
from .mcp_production import LIMIT,VALIDATION_OPERATIONS

# Explicit adapter contracts; auxiliary inputs and multi-output bundles are
# resolved during preflight, rather than guessing names from an AI response.
CONTRACTS = {
    "mesh-native-nif": ({"mesh"}, {"": "mesh"}),
    "mesh-create": ({"other"}, {"": "mesh"}),
    "mesh-model": ({"mesh"}, {"": "mesh"}),
    "mesh-lod": ({"mesh"}, {"": "mesh"}),
    "mesh-preview": ({"mesh"}, {"": "texture"}),
    "scene-render": ({"scene"}, {"": "texture"}),
    "native-build": ({"records", "quest"}, {"": "plugin", ".ids": "ledger"}),
    "navmesh": (None, {"": "other"}),
    "font": (None, {"": "other"}),
    "fuz": ({"audio"}, {"": "audio"}),
    "audio-normalize": ({"audio"}, {"": "audio"}),
    "validate-quest": ({"quest","other"}, {"": "other"}),
    "validate-interior": ({"interior","other"}, {"": "other"}),
    "validate-papyrus": ({"other"}, {"": "other"}),
    "validate-legacy-script": ({"other"}, {"": "other"}),
    "validate-world": ({"plugin"}, {"": "other"}),
    "texture-synthesize": ({"texture"}, {".height": "texture", ".normal": "texture",
        ".roughness": "texture", ".metallic": "texture", ".occlusion": "texture",
        ".emissive_candidate": "texture", ".light_candidate": "texture"}),
    "texture-material": ({"texture"}, {".n.png": "texture", ".n.dds": "texture",
                                               ".s.png": "texture", ".s.dds": "texture"}),
}
PLAN_LIMIT = 128 * 1024
RECEIPT_LIMIT = 32 * 1024

def plan_bytes(spec):
    raw=json.dumps(spec,sort_keys=True,ensure_ascii=True,separators=(",", ":"),allow_nan=False).encode("ascii")
    if len(raw)>PLAN_LIMIT:raise ValueError("workflow plan size limit")
    return raw

def sha(value):
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value):
        raise ValueError("invalid content hash")
    return value

def list_ids(value, limit):
    if not isinstance(value, list) or len(value) > limit:
        raise ValueError("invalid identifier list")
    result = [identifier(i) for i in value]
    if len(set(i.casefold() for i in result)) != len(result):
        raise ValueError("duplicate identifier")
    return result

class Graph:
    def __init__(self, project, plan_id, available, *, candidate=None):
        self.project = project
        self.plan_id = identifier(plan_id)
        self.available = set(available) & OPERATIONS
        self.manifest = project.read()
        self.persisted = candidate is None
        if candidate is None:
            a = self.manifest["artifacts"].get(plan_id)
            if not a or a["kind"] != "other":
                raise ValueError("workflow plan must be a JSON other artifact")
            self.plan_sha = a["sha256"]
            spec = read_json(project._object(a), PLAN_LIMIT)
        else:
            if any(k.casefold()==plan_id.casefold() for k in self.manifest["artifacts"]):
                raise ValueError("candidate plan ID already exists")
            raw=plan_bytes(candidate)
            self.plan_sha=hashlib.sha256(raw).hexdigest()
            spec=candidate
        if not isinstance(spec, dict) or set(spec) != {"schema", "inputs", "steps"} or type(spec["schema"]) is not int or spec["schema"] != 1:
            raise ValueError("invalid workflow schema")
        if not isinstance(spec["inputs"], dict) or len(spec["inputs"]) > 128:
            raise ValueError("invalid workflow inputs")
        self.external = {identifier(k): sha(v) for k, v in spec["inputs"].items()}
        if len(set(k.casefold() for k in self.external)) != len(self.external):
            raise ValueError("duplicate workflow inputs")
        if not isinstance(spec["steps"], list) or not 1 <= len(spec["steps"]) <= 64:
            raise ValueError("workflow step budget")
        self.steps = {}
        self.claims = {}
        reserved = {plan_id.casefold(), *(k.casefold() for k in self.external)}
        for step in spec["steps"]:
            required = {"id", "operation", "input", "output"}
            if not isinstance(step, dict) or not required <= step.keys() or set(step) - required - {"depends_on", "aux_id", "master_ids", "edits_json"}:
                raise ValueError("invalid workflow step")
            key = identifier(step["id"])
            if key.casefold() in {k.casefold() for k in self.steps}:
                raise ValueError("duplicate step ID")
            op = step["operation"]
            if not isinstance(op, str) or op not in CONTRACTS:
                raise ValueError("unsupported workflow adapter")
            source, output = identifier(step["input"]), identifier(step["output"])
            aux = identifier(step["aux_id"]) if "aux_id" in step else None
            masters = list_ids(step.get("master_ids", []), 4)
            edit = step.get("edits_json")
            if (masters and op not in ("native-build","validate-world") or aux is not None and op not in ("fuz", "texture-material", "texture-synthesize", "mesh-native-nif")
                    or (op == "texture-material" and aux is None)
                    or (op == "mesh-model" and (not isinstance(edit, str) or len(edit) > 65536))
                    or (op != "mesh-model" and "edits_json" in step)):
                raise ValueError("invalid adapter parameters")
            output_kinds = {identifier(output+s): kind for s,kind in CONTRACTS[op][1].items()}
            receipt = identifier("workflow."+plan_id+"."+key)
            if receipt.casefold() in {k.casefold() for k in set(output_kinds)|{output}}:
                raise ValueError("workflow receipt collision")
            # Some adapters reserve their base ID even when publishing suffixes.
            for claim in set(output_kinds) | {receipt, output}:
                if claim.casefold() in reserved:
                    raise ValueError("workflow artifact ID collision")
                reserved.add(claim.casefold())
            for claim, kind in output_kinds.items():
                self.claims[claim] = (key, kind)
            args = {"operation": op, "id": source, "output_id": output}
            if aux is not None:args["aux_id"] = aux
            if masters:args["master_ids"] = masters
            if edit is not None:args["edits_json"] = edit
            self.steps[key] = {"args": args, "receipt": receipt, "outputs": output_kinds,
                               "inputs": [source]+([aux] if aux is not None else [])+masters,
                               "deps": set(list_ids(step.get("depends_on", []),64))}
        for key, step in self.steps.items():
            op = step["args"]["operation"]
            for index, inp in enumerate(step["inputs"]):
                if inp in self.claims:
                    owner, kind = self.claims[inp]
                    step["deps"].add(owner)
                elif inp in self.external:
                    kind = self.manifest["artifacts"].get(inp, {}).get("kind")
                else:raise ValueError("unbound workflow input")
                if index == 0:
                    allowed = CONTRACTS[op][0]
                elif "aux_id" in step["args"]:
                    allowed = {"texture"} if op == "texture-material" else {"other"} if op in ("texture-synthesize","mesh-native-nif") else None
                else:allowed = {"plugin"}
                if kind is not None and allowed is not None and kind not in allowed:
                    raise ValueError("adapter input kind mismatch")
            if key in step["deps"] or not step["deps"] <= self.steps.keys():
                raise ValueError("invalid workflow dependency")
        remaining = set(self.steps)
        self.order = []
        while remaining:
            ready = sorted(k for k in remaining if self.steps[k]["deps"] <= set(self.order))
            if not ready:raise ValueError("workflow dependency cycle")
            self.order.extend(ready);remaining.difference_update(ready)

    def _verified(self, key):
        a = self.manifest["artifacts"].get(key)
        if not a:raise ValueError("missing artifact")
        self.project._object(a)
        return a

    def _binding(self, key):
        step = self.steps[key]
        return {"schema": 1, "plan_id": self.plan_id, "plan_sha256": self.plan_sha,
                "step_id": key, "operation": step["args"]["operation"],
                "input_sha256": {k:self._verified(k)["sha256"] for k in step["inputs"]},
                "dependency_receipts": {d:self._verified(self.steps[d]["receipt"])["sha256"] for d in sorted(step["deps"])}}

    def status(self):
        artifacts = self.manifest["artifacts"]
        by_fold = {k.casefold() for k in artifacts}
        bad = set()
        for key,h in self.external.items():
            try:
                if self._verified(key)["sha256"] != h:bad.add(key)
            except (ValueError,OSError):bad.add(key)
        rows = {}
        for key in self.order:
            step = self.steps[key]; reason = None
            dep_states = [rows[d]["state"] for d in step["deps"]]
            if any(x=="blocked" for x in dep_states):reason = "dependency blocked"
            elif any(inp in bad for inp in step["inputs"]):reason = "pinned input missing, changed or corrupt"
            elif step["receipt"] in artifacts:
                try:
                    if any(x!="completed" for x in dep_states):raise ValueError("dependency incomplete")
                    r = read_json(self.project._object(self._verified(step["receipt"])), RECEIPT_LIMIT)
                    expected = {k:self._verified(k) for k in step["outputs"]}
                    if any(expected[k]["kind"] != kind for k,kind in step["outputs"].items()):
                        raise ValueError("output kind mismatch")
                    if r != {**self._binding(key), "outputs": expected}:raise ValueError("receipt mismatch")
                except (ValueError,KeyError,OSError,TypeError):reason = "stage receipt or output changed/corrupt"
                else:
                    if step["args"]["operation"] in VALIDATION_OPERATIONS:
                        try:
                            report_id=step["args"]["output_id"]
                            report=read_json(self.project._object(expected[report_id]),LIMIT)
                            if report.get("schema")!=1 or type(report.get("passed")) is not bool:
                                raise ValueError("invalid validation report")
                        except (ValueError,OSError,KeyError,TypeError,AttributeError):
                            rows[key]={"id":key,"state":"blocked","reason":"invalid validation report","outputs":list(step["outputs"])}
                            continue
                        if not report["passed"]:
                            rows[key]={"id":key,"state":"blocked","reason":"validation gate failed",
                                       "report_id":report_id,"outputs":list(step["outputs"]),"receipt":step["receipt"]}
                            continue
                    rows[key] = {"id":key,"state":"completed","operation":step["args"]["operation"],
                                 "dependencies":sorted(step["deps"]),"outputs":list(step["outputs"]),
                                 "output_sha256":{k:a["sha256"] for k,a in expected.items()},"receipt":step["receipt"]}
                    continue
            elif any(k.casefold() in by_fold for k in set(step["outputs"])|{step["receipt"], step["args"]["output_id"]}):
                reason = "output occupied without matching receipt"
            elif step["args"]["operation"] not in self.available:reason = "production adapter unavailable"
            if reason:state = "blocked"
            else:state = "ready" if all(x=="completed" for x in dep_states) else "waiting"
            rows[key] = {"id":key, "state":state, "operation":step["args"]["operation"],
                         "dependencies":sorted(step["deps"]), "outputs":list(step["outputs"])}
            if reason:rows[key]["reason"]=reason
        ready = [k for k in self.order if rows[k]["state"]=="ready"]
        complete = all(row["state"]=="completed" for row in rows.values())
        return {"plan_id":self.plan_id, "plan_sha256":self.plan_sha,
                "revision":self.manifest["revision"], "state":"completed" if complete else "ready" if ready else "blocked",
                "steps":list(rows.values()), "next":ready[0] if ready else None}

    def stage(self, production, revision, step_id=None, jobs=None):
        production.pending = None
        if not self.persisted:raise ValueError("persist the verified plan before staging")
        state = self.status()
        if revision != state["revision"] or self.project.read()["revision"] != revision:
            raise ValueError("stale workflow revision")
        key = step_id if step_id is not None else state["next"]
        if key is None or not any(r["id"]==key and r["state"]=="ready" for r in state["steps"]):
            raise ValueError("workflow step is not ready")
        step = self.steps[key]
        try:
            if jobs is None:
                q = production.preview(**step["args"], revision=revision)
            else:
                j = jobs.start({**step["args"], "revision":revision})["job_id"]
                while jobs.status(j)["state"] in ("queued","running","cancelling"):
                    time.sleep(.05)
                q = jobs.collect(j)
                if "outputs" not in q:
                    jobs.discard(j)
                    raise ValueError("isolated workflow stage failed or was cancelled")
            metadata = {a["id"]:{k:v for k,v in a.items() if k!="id"} for a in q["outputs"]}
            if {k:a["kind"] for k,a in metadata.items()} != step["outputs"]:
                raise ValueError("adapter output contract mismatch")
            raw = json.dumps({**self._binding(key), "outputs":metadata},sort_keys=True,
                             separators=(",", ":"),allow_nan=False).encode("ascii")
            if len(raw)>RECEIPT_LIMIT or sum(a["size"] for a in q["outputs"])+len(raw)>LIMIT:
                raise ValueError("workflow receipt/output budget")
            name = "generated-"+step["receipt"]+".json"
            q["outputs"].append({"id":step["receipt"],"kind":"other","filename":name,
                                 "size":len(raw),"sha256":hashlib.sha256(raw).hexdigest()})
            if production.pending:
                production.pending[2].append((step["receipt"],"other",name,raw))
            q["workflow"] = {"plan_id":self.plan_id,"step_id":key,"receipt":step["receipt"]}
            return q
        except Exception:
            production.pending = None
            raise

def run(project, plan_id, available, plan_sha256, max_steps=64):
    """Explicit locally-authorized execution through isolated staging."""
    from .mcp_operations import CreationSession
    from .mcp_production import Production
    from .mcp_production_jobs import ProductionJobs
    sha(plan_sha256)
    if type(max_steps) is not int or not 1 <= max_steps <= 64:raise ValueError("invalid step limit")
    production = Production(project, CreationSession(project, True), True)
    jobs = ProductionJobs(production)
    commits = []
    try:
        for _ in range(max_steps):
            g = Graph(project, plan_id, available)
            if g.plan_sha != plan_sha256:raise ValueError("workflow plan changed")
            status = g.status()
            if not status["next"]:break
            q = g.stage(production, status["revision"], jobs=jobs)
            applied = production.apply(q["proposal_token"])
            commits.append({"step_id":q["workflow"]["step_id"],"revision":applied["revision"]})
        result = Graph(project,plan_id,available)
        if result.plan_sha != plan_sha256:raise ValueError("workflow plan changed")
        return {**result.status(), "commits":commits}
    finally:jobs.close()

