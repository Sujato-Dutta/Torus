# Consolidated verification handoff

Manual feature testing is deferred at the owner's request. This checklist is not a record of passing manual results; [STATUS.md](STATUS.md) records automated checks separately. Use disposable projects and restricted test keys with provider-side limits before real work.

## Build and core regression

- Install requirements into `venv/`, run the backend, build the frontend, and verify owner connection plus API docs.
- Run `venv/Scripts/python.exe -m pytest backend/tests -q` (or `venv/bin/python`). New control regressions use fixtures and make no Docker/model calls.
- Run the controlled evaluator and inspect its synthetic/not-run labels. No real-agent quality claim should appear.
- Confirm another API worker/controller is rejected for the same data directory.

## Source and memory

- Create a disposable directory with README, code, a binary, `.env`, dependency folders and a symlink/junction if supported. Only explicitly selected eligible text is imported; excluded paths and traversal fail.
- Preserve CRLF source bytes through import and unchanged-diff checks.
- Review source evidence, verify a scoped memory claim, then reimport a changed referenced file. It becomes stale and disappears from new Passports.
- Check target/source agent scopes, artifact reads, revoked/rotated tokens, expiry and supersession, including transitive prerequisites.
- Confirm pending/unverified/poisoned claims never become trusted merely by appearing in source or an agent response.

## Provider and sandbox execution

- Build a reviewed runner image. Configure a restricted API key, available model and explicit current rates. Enroll a matching API identity.
- Preparing a run must not start it or incur usage before approval. Wrong-provider identities, duplicate task runs and oversized reservations fail.
- With Docker unavailable or image missing, execution fails before a model call, with no host fallback.
- Approve a small run. Verify no host mounts/network/key env inside the container, resource limits, approved-command selection and file path restrictions.
- With per-file approval enabled, reject a write, approve another, and confirm deletion always requests approval. Expired decisions must not authorize execution.
- Verify final checks run on final files and remain pending evidence. Request changes and ensure previous-revision evidence cannot accept the revised task; newer unverified evidence cannot be bypassed.
- Inspect reported usage, price assumptions, token/turn/time caps, reservations, deadline handling, schedules and prerequisite blockers. Exercise an API rejection and an ambiguous request timeout without silent retry.

## Continuity and integration

- Pause during a run; wait for a stopped durable snapshot. Cancel during a check. Restart during an active paid/tool turn and inspect interrupted/uncertain states.
- Perform an approved cross-provider handoff, selecting its exact source run for continuation. Changed task/context/files or unapproved cross-agent continuation must fail.
- Review diffs, create an overlapping-run scenario, modify a host file before integration, and confirm conflict detection prevents overwrite.
- Accept evidence/task completion, approve integration, then apply. Confirm exact bytes and stale-memory invalidation.
- Interrupt source integration in a disposable directory. Reconciliation must verify actual files without writing them; abandonment must explicitly record uncertainty and leave files unchanged.

## Routing and independent consensus

- In Control → Orchestration, configure capability tags and complexity/concurrency limits. Required tags, disabled profiles, competing leases and capacity must affect recommendations and actual assignment/start admission. An accepted handoff must not bypass those limits.
- Compare managed agents in Prepare run using different token estimates/preferences. No provider call should occur. Inspect exclusions, sample counts and unknown durations; zero-history agents must not display fabricated performance results. Selecting a suggestion must populate both connection and identity, while retaining ordinary run approval.
- Set a review quorum and optional provider diversity. Submit criterion evidence and send the task to review. Completion must fail until the configured round succeeds; self-review and impossible provider-diversity assignments must fail.
- Assign a round and connect reviewer-only identities through MCP/HTTP without task leases. Confirm exact file/evidence packet access and refusal of unrelated project tasks, Passports, general artifact reads, execution and owner impersonation. Each reviewer sees only its own votes.
- Approve with one reviewer, request changes with another and verify dissent blocks completion. Abstentions never count as approvals; every selected reviewer must respond. Duplicate votes and replacement rounds in the same revision must fail.
- Replace current evidence, change the contract/file checkpoint or revoke a reviewer. Previous votes must not accept changed work. Request changes, produce new-revision evidence and assign a fresh round. Old records stay historical.
- Independently inspect the packet hash, owner evidence verification, accepted completion and completion-report review export. Consensus alone must not verify artifacts, apply files or initiate paid execution.

## Objective plans and batch dispatch

- Propose a graph with forward/local references and existing prerequisites. Cycles, missing references, duplicate keys/dependencies and oversized allocations must fail without partial writes. Proposal/approval alone must create no tasks or paid calls.
- Approve and commit a plan. All tasks and resolved dependencies appear together. Repeating commit returns the same task IDs. Changed project settings, expired deadlines, consumed allocation capacity or cancelled proposals prevent stale commits.
- Prepare a multi-provider batch with explicit task snapshots, commands and caps. One invalid member must leave no new run, reservation or approval. Confirm one exact batch gate queues all selected members together and rejection cancels all of them.
- Verify independent tasks can use both workers while busy identities do not starve other ready agents. Downstream tasks wait for accepted prerequisites. Expired approvals, changed contracts and aborted prerequisites pause queued work visibly.
- Confirm dependent runs retain their explicitly approved snapshots. Cancel/reprepare with a fresh import when downstream work needs newly integrated source; no unapproved file transfer should occur.
- Cancel batches before approval, while queued and during active tools/provider calls. Unfinished work stops at documented boundaries, pending starts/tools become unusable, completed output and accepted tasks remain, and in-flight charges still settle. Inspect plan/batch progress and completion-report exports.

## Interface and external agent

- Walk through all desktop/mobile views, dialogs, keyboard focus, error states, stale/expired statuses, source search, token handling and export downloads.
- Open two tabs; mutations should update through the event stream. Interrupt it and confirm polling/reconnection works without URL tokens.
- Connect one real MCP client. Exercise assigned context, evidence, coordination and handoff. Owner credentials and out-of-scope requests must be refused.
- Rotate/revoke agent and provider credentials. Future requests/runs stop, without secrets appearing in exports or logs.

## Native coding-agent adapters

- Check Settings native setup status, including missing executables/SDKs and incompatible Codex restricted-read schemas. Refresh after updating the executable. Metadata discovery must not log in, import credentials or generate paid output.
- Configure explicit native API-key connections and matching identities. Missing advisory-limit consent must reject both individual/batch preparation. Review the exact native disclosure before approval; Docker failure must prevent generation.
- Exercise a small native run using a supported Codex build/Claude SDK. Confirm proposed reads/writes/checks execute through Torus's Docker tools and existing approvals. Native builtin shell/files/network/MCP/plugin requests must not escape the configured restrictions. Verify selected model/account, structured formatter behavior and actual SDK/CLI compatibility.
- Inspect temporary working/config directories and process environments: no host repository import, inherited consumer login, extra provider/cloud credential or interpreter/proxy override. Check normal process-tree cleanup and separately assess hard-crash temporary-file retention.
- Test native cancellation, timeout, malformed output, unknown usage, cap overrun and restart. No uncertain paid action is automatically replayed; known usage is accounted before pausing invalid proposals. Final checks still leave pending evidence and owner acceptance remains necessary.
- Verify native/direct adapters from one vendor cannot satisfy a two-provider review quorum. Native reviewer runs are not automatically launched by a review assignment.

## Storage and deployment

- Back up database and key. In a disposable copy, stop the server and run legacy encryption migration; inspect envelopes, audit integrity and encrypted rollback backup. Check failure with a missing/wrong key.
- Verify application and runner Dockerfiles separately. The default API container has no daemon socket and is not the documented managed-run host setup.
- Retest restart recovery, dependency/model SDK compatibility and actual provider billing before trusting real unattended work.
