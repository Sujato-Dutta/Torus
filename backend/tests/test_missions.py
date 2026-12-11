"""Atomic objective/dispatch contracts. Fixtures never execute a model or container."""

from concurrent.futures import Future

from backend import db
from backend.runtime import approved_payload, start_payload
from backend.tests.test_control import api_project
from backend.tests.test_workflows import client, post


def proposal():
    # Deliberately forward-referenced so creation must use topological order.
    return {"name": "Fixture milestone", "objective": "Deliver a reviewed contract and consumer", "tasks": [
        {"key": "consumer", "title": "Use contract", "acceptance": ["Consumer verified"], "budget_usd": 2, "depends_on": ["contract"]},
        {"key": "contract", "title": "Define contract", "acceptance": ["Contract verified"], "budget_usd": 2},
    ]}


def approve(client, path, record, verdict="approved", status=200):
    return post(client, f"{path}/approvals/{record['approval_id']}/review", {"verdict": verdict, "note": "Fixture permissions inspected"}, status)


def batch(client, tmp_path):
    path, _, agent, connection, first = api_project(client, tmp_path)
    second = post(client, path + "/tasks", {"title": "Dependent task", "acceptance": ["Dependent evidence"], "budget_usd": 2, "dependencies": [first["id"]]}, 201)
    data = {"name": "Fixture dispatch", "runs": [{"task_id": task["id"], "agent_id": agent["id"], "connection_id": connection["id"], "max_cost_usd": 1} for task in (first, second)]}
    return path, agent, first, second, data


def test_plan_commit_requires_exact_approval_and_creates_forward_dag_once(client, tmp_path):
    path, _, agent, _, _ = api_project(client, tmp_path)
    record = post(client, path + "/plans", proposal(), 201)
    assert record["order"] == ["contract", "consumer"]
    assert len(client.get("/api" + path).json()["tasks"]) == 1
    post(client, f"{path}/plans/{record['id']}/commit", status=409)
    approve(client, path, record)
    committed = post(client, f"{path}/plans/{record['id']}/commit")
    assert post(client, f"{path}/plans/{record['id']}/commit")["task_ids"] == committed["task_ids"]
    tasks = client.get("/api" + path).json()["tasks"]
    assert len(tasks) == 3
    consumer = next(task for task in tasks if task.get("plan_key") == "consumer")
    assert consumer["dependencies"] == [committed["task_ids"]["contract"]]
    assert consumer["orchestration"]["review_quorum"] == 0
    assert consumer["state"] == "planned"
    assert client.get("/api" + path + "/plans", headers={"Authorization": f"Bearer {agent['token']}"}).status_code == 403
    post(client, f"{path}/plans/{record['id']}/cancel", status=409)


def test_invalid_graphs_do_not_write_proposals_or_partial_tasks(client, tmp_path):
    path, _, _, _, _ = api_project(client, tmp_path)
    cyclic = proposal()
    cyclic["tasks"][1]["depends_on"] = ["consumer"]
    post(client, path + "/plans", cyclic, status=422)
    unknown = proposal()
    unknown["tasks"][0]["depends_on"] = ["missing"]
    post(client, path + "/plans", unknown, status=422)
    duplicate = proposal()
    duplicate["tasks"][1]["key"] = "consumer"
    post(client, path + "/plans", duplicate, status=422)
    over_budget = proposal()
    over_budget["tasks"][0]["budget_usd"] = 8
    post(client, path + "/plans", over_budget, status=409)
    assert client.get("/api" + path + "/plans").json() == []
    snapshot = client.get("/api" + path).json()
    assert len(snapshot["tasks"]) == 1 and not snapshot["approvals"]


def test_commit_rechecks_live_budget_and_does_not_partially_create_graph(client, tmp_path):
    path, _, _, _, _ = api_project(client, tmp_path)
    record = post(client, path + "/plans", proposal(), 201)
    approve(client, path, record)
    post(client, path + "/tasks", {"title": "Other allocation", "acceptance": ["Other verified"], "budget_usd": 4}, 201)
    post(client, f"{path}/plans/{record['id']}/commit", status=409)
    snapshot = client.get("/api" + path).json()
    assert len(snapshot["tasks"]) == 2
    assert not any(task.get("plan_id") == record["id"] for task in snapshot["tasks"])
    assert snapshot["approvals"][0]["state"] == "approved"


def test_plan_project_change_and_cancellation_invalidate_commit(client, tmp_path):
    path, _, _, _, _ = api_project(client, tmp_path)
    record = post(client, path + "/plans", proposal(), 201)
    approve(client, path, record)
    project = client.get("/api" + path).json()["project"]
    post(client, path + "/settings", {key: ("Changed goal" if key == "goal" else project[key]) for key in ("name", "goal", "root", "budget_usd", "state")})
    post(client, f"{path}/plans/{record['id']}/commit", status=409)
    post(client, f"{path}/plans/{record['id']}/cancel")
    post(client, f"{path}/plans/{record['id']}/commit", status=409)
    assert len(client.get("/api" + path).json()["tasks"]) == 1


def test_dispatch_reserves_and_queues_all_members_with_one_exact_gate(client, tmp_path):
    path, agent, first, _, data = batch(client, tmp_path)
    record = post(client, path + "/dispatches", data, 201)
    snapshot = client.get("/api" + path).json()
    assert len(snapshot["approvals"]) == 1
    assert all(run["state"] == "waiting_approval" and run["approval_id"] == record["approval_id"] for run in snapshot["runs"])
    post(client, f"{path}/tasks/{first['id']}/spend", {"amount_usd": 2.1, "reference": "Reserved cap cannot be consumed"}, status=409)
    approve(client, path, record)
    assert all(run["state"] == "queued" for run in client.get("/api" + path).json()["runs"])
    pid = path.split("/")[-1]
    with client.app.state.service.database.transaction() as con:
        gate = db.get(con, pid, "approval", record["approval_id"])
        for rid in record["run_ids"]:
            run = db.get(con, pid, "run", rid)
            files = db.get(con, pid, "run_files", rid)["files"]
            assert approved_payload(gate, rid) == start_payload(run, files)
    post(client, path + "/dispatches", data, status=403, token=agent["token"])
    post(client, f"{path}/dispatches/{record['id']}/cancel")
    assert all(run["state"] == "cancelled" for run in client.get("/api" + path).json()["runs"])
    assert client.get("/api" + path + "/dispatches").json()[0]["phase"] == "cancelled"


def test_one_invalid_member_rolls_back_all_reservations_events_and_approvals(client, tmp_path):
    path, _, _, _, data = batch(client, tmp_path)
    before = client.get("/api" + path).json()
    data["runs"][1]["max_cost_usd"] = 5
    post(client, path + "/dispatches", data, status=409)
    after = client.get("/api" + path).json()
    assert after["runs"] == [] and after["approvals"] == [] and after["events"] == before["events"]
    assert client.get("/api" + path + "/dispatches").json() == []
    duplicate = {"name": "Duplicate", "runs": [data["runs"][0], data["runs"][0]]}
    post(client, path + "/dispatches", duplicate, status=422)


def test_mutated_dispatch_member_cannot_partially_queue_the_batch(client, tmp_path):
    path, _, _, _, data = batch(client, tmp_path)
    record = post(client, path + "/dispatches", data, 201)
    pid = path.split("/")[-1]
    with client.app.state.service.database.transaction() as con:
        files = db.get(con, pid, "run_files", record["run_ids"][1])
        files["files"] = {"changed.py": "print('unapproved fixture')"}
        db.put(con, pid, "run_files", files)
    approve(client, path, record, status=409)
    snapshot = client.get("/api" + path).json()
    assert all(run["state"] == "waiting_approval" for run in snapshot["runs"])
    assert snapshot["approvals"][0]["state"] == "pending"
    with client.app.state.service.database.transaction() as con:
        files["files"] = {}
        db.put(con, pid, "run_files", files)
    post(client, f"{path}/tasks/{data['runs'][1]['task_id']}/settings", {"role": "Changed after preparation"})
    approve(client, path, record, status=409)
    assert all(run["state"] == "waiting_approval" for run in client.get("/api" + path).json()["runs"])


def test_scheduler_pauses_batch_for_aborted_prerequisite_and_expired_gate(client, tmp_path, monkeypatch):
    path, _, first, _, data = batch(client, tmp_path)
    record = post(client, path + "/dispatches", data, 201)
    approve(client, path, record)
    pid = path.split("/")[-1]
    runtime = client.app.state.runtime
    with runtime.database.transaction() as con:
        task = db.get(con, pid, "task", first["id"])
        task["state"] = "aborted"
        db.put(con, pid, "task", task)
    # Run one scheduler tick and fail if any execution would be submitted.
    def never_submit(*args, **kwargs):
        raise AssertionError("Blocked fixture must not launch an execution")
    monkeypatch.setattr(runtime.pool, "submit", never_submit)
    monkeypatch.setattr(runtime.stopping, "wait", lambda seconds: runtime.stopping.set())
    runtime._schedule()
    states = client.get("/api" + path).json()["runs"]
    assert states[0]["state"] == "cancelled" and states[1]["state"] == "paused"
    assert "aborted" in states[1]["blocked_reason"]
    assert client.get("/api" + path + "/dispatches").json()[0]["phase"] == "needs_attention"
    with runtime.database.transaction() as con:
        gate = db.get(con, pid, "approval", record["approval_id"])
        gate["expires_at"] = "2020-01-01T00:00:00+00:00"
        db.put(con, pid, "approval", gate)
        run = db.get(con, pid, "run", record["run_ids"][1])
        run["state"] = "queued"
        db.put(con, pid, "run", run)
    runtime.stopping.clear()
    runtime._schedule()
    states = client.get("/api" + path).json()["runs"]
    assert states[1]["state"] == "paused" and "expired" in states[1]["blocked_reason"]


def test_busy_identity_does_not_starve_another_agents_ready_task(client, tmp_path, monkeypatch):
    path, _, busy_agent, connection, occupied = api_project(client, tmp_path)
    post(client, f"{path}/agents/{busy_agent['id']}/profile", {"max_parallel_tasks": 1})
    post(client, f"{path}/tasks/{occupied['id']}/lease", {"agent_id": busy_agent["id"]})
    ready_agent = post(client, path + "/agents", {"name": "Available executor", "provider": "openai"}, 201)
    tasks = [post(client, path + "/tasks", {"title": f"Independent task {index}", "acceptance": ["Verified result"], "budget_usd": 1}, 201) for index in range(3)]
    data = {"name": "Capacity fixture", "runs": [{"task_id": task["id"], "agent_id": (busy_agent if index < 2 else ready_agent)["id"], "connection_id": connection["id"], "max_cost_usd": .5} for index, task in enumerate(tasks)]}
    record = post(client, path + "/dispatches", data, 201)
    approve(client, path, record)
    runtime = client.app.state.runtime
    submitted = []
    def capture_submit(function, pid, rid):
        submitted.append(rid)
        return Future()  # Records admission without running provider or Docker code.
    monkeypatch.setattr(runtime.pool, "submit", capture_submit)
    monkeypatch.setattr(runtime.stopping, "wait", lambda seconds: runtime.stopping.set())
    runtime._schedule()
    assert submitted == [record["run_ids"][2]]
    runs = client.get("/api" + path).json()["runs"]
    assert all("concurrency limit" in run["blocked_reason"] for run in runs[:2])
    assert not runtime.last_scheduler_error
