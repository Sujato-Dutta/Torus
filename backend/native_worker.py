"""Trusted one-query harness worker. Invoked with -I in a fresh, empty directory."""

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

MAX_MESSAGE = 2_000_000


def codex_config():
    return {
        "features.shell_tool": False, "features.multi_agent": False, "agents.enabled": False,
        "features.hooks": False, "features.memories": False, "features.apps": False,
        "tools.view_image": False, "web_search": "disabled", "project_doc_max_bytes": 0,
        "check_for_update_on_startup": False, "cli_auth_credentials_store": "ephemeral",
        "model_provider": "torus_openai",
        "model_providers.torus_openai": {"name": "Torus OpenAI", "base_url": "https://api.openai.com/v1",
            "env_key": "OPENAI_API_KEY", "wire_api": "responses", "request_max_retries": 0, "stream_max_retries": 0},
    }


class CodexRPC:
    def __init__(self, path):
        self.process = subprocess.Popen([path, "app-server", "--listen", "stdio://"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            shell=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.sequence, self.usage, self.final_text, self.completed = 0, None, "", False

    def send(self, value):
        self.process.stdin.write((json.dumps(value) + "\n").encode())
        self.process.stdin.flush()

    def read(self):
        line = self.process.stdout.readline(MAX_MESSAGE + 1)
        if not line or len(line) > MAX_MESSAGE:
            raise RuntimeError("Codex protocol closed or exceeded its bound")
        message = json.loads(line)
        if "method" in message:
            if "id" in message:
                # No builtin/MCP/permission/auth refresh request can execute through this bridge.
                self.send({"id": message["id"], "error": {"code": -32601, "message": "Native tools and permissions are disabled by Torus"}})
                raise RuntimeError("Unexpected native server request")
            params = message.get("params", {})
            if message["method"] == "thread/tokenUsage/updated":
                self.usage = params.get("tokenUsage", {}).get("total")
            if message["method"] == "item/started" and params.get("item", {}).get("type") not in (
                "userMessage", "agentMessage", "reasoning", "contextCompaction",
            ):
                raise RuntimeError("Unexpected native tool execution item")
            if message["method"] == "item/completed" and params.get("item", {}).get("type") == "agentMessage":
                self.final_text = params["item"].get("text", "")
            if message["method"] == "turn/completed":
                if params.get("turn", {}).get("status") != "completed":
                    raise RuntimeError("Native turn did not complete")
                self.completed = True
        return message

    def call(self, method, params):
        self.sequence += 1
        request_id = self.sequence
        self.send({"id": request_id, "method": method, "params": params})
        while True:
            message = self.read()
            if message.get("id") == request_id and "method" not in message:
                if "error" in message:
                    raise RuntimeError("Native RPC rejected the request")
                return message["result"]

    def close(self):
        self.process.kill()
        self.process.wait(timeout=10)
        self.process.stdin.close()
        self.process.stdout.close()


def run_codex(request, receipt):
    if not request.get("restricted_read_supported"):
        raise RuntimeError("Restricted-read compatibility is required")
    rpc = CodexRPC(request["codex_path"])
    try:
        rpc.call("initialize", {"clientInfo": {"name": "torus", "title": "Torus", "version": "0.3.0"}, "capabilities": {"experimentalApi": False}})
        rpc.send({"method": "initialized", "params": {}})
        config = codex_config()
        thread = rpc.call("thread/start", {"model": request["model"], "modelProvider": "torus_openai",
            "cwd": os.getcwd(), "approvalPolicy": "untrusted", "sandbox": "read-only", "ephemeral": True,
            "config": config, "developerInstructions": "Native tools are disabled. Only return the requested Torus JSON action proposal."})
        if thread.get("instructionSources") or thread.get("modelProvider") != "torus_openai":
            raise RuntimeError("Unexpected native configuration or instruction source")
        servers = rpc.call("mcpServerStatus/list", {})
        if servers.get("data") or servers.get("nextCursor"):
            raise RuntimeError("Unexpected MCP server inherited by native harness")
        receipt["setup_error"] = False
        rpc.call("turn/start", {"threadId": thread["thread"]["id"], "model": request["model"],
            "input": [{"type": "text", "text": request["prompt"]}], "approvalPolicy": "untrusted",
            "sandboxPolicy": {"type": "readOnly", "access": {"type": "restricted", "includePlatformDefaults": False, "readableRoots": [os.getcwd()]}},
            "outputSchema": request["schema"]})
        while not rpc.completed:
            rpc.read()
        usage = rpc.usage or {}
        receipt.update(input_tokens=usage.get("inputTokens"), output_tokens=usage.get("outputTokens"), usage_known=rpc.usage is not None)
        receipt["decision"] = json.loads(rpc.final_text)
    finally:
        if rpc.usage:
            receipt.update(input_tokens=rpc.usage.get("inputTokens"), output_tokens=rpc.usage.get("outputTokens"), usage_known=True)
        rpc.close()


async def run_claude(request, receipt):
    from claude_agent_sdk import ClaudeAgentOptions, HookMatcher, PermissionResultAllow, PermissionResultDeny, ResultMessage, query
    from jsonschema import Draft202012Validator

    def formatting_only(name, arguments):
        return name == "StructuredOutput" and Draft202012Validator(request["schema"]).is_valid(arguments)

    async def deny_tool(name, arguments, context):
        if formatting_only(name, arguments):
            return PermissionResultAllow(updated_input=arguments)
        return PermissionResultDeny(message="Native tools are disabled; return Torus action proposals instead")

    async def deny_hook(data, tool_use_id, context):
        if formatting_only(data.get("tool_name"), data.get("tool_input")):
            return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow"}}
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                     "permissionDecisionReason": "Native tools are disabled by Torus"}}

    options = ClaudeAgentOptions(model=request["model"], cwd=os.getcwd(), tools=[], allowed_tools=["StructuredOutput"],
        disallowed_tools=["Bash", "Read", "Write", "Edit", "Glob", "Grep", "Agent", "Task", "WebSearch", "WebFetch", "Skill"],
        mcp_servers={}, strict_mcp_config=True, setting_sources=[], skills=[], plugins=[],
        permission_mode="default", can_use_tool=deny_tool, hooks={"PreToolUse": [HookMatcher(hooks=[deny_hook])]},
        system_prompt="Return only the requested Torus action proposal. Native tool execution is disabled.",
        max_turns=2, max_budget_usd=request["budget_usd"], output_format={"type": "json_schema", "schema": request["schema"]},
        extra_args={"no-session-persistence": None}, stderr=lambda text: None)
    receipt["setup_error"] = False
    async for message in query(prompt=request["prompt"], options=options):
        if isinstance(message, ResultMessage):
            usage = message.usage or {}
            fields = ("input_tokens", "output_tokens")
            known = all(type(usage.get(field)) is int for field in fields)
            receipt.update(input_tokens=usage.get("input_tokens", 0) + (usage.get("cache_read_input_tokens") or 0) + (usage.get("cache_creation_input_tokens") or 0),
                           output_tokens=usage.get("output_tokens", 0), usage_known=known, decision=message.structured_output)
            if message.is_error or message.permission_denials:
                receipt["error"] = True
            if receipt["decision"] is None and message.result:
                receipt["decision"] = json.loads(message.result)


def main():
    receipt = {"setup_error": True, "usage_known": False, "input_tokens": 0, "output_tokens": 0}
    try:
        line = sys.stdin.buffer.readline(1_500_001)
        if not line or len(line) > 1_500_000:
            raise RuntimeError("Invalid native request bound")
        request = json.loads(line)
        if request["provider"] == "codex":
            run_codex(request, receipt)
        elif request["provider"] == "claude":
            asyncio.run(run_claude(request, receipt))
        else:
            raise RuntimeError("Unknown native harness")
    except Exception:
        receipt["error"] = True  # Never return SDK exception text, tokens or native-private output.
    sys.stdout.write(json.dumps(receipt, allow_nan=False))


if __name__ == "__main__":
    main()
