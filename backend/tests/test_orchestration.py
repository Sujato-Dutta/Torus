"""Orchestration regression cases for later execution; no provider or Docker calls."""

from backend import db
from backend.tests.test_control import api_project, prepare_run
from backend.tests.test_workflows import client, post, setup_project, lease, evidence, verify_artifact


def in_review(client, path, task, executor):
    lease(client, path, task, executor)
    source = evidence(client, path, task, token=executor["token"])
    verify_artifact(client, path, source)
    post(client, f"{path}/tasks/{task['id']}/transition", {"state": "review"})
    return source


def assign(client, path, task, reviewers):
    return post(client, f"{path}/tasks/{task['id']}/reviews", {"reviewer_ids": [a["id"] for a in reviewers]}, 201)


def vote(client, path, record, reviewer, verdict="approve", status=200):
    return post(client, f"{path}/reviews/{record['id']}/vote", {
        "packet_hash": record["packet_hash"], "verdict": verdict, "note": "Independently inspected the assigned packet",
    }, status, reviewer["token"])


def test_private_checkpoints_do_not_overwrite_their_run(client, tmp_path):
    path, _, agent, connection, task = api_project(client, tmp_path)
    run = prepare_run(client, path, agent, connection, task)
    pid = path.split("/")[-1]
    database = client.app.state.service.database
    with database.transaction() as con:
        saved_run = db.get(con, pid, "run", run["id"])
        files = db.get(con, pid, "run_files", run["id"])
        private = db.get(con, pid, "run_state", run["id"])
        assert saved_run["state"] == "waiting_approval"
        assert files["files"] == {}
        private["provider_state"] = {"fixture": "private continuation"}
        db.put(con, pid, "run_state", private)
        assert db.get(con, pid, "run", run["id"]) == saved_run
        assert db.get(con, pid, "run_files", run["id"]) == files
    assert "private continuation" not in db.canonical(client.get("/api" + path).json())


def test_routing_filters_capabilities_and_records_no_invented_results(client, tmp_path):
    path, _, agent, connection, task = api_project(client, tmp_path)
    post(client, f"{path}/tasks/{task['id']}/policy", {
        "required_capabilities": ["python"], "complexity": "high", "preference": "quality",
    })
    result = post(client, f"{path}/tasks/{task['id']}/routing")
    assert result["recommended"] is None
    assert "Missing declared capabilities" in result["candidates"][0]["reasons"][0]
    post(client, f"{path}/agents/{agent['id']}/profile", {"capabilities": ["python"], "max_complexity": "high"})
    result = post(client, f"{path}/tasks/{task['id']}/routing")
    assert result["recommended"]["connection_id"] == connection["id"]
    assert result["recommended"]["observations"]["samples"] == 0
    assert result["recommended"]["observations"]["quality_score"] == .5
    assert "api_key" not in db.canonical(result)
    passport = post(client, path + "/passports", {"task_id": task["id"], "agent_id": agent["id"], "token_budget": 4000})
    assert passport["task"]["orchestration"]["required_capabilities"] == ["python"]
    post(client, f"{path}/tasks/{task['id']}/routing", token=agent["token"], status=403)
    prepare_run(client, path, agent, connection, task)
    assert post(client, f"{path}/tasks/{task['id']}/routing")["recommended"] is None


def test_declared_capacity_and_capabilities_apply_to_leases_and_handoffs(client):
    path, executor, target, first = setup_project(client)
    post(client, f"{path}/agents/{target['id']}/profile", {"max_parallel_tasks": 1})
    second = post(client, path + "/tasks", {"title": "Concurrent work", "acceptance": ["Independent evidence"], "budget_usd": 1}, 201)
    lease(client, path, second, target)
    lease(client, path, first, target, status=409)
    lease(client, path, first, executor)
    checkpoint = post(client, f"{path}/tasks/{first['id']}/handoffs", {"target_agent_id": target["id"], "checkpoint": "Scoped continuation"}, 201)
    post(client, f"{path}/handoffs/{checkpoint['id']}/accept", status=409)
    post(client, f"{path}/tasks/{second['id']}/transition", {"state": "paused"})
    post(client, f"{path}/handoffs/{checkpoint['id']}/accept")


def test_review_access_is_separate_and_current_consensus_gates_completion(client):
    path, executor, reviewer, task = setup_project(client)
    post(client, f"{path}/tasks/{task['id']}/policy", {"review_quorum": 1})
    in_review(client, path, task, executor)
    post(client, f"{path}/tasks/{task['id']}/transition", {"state": "done"}, status=409)
    post(client, f"{path}/tasks/{task['id']}/reviews", {"reviewer_ids": [executor["id"]]}, status=409)
    record = assign(client, path, task, [reviewer])
    delivered = client.get(f"/api{path}/reviews/{record['id']}/packet", headers={"Authorization": f"Bearer {reviewer['token']}"})
    assert delivered.status_code == 200
    assert delivered.json()["packet_hash"] == record["packet_hash"]
    assert delivered.json()["packet"]["evidence"][0]["content"] == "pytest: 1 passed"
    assert client.get(f"/api{path}/reviews/{record['id']}/packet", headers={"Authorization": f"Bearer {executor['token']}"}).status_code == 403
    assert client.get("/api" + path + "/tasks", headers={"Authorization": f"Bearer {reviewer['token']}"}).json() == []
    post(client, f"{path}/reviews/{record['id']}/vote", {"packet_hash": record["packet_hash"], "verdict": "approve", "note": "Owner cannot impersonate reviewer"}, status=403)
    vote(client, path, record, reviewer)
    vote(client, path, record, reviewer, status=409)
    post(client, f"{path}/tasks/{task['id']}/transition", {"state": "done"})
    assert client.get("/api" + path + "/reviews").json()[0]["status"]["state"] == "satisfied"


def test_conflicts_are_not_outvoted_or_replaced_and_peer_votes_are_hidden(client):
    path, executor, first, task = setup_project(client)
    second = post(client, path + "/agents", {"name": "Independent reviewer", "provider": "gemini"}, 201)
    in_review(client, path, task, executor)
    record = assign(client, path, task, [first, second])
    vote(client, path, record, first)
    post(client, f"{path}/tasks/{task['id']}/transition", {"state": "done"}, status=409)
    own = client.get("/api" + path + "/reviews", headers={"Authorization": f"Bearer {second['token']}"}).json()[0]
    assert own["votes"] == [] and "status" not in own
    vote(client, path, record, second, "request_changes")
    assert client.get("/api" + path + "/reviews").json()[0]["status"]["state"] == "conflict"
    post(client, f"{path}/tasks/{task['id']}/transition", {"state": "done"}, status=409)
    post(client, f"{path}/tasks/{task['id']}/reviews", {"reviewer_ids": [first["id"]]}, status=409)
    post(client, f"{path}/tasks/{task['id']}/transition", {"state": "planned"})
    assert client.get("/api" + path + "/reviews").json()[0]["status"]["state"] == "stale"


def test_replaced_evidence_and_revision_changes_invalidate_review(client):
    path, executor, reviewer, task = setup_project(client)
    in_review(client, path, task, executor)
    record = assign(client, path, task, [reviewer])
    vote(client, path, record, reviewer)
    replacement = evidence(client, path, task)
    verify_artifact(client, path, replacement)
    assert client.get("/api" + path + "/reviews").json()[0]["status"]["state"] == "stale"
    assert client.get(f"/api{path}/reviews/{record['id']}/packet").status_code == 409
    post(client, f"{path}/tasks/{task['id']}/transition", {"state": "done"}, status=409)


def test_provider_diversity_must_be_satisfiable_and_revocation_removes_votes(client):
    path, executor, first, task = setup_project(client)
    second = post(client, path + "/agents", {"name": "Same provider", "provider": "claude"}, 201)
    post(client, f"{path}/tasks/{task['id']}/policy", {"review_quorum": 2, "distinct_review_providers": True})
    in_review(client, path, task, executor)
    post(client, f"{path}/tasks/{task['id']}/reviews", {"reviewer_ids": [first["id"], second["id"]]}, status=409)
    third = post(client, path + "/agents", {"name": "Other provider", "provider": "gemini"}, 201)
    record = assign(client, path, task, [first, third])
    vote(client, path, record, first)
    vote(client, path, record, third)
    post(client, f"{path}/agents/{third['id']}/revoke")
    post(client, f"{path}/tasks/{task['id']}/transition", {"state": "done"}, status=409)


def test_review_binds_executed_file_checkpoint_and_rejects_later_mutation(client, tmp_path):
    path, _, executor, connection, task = api_project(client, tmp_path)
    run = prepare_run(client, path, executor, connection, task)
    pid = path.split("/")[-1]
    database = client.app.state.service.database
    # Construct an explicit stopped-run fixture, without executing an SDK or container.
    with database.transaction() as con:
        run.update(state="completed", started_at="2026-10-01T10:00:00+00:00", stopped_at="2026-10-01T10:01:00+00:00")
        db.put(con, pid, "run", run)
        files = db.get(con, pid, "run_files", run["id"])
        files["files"] = {"feature.py": "print('reviewed fixture')\n"}
        db.put(con, pid, "run_files", files)
    unused = prepare_run(client, path, executor, connection, task)
    post(client, f"{path}/runs/{unused['id']}/cancel")
    reviewer = post(client, path + "/agents", {"name": "Code reviewer", "provider": "claude"}, 201)
    in_review(client, path, task, executor)
    record = assign(client, path, task, [reviewer])
    packet = client.get(f"/api{path}/reviews/{record['id']}/packet").json()["packet"]
    assert packet["checkpoint"]["run_id"] == run["id"]  # a later unused preparation cannot replace executed output
    assert packet["checkpoint"]["files"] == files["files"]
    vote(client, path, record, reviewer)
    with database.transaction() as con:
        files["files"]["feature.py"] = "print('changed after review')\n"
        db.put(con, pid, "run_files", files)
    post(client, f"{path}/tasks/{task['id']}/transition", {"state": "done"}, status=409)
    assert client.get("/api" + path + "/reviews").json()[0]["status"]["state"] == "stale"
