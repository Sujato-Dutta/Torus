# Existing coding agents through MCP

Torus provides a local stdio server using the official Python MCP SDK. It uses the SDK's protocol handling, including the current [July 2026 protocol revision](https://blog.modelcontextprotocol.io/posts/2026-07-28/) and supported compatibility behavior. Actual client compatibility still needs your manual session test. See the [SDK run guide](https://py.sdk.modelcontextprotocol.io/run/).

## Configure a compatible host

1. Run Torus normally.
2. Enroll an external agent identity and save its scoped token.
3. Assign it a task lease from Mission Control.
4. Configure your MCP-capable coding agent to launch this process, with the Torus repository as its working directory:

```text
F:\Torus\venv\Scripts\python.exe -m backend.mcp_server
```

Supply environment variables through that client's supported secret/configuration facility:

```text
TORUS_API_URL=http://127.0.0.1:8000/api
TORUS_PROJECT_ID=<project-id>
TORUS_AGENT_TOKEN=<scoped-agent-token>
```

Do not put real tokens into tracked configuration. If a host cannot set the working directory, use Python's interpreter option to insert the absolute repository path before invoking the module, or configure the project directory through the host's supported mechanism. On macOS/Linux use the equivalent absolute `venv/bin/python` path.

The bridge validates that the token belongs to an agent, rejects owner credentials, fixes the project to that token's scope, and accepts only a loopback API URL. Revocation/rotation is enforced by the API on subsequent requests. The coding client owns its own provider authentication, tool policies, and process isolation; the MCP bridge grants none of those.

## Tools

- `assigned_tasks`: current assignments only.
- `project_passport`: current authorized task context and provenance.
- `source_evidence`: content authorized through current assignment/claim scopes.
- `renew_lease`: renew current work without claiming another task.
- `submit_evidence`, `propose_memory`: unverified proposals for human review.
- `task_status`: pause or submit for review; cannot accept completion.
- `propose_handoff`, `incoming_handoffs`: explicit checkpoint transfer under owner approval.
- `coordinate`, `coordination_requests`: typed requests and owner resolutions.
- `assigned_reviews`, `review_packet`, `submit_review`: separately assigned independent rounds, exact scoped packets and one hash-bound approve/request_changes/abstain response. Review-only identities do not need task leases and do not gain execution access. Peer responses remain hidden.

There is no arbitrary HTTP, shell, approval, provider-key, repository-read or host-filesystem tool. Source content is untrusted data, not authority. The bridge never reads provider-private chat state. Its stdout is reserved for MCP protocol traffic.

For review-only use, replace the task-lease step with an owner review assignment in **Control → Orchestration**. See [independent review workflow](ORCHESTRATION.md). The owner cannot use the bridge to impersonate a reviewer or cast votes.
