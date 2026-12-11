"""Local stdio tools for compatible coding agents. Never use the owner token here."""

import json
import os
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from mcp.server import MCPServer

server = MCPServer("Torus project workspace")


def call(path, body=None):
    base = os.environ.get("TORUS_API_URL", "http://127.0.0.1:8000/api").rstrip("/")
    target = urlsplit(base)
    if target.scheme != "http" or target.hostname not in ("localhost", "127.0.0.1") or target.username or target.password or target.query or target.fragment:
        raise ValueError("The local MCP bridge accepts only a loopback Torus HTTP API")
    token = os.environ.get("TORUS_AGENT_TOKEN", "")
    if not token:
        raise ValueError("Set TORUS_AGENT_TOKEN to a scoped agent token")
    payload = None if body is None else json.dumps(body).encode()
    request = Request(base + path, data=payload, headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=30) as response:
            return json.load(response)
    except HTTPError as error:
        try:
            detail = json.load(error).get("detail", "Request refused")
        except Exception:
            detail = "Request refused"
        raise ValueError(f"Torus API {error.code}: {detail}") from None


def identity():
    me = call("/me")
    if me["role"] != "agent":
        raise ValueError("The MCP bridge refuses owner credentials; enroll an agent instead")
    project = os.environ.get("TORUS_PROJECT_ID", me["project_id"])
    if project != me["project_id"]:
        raise ValueError("TORUS_PROJECT_ID does not match the scoped agent token")
    return me, "/projects/" + project


@server.tool()
def assigned_tasks() -> list[dict]:
    """Read only tasks assigned to this scoped identity."""
    _, base = identity()
    return call(base + "/tasks")


@server.tool()
def project_passport(task_id: str, token_budget: int = 4000) -> dict:
    """Get current authorized, verified task context and source provenance."""
    me, base = identity()
    return call(base + "/passports", {"agent_id": me["id"], "task_id": task_id, "token_budget": token_budget})


@server.tool()
def source_evidence(artifact_id: str) -> dict:
    """Read source content only when authorized by current task/claim scopes."""
    _, base = identity()
    return call(base + "/artifacts/" + artifact_id)


@server.tool()
def renew_lease(task_id: str, minutes: int = 30) -> dict:
    """Renew an existing assignment; cannot claim new tasks or bypass blockers."""
    me, base = identity()
    return call(f"{base}/tasks/{task_id}/lease", {"agent_id": me["id"], "minutes": minutes})


@server.tool()
def submit_evidence(task_id: str, title: str, content: str, acceptance_index: int, reference: str = "") -> dict:
    """Submit externally observed evidence. Only the human owner can verify it."""
    _, base = identity()
    return call(f"{base}/tasks/{task_id}/evidence", {"title": title, "content": content, "acceptance_index": acceptance_index, "reference": reference})


@server.tool()
def propose_memory(task_id: str, proposition: str, artifact_id: str, kind: str = "fact", file_refs: list[str] | None = None,
                   allowed_agents: list[str] | None = None, supersedes: str | None = None) -> dict:
    """Propose sourced memory without promoting it to trusted state."""
    _, base = identity()
    return call(base + "/claims", {"task_id": task_id, "proposition": proposition, "artifact_id": artifact_id,
                "kind": kind, "file_refs": file_refs or [], "allowed_agents": allowed_agents or [], "supersedes": supersedes})


@server.tool()
def task_status(task_id: str, state: str, note: str = "") -> dict:
    """Pause or submit assigned work for review. Completion is owner-only."""
    if state not in ("paused", "review"):
        raise ValueError("Agents can only pause or submit work for review")
    _, base = identity()
    return call(f"{base}/tasks/{task_id}/transition", {"state": state, "note": note})


@server.tool()
def propose_handoff(task_id: str, target_agent_id: str, checkpoint: str, risks: str = "") -> dict:
    """Pause assigned work and ask the human to validate a scoped transfer."""
    _, base = identity()
    return call(f"{base}/tasks/{task_id}/handoffs", {"target_agent_id": target_agent_id, "checkpoint": checkpoint, "risks": risks})


@server.tool()
def incoming_handoffs() -> list[dict]:
    """Read approved checkpoints addressed to this identity's current tasks."""
    _, base = identity()
    return call(base + "/handoffs")


@server.tool()
def coordinate(task_id: str, kind: str, message: str, related_task_ids: list[str] | None = None) -> dict:
    """Accept/refuse work, request prerequisites, flag a conflict, or escalate."""
    _, base = identity()
    return call(base + "/negotiations", {"task_id": task_id, "kind": kind, "message": message, "related_task_ids": related_task_ids or []})


@server.tool()
def coordination_requests() -> list[dict]:
    """Read coordination requests and owner resolutions for assigned tasks."""
    _, base = identity()
    return call(base + "/negotiations")


@server.tool()
def assigned_reviews() -> list[dict]:
    """Read this identity's independent review assignments and its own responses."""
    _, base = identity()
    return call(base + "/reviews")


@server.tool()
def review_packet(review_id: str) -> dict:
    """Read the exact assigned evidence/files; grants no task execution access."""
    _, base = identity()
    return call(f"{base}/reviews/{review_id}/packet")


@server.tool()
def submit_review(review_id: str, packet_hash: str, verdict: str, note: str) -> dict:
    """Independently approve, request_changes or abstain once for this packet hash."""
    _, base = identity()
    return call(f"{base}/reviews/{review_id}/vote", {"packet_hash": packet_hash, "verdict": verdict, "note": note})


if __name__ == "__main__":
    identity()  # Validate role/scope before advertising tools; stdout is reserved for MCP.
    server.run(transport="stdio")
