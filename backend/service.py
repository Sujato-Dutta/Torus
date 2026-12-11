"""Project operations and invariants, independent of the HTTP transport."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException

from . import db
from .context import build_passport, current, visible


def fail(message, status=409):
    raise HTTPException(status, message)


def require(value, message="Object not found"):
    if value is None:
        fail(message, 404)
    return value


def owner(actor):
    if actor["id"] != "owner":
        fail("This operation requires the human project owner", 403)


def scoped(actor, project_id):
    if actor["id"] != "owner" and actor["project_id"] != project_id:
        fail("Project access denied", 403)


def task_access(actor, task):
    if actor["id"] != "owner" and task.get("agent_id") != actor["id"]:
        fail("Task is outside this agent's assignment", 403)


def active_lease(task):
    return bool(task.get("lease_until") and task["lease_until"] > db.now())


def task_signature(task):
    return db.digest(task)


class Service:
    def __init__(self, database):
        self.database = database

    def authenticate(self, token, owner_token):
        if secrets.compare_digest(token.encode(), owner_token.encode()):
            return {"id": "owner", "role": "owner"}
        with self.database.transaction() as con:
            row = con.execute("SELECT agent_id,project_id FROM credentials WHERE token_hash=?",
                              (hashlib.sha256(token.encode()).hexdigest(),)).fetchone()
            if row:
                return {"id": row[0], "project_id": row[1], "role": "agent"}
        fail("Invalid access token", 401)

    def projects(self, actor):
        owner(actor)
        with self.database.transaction() as con:
            import json
            return [json.loads(r[0]) for r in con.execute("SELECT torus_open(body) FROM projects ORDER BY rowid DESC")]

    def create_project(self, actor, data):
        owner(actor)
        body = {"id": db.uid(), **data, "created_at": db.now(), "state": "active"}
        with self.database.transaction() as con:
            con.execute("INSERT INTO projects VALUES(?,torus_seal(?))", (body["id"], db.canonical(body)))
            db.event(con, body["id"], actor["id"], "project.created", body)
        return body

    def snapshot(self, actor, project_id):
        owner(actor)
        with self.database.transaction() as con:
            project = require(db.project(con, project_id), "Project not found")
            records = db.events(con, project_id)
            snapshot = {"project": project, **{kind + "s": db.all_objects(con, project_id, kind)
                    for kind in ("agent", "task", "claim", "artifact", "handoff", "import", "run", "approval", "negotiation")},
                    "events": records, "audit_valid": db.verify_events(records)}
            for agent in snapshot["agents"]:
                agent["execution_available"] = agent["provider"] in ("openai", "anthropic", "gemini", "codex", "claude")
            return snapshot

    def create_agent(self, actor, project_id, data):
        owner(actor)
        token = secrets.token_urlsafe(32)
        body = {"id": db.uid(), **data, "project_id": project_id, "created_at": db.now(),
                "access_mode": "scoped_api", "execution_available": data["provider"] in ("openai", "anthropic", "gemini", "codex", "claude")}
        with self.database.transaction() as con:
            require(db.project(con, project_id), "Project not found")
            db.put(con, project_id, "agent", body)
            con.execute("INSERT INTO credentials VALUES(?,?,?)",
                        (hashlib.sha256(token.encode()).hexdigest(), body["id"], project_id))
            db.event(con, project_id, actor["id"], "agent.enrolled", body)
        return {**body, "token": token}

    def revoke_agent(self, actor, project_id, agent_id):
        owner(actor)
        with self.database.transaction() as con:
            agent = require(db.get(con, project_id, "agent", agent_id))
            con.execute("DELETE FROM credentials WHERE agent_id=?", (agent_id,))
            agent["revoked"] = True
            db.put(con, project_id, "agent", agent)
            for task in db.all_objects(con, project_id, "task"):
                if task.get("agent_id") == agent_id and task["state"] == "running":
                    task.update(state="paused", lease_until=None)
                    db.put(con, project_id, "task", task)
            from .control import ACTIVE_RUNS
            for run in db.all_objects(con, project_id, "run"):
                if run["agent_id"] == agent_id and run["state"] in ACTIVE_RUNS:
                    run["state"] = "cancelling" if run["state"] in ("running", "waiting_tool_approval", "pausing") else "cancelled"
                    db.put(con, project_id, "run", run)
            db.event(con, project_id, actor["id"], "agent.revoked", {"agent_id": agent_id})
        return agent

    def create_task(self, actor, project_id, data):
        owner(actor)
        with self.database.transaction() as con:
            project = require(db.project(con, project_id))
            if project.get("state") == "archived":
                fail("Archived projects cannot receive new work")
            tasks = db.all_objects(con, project_id, "task")
            if len(set(data["dependencies"])) != len(data["dependencies"]):
                fail("Duplicate dependencies", 422)
            for dep in data["dependencies"]:
                require(db.get(con, project_id, "task", dep), "Dependency must be an existing task in this project")
            if sum(t["budget_usd"] for t in tasks) + data["budget_usd"] > project["budget_usd"] + 1e-9:
                fail("Task allocations exceed the project budget")
            task = {"id": db.uid(), **data, "state": "planned", "agent_id": None,
                    "lease_until": None, "spent_usd": 0, "created_at": db.now()}
            db.put(con, project_id, "task", task)
            db.event(con, project_id, actor["id"], "task.created", task)
        return task

    def list_tasks(self, actor, project_id):
        scoped(actor, project_id)
        with self.database.transaction() as con:
            require(db.project(con, project_id))
            return [t for t in db.all_objects(con, project_id, "task")
                    if actor["id"] == "owner" or t["agent_id"] == actor["id"]]

    def lease(self, actor, project_id, task_id, data):
        # Only an owner assigns work; agents can renew their existing assignments.
        scoped(actor, project_id)
        with self.database.transaction() as con:
            task = require(db.get(con, project_id, "task", task_id))
            agent = require(db.get(con, project_id, "agent", data["agent_id"]))
            if task.get("deadline") and datetime.fromisoformat(task["deadline"]) <= datetime.now(timezone.utc):
                fail("Task deadline has passed; update it before leasing")
            if agent.get("revoked"):
                fail("Agent access was revoked", 403)
            if actor["id"] != "owner":
                task_access(actor, task)
                if data["agent_id"] != actor["id"]:
                    fail("Agents cannot delegate assignments", 403)
            if task["state"] not in ("planned", "paused", "running"):
                fail("Task cannot be leased in its current state")
            if active_lease(task) and task["agent_id"] != data["agent_id"]:
                fail("Task already has an active lease")
            for dep in task["dependencies"]:
                if require(db.get(con, project_id, "task", dep))["state"] != "done":
                    fail("Dependencies must be accepted before execution")
            if task["spent_usd"] >= task["budget_usd"]:
                fail("Task budget is exhausted")
            from .orchestration import admission
            reason = admission(con, project_id, agent, task)
            if reason:
                fail(reason)
            task["executor_ids"] = sorted(set(task.get("executor_ids", [])) | {data["agent_id"]})
            task.update(agent_id=data["agent_id"], state="running",
                        lease_until=(datetime.now(timezone.utc) + timedelta(minutes=data["minutes"])).isoformat())
            db.put(con, project_id, "task", task)
            db.event(con, project_id, actor["id"], "task.leased", {"task_id": task_id, "agent_id": task["agent_id"], "lease_until": task["lease_until"]})
        return task

    def transition(self, actor, project_id, task_id, data):
        scoped(actor, project_id)
        with self.database.transaction() as con:
            task = require(db.get(con, project_id, "task", task_id))
            task_access(actor, task)
            state = data["state"]
            transitions = {"planned": {"aborted"}, "running": {"paused", "review", "aborted"},
                           "paused": {"aborted"}, "review": {"done", "planned", "aborted"}}
            if state not in transitions.get(task["state"], set()):
                fail("Invalid task state transition")
            if state in ("done", "planned", "aborted"):
                owner(actor)
            elif actor["id"] != "owner" and not active_lease(task):
                fail("Renew the expired lease before updating task state")
            if state == "done":
                evidence = db.all_objects(con, project_id, "artifact")
                for index in range(len(task["acceptance"])):
                    candidates = [a for a in evidence if a["task_id"] == task_id and a["acceptance_index"] == index
                                  and a.get("acceptance_revision", 0) == task.get("acceptance_revision", 0)]
                    latest = candidates[-1] if candidates else None
                    if not latest or latest["verification"] != "verified" or hashlib.sha256(latest["content"].encode()).hexdigest() != latest["content_hash"]:
                        fail("Each criterion needs its latest evidence verified in the current acceptance revision")
                from .orchestration import assert_consensus
                assert_consensus(con, project_id, task)
            if state == "planned":
                task["acceptance_revision"] = task.get("acceptance_revision", 0) + 1
            task.update(state=state, lease_until=None)
            db.put(con, project_id, "task", task)
            db.event(con, project_id, actor["id"], "task." + state, {"task_id": task_id, "note": data["note"]})
        return task

    def add_evidence(self, actor, project_id, task_id, data):
        scoped(actor, project_id)
        with self.database.transaction() as con:
            task = require(db.get(con, project_id, "task", task_id))
            task_access(actor, task)
            if task["state"] in ("done", "aborted"):
                fail("Closed tasks cannot receive new evidence")
            if actor["id"] != "owner" and (task["state"] != "running" or not active_lease(task)):
                fail("Evidence submission requires an active task lease")
            if data["acceptance_index"] >= len(task["acceptance"]):
                fail("Acceptance criterion does not exist", 422)
            body = {"id": db.uid(), **data, "task_id": task_id, "source_actor": actor["id"],
                    "acceptance_revision": task.get("acceptance_revision", 0),
                    "content_hash": hashlib.sha256(data["content"].encode()).hexdigest(),
                    "verification": "pending", "created_at": db.now()}
            db.put(con, project_id, "artifact", body)
            db.event(con, project_id, actor["id"], "evidence.submitted", body)
        return body

    def read_evidence(self, actor, project_id, artifact_id):
        scoped(actor, project_id)
        with self.database.transaction() as con:
            source = require(db.get(con, project_id, "artifact", artifact_id))
            if actor["id"] != "owner":
                assigned = [t for t in db.all_objects(con, project_id, "task") if t["agent_id"] == actor["id"]]
                relevant = {t["id"] for t in assigned}
                pending = [d for t in assigned for d in t["dependencies"]]
                while pending:
                    tid = pending.pop()
                    if tid in relevant:
                        continue
                    relevant.add(tid)
                    dependency = db.get(con, project_id, "task", tid)
                    if dependency:
                        pending.extend(dependency["dependencies"])
                own = source["source_actor"] == actor["id"] and source["task_id"] in {t["id"] for t in assigned}
                authorized = source["verification"] == "verified" and any(
                    c["artifact_id"] == artifact_id and c["task_id"] in relevant and current(c) and visible(c, actor["id"])
                    for c in db.all_objects(con, project_id, "claim"))
                if not own and not authorized:
                    fail("Evidence is outside the current task and claim scope", 403)
            if hashlib.sha256(source["content"].encode()).hexdigest() != source["content_hash"]:
                fail("Evidence integrity check failed")
        return source

    def review_evidence(self, actor, project_id, artifact_id, data):
        owner(actor)
        with self.database.transaction() as con:
            body = require(db.get(con, project_id, "artifact", artifact_id))
            if body["verification"] != "pending":
                fail("Evidence has already been reviewed; submit a new artifact")
            if hashlib.sha256(body["content"].encode()).hexdigest() != body["content_hash"]:
                fail("Source content hash mismatch; evidence cannot be reviewed")
            body.update(verification=data["verdict"], reviewed_by=actor["id"], review_note=data["note"])
            db.put(con, project_id, "artifact", body)
            db.event(con, project_id, actor["id"], "evidence." + data["verdict"], {"artifact_id": artifact_id, "note": data["note"]})
        return body

    def create_claim(self, actor, project_id, data):
        scoped(actor, project_id)
        from .workspace import relative_path
        data["file_refs"] = [relative_path(path) for path in data.get("file_refs", [])]
        with self.database.transaction() as con:
            task = require(db.get(con, project_id, "task", data["task_id"]))
            task_access(actor, task)
            artifact = require(db.get(con, project_id, "artifact", data["artifact_id"]))
            if artifact["task_id"] != task["id"]:
                fail("Claim evidence must belong to the same task")
            for agent_id in data["allowed_agents"]:
                require(db.get(con, project_id, "agent", agent_id), "Unknown visibility scope")
            if data["expires_at"]:
                try:
                    expiry = datetime.fromisoformat(data["expires_at"])
                    if expiry.tzinfo is None or expiry <= datetime.now(timezone.utc):
                        raise ValueError()
                    data["expires_at"] = expiry.astimezone(timezone.utc).isoformat()
                except ValueError:
                    fail("Expiry must be a future timezone-aware ISO timestamp", 422)
            if data["supersedes"]:
                old = require(db.get(con, project_id, "claim", data["supersedes"]))
                if old["task_id"] != task["id"] or old["superseded_by"]:
                    fail("Supersession must replace the current claim in this task")
                if actor["id"] != "owner" and not visible(old, actor["id"]):
                    fail("Claim access denied", 403)
            body = {"id": db.uid(), **data, "verification": "pending", "confidence": "unverified",
                    "superseded_by": None, "source_actor": actor["id"], "created_at": db.now()}
            db.put(con, project_id, "claim", body)
            db.event(con, project_id, actor["id"], "memory.proposed", body)
        return body

    def review_claim(self, actor, project_id, claim_id, data):
        owner(actor)
        with self.database.transaction() as con:
            claim = require(db.get(con, project_id, "claim", claim_id))
            if claim["verification"] != "pending":
                fail("Claim has already been reviewed; propose a superseding claim")
            artifact = require(db.get(con, project_id, "artifact", claim["artifact_id"]))
            if data["verdict"] == "verified":
                if artifact["verification"] != "verified":
                    fail("Verify the source evidence before promoting a memory claim")
                if hashlib.sha256(artifact["content"].encode()).hexdigest() != artifact["content_hash"]:
                    fail("Source evidence hash mismatch")
                if claim["expires_at"] and claim["expires_at"] <= db.now():
                    fail("An expired claim cannot be verified")
                if claim["supersedes"]:
                    old = require(db.get(con, project_id, "claim", claim["supersedes"]))
                    if old["superseded_by"]:
                        fail("This claim was already superseded")
                    old["superseded_by"] = claim_id
                    db.put(con, project_id, "claim", old)
                    db.event(con, project_id, actor["id"], "memory.superseded", {"claim_id": old["id"], "superseded_by": claim_id})
            claim.update(verification=data["verdict"], verified_by=actor["id"],
                         confidence="human_verified" if data["verdict"] == "verified" else "rejected",
                         review_note=data["note"])
            db.put(con, project_id, "claim", claim)
            db.event(con, project_id, actor["id"], "memory." + data["verdict"], {"claim_id": claim_id, "note": data["note"]})
        return claim

    def passport(self, actor, project_id, data):
        scoped(actor, project_id)
        with self.database.transaction() as con:
            project = require(db.project(con, project_id))
            task = require(db.get(con, project_id, "task", data["task_id"]))
            agent = require(db.get(con, project_id, "agent", data["agent_id"]))
            if agent.get("revoked"):
                fail("Agent access was revoked", 403)
            if actor["id"] != "owner":
                task_access(actor, task)
                if data["agent_id"] != actor["id"]:
                    fail("Cannot request another agent's context", 403)
            try:
                bundle = build_passport(con, project, task, data["agent_id"], data["token_budget"])
            except ValueError as exc:
                fail(str(exc), 422)
            # Persist the exact bundle so an audit can reconstruct what was delivered.
            db.event(con, project_id, actor["id"], "passport.delivered", {"bundle": bundle})
        return bundle

    def create_handoff(self, actor, project_id, task_id, data):
        scoped(actor, project_id)
        with self.database.transaction() as con:
            project = require(db.project(con, project_id))
            task = require(db.get(con, project_id, "task", task_id))
            task_access(actor, task)
            target = require(db.get(con, project_id, "agent", data["target_agent_id"]))
            if target.get("revoked"):
                fail("Target agent access was revoked", 403)
            if target["id"] == task["agent_id"] or not task["agent_id"]:
                fail("Handoff requires distinct source and target agents")
            if task["state"] not in ("running", "paused"):
                fail("Only running or paused work can be handed off")
            if actor["id"] != "owner" and not active_lease(task):
                fail("An active lease is required to propose a handoff")
            from .control import ACTIVE_RUNS
            managed = [r for r in db.all_objects(con, project_id, "run") if r["task_id"] == task_id and r["agent_id"] == task["agent_id"]]
            if any(r["state"] in ACTIVE_RUNS for r in managed):
                fail("Pause or cancel the managed run and wait for its checkpoint before handing off")
            source_run = managed[-1] if managed else None
            source_files = db.get(con, project_id, "run_files", source_run["id"]) if source_run else None
            # Checkpoint and risk text are shared only if an owner approves the transfer.
            task.update(state="paused", lease_until=None)
            db.put(con, project_id, "task", task)
            try:
                bundle = build_passport(con, project, task, target["id"], 16000)
            except ValueError as exc:
                fail(str(exc), 422)
            body = {"id": db.uid(), "task_id": task_id, "source_agent_id": task["agent_id"], **data,
                    "passport": bundle, "task_hash": task_signature(task), "state": "pending",
                    "source_run_id": source_run["id"] if source_run else None,
                    "files_hash": db.digest(source_files["files"]) if source_files else None,
                    "created_at": db.now()}
            db.put(con, project_id, "handoff", body)
            db.event(con, project_id, actor["id"], "handoff.proposed", body)
        if actor["id"] != "owner":
            return {k: v for k, v in body.items() if k not in ("passport", "task_hash")}
        return body

    def accept_handoff(self, actor, project_id, handoff_id):
        owner(actor)
        with self.database.transaction() as con:
            project = require(db.project(con, project_id))
            handoff = require(db.get(con, project_id, "handoff", handoff_id))
            task = require(db.get(con, project_id, "task", handoff["task_id"]))
            target = require(db.get(con, project_id, "agent", handoff["target_agent_id"]))
            if target.get("revoked"):
                fail("Target agent access was revoked", 403)
            if handoff["state"] != "pending" or task_signature(task) != handoff["task_hash"]:
                fail("Handoff is stale or already accepted; create a fresh checkpoint")
            if handoff.get("source_run_id"):
                from .control import ACTIVE_RUNS
                source_run = require(db.get(con, project_id, "run", handoff["source_run_id"]))
                source_files = require(db.get(con, project_id, "run_files", source_run["id"]))
                if source_run["state"] in ACTIVE_RUNS or db.digest(source_files["files"]) != handoff["files_hash"]:
                    fail("Source files or execution state changed; create a fresh checkpoint")
            try:
                fresh = build_passport(con, project, task, target["id"], 16000)
            except ValueError as exc:
                fail(str(exc), 422)
            if fresh != handoff["passport"]:
                fail("Verified context changed; create a fresh checkpoint")
            for dep in task["dependencies"]:
                if require(db.get(con, project_id, "task", dep))["state"] != "done":
                    fail("A prerequisite is no longer accepted")
            if task["spent_usd"] >= task["budget_usd"]:
                fail("Task budget is exhausted")
            from .orchestration import admission
            reason = admission(con, project_id, target, task)
            if reason:
                fail(reason)
            if task.get("deadline") and datetime.fromisoformat(task["deadline"]) <= datetime.now(timezone.utc):
                fail("Task deadline has passed; update it before accepting the handoff")
            task["executor_ids"] = sorted(set(task.get("executor_ids", [])) | {handoff["source_agent_id"], target["id"]})
            task.update(agent_id=target["id"], state="running",
                        lease_until=(datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat())
            handoff.update(state="accepted", verified_by="owner", accepted_at=db.now())
            db.put(con, project_id, "task", task)
            db.put(con, project_id, "handoff", handoff)
            db.event(con, project_id, actor["id"], "handoff.accepted", {"handoff_id": handoff_id, "task_id": task["id"], "bundle_hash": fresh["hash"]})
        return handoff

    def handoffs(self, actor, project_id):
        scoped(actor, project_id)
        with self.database.transaction() as con:
            assigned = {t["id"] for t in db.all_objects(con, project_id, "task") if t["agent_id"] == actor["id"]}
            return [h for h in db.all_objects(con, project_id, "handoff")
                    if actor["id"] == "owner" or (h["state"] == "accepted" and
                    h["target_agent_id"] == actor["id"] and h["task_id"] in assigned)]

    def spend(self, actor, project_id, task_id, data):
        owner(actor)
        with self.database.transaction() as con:
            task = require(db.get(con, project_id, "task", task_id))
            from .control import ACTIVE_RUNS
            reserved = sum(max(0, run["max_cost_usd"] - run["spent_usd"]) for run in db.all_objects(con, project_id, "run")
                           if run["task_id"] == task_id and run["state"] in ACTIVE_RUNS)
            if task["spent_usd"] + reserved + data["amount_usd"] > task["budget_usd"] + 1e-9:
                fail("Recorded spend would exceed the task budget")
            task["spent_usd"] = round(task["spent_usd"] + data["amount_usd"], 6)
            db.put(con, project_id, "task", task)
            db.event(con, project_id, actor["id"], "budget.recorded", {"task_id": task_id, **data})
        return task

    def memory_check(self, actor, project_id):
        owner(actor)
        with self.database.transaction() as con:
            claims = db.all_objects(con, project_id, "claim")
            artifacts = {a["id"]: a for a in db.all_objects(con, project_id, "artifact")}
            issues = []
            for claim in claims:
                if claim["verification"] != "verified" or claim["superseded_by"]:
                    continue
                source = artifacts.get(claim["artifact_id"])
                if claim.get("stale"):
                    issues.append({"claim_id": claim["id"], "reason": "referenced files changed"})
                elif not current(claim):
                    issues.append({"claim_id": claim["id"], "reason": "expired"})
                if not source or source["verification"] != "verified":
                    issues.append({"claim_id": claim["id"], "reason": "unverified source"})
                elif hashlib.sha256(source["content"].encode()).hexdigest() != source["content_hash"]:
                    issues.append({"claim_id": claim["id"], "reason": "source hash mismatch"})
            result = {"checked": len(claims), "issues": issues, "passed": not issues, "time": db.now()}
            db.event(con, project_id, actor["id"], "memory.checked", result)
        return result
