"""Integration tests for the product's trust and continuity guarantees."""

import hashlib
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from backend import db
from backend.main import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(tmp_path, "owner-test-token-" + "x" * 32, enable_runtime=False)
    with TestClient(app) as c:
        c.headers["Authorization"] = "Bearer owner-test-token-" + "x" * 32
        yield c


def post(client, path, data=None, status=200, token=None):
    kwargs = {"json": data or {}}
    if token:
        kwargs["headers"] = {"Authorization": f"Bearer {token}"}
    response = client.post("/api" + path, **kwargs)
    assert response.status_code == status, response.text
    return response.json()


def setup_project(client, criteria=None):
    p = post(client, "/projects", {"name": "Continuity lab", "goal": "Continue a feature across agent sessions", "budget_usd": 10}, 201)
    path = f"/projects/{p['id']}"
    a = post(client, path + "/agents", {"name": "Agent A", "provider": "codex"}, 201)
    b = post(client, path + "/agents", {"name": "Agent B", "provider": "claude"}, 201)
    t = post(client, path + "/tasks", {"title": "Build feature", "acceptance": criteria or ["Health check passes"], "budget_usd": 3}, 201)
    return path, a, b, t


def lease(client, path, task, agent, status=200):
    return post(client, f"{path}/tasks/{task['id']}/lease", {"agent_id": agent["id"]}, status)


def evidence(client, path, task, index=0, token=None):
    return post(client, f"{path}/tasks/{task['id']}/evidence", {
        "title": "Acceptance test", "content": "pytest: 1 passed", "acceptance_index": index}, 201, token)


def verify_artifact(client, path, artifact):
    return post(client, f"{path}/artifacts/{artifact['id']}/review", {"verdict": "verified", "note": "Inspected source output"})


def claim(client, path, task, artifact, **kwargs):
    return post(client, path + "/claims", {"proposition": "The health check passes", "task_id": task["id"], "artifact_id": artifact["id"], **kwargs}, 201)


def verify_claim(client, path, c):
    return post(client, f"{path}/claims/{c['id']}/review", {"verdict": "verified", "note": "Proposition confirmed against source"})


def passport(client, path, task, agent, budget=4000, token=None, status=200):
    return post(client, path + "/passports", {"task_id": task["id"], "agent_id": agent["id"], "token_budget": budget}, status, token)


def handoff(client, path, task, target, token=None):
    return post(client, f"{path}/tasks/{task['id']}/handoffs", {"target_agent_id": target["id"], "checkpoint": "Health endpoint added; add auth coverage next", "risks": "Review error cases"}, 201, token)


def test_cross_agent_golden_path_and_durable_audit(client):
    path, a, b, task = setup_project(client)
    lease(client, path, task, a)
    source = evidence(client, path, task, token=a["token"])
    verify_artifact(client, path, source)
    c = claim(client, path, task, source)
    verify_claim(client, path, c)
    checkpoint = handoff(client, path, task, b, a["token"])
    assert "passport" not in checkpoint  # source must not see target-only context
    post(client, f"{path}/handoffs/{checkpoint['id']}/accept")
    received = passport(client, path, task, b, token=b["token"])
    assert received["claims"][0]["id"] == c["id"]
    post(client, f"{path}/tasks/{task['id']}/transition", {"state": "review"}, token=b["token"])
    post(client, f"{path}/tasks/{task['id']}/transition", {"state": "done"})
    snapshot = client.get("/api" + path).json()
    assert snapshot["tasks"][0]["state"] == "done"
    assert snapshot["audit_valid"]
    assert any(e["type"] == "passport.delivered" and e["payload"]["bundle"] == received for e in snapshot["events"])
    assert a["token"] not in db.canonical(snapshot)
    # Fresh app process can reopen the same database and reconstruct state.
    with TestClient(create_app(client.app.state.service.database.path.parent, "y" * 32, enable_runtime=False)) as reopened:
        assert reopened.get("/api" + path, headers={"Authorization": "Bearer " + "y" * 32}).json()["tasks"][0]["state"] == "done"


def test_authorization_blocks_cross_project_and_privilege_escalation(client):
    path, a, b, task = setup_project(client)
    other, _, _, other_task = setup_project(client)
    assert client.get("/api/projects", headers={"Authorization": f"Bearer {a['token']}"}).status_code == 403
    post(client, other + "/passports", {"task_id": other_task["id"], "agent_id": a["id"]}, 403, a["token"])
    passport(client, path, task, a, token=a["token"], status=403)
    lease(client, path, task, a)
    passport(client, path, task, b, token=a["token"], status=403)
    post(client, f"{path}/tasks/{task['id']}/transition", {"state": "review"}, token=a["token"])
    post(client, f"{path}/tasks/{task['id']}/transition", {"state": "done"}, 403, a["token"])
    assert client.get("/api" + path, headers={"Authorization": f"Bearer {a['token']}"}).status_code == 403
    assert client.get("/api/projects", headers={"Authorization": "Bearer invalid"}).status_code == 401


def test_completion_requires_verified_evidence_for_each_criterion(client):
    path, a, _, task = setup_project(client, ["Health passes", "Auth fails closed"])
    lease(client, path, task, a)
    first = evidence(client, path, task)
    post(client, f"{path}/tasks/{task['id']}/transition", {"state": "review"})
    post(client, f"{path}/tasks/{task['id']}/transition", {"state": "done"}, 409)
    verify_artifact(client, path, first)
    post(client, f"{path}/tasks/{task['id']}/transition", {"state": "done"}, 409)
    second = evidence(client, path, task, 1)
    verify_artifact(client, path, second)
    post(client, f"{path}/tasks/{task['id']}/transition", {"state": "done"})
    evidence_path = f"{path}/tasks/{task['id']}/evidence"
    post(client, evidence_path, {"title": "Late", "content": "changed", "acceptance_index": 0}, 409)


def test_unverified_memory_scopes_supersession_and_expiry(client):
    path, a, b, task = setup_project(client)
    lease(client, path, task, a)
    source = evidence(client, path, task)
    c = claim(client, path, task, source, allowed_agents=[a["id"]])
    post(client, f"{path}/claims/{c['id']}/review", {"verdict": "verified", "note": "No verified source yet"}, 409)
    assert not passport(client, path, task, a)["claims"]
    verify_artifact(client, path, source)
    verify_claim(client, path, c)
    assert passport(client, path, task, a)["claims"][0]["id"] == c["id"]
    assert not passport(client, path, task, b)["claims"]
    replacement = claim(client, path, task, source, proposition="A newer decision", supersedes=c["id"])
    # Proposal doesn't remove the old truth until review.
    assert passport(client, path, task, a)["claims"][0]["id"] == c["id"]
    verify_claim(client, path, replacement)
    assert [v["id"] for v in passport(client, path, task, a)["claims"]] == [replacement["id"]]
    expiry = (datetime.now(timezone.utc) + timedelta(seconds=10)).isoformat()
    expiring = claim(client, path, task, source, expires_at=expiry)
    verify_claim(client, path, expiring)
    database = client.app.state.service.database
    with database.transaction() as con:
        changed = db.get(con, path.split('/')[-1], "claim", expiring["id"])
        changed["expires_at"] = "2020-01-01T00:00:00+00:00"
        db.put(con, path.split('/')[-1], "claim", changed)
    assert expiring["id"] not in [v["id"] for v in passport(client, path, task, a)["claims"]]
    check = post(client, path + "/memory-check")
    assert check["issues"] == [{"claim_id": expiring["id"], "reason": "expired"}]


def test_stale_handoff_and_duplicate_acceptance_are_rejected(client):
    path, a, b, task = setup_project(client)
    lease(client, path, task, a)
    h = handoff(client, path, task, b)
    source = evidence(client, path, task)
    verify_artifact(client, path, source)
    c = claim(client, path, task, source)
    verify_claim(client, path, c)
    post(client, f"{path}/handoffs/{h['id']}/accept", status=409)
    fresh = handoff(client, path, task, b)
    post(client, f"{path}/handoffs/{fresh['id']}/accept")
    post(client, f"{path}/handoffs/{fresh['id']}/accept", status=409)


def test_dependency_and_budget_enforcement(client):
    path, a, b, task = setup_project(client)
    dependent = post(client, path + "/tasks", {"title": "Integrate", "acceptance": ["Integration tests pass"], "dependencies": [task["id"]], "budget_usd": 2}, 201)
    lease(client, path, dependent, b, 409)
    post(client, path + "/tasks", {"title": "Too expensive", "acceptance": ["Pass"], "budget_usd": 6}, 409)
    post(client, f"{path}/tasks/{task['id']}/spend", {"amount_usd": 3.01, "reference": "invoice"}, 409)
    lease(client, path, task, a)
    post(client, f"{path}/tasks/{task['id']}/spend", {"amount_usd": 3, "reference": "invoice"})
    lease(client, path, task, a, 409)
    source = evidence(client, path, task)
    verify_artifact(client, path, source)
    post(client, f"{path}/tasks/{task['id']}/transition", {"state": "review"})
    post(client, f"{path}/tasks/{task['id']}/transition", {"state": "done"})
    assert lease(client, path, dependent, b)["state"] == "running"


def test_parallel_leases_do_not_duplicate_ownership(client):
    path, a, b, task = setup_project(client)
    pid = path.split('/')[-1]
    service = client.app.state.service
    def acquire(agent):
        try:
            service.lease({"id": "owner"}, pid, task["id"], {"agent_id": agent["id"], "minutes": 30})
            return 200
        except Exception as exc:
            return exc.status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(acquire, [a, b]))
    assert sorted(outcomes) == [200, 409]


def test_revoked_agents_and_expired_leases_fail_closed(client):
    path, a, b, task = setup_project(client)
    lease(client, path, task, a)
    database = client.app.state.service.database
    pid = path.split('/')[-1]
    with database.transaction() as con:
        t = db.get(con, pid, "task", task["id"])
        t["lease_until"] = "2020-01-01T00:00:00+00:00"
        db.put(con, pid, "task", t)
    post(client, f"{path}/tasks/{task['id']}/transition", {"state": "review"}, 409, a["token"])
    post(client, f"{path}/tasks/{task['id']}/evidence", {"title": "No lease", "content": "x", "acceptance_index": 0}, 409, a["token"])
    lease(client, path, task, b)
    post(client, f"{path}/agents/{b['id']}/revoke")
    assert client.get("/api/me", headers={"Authorization": f"Bearer {b['token']}"}).status_code == 401
    lease(client, path, task, b, 403)
    assert client.get("/api" + path).json()["tasks"][0]["state"] == "paused"


def test_event_log_is_append_only_and_detects_tampering(client):
    path, _, _, _ = setup_project(client)
    database = client.app.state.service.database
    with pytest.raises(sqlite3.IntegrityError):
        with database.transaction() as con:
            con.execute("UPDATE events SET actor='attacker'")
    with pytest.raises(sqlite3.IntegrityError):
        with database.transaction() as con:
            con.execute("DELETE FROM events")
    records = client.get("/api" + path).json()["events"]
    assert db.verify_events(records)
    records[0]["payload"]["goal"] = "modified"
    assert not db.verify_events(records)


def test_passport_budget_provenance_and_corrupted_artifacts(client):
    path, _, b, task = setup_project(client)
    source = evidence(client, path, task)
    verify_artifact(client, path, source)
    for i in range(8):
        c = claim(client, path, task, source, proposition=f"Fact {i}: " + "evidence " * 45)
        verify_claim(client, path, c)
    bundle = passport(client, path, task, b, budget=2000)
    assert len(db.canonical(bundle).encode()) <= 2000
    assert bundle["omitted_claims"] > 0
    assert all(c["artifact_id"] == source["id"] for c in bundle["claims"])
    assert db.digest({k: v for k, v in bundle.items() if k != "hash"}) == bundle["hash"]
    passport(client, path, task, b, budget=256, status=422)
    with client.app.state.service.database.transaction() as con:
        artifact = db.get(con, path.split('/')[-1], "artifact", source["id"])
        artifact["content"] = "tampered source"
        db.put(con, path.split('/')[-1], "artifact", artifact)
    assert not passport(client, path, task, b)["claims"]
    assert not post(client, path + "/memory-check")["passed"]


def test_validation_and_origin_checks(client):
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/projects", headers={"Host": "attacker.invalid"}).status_code == 400
    assert client.post("/api/projects", headers={"Origin": "https://attacker.invalid"}, json={}).status_code == 403
    post(client, "/projects", {"name": " ", "goal": "x"}, 422)
    path, _, _, task = setup_project(client)
    post(client, path + "/tasks", {"title": "Invalid", "acceptance": ["  "]}, 422)
    post(client, path + "/tasks", {"title": "Invalid", "acceptance": ["x"], "dependencies": [task["id"], task["id"]]}, 422)
    post(client, path + "/tasks", {"title": "No scope bypass", "acceptance": ["x"], "state": "done"}, 422)
