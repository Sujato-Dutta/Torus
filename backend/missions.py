"""Owner-reviewed objective plans and atomic multi-task dispatch."""

from pydantic import ValidationError

from . import db
from .control import ACTIVE_RUNS, approval
from .contracts import contract_signature
from .models import PlanCreate
from .runtime import approved_payload, start_expiry, start_payload
from .service import fail, owner, require


def project_signature(project):
    return db.digest({key: project.get(key) for key in ("id", "name", "goal", "root", "budget_usd", "state")})


def validate_graph(con, pid, definition):
    nodes = definition["tasks"]
    keys = [node["key"] for node in nodes]
    if len(set(keys)) != len(keys):
        fail("Plan task keys must be unique", 422)
    known = set(keys)
    for node in nodes:
        for field in ("depends_on", "dependencies"):
            if len(set(node[field])) != len(node[field]):
                fail("Plan dependencies must be unique", 422)
        if any(key not in known for key in node["depends_on"]):
            fail("Every local dependency must reference a task key in this plan", 422)
        for tid in node["dependencies"]:
            dependency = require(db.get(con, pid, "task", tid), "External dependency is not in this project")
            if dependency["state"] == "aborted":
                fail("A plan cannot depend on an aborted task")
    remaining = {node["key"]: set(node["depends_on"]) for node in nodes}
    order = []
    while remaining:
        ready = [key for key in remaining if not remaining[key]]
        if not ready:
            fail("The proposed task graph contains a dependency cycle", 422)
        for key in ready:
            order.append(key)
            remaining.pop(key)
        for dependencies in remaining.values():
            dependencies.difference_update(ready)
    return order


def plan_budget(con, pid, project, definition):
    allocated = sum(task["budget_usd"] for task in db.all_objects(con, pid, "task"))
    proposed = sum(node["budget_usd"] for node in definition["tasks"])
    if allocated + proposed > project["budget_usd"] + 1e-9:
        fail("Plan task allocations exceed the project's unallocated budget")
    return proposed


class Missions:
    def __init__(self, database, runtime):
        self.database, self.runtime = database, runtime

    def create_plan(self, actor, pid, definition):
        owner(actor)
        with self.database.transaction() as con:
            project = require(db.project(con, pid))
            if project.get("state") == "archived":
                fail("Archived projects cannot receive objective plans")
            order = validate_graph(con, pid, definition)
            allocation = plan_budget(con, pid, project, definition)
            record = {"id": db.uid(), "definition": definition, "order": order, "budget_usd": allocation,
                      "state": "waiting_approval", "created_at": db.now(), "task_ids": {}}
            payload = {"plan_id": record["id"], "project_hash": project_signature(project),
                       "definition": definition, "order": order, "budget_usd": allocation,
                       "notice": "Creates this exact task graph and allocates budgets. Does not run agents or authorize provider charges."}
            gate = approval(con, pid, "objective_plan", payload)
            record["approval_id"] = gate["id"]
            db.put(con, pid, "plan", record)
            db.event(con, pid, "owner", "plan.proposed", record)
        return record

    def commit_plan(self, actor, pid, plan_id):
        owner(actor)
        with self.database.transaction() as con:
            record = require(db.get(con, pid, "plan", plan_id))
            if record["state"] == "committed":
                return record  # A lost HTTP response must not create another graph.
            if record["state"] != "waiting_approval":
                fail("This plan cannot be committed")
            gate = require(db.get(con, pid, "approval", record["approval_id"]))
            if gate["state"] != "approved" or gate["expires_at"] <= db.now() or db.digest(gate["payload"]) != gate["payload_hash"]:
                fail("Commit requires a current approved objective plan")
            project = require(db.project(con, pid))
            if gate["payload"]["project_hash"] != project_signature(project) or record["definition"] != gate["payload"]["definition"]:
                fail("Project or plan changed; propose a fresh plan for review")
            try:
                definition = PlanCreate.model_validate(record["definition"]).model_dump(mode="json")
            except ValidationError:
                fail("Plan has invalid or expired task deadlines; propose an updated plan")
            order = validate_graph(con, pid, definition)
            plan_budget(con, pid, project, definition)
            ids = {key: db.uid() for key in order}
            nodes = {node["key"]: node for node in definition["tasks"]}
            for key in order:
                node = nodes[key]
                task = {k: v for k, v in node.items() if k not in ("key", "depends_on", "dependencies")}
                task.update(id=ids[key], dependencies=[*node["dependencies"], *[ids[dep] for dep in node["depends_on"]]],
                            plan_id=plan_id, plan_key=key, state="planned", agent_id=None, lease_until=None,
                            spent_usd=0, created_at=db.now())
                db.put(con, pid, "task", task)
                db.event(con, pid, "owner", "task.created", task)
            record.update(state="committed", task_ids=ids, committed_at=db.now())
            gate.update(state="executed", executed_at=db.now())
            db.put(con, pid, "plan", record)
            db.put(con, pid, "approval", gate)
            db.event(con, pid, "owner", "plan.committed", {"plan_id": plan_id, "task_ids": ids})
        return record

    def cancel_plan(self, actor, pid, plan_id):
        owner(actor)
        with self.database.transaction() as con:
            record = require(db.get(con, pid, "plan", plan_id))
            if record["state"] == "committed":
                fail("Committed plans retain their history; manage individual tasks instead")
            gate = require(db.get(con, pid, "approval", record["approval_id"]))
            record.update(state="cancelled", cancelled_at=db.now())
            if gate["state"] in ("pending", "approved"):
                gate.update(state="cancelled", note="Objective plan cancelled by owner")
                db.put(con, pid, "approval", gate)
            db.put(con, pid, "plan", record)
            db.event(con, pid, "owner", "plan.cancelled", {"plan_id": plan_id})
        return record

    def plans(self, actor, pid):
        owner(actor)
        with self.database.transaction() as con:
            require(db.project(con, pid))
            tasks = {task["id"]: task for task in db.all_objects(con, pid, "task")}
            records = db.all_objects(con, pid, "plan")
            for record in records:
                gate = require(db.get(con, pid, "approval", record["approval_id"]))
                record["approval_state"] = "expired" if gate["state"] in ("pending", "approved") and gate["expires_at"] <= db.now() else gate["state"]
                states = [tasks[tid]["state"] for tid in record["task_ids"].values()]
                record["progress"] = {"accepted": states.count("done"), "total": len(record["definition"]["tasks"]),
                                      "aborted": states.count("aborted"), "complete": bool(states) and all(state == "done" for state in states)}
        return records

    def create_dispatch(self, actor, pid, data):
        owner(actor)
        with self.database.transaction() as con:
            record = {"id": db.uid(), "name": data["name"], "state": "waiting_approval", "created_at": db.now()}
            runs, starts = [], []
            for item in data["runs"]:
                task = require(db.get(con, pid, "task", item["task_id"]))
                if any(require(db.get(con, pid, "task", dep))["state"] == "aborted" for dep in task["dependencies"]):
                    fail("Dispatch includes a task with an aborted prerequisite")
                run = self.runtime.prepare(con, pid, item, make_approval=False)
                files = require(db.get(con, pid, "run_files", run["id"]))["files"]
                starts.append(start_payload(run, files))
                runs.append(run)
            gate = approval(con, pid, "dispatch", {"dispatch_id": record["id"], "name": data["name"],
                            "starts": starts, "max_cost_usd": sum(run["max_cost_usd"] for run in runs),
                            "notice": "Approves all listed provider disclosures, isolated snapshots, commands and caps. Dependencies require owner acceptance. No automatic upstream file transfer or integration."},
                            expires_at=max(start_expiry(run) for run in runs))
            record.update(run_ids=[run["id"] for run in runs], approval_id=gate["id"], max_cost_usd=gate["payload"]["max_cost_usd"])
            for run in runs:
                run.update(approval_id=gate["id"], dispatch_id=record["id"])
                db.put(con, pid, "run", run)
            db.put(con, pid, "dispatch", record)
            db.event(con, pid, "owner", "dispatch.prepared", record)
        return record

    def dispatches(self, actor, pid):
        owner(actor)
        with self.database.transaction() as con:
            require(db.project(con, pid))
            records = db.all_objects(con, pid, "dispatch")
            for record in records:
                runs = [require(db.get(con, pid, "run", rid)) for rid in record["run_ids"]]
                states = [run["state"] for run in runs]
                accepted = sum(require(db.get(con, pid, "task", run["task_id"]))["state"] == "done" for run in runs)
                record["progress"] = {"accepted": accepted, "total": len(runs), "spent_usd": sum(run["spent_usd"] for run in runs),
                                      "active": sum(state in ACTIVE_RUNS for state in states),
                                      "needs_attention": sum(state in ("paused", "failed", "interrupted", "cancelled") for state in states)}
                gate = require(db.get(con, pid, "approval", record["approval_id"]))
                record["approval_state"] = gate["state"]
                if record["state"] in ("cancelled", "rejected"):
                    phase = record["state"]
                elif record["state"] == "waiting_approval":
                    phase = "expired" if gate["expires_at"] <= db.now() else gate["state"]
                elif accepted == len(runs):
                    phase = "done"
                elif any(state in ("running", "waiting_tool_approval", "pausing", "cancelling") for state in states):
                    phase = "running"
                elif record["progress"]["needs_attention"]:
                    phase = "needs_attention"
                else:
                    phase = "review" if all(state == "completed" for state in states) else "queued"
                record["phase"] = phase
        return records

    def cancel_dispatch(self, actor, pid, dispatch_id):
        owner(actor)
        stopping = []
        with self.database.transaction() as con:
            record = require(db.get(con, pid, "dispatch", dispatch_id))
            gate = require(db.get(con, pid, "approval", record["approval_id"]))
            for rid in record["run_ids"]:
                run = require(db.get(con, pid, "run", rid))
                if run["state"] in ("completed", "cancelled"):
                    continue
                active = run["state"] in ("running", "waiting_tool_approval", "pausing", "cancelling")
                run.update(state="cancelling" if active else "cancelled", blocked_reason="Dispatch cancelled by owner")
                if active:
                    stopping.append(rid)
                db.put(con, pid, "run", run)
            for pending in db.all_objects(con, pid, "approval"):
                if pending["state"] == "pending" and pending["kind"] in ("tool", "run_start") and pending.get("run_id") in record["run_ids"]:
                    pending.update(state="cancelled", note="Dispatch cancelled by owner")
                    db.put(con, pid, "approval", pending)
            if gate["state"] in ("pending", "approved"):
                gate.update(state="cancelled", note="Dispatch cancelled by owner")
                db.put(con, pid, "approval", gate)
            record.update(state="cancelled", cancelled_at=db.now())
            db.put(con, pid, "dispatch", record)
            db.event(con, pid, "owner", "dispatch.cancelled", {"dispatch_id": dispatch_id, "stopping_runs": stopping})
        for rid in stopping:
            with self.runtime.lock:
                sandbox = self.runtime.inflight.get(rid, {}).get("sandbox")
            if sandbox:
                sandbox.stop()
        return record


def review_dispatch(con, pid, gate, verdict):
    """Called inside the approval transaction: all queue, or none queue."""
    record = require(db.get(con, pid, "dispatch", gate["payload"]["dispatch_id"]))
    if record["state"] != "waiting_approval":
        fail("Dispatch is no longer waiting for approval")
    for rid in record["run_ids"]:
        run = require(db.get(con, pid, "run", rid))
        if run["state"] != "waiting_approval" or run["approval_id"] != gate["id"]:
            fail("A dispatch member changed; cancel and prepare a fresh dispatch")
        task = require(db.get(con, pid, "task", run["task_id"]))
        if verdict == "approved" and contract_signature(task) != run["contract_hash"]:
            fail("A dispatch task contract changed; cancel and prepare a fresh dispatch")
        files = require(db.get(con, pid, "run_files", rid))["files"]
        if start_payload(run, files) != approved_payload(gate, rid):
            fail("Dispatch start permissions or file checkpoint changed")
        run["state"] = "queued" if verdict == "approved" else "cancelled"
        db.put(con, pid, "run", run)
    record["state"] = "queued" if verdict == "approved" else "rejected"
    db.put(con, pid, "dispatch", record)
