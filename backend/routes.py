"""Feature routes, kept separate from HTTP bootstrap and existing core contracts."""

import asyncio
import json

from fastapi import Depends, HTTPException, Request
from fastapi.responses import StreamingResponse

from . import db, models
from .control import approval
from .orchestration import Orchestration
from .missions import Missions
from .native import availability
from .service import fail, owner, require


def register_routes(app, actor, service, control, workspace, runtime):
    database = service.database
    orchestration = Orchestration(database)
    missions = Missions(database, runtime)

    @app.get("/api/native-status")
    def native_status(refresh: bool = False, a=Depends(actor)):
        owner(a)
        return availability(refresh=refresh)

    @app.get("/api/projects/{pid}/plans")
    def plans(pid: str, a=Depends(actor)):
        return missions.plans(a, pid)

    @app.post("/api/projects/{pid}/plans", status_code=201)
    def create_plan(pid: str, data: models.PlanCreate, a=Depends(actor)):
        return missions.create_plan(a, pid, data.model_dump(mode="json"))

    @app.post("/api/projects/{pid}/plans/{plan_id}/{action}")
    def plan_action(pid: str, plan_id: str, action: str, a=Depends(actor)):
        if action == "commit":
            return missions.commit_plan(a, pid, plan_id)
        if action == "cancel":
            return missions.cancel_plan(a, pid, plan_id)
        fail("Unknown plan action", 404)

    @app.get("/api/projects/{pid}/dispatches")
    def dispatches(pid: str, a=Depends(actor)):
        return missions.dispatches(a, pid)

    @app.post("/api/projects/{pid}/dispatches", status_code=201)
    def create_dispatch(pid: str, data: models.DispatchCreate, a=Depends(actor)):
        return missions.create_dispatch(a, pid, data.model_dump(mode="json"))

    @app.post("/api/projects/{pid}/dispatches/{dispatch_id}/cancel")
    def cancel_dispatch(pid: str, dispatch_id: str, a=Depends(actor)):
        return missions.cancel_dispatch(a, pid, dispatch_id)

    @app.post("/api/projects/{pid}/agents/{aid}/profile")
    def agent_profile(pid: str, aid: str, data: models.AgentProfile, a=Depends(actor)):
        return orchestration.configure_agent(a, pid, aid, data.model_dump())

    @app.post("/api/projects/{pid}/tasks/{tid}/policy")
    def task_policy(pid: str, tid: str, data: models.TaskPolicy, a=Depends(actor)):
        return orchestration.configure_task(a, pid, tid, data.model_dump())

    @app.post("/api/projects/{pid}/tasks/{tid}/routing")
    def task_routing(pid: str, tid: str, data: models.RoutingRequest, a=Depends(actor)):
        return orchestration.route(a, pid, tid, data.model_dump())

    @app.post("/api/projects/{pid}/tasks/{tid}/reviews", status_code=201)
    def create_review(pid: str, tid: str, data: models.ReviewCreate, a=Depends(actor)):
        return orchestration.create_review(a, pid, tid, data.model_dump())

    @app.get("/api/projects/{pid}/reviews")
    def reviews(pid: str, a=Depends(actor)):
        return orchestration.reviews(a, pid)

    @app.get("/api/projects/{pid}/reviews/{rid}/packet")
    def review_packet(pid: str, rid: str, a=Depends(actor)):
        return orchestration.packet(a, pid, rid)

    @app.post("/api/projects/{pid}/reviews/{rid}/vote")
    def review_vote(pid: str, rid: str, data: models.ReviewVote, a=Depends(actor)):
        return orchestration.vote(a, pid, rid, data.model_dump())

    @app.post("/api/projects/{pid}/settings")
    def project_settings(pid: str, data: models.ProjectEdit, a=Depends(actor)):
        return control.project_settings(a, pid, data.model_dump(mode="json"))

    @app.get("/api/projects/{pid}/files")
    def files(pid: str, a=Depends(actor)):
        return workspace.inventory(a, pid)

    @app.get("/api/projects/{pid}/artifacts/{aid}")
    def artifact(pid: str, aid: str, a=Depends(actor)):
        return service.read_evidence(a, pid, aid)

    @app.post("/api/projects/{pid}/imports", status_code=201)
    def imports(pid: str, data: models.ImportRequest, a=Depends(actor)):
        return workspace.import_files(a, pid, data.model_dump(mode="json"))

    @app.get("/api/projects/{pid}/connections")
    def connections(pid: str, a=Depends(actor)):
        return control.connections(a, pid)

    @app.post("/api/projects/{pid}/connections", status_code=201)
    def connect(pid: str, data: models.ConnectionCreate, a=Depends(actor)):
        return control.connect(a, pid, data.model_dump(mode="json"))

    @app.post("/api/projects/{pid}/connections/{cid}/revoke")
    def revoke_connection(pid: str, cid: str, a=Depends(actor)):
        return control.revoke_connection(a, pid, cid)

    @app.post("/api/projects/{pid}/runs", status_code=201)
    def create_run(pid: str, data: models.RunCreate, a=Depends(actor)):
        return runtime.create(a, pid, data.model_dump(mode="json"))

    @app.post("/api/projects/{pid}/runs/{rid}/{action}")
    def run_action(pid: str, rid: str, action: str, a=Depends(actor)):
        if action not in ("pause", "resume", "cancel", "request-apply"):
            fail("Unknown run action", 404)
        if action == "request-apply":
            owner(a)
            preview = workspace.changes(a, pid, rid)
            if not preview["files"] or preview["applied"]:
                fail("No unapplied changes are available")
            if preview["conflicts"]:
                fail("Source files conflict with this snapshot; resolve them before integration")
            with database.transaction() as con:
                existing = [r for r in db.all_objects(con, pid, "approval") if r["kind"] == "apply" and
                            r.get("run_id") == rid and r["state"] == "pending" and r["expires_at"] > db.now()]
                if existing:
                    return existing[-1]
                return approval(con, pid, "apply", {"run_id": rid, "review_hash": preview["hash"],
                                "root": require(db.project(con, pid))["root"],
                                "files": [{k: v for k, v in f.items() if k != "patch"} for f in preview["files"]]}, run_id=rid)
        return runtime.action(a, pid, rid, action)

    @app.get("/api/projects/{pid}/runs/{rid}/changes")
    def run_changes(pid: str, rid: str, a=Depends(actor)):
        return workspace.changes(a, pid, rid)

    @app.get("/api/projects/{pid}/runs/{rid}/files")
    def run_files(pid: str, rid: str, a=Depends(actor)):
        owner(a)
        with database.transaction() as con:
            require(db.get(con, pid, "run", rid))
            return require(db.get(con, pid, "run_files", rid))

    @app.post("/api/projects/{pid}/approvals/{aid}/review")
    def review_approval(pid: str, aid: str, data: models.ApprovalReview, a=Depends(actor)):
        return control.review(a, pid, aid, data.model_dump(mode="json"))

    @app.post("/api/projects/{pid}/approvals/{aid}/execute")
    def execute_approval(pid: str, aid: str, a=Depends(actor)):
        owner(a)
        with database.transaction() as con:
            record = require(db.get(con, pid, "approval", aid))
            if record["kind"] != "apply" or record["state"] != "approved" or record["expires_at"] <= db.now():
                fail("This action needs a current approved integration request")
            if db.digest(record["payload"]) != record["payload_hash"]:
                fail("Approved payload changed")
            record["state"] = "executing"
            db.put(con, pid, "approval", record)
        try:
            result = workspace.apply(a, pid, record["payload"]["run_id"], record["payload"]["review_hash"])
        except Exception:
            with database.transaction() as con:
                record.update(state="failed", execution_note="Integration failed or conflicted; request a fresh review")
                db.put(con, pid, "approval", record)
                db.event(con, pid, "owner", "approval.execution_failed", {"approval_id": aid})
            raise
        with database.transaction() as con:
            record.update(state="executed", executed_at=db.now())
            db.put(con, pid, "approval", record)
            db.event(con, pid, "owner", "approval.executed", {"approval_id": aid})
        return result

    @app.post("/api/projects/{pid}/tasks/{tid}/settings")
    def task_settings(pid: str, tid: str, data: models.TaskEdit, a=Depends(actor)):
        return control.task_settings(a, pid, tid, data.model_dump(mode="json"))

    @app.post("/api/projects/{pid}/approvals/{aid}/reconcile")
    def reconcile(pid: str, aid: str, data: models.ApprovalReconcile, a=Depends(actor)):
        return workspace.reconcile(a, pid, aid, data.model_dump(mode="json"))

    @app.post("/api/projects/{pid}/approvals/{aid}/cancel")
    def cancel_integration(pid: str, aid: str, a=Depends(actor)):
        return control.cancel_integration(a, pid, aid)

    @app.post("/api/projects/{pid}/agents/{aid}/rotate")
    def rotate_agent(pid: str, aid: str, data: models.RotateToken, a=Depends(actor)):
        return control.rotate_agent(a, pid, aid)

    @app.post("/api/projects/{pid}/negotiations", status_code=201)
    def negotiate(pid: str, data: models.NegotiationCreate, a=Depends(actor)):
        return control.negotiate(a, pid, data.model_dump(mode="json"))

    @app.get("/api/projects/{pid}/negotiations")
    def negotiations(pid: str, a=Depends(actor)):
        return control.list_negotiations(a, pid)

    @app.post("/api/projects/{pid}/negotiations/{nid}/resolve")
    def resolve_negotiation(pid: str, nid: str, data: models.NegotiationResolve, a=Depends(actor)):
        return control.resolve(a, pid, nid, data.model_dump(mode="json"))

    @app.get("/api/projects/{pid}/completion-report")
    def completion_report(pid: str, a=Depends(actor)):
        snapshot = service.snapshot(a, pid)
        return {"project": snapshot["project"], "generated_at": db.now(), "audit_valid": snapshot["audit_valid"],
                "objective_plans": missions.plans(a, pid), "dispatches": missions.dispatches(a, pid),
                "tasks": [{"id": t["id"], "title": t["title"], "state": t["state"], "acceptance": t["acceptance"],
                           "evidence": [v for v in snapshot["artifacts"] if v["task_id"] == t["id"] and v["verification"] == "verified"]} for t in snapshot["tasks"]],
                "independent_reviews": orchestration.reviews(a, pid),
                "spend_usd": sum(t["spent_usd"] for t in snapshot["tasks"]),
                "open_issues": [n for n in snapshot["negotiations"] if n["state"] == "open"],
                "unverified_task_count": sum(t["state"] not in ("done", "aborted") for t in snapshot["tasks"])}

    @app.get("/api/projects/{pid}/stream")
    async def stream(pid: str, request: Request, after: int = 0, a=Depends(actor)):
        owner(a)
        if after < 0:
            fail("Event cursor must be nonnegative", 422)
        with database.transaction() as con:
            require(db.project(con, pid))
        token = request.headers.get("Authorization", "").split(" ", 1)[-1]

        async def generate():
            cursor = after
            while not await request.is_disconnected():
                try:
                    fresh_actor = await asyncio.to_thread(service.authenticate, token, request.app.state.owner_token)
                    owner(fresh_actor)
                    rows = await asyncio.to_thread(read_events, pid, cursor)
                except HTTPException:
                    return
                for row in rows:
                    cursor = row["sequence"]
                    # Payload stays in authorized snapshots; streams carry only invalidation metadata.
                    yield "id: " + str(cursor) + "\ndata: " + json.dumps(row) + "\n\n"
                if not rows:
                    yield ": heartbeat\n\n"
                await asyncio.sleep(1)

        return StreamingResponse(generate(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no", "Cache-Control": "no-store"})

    def read_events(pid, cursor):
        with database.transaction() as con:
            return [dict(r) for r in con.execute("SELECT sequence,id,type,time,actor FROM events WHERE project_id=? AND sequence>? ORDER BY sequence LIMIT 100", (pid, cursor))]
