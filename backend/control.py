"""Owner policy, provider connections, approvals, and typed coordination requests."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from . import db
from .service import fail, owner, require, scoped, task_access

ACTIVE_RUNS = {"waiting_approval", "queued", "running", "waiting_tool_approval", "pausing", "cancelling"}


def approval(con, pid, kind, payload, *, run_id=None, expires_at=None):
    record = {"id": db.uid(), "kind": kind, "payload": payload, "payload_hash": db.digest(payload),
              "run_id": run_id, "state": "pending", "created_at": db.now(),
              "expires_at": expires_at or (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat()}
    db.put(con, pid, "approval", record)
    db.event(con, pid, "system", "approval.requested", record)
    return record


class Control:
    def __init__(self, database):
        self.database = database

    def connections(self, actor, pid):
        owner(actor)
        with self.database.transaction() as con:
            require(db.project(con, pid))
            return [{k: v for k, v in c.items() if k != "api_key"} for c in db.all_objects(con, pid, "connection")]

    def connect(self, actor, pid, data):
        owner(actor)
        with self.database.transaction() as con:
            require(db.project(con, pid))
            connection = {"id": db.uid(), **data, "created_at": db.now(), "revoked": False}
            db.put(con, pid, "connection", connection)
            public = {k: v for k, v in connection.items() if k != "api_key"}
            db.event(con, pid, "owner", "provider.configured", public)
        return public

    def revoke_connection(self, actor, pid, cid):
        owner(actor)
        with self.database.transaction() as con:
            connection = require(db.get(con, pid, "connection", cid))
            connection.update(revoked=True, api_key="")
            db.put(con, pid, "connection", connection)
            for run in db.all_objects(con, pid, "run"):
                if run["connection_id"] == cid and run["state"] in ACTIVE_RUNS:
                    run["state"] = "cancelling" if run["state"] in ("running", "waiting_tool_approval") else "cancelled"
                    db.put(con, pid, "run", run)
            db.event(con, pid, "owner", "provider.revoked", {"connection_id": cid})
        return {"revoked": True}

    def review(self, actor, pid, aid, data):
        owner(actor)
        with self.database.transaction() as con:
            record = require(db.get(con, pid, "approval", aid))
            if record["state"] != "pending":
                fail("Approval has already been decided")
            if record["expires_at"] <= db.now():
                fail("Approval expired; request a fresh action")
            if db.digest(record["payload"]) != record["payload_hash"]:
                fail("Approval payload changed")
            record.update(state=data["verdict"], note=data["note"], reviewed_by="owner", reviewed_at=db.now())
            db.put(con, pid, "approval", record)
            if record["kind"] == "run_start":
                run = require(db.get(con, pid, "run", record["run_id"]))
                if run["state"] != "waiting_approval":
                    fail("Run is no longer waiting for this approval")
                run["state"] = "queued" if data["verdict"] == "approved" else "cancelled"
                db.put(con, pid, "run", run)
            elif record["kind"] == "dispatch":
                from .missions import review_dispatch
                review_dispatch(con, pid, record, data["verdict"])
            db.event(con, pid, "owner", "approval." + data["verdict"], {"approval_id": aid, "kind": record["kind"], "note": data["note"]})
        return record

    def project_settings(self, actor, pid, data):
        owner(actor)
        with self.database.transaction() as con:
            project = require(db.project(con, pid))
            if any(r["state"] in ACTIVE_RUNS for r in db.all_objects(con, pid, "run")):
                fail("Stop queued and active runs before changing project settings")
            if any(a["kind"] == "apply" and a["state"] in ("pending", "approved", "executing", "interrupted", "failed") for a in db.all_objects(con, pid, "approval")):
                fail("Cancel pending integrations or reconcile interrupted/failed integrations before changing project settings")
            if data["budget_usd"] + 1e-9 < sum(t["budget_usd"] for t in db.all_objects(con, pid, "task")):
                fail("Budget cannot be below allocated task budgets")
            project.update(data)
            con.execute("UPDATE projects SET body=torus_seal(?) WHERE id=?", (db.canonical(project), pid))
            db.event(con, pid, "owner", "project.updated", project)
        return project

    def task_settings(self, actor, pid, tid, data):
        owner(actor)
        with self.database.transaction() as con:
            task = require(db.get(con, pid, "task", tid))
            if task["state"] in ("done", "aborted"):
                fail("Closed tasks cannot be edited")
            task.update(deadline=data["deadline"], role=data["role"])
            db.put(con, pid, "task", task)
            db.event(con, pid, "owner", "task.updated", {"task_id": tid, **data})
        return task

    def cancel_integration(self, actor, pid, aid):
        owner(actor)
        with self.database.transaction() as con:
            gate = require(db.get(con, pid, "approval", aid))
            if gate["kind"] != "apply" or gate["state"] not in ("pending", "approved"):
                fail("Only unexecuted integrations can be cancelled")
            gate.update(state="cancelled", note="Integration cancelled by owner", cancelled_at=db.now())
            db.put(con, pid, "approval", gate)
            db.event(con, pid, "owner", "integration.cancelled", {"approval_id": aid})
        return gate

    def rotate_agent(self, actor, pid, aid):
        owner(actor)
        token = secrets.token_urlsafe(32)
        with self.database.transaction() as con:
            agent = require(db.get(con, pid, "agent", aid))
            if agent.get("revoked"):
                fail("Enroll a new identity instead of reactivating revoked access")
            con.execute("DELETE FROM credentials WHERE agent_id=? AND project_id=?", (aid, pid))
            con.execute("INSERT INTO credentials VALUES(?,?,?)", (hashlib.sha256(token.encode()).hexdigest(), aid, pid))
            db.event(con, pid, "owner", "agent.token_rotated", {"agent_id": aid})
        return {"agent_id": aid, "token": token}

    def negotiate(self, actor, pid, data):
        scoped(actor, pid)
        with self.database.transaction() as con:
            task = require(db.get(con, pid, "task", data["task_id"]))
            task_access(actor, task)
            for related in data["related_task_ids"]:
                item = require(db.get(con, pid, "task", related))
                if actor["id"] != "owner" and item["id"] not in task["dependencies"]:
                    task_access(actor, item)
            record = {"id": db.uid(), **data, "actor": actor["id"], "state": "open", "created_at": db.now()}
            db.put(con, pid, "negotiation", record)
            db.event(con, pid, actor["id"], "coordination." + data["kind"], record)
        return record

    def resolve(self, actor, pid, nid, data):
        owner(actor)
        with self.database.transaction() as con:
            record = require(db.get(con, pid, "negotiation", nid))
            if record["state"] != "open":
                fail("Coordination request is already resolved")
            record.update(state="resolved", resolution=data["resolution"], resolved_at=db.now(), resolved_by="owner")
            db.put(con, pid, "negotiation", record)
            db.event(con, pid, "owner", "coordination.resolved", record)
        return record

    def list_negotiations(self, actor, pid):
        scoped(actor, pid)
        with self.database.transaction() as con:
            assigned = {t["id"] for t in db.all_objects(con, pid, "task") if t["agent_id"] == actor["id"]}
            return [n for n in db.all_objects(con, pid, "negotiation") if actor["id"] == "owner" or n["task_id"] in assigned]
