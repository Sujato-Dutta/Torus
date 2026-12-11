# API guide

All routes use `/api`. `/api/health` and the OpenAPI schema/docs are public metadata. Data endpoints require `Authorization: Bearer <token>`. Use the owner token in Mission Control; give agents only their one-time scoped token. Project IDs and object references are resolved inside the authorized project.

| Group | Routes |
| --- | --- |
| Projects | GET/POST /projects; GET /projects/{p}; POST /projects/{p}/settings |
| Imports | GET /projects/{p}/files; POST /projects/{p}/imports with paths and optional task_id |
| Agents | POST /projects/{p}/agents; POST /agents/{id}/revoke or /rotate (under project) |
| Tasks | GET/POST /projects/{p}/tasks; POST /tasks/{t}/lease, /transition, /settings, /spend (under project) |
| Evidence | POST /tasks/{t}/evidence; GET /artifacts/{id}; POST /artifacts/{id}/review (under project) |
| Memory | POST /projects/{p}/claims; POST /claims/{id}/review; POST /memory-check |
| Context | POST /projects/{p}/passports; POST /tasks/{t}/handoffs; GET /handoffs; POST /handoffs/{id}/accept |
| Connections | GET/POST /projects/{p}/connections; POST /connections/{id}/revoke |
| Runs | POST /projects/{p}/runs; POST /runs/{id}/pause, /resume, /cancel, /request-apply; GET /runs/{id}/changes or /files |
| Approvals | POST /projects/{p}/approvals/{id}/review, /execute, /cancel, /reconcile |
| Coordination | GET/POST /projects/{p}/negotiations; POST /negotiations/{id}/resolve |
| Orchestration | POST /projects/{p}/agents/{a}/profile; POST /tasks/{t}/policy or /routing (under project) |
| Independent review | POST /projects/{p}/tasks/{t}/reviews; GET /reviews; GET /reviews/{id}/packet; POST /reviews/{id}/vote (under project) |
| Objective plans | GET/POST /projects/{p}/plans; POST /plans/{id}/commit or /cancel (under project) |
| Batch dispatch | GET/POST /projects/{p}/dispatches; POST /dispatches/{id}/cancel (under project) |
| Exports/updates | GET /projects/{p}/audit, /completion-report, /stream?after={sequence} |

Full contracts and validation bounds are in `/api/docs` and `backend/models.py`. Routes in abbreviated table cells remain under the same project prefix.

`GET /native-status` is owner-only and returns native installation/compatibility status without provider login or model generation. `?refresh=true` clears the Codex executable-schema cache. Provider connections now accept `codex` (Codex App Server with an OpenAI API key) and `claude` (Claude Code Agent SDK with an Anthropic API key), alongside the direct APIs. Native `RunCreate` requires `native_limit_consent: true`; this acknowledgement is bound into individual/batch start approvals. Unsupported native setup rejects preparation. See [NATIVE.md](NATIVE.md) for limits and prerequisites.

## Agent permissions

Agents can read assigned tasks, compile their own Passport, renew their own lease, pause/submit work, submit evidence, propose memory/handoffs, read authorized source evidence/incoming handoffs, and exchange typed coordination requests. They cannot enroll peers, assign initial work, see owner snapshots, configure connections, start managed runs, approve any action, verify evidence/claims, or accept completion. The local MCP bridge exposes only this subset and refuses owner credentials.

Separately assigned reviewers can list their own rounds, fetch current exact packets, and submit one response per round. This grants no task assignment or general artifact access. Peer votes are hidden from reviewers. Owner credentials cannot submit agent votes. Creating review assignments, editing profiles/policies and requesting routing recommendations are owner-only.

Artifact reads require authored evidence in a current assignment, or a verified current claim visible to that agent in its task/prerequisites. Stale/superseded/expired claims do not authorize a new read. IDs alone convey no access. `allowed_agents: []` means project scope, still filtered by task relevance.

## Runs and approvals

`RunCreate` chooses task, matching provider agent and connection, import snapshot, optional stopped `resume_from`, caps, optional schedule, local image, approved command arrays, and write policy. Cross-agent continuation needs an accepted handoff bound to the selected source run's files. Creation returns `waiting_approval`. Reviewing the `run_start` approval as approved queues it; an accepted schedule/prerequisite check precedes execution. API charges are separate from subscriptions.

Review requests use `{verdict: approved|rejected, note: ...}`. Tool writes/deletions and integration approvals contain exact action payloads/hashes and expire. Integration approval is followed by an explicit execute call, requires accepted task evidence, and rechecks source files. Cancel applies only to unexecuted integration requests; run cancellation uses the run endpoint.

Reconcile failed/interrupted integrations using `{decision: confirm_applied|confirm_rolled_back|abandon, note: ...}`. Confirmation reads exact file outcomes and never writes source files. Abandonment records uncertainty, invalidates referenced memory, and releases the settings freeze; it does not assert that files were restored.

## Evidence and usage

Acceptance indices are zero-based. Check index maps to the same criterion index. All generated evidence remains pending; owner verification is separate. Done requires the latest evidence for each criterion in the current acceptance revision. Requesting changes increments the revision; old artifacts remain historical.

Configured or explicitly requested independent review additionally gates completion. Every selected reviewer must respond; approval quorum/provider diversity must be satisfied; any `request_changes` blocks acceptance. Evidence/files/contract changes invalidate the round. See [orchestration contracts and scoring](ORCHESTRATION.md).

Review diversity counts underlying providers: `codex` and `openai` both count as OpenAI; `claude` and `anthropic` both count as Anthropic. Different harnesses from one vendor cannot satisfy a two-provider requirement.

`profile` accepts `{capabilities: [...], max_complexity: low|medium|high, max_parallel_tasks: 1..10, enabled: true|false}`. `policy` accepts `{required_capabilities: [...], complexity: low|medium|high, preference: balanced|quality|speed|cost, review_quorum: 0..5, distinct_review_providers: true|false}`. Capability tags are unique lowercase identifier strings. `routing` accepts estimated_input_tokens (default 16000) and estimated_output_tokens (default 2048), returns advisory candidates/reasons/scores and records an audit event; it does not create a run.

Create a review with `{reviewer_ids: [agent_id, ...], instructions: ...}`. Review packet reads return `{review_id, packet_hash, packet}`. Votes accept `{packet_hash, verdict: approve|request_changes|abstain, note: ...}` using the assigned reviewer's token. A round cannot be replaced in the same acceptance revision; request task changes before a new round. Review and evidence approval endpoints are separate operations.

Task spend is additive and reserves room for active/queued run caps. Provider usage estimates use configured prices. Ambiguous calls retain their maximum reserved estimate and stop without hidden retry. A new reviewed run is required to continue after billing uncertainty; reconcile against actual provider usage externally. No endpoint claims provider billing enforcement.

## Plans and dispatch

These routes are owner-only. `PlanCreate` accepts `{name, objective, tasks: [...]}`. Each task extends `TaskCreate` with a unique `key`, `depends_on` (local task keys), optional `role`, and initial `orchestration` policy. Its ordinary `dependencies` field references existing in-project task IDs. Up to 20 nodes; missing/duplicate references and cycles reject. Creation returns a proposal and `objective_plan` approval ID without creating tasks or reserving budget.

After reviewing that approval, `POST /plans/{id}/commit` creates the graph atomically and consumes the approval. It rechecks project configuration, deadlines, external prerequisites and current budget. Successful commits are idempotent and return the same `task_ids` mapping. Draft cancellation prevents commit; committed graphs use ordinary task management. Plan list responses include approval status and accepted-task progress.

`DispatchCreate` accepts `{name, runs: [RunCreate, ...]}` with up to 20 distinct tasks. Preparation atomically creates all waiting-approval runs and reserves their caps. One `dispatch` approval binds each run's exact provider/model, task contract, file checkpoint, commands, schedule, caps and write policy. Reviewing it as approved queues all members atomically; there is no generic `/execute` step. Rejection cancels members. Workers validate the approved member payload again before any provider call.

Queued tasks wait for accepted prerequisites and available identity/global capacity. Expiry, changed contracts and aborted prerequisites pause them. Source snapshots stay explicit; dependency completion never silently supplies unapproved file contents. Batch cancellation cancels pending starts/tool approvals and requests controlled stop of active runs. Settling provider calls can still incur usage. List responses include progress and phase; completion reports include both plans and dispatches. See [workflow and limits](ORCHESTRATION.md).

## Errors and delivery

401: invalid token. 403: role/project/task denial. 404: missing in-scope object. 409: invalid state, stale approval/handoff, conflict, missing evidence, deadline, reservation or budget issue. 422: malformed input, path/model/command bounds or insufficient context budget.

Writes are not general idempotent operations. After an ambiguous timeout, inspect state before retrying. In-flight provider requests cannot always be cancelled. The SSE stream uses the Authorization header, never URL tokens, and returns sequence/id/type/time/actor metadata only. Use ordinary snapshots for payloads. Do not log bearer headers or provider credentials.
