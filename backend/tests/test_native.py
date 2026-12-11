"""Native bridge contracts; fake harness/SDK responses, no paid generation or Docker."""

import asyncio
import io
import json
import os
import sys

import pytest
from jsonschema import Draft202012Validator

from backend import db, native, native_worker
from backend.native_process import bounded_query
from backend.runtime import TOOLS
from backend.tests.test_workflows import client, post, setup_project, lease, evidence, verify_artifact


def native_fixture(client, monkeypatch, provider="codex"):
    monkeypatch.setattr(native, "require_native", lambda provider: None)
    project = post(client, "/projects", {"name": "Native fixture", "goal": "Supervised native actions", "budget_usd": 5}, 201)
    path = "/projects/" + project["id"]
    agent = post(client, path + "/agents", {"name": "Native executor", "provider": provider}, 201)
    connection = post(client, path + "/connections", {"name": "Never called", "provider": provider, "model": "fixture-native-model",
        "api_key": "fixture-native-key-" + "x" * 32, "input_usd_per_million": 1, "output_usd_per_million": 1}, 201)
    task = post(client, path + "/tasks", {"title": "Native action", "acceptance": ["Reviewed actual result"], "budget_usd": 2}, 201)
    return path, agent, connection, task


def test_restricted_read_compatibility_rejects_older_or_incomplete_protocols():
    policy = {"oneOf": [{"properties": {"type": {"enum": ["readOnly"]}}}]}
    document = {"definitions": {"SandboxPolicy": policy}}
    assert not native.supports_restricted_read(document)
    policy["oneOf"][0]["properties"]["access"] = {"$ref": "#/definitions/ReadOnlyAccess"}
    document["definitions"]["ReadOnlyAccess"] = {"oneOf": [{"properties": {
        "type": {"enum": ["restricted"]}, "readableRoots": {"type": "array"}, "includePlatformDefaults": {"type": "boolean"},
    }}]}
    assert native.supports_restricted_read(document)
    del document["definitions"]["ReadOnlyAccess"]["oneOf"][0]["properties"]["readableRoots"]
    assert not native.supports_restricted_read(document)


def test_native_environment_does_not_inherit_credentials_config_or_injection(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "private-consumer-session")
    monkeypatch.setenv("OPENAI_API_KEY", "other-project-key")
    monkeypatch.setenv("NODE_OPTIONS", "--require=untrusted.js")
    monkeypatch.setenv("HTTP_PROXY", "http://untrusted.invalid")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "private-cloud-key")
    env = native.isolated_environment(tmp_path, "claude", "fixture-explicit-key", 2048)
    assert env["ANTHROPIC_API_KEY"] == "fixture-explicit-key"
    assert not {"ANTHROPIC_AUTH_TOKEN", "OPENAI_API_KEY", "NODE_OPTIONS", "HTTP_PROXY", "AWS_SECRET_ACCESS_KEY"} & set(env)
    assert env["ANTHROPIC_BASE_URL"] == "https://api.anthropic.com"
    assert env["CLAUDE_CODE_MAX_RETRIES"] == "0"
    assert env["CLAUDE_CONFIG_DIR"].startswith(str(tmp_path))


def test_action_schema_excludes_arbitrary_tools_and_extra_arguments():
    validator = Draft202012Validator(native.decision_schema(TOOLS))
    valid = {"summary": "Inspect files", "actions": [{"name": "list_files", "arguments": {}}]}
    assert validator.is_valid(valid)
    assert not validator.is_valid({"summary": "Host command", "actions": [{"name": "exec_command", "arguments": {"cmd": "anything"}}]})
    assert not validator.is_valid({"summary": "Extra field", "actions": [{"name": "list_files", "arguments": {"path": "/"}}]})
    assert not validator.is_valid({"summary": "Too many", "actions": valid["actions"] * 9})


def test_native_adapter_preserves_model_and_explicit_history_without_executing_actions(monkeypatch):
    monkeypatch.setattr(native, "require_native", lambda provider: None)
    monkeypatch.setattr(native, "codex_path", lambda: "fixture-codex")
    seen = {}
    def fake_query(argv, payload, **kwargs):
        seen.update(request=json.loads(payload), argv=argv, env=kwargs["env"])
        return json.dumps({"decision": {"summary": "Read source", "actions": [{"name": "read_file", "arguments": {"path": "main.py"}}]},
                           "input_tokens": 100, "output_tokens": 30, "usage_known": True}).encode()
    monkeypatch.setattr(native, "bounded_query", fake_query)
    adapter = native.NativeAdapter("codex", "fixture-secret-key")
    turn = adapter.turn(model="explicit-model", prompt="Authorized task", state={}, tools=TOOLS, max_output_tokens=1024, budget_usd=.1, guard=lambda: None)
    assert seen["request"]["model"] == "explicit-model"
    assert "fixture-secret-key" not in db.canonical(seen["request"])
    assert seen["env"]["OPENAI_API_KEY"] == "fixture-secret-key"
    assert "-I" in seen["argv"] and turn.usage_known and not turn.error
    assert turn.calls[0]["name"] == "read_file"
    updated = adapter.results(turn.state, [{"id": turn.calls[0]["id"], "name": "read_file", "result": {"content": "fixture"}}])
    assert updated["history"][-1]["results"][0]["result"]["content"] == "fixture"
    assert "results" not in turn.state["history"][-1]
    adapter.close()
    assert adapter.key == ""


def test_invalid_native_output_keeps_usage_but_never_becomes_completion(monkeypatch):
    monkeypatch.setattr(native, "require_native", lambda provider: None)
    monkeypatch.setattr(native, "bounded_query", lambda *args, **kwargs: json.dumps({"decision": {"summary": "Unsafe", "actions": [{"name": "Bash", "arguments": {}}]},
        "input_tokens": 123, "output_tokens": 45, "usage_known": True}).encode())
    result = native.NativeAdapter("claude", "fixture-key").turn(model="fixture", prompt="Task", state={}, tools=TOOLS, max_output_tokens=128, budget_usd=.1, guard=lambda: None)
    assert result.error and result.calls == [] and result.input_tokens == 123 and result.usage_known
    monkeypatch.setattr(native, "bounded_query", lambda *args, **kwargs: b'{"setup_error":true}')
    with pytest.raises(native.NativeSetupError):
        native.NativeAdapter("claude", "fixture-key").turn(model="fixture", prompt="Task", state={}, tools=TOOLS, max_output_tokens=128, budget_usd=.1, guard=lambda: None)


@pytest.mark.parametrize("provider", ["codex", "claude"])
def test_native_start_requires_explicit_advisory_limit_consent(client, monkeypatch, provider):
    # Runtime imports this guard directly; patch it so no real CLI introspection is needed.
    monkeypatch.setattr("backend.runtime.require_native", lambda provider: None)
    path, agent, connection, task = native_fixture(client, monkeypatch, provider)
    body = {"task_id": task["id"], "agent_id": agent["id"], "connection_id": connection["id"], "max_cost_usd": 1}
    post(client, path + "/runs", body, status=422)
    run = post(client, path + "/runs", {**body, "native_limit_consent": True}, 201)
    snapshot = client.get("/api" + path).json()
    gate = next(item for item in snapshot["approvals"] if item["id"] == run["approval_id"])
    assert gate["payload"]["native_limit_consent"] is True and "advisory" in gate["payload"]["native_notice"]
    assert "fixture-native-key" not in db.canonical(snapshot)
    assert client.get("/api/native-status", headers={"Authorization": f"Bearer {agent['token']}"}).status_code == 403


def test_codex_worker_uses_restricted_rpc_and_collects_total_usage(monkeypatch, tmp_path):
    class Stream(io.BytesIO):
        def close(self):
            pass
    events = [
        {"id": 1, "result": {}},
        {"id": 2, "result": {"thread": {"id": "fixture-thread"}, "modelProvider": "torus_openai", "instructionSources": []}},
        {"id": 3, "result": {"data": [], "nextCursor": None}},
        {"id": 4, "result": {"turn": {"id": "fixture-turn"}}},
        {"method": "thread/tokenUsage/updated", "params": {"tokenUsage": {"total": {"inputTokens": 120, "outputTokens": 20}}}},
        {"method": "item/completed", "params": {"item": {"type": "agentMessage", "text": '{"summary":"Done","actions":[]}'}}},
        {"method": "turn/completed", "params": {"turn": {"status": "completed"}}},
    ]
    class Child:
        stdin = Stream()
        stdout = Stream(b"\n".join(json.dumps(event).encode() for event in events) + b"\n")
        def kill(self): pass
        def wait(self, timeout): return 0
    monkeypatch.setattr(native_worker.subprocess, "Popen", lambda *args, **kwargs: Child())
    monkeypatch.chdir(tmp_path)
    receipt = {"setup_error": True}
    native_worker.run_codex({"codex_path": "fixture-cli", "model": "explicit-model", "restricted_read_supported": True,
                             "prompt": "Authorized context", "schema": native.decision_schema(TOOLS)}, receipt)
    sent = [json.loads(line) for line in Child.stdin.getvalue().splitlines()]
    thread = next(item["params"] for item in sent if item.get("method") == "thread/start")
    turn = next(item["params"] for item in sent if item.get("method") == "turn/start")
    assert thread["config"]["features.shell_tool"] is False and thread["ephemeral"] is True
    assert turn["sandboxPolicy"]["access"]["readableRoots"] == [str(tmp_path)]
    assert turn["sandboxPolicy"]["access"]["includePlatformDefaults"] is False
    assert receipt["usage_known"] and receipt["input_tokens"] == 120 and receipt["decision"]["actions"] == []


def test_claude_worker_limits_tools_and_allows_only_schema_formatter(monkeypatch):
    import claude_agent_sdk as sdk
    captured = {}
    decision = {"summary": "Inspect files", "actions": [{"name": "list_files", "arguments": {}}]}
    async def fake_query(*, prompt, options):
        captured["options"] = options
        yield sdk.ResultMessage(subtype="success", duration_ms=1, duration_api_ms=1, is_error=False, num_turns=1, session_id="fixture-session",
            structured_output=decision, usage={"input_tokens": 10, "output_tokens": 7, "cache_read_input_tokens": 5, "cache_creation_input_tokens": 3})
    monkeypatch.setattr(sdk, "query", fake_query)
    receipt = {"setup_error": True}
    asyncio.run(native_worker.run_claude({"model": "explicit-model", "budget_usd": .1, "prompt": "Authorized context", "schema": native.decision_schema(TOOLS)}, receipt))
    options = captured["options"]
    assert options.tools == [] and options.allowed_tools == ["StructuredOutput"]
    assert options.strict_mcp_config and not options.mcp_servers and options.setting_sources == []
    assert options.max_turns == 2 and options.max_budget_usd == .1
    assert (asyncio.run(options.can_use_tool("Bash", {}, None))).behavior == "deny"
    assert (asyncio.run(options.can_use_tool("StructuredOutput", decision, None))).behavior == "allow"
    hook = options.hooks["PreToolUse"][0].hooks[0]
    assert asyncio.run(hook({"tool_name": "Read", "tool_input": {"file_path": "/private"}}, None, None))["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert receipt["usage_known"] and receipt["input_tokens"] == 18 and receipt["output_tokens"] == 7


def test_native_process_bounds_and_cancellation_without_harness_or_provider(tmp_path):
    env = {name: value for name, value in os.environ.items() if name.upper() in ("SYSTEMROOT", "WINDIR", "PATH")}
    result = bounded_query([sys.executable, "-I", "-c", "import sys; sys.stdout.buffer.write(sys.stdin.buffer.read())"],
        b"fixture", cwd=tmp_path, env=env, guard=lambda: None)
    assert result == b"fixture"
    def cancel():
        raise RuntimeError("Fixture cancellation")
    with pytest.raises(RuntimeError, match="Fixture cancellation"):
        bounded_query([sys.executable, "-I", "-c", "import sys,time; sys.stdin.buffer.read(); time.sleep(10)"],
            b"fixture", cwd=tmp_path, env=env, guard=cancel)


def test_native_and_direct_adapters_from_same_vendor_do_not_satisfy_diversity(client):
    path, executor, claude, task = setup_project(client)
    direct = post(client, path + "/agents", {"name": "Direct Anthropic", "provider": "anthropic"}, 201)
    post(client, f"{path}/tasks/{task['id']}/policy", {"review_quorum": 2, "distinct_review_providers": True})
    lease(client, path, task, executor)
    source = evidence(client, path, task)
    verify_artifact(client, path, source)
    post(client, f"{path}/tasks/{task['id']}/transition", {"state": "review"})
    post(client, f"{path}/tasks/{task['id']}/reviews", {"reviewer_ids": [claude["id"], direct["id"]]}, status=409)


@pytest.mark.parametrize("outcome", ["success", "invalid", "unknown_usage"])
def test_native_runtime_executes_only_after_known_usage_and_preserves_review_gate(client, monkeypatch, outcome):
    monkeypatch.setattr("backend.runtime.require_native", lambda provider: None)
    path, agent, connection, task = native_fixture(client, monkeypatch, "claude")
    executed = []
    class Sandbox:
        def __init__(self, rid, image): pass
        def start(self, files): pass
        def stop(self): pass
        def files(self, protected=()): return {}
        def execute(self, name, arguments, commands):
            executed.append(name)
            return {"files": []}
    monkeypatch.setattr("backend.runtime.DockerSandbox", Sandbox)
    calls = []
    def fake_query(argv, payload, **kwargs):
        calls.append(json.loads(payload))
        decision = {"summary": "Next action", "actions": [{"name": "list_files", "arguments": {}}] if len(calls) == 1 else []}
        if outcome == "invalid":
            decision["actions"] = [{"name": "Bash", "arguments": {}}]
        return json.dumps({"decision": decision, "input_tokens": 100, "output_tokens": 20, "usage_known": outcome != "unknown_usage"}).encode()
    monkeypatch.setattr(native, "bounded_query", fake_query)
    run = post(client, path + "/runs", {"task_id": task["id"], "agent_id": agent["id"], "connection_id": connection["id"],
               "max_cost_usd": 1, "native_limit_consent": True}, 201)
    post(client, f"{path}/approvals/{run['approval_id']}/review", {"verdict": "approved", "note": "Fixture bridge only"})
    runtime = client.app.state.runtime
    runtime.inflight[run["id"]] = {"sandbox": None}
    runtime._work(path.split("/")[-1], run["id"])
    snapshot = client.get("/api" + path).json()
    finished = snapshot["runs"][0]
    if outcome == "success":
        assert executed == ["list_files"] and len(calls) == 2
        assert finished["state"] == "completed" and snapshot["tasks"][0]["state"] == "review"
        post(client, f"{path}/tasks/{task['id']}/transition", {"state": "done"}, status=409)
    else:
        assert executed == [] and finished["state"] == "paused"
        assert bool(finished.get("billing_uncertain")) == (outcome == "unknown_usage")
    assert finished["spent_usd"] > 0 and snapshot["audit_valid"]
