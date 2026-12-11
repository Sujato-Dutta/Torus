"""Regression cases for the execution/control slice. No provider or Docker calls."""

import pytest

from backend import db
from backend.locking import InstanceLock
from backend.tests.test_workflows import client, post, setup_project, lease, evidence, verify_artifact, claim, verify_claim


def api_project(client, tmp_path):
    root = tmp_path / "repository"
    root.mkdir()
    (root / "README.md").write_bytes(b"original\r\n")
    project = post(client, "/projects", {"name": "Execution fixture", "goal": "Review an isolated change", "root": str(root), "budget_usd": 10}, 201)
    base = f"/projects/{project['id']}"
    agent = post(client, base + "/agents", {"name": "API fixture", "provider": "openai"}, 201)
    connection = post(client, base + "/connections", {"name": "Never called", "provider": "openai", "model": "fixture-model", "api_key": "fixture-only-key-" + "x" * 32,
        "input_usd_per_million": 1, "output_usd_per_million": 1}, 201)
    task = post(client, base + "/tasks", {"title": "Implement fixture", "acceptance": ["Reviewed fixture output"], "budget_usd": 3}, 201)
    return base, root, agent, connection, task


def prepare_run(client, base, agent, connection, task, imported=None):
    return post(client, base + "/runs", {"task_id": task["id"], "agent_id": agent["id"], "connection_id": connection["id"],
        "import_id": imported["id"] if imported else None, "max_cost_usd": 1}, 201)


def test_connections_are_encrypted_and_keys_never_returned(client, tmp_path):
    base, _, _, connection, _ = api_project(client, tmp_path)
    assert "api_key" not in connection
    records = client.get("/api" + base + "/connections").json()
    assert "api_key" not in records[0]
    database = client.app.state.service.database
    with database.transaction() as con:
        stored = con.execute("SELECT body FROM objects WHERE id=?", (connection["id"],)).fetchone()[0]
        assert stored.startswith("fernet:")
        assert "fixture-only-key" not in stored
    snapshot = client.get("/api" + base).json()
    assert "fixture-only-key" not in db.canonical(snapshot)
    assert snapshot["audit_valid"]


def test_import_is_explicit_and_rejects_credentials_and_traversal(client, tmp_path):
    base, root, _, _, _ = api_project(client, tmp_path)
    (root / ".env").write_text("PRIVATE_VALUE=unshared", encoding="utf-8")
    files = client.get("/api" + base + "/files").json()["files"]
    assert [f["path"] for f in files] == ["README.md"]
    post(client, base + "/imports", {"paths": [".env"]}, 422)
    post(client, base + "/imports", {"paths": ["../outside.txt"]}, 422)
    imported = post(client, base + "/imports", {"paths": ["README.md"]}, 201)
    assert imported["files"]["README.md"] == "original\r\n"
    snapshot = client.get("/api" + base).json()
    assert snapshot["artifacts"][0]["verification"] == "pending"
    assert snapshot["claims"] == []


def test_runs_require_approval_and_reserve_task_budget(client, tmp_path):
    base, _, agent, connection, task = api_project(client, tmp_path)
    run = prepare_run(client, base, agent, connection, task)
    assert run["state"] == "waiting_approval"
    post(client, f"{base}/tasks/{task['id']}/spend", {"amount_usd": 2.1, "reference": "Cannot consume reserved funds"}, 409)
    post(client, f"{base}/approvals/{run['approval_id']}/review", {"verdict": "approved", "note": "Fixture only, runtime disabled"})
    assert client.get("/api" + base).json()["runs"][0]["state"] == "queued"
    post(client, f"{base}/runs/{run['id']}/cancel")
    assert client.get("/api" + base).json()["tasks"][0]["spent_usd"] == 0


def test_reimport_invalidates_sourced_memory(client, tmp_path):
    base, root, _, _, task = api_project(client, tmp_path)
    imported = post(client, base + "/imports", {"paths": ["README.md"], "task_id": task["id"]}, 201)
    artifact_id = imported["artifact_ids"][0]
    verify_artifact(client, base, {"id": artifact_id})
    c = claim(client, base, task, {"id": artifact_id}, proposition="Original document reviewed", file_refs=["README.md"])
    verify_claim(client, base, c)
    (root / "README.md").write_text("updated\n", encoding="utf-8")
    post(client, base + "/imports", {"paths": ["README.md"], "task_id": task["id"]}, 201)
    assert client.get("/api" + base).json()["claims"][0]["stale"] is True


def test_source_integration_is_conflict_checked_and_approval_bound(client, tmp_path):
    base, root, agent, connection, task = api_project(client, tmp_path)
    imported = post(client, base + "/imports", {"paths": ["README.md"], "task_id": task["id"]}, 201)
    run = prepare_run(client, base, agent, connection, task, imported)
    # Construct a stopped outcome fixture, rather than pretending a provider executed it.
    database = client.app.state.service.database
    pid = base.split("/")[-1]
    with database.transaction() as con:
        run["state"] = "completed"
        db.put(con, pid, "run", run)
        snapshot = db.get(con, pid, "run_files", run["id"])
        snapshot["files"] = {"README.md": "reviewed change\n"}
        db.put(con, pid, "run_files", snapshot)
    preview = client.get(f"/api{base}/runs/{run['id']}/changes").json()
    assert preview["conflicts"] == 0  # CRLF baseline comparison must preserve bytes.
    gate = post(client, f"{base}/runs/{run['id']}/request-apply")
    post(client, f"{base}/approvals/{gate['id']}/review", {"verdict": "approved", "note": "Fixture diff inspected"})
    post(client, f"{base}/approvals/{gate['id']}/execute", status=409)
    assert (root / "README.md").read_bytes() == b"original\r\n"
    post(client, f"{base}/approvals/{gate['id']}/reconcile", {"decision": "confirm_rolled_back", "note": "No file changes occurred"})
    lease(client, base, task, agent)
    source = evidence(client, base, task)
    verify_artifact(client, base, source)
    post(client, f"{base}/tasks/{task['id']}/transition", {"state": "review"})
    post(client, f"{base}/tasks/{task['id']}/transition", {"state": "done"})
    gate = post(client, f"{base}/runs/{run['id']}/request-apply")
    post(client, f"{base}/approvals/{gate['id']}/review", {"verdict": "approved", "note": "Completion and diff reviewed"})
    post(client, f"{base}/approvals/{gate['id']}/execute")
    assert (root / "README.md").read_text() == "reviewed change\n"
    post(client, f"{base}/approvals/{gate['id']}/execute", status=409)


def test_changes_requested_needs_new_acceptance_evidence(client):
    base, agent, _, task = setup_project(client)
    lease(client, base, task, agent)
    old = evidence(client, base, task)
    verify_artifact(client, base, old)
    post(client, f"{base}/tasks/{task['id']}/transition", {"state": "review"})
    post(client, f"{base}/tasks/{task['id']}/transition", {"state": "planned"})
    lease(client, base, task, agent)
    post(client, f"{base}/tasks/{task['id']}/transition", {"state": "review"})
    post(client, f"{base}/tasks/{task['id']}/transition", {"state": "done"}, 409)
    new = evidence(client, base, task)
    verify_artifact(client, base, new)
    post(client, f"{base}/tasks/{task['id']}/transition", {"state": "done"})


def test_controller_lock_prevents_duplicate_workers(tmp_path):
    lock = InstanceLock(tmp_path)
    try:
        with pytest.raises(RuntimeError, match="Another Torus"):
            InstanceLock(tmp_path)
    finally:
        lock.close()


def test_mcp_refuses_owner_tokens(monkeypatch):
    from backend import mcp_server
    monkeypatch.setattr(mcp_server, "call", lambda path: {"role": "owner", "id": "owner"})
    with pytest.raises(ValueError, match="refuses owner"):
        mcp_server.identity()
