# Architecture and trust boundaries

## Modules

| Module | Concern |
| --- | --- |
| main.py / routes.py | HTTP composition, bearer dependency, host/origin rules, static UI, feature routes and event stream |
| models.py | Strict validated input contracts; unknown fields rejected |
| service.py | Project/agent/task/evidence/memory/passport/handoff invariants |
| db.py / security.py | SQLite transactions, encrypted payloads, canonical hashes, append-only events, key custody and redaction |
| context.py | Permission-filtered, current, evidence-linked context for a task and transitive prerequisites |
| control.py | Provider connections, action approvals, settings, token rotation, typed coordination |
| orchestration.py / contracts.py | Capability/complexity/concurrency admission, explainable routing, shared execution signatures and exact-packet independent consensus |
| missions.py | Objective DAG proposals, exact approvals, atomic graph commit, transactional batch preparation/queueing, cancellation and progress |
| workspace.py | Selected-file imports, diff/conflict review, guarded source integration, reconciliation |
| runtime.py / locking.py | Single-controller scheduling, run lifecycle, reservations, paid-call/tool coordination, recovery |
| adapters.py | Provider-specific official SDK message/tool formats; no host tool execution |
| native.py / native_worker.py / native_process.py | Native compatibility discovery, schema-validated action bridge, isolated harness configuration and bounded process-tree lifecycle |
| sandbox.py / worker.py | Docker-only process boundary and constant in-container file/check worker |
| mcp_server.py | Local scoped stdio connector for compatible external coding agents |
| evaluate.py / benchmark.py | Synthetic contract evaluation and reviewed real paired-record aggregation |

Frontend modules separate the shell/data lifecycle, project views, control views/forms, task detail, shared controls, typed transport, dependency visualization and event subscription. No queues, microservices, vector database or ORM are introduced.

## Persistence and authority

Projects, typed objects, token digests and events remain in SQLite. `BEGIN IMMEDIATE` serializes validate/write operations; projections and events commit together. The schema remains version 1 with backward-readable encrypted payload envelopes. Private companion objects use namespaced physical IDs so run/review IDs can refer to their files, continuations and packets without primary-key collisions. Logical IDs inside encrypted records remain unchanged. Application-level record encryption is not whole-database encryption: indexed IDs, object kinds, relationships, event types/timestamps and credential digests remain visible.

New JSON payloads are encrypted with authenticated Fernet using a local key or TORUS_STORAGE_KEY. Older plaintext rows are readable until the explicit stopped-application migration. Provider connection keys are encrypted and excluded from public reads, snapshots and events. Native provider conversation state is stored in a separate encrypted object kind excluded from owner project exports and all agent APIs. Shared checkpoints contain explicit files, public summaries, constraints and reviewed context; provider-internal state is not transferred across providers.

Canonical plaintext event hashes link each project history. SQLite triggers forbid ordinary event updates/deletion. Migration re-encrypts envelopes without changing logical event contents/hashes. A database+key administrator can rewrite history; the chain is not externally signed. Complete authorized evidence and delivered passports are retained in the audit, so retention and private content selection matter.

One human owner controls the local instance. Agent tokens are project-scoped and assignment-filtered. Only the owner can configure providers, create/assign work, verify evidence/claims, approve starts/tools/handoffs/integration, or accept completion. Independent agent review uses separately enrolled scoped identities; team/human reviewer accounts remain future work. Artifact reads require current assignment plus authored evidence or an authorized current claim; exact review packets provide a separate explicit access grant. Audit and provider configuration remain owner-only.

## Execution boundaries

An execution identity needs explicit model/key/pricing configuration; enrollment alone does not start execution. Codex/Claude identities can use external MCP/HTTP or matching constrained native API-key connections. Creating a run reserves capacity within the task budget and creates a start approval describing provider disclosure, cap, image, approved checks and write policy. Native starts additionally bind advisory-limit consent and require local compatibility. Accepted queued runs wait for schedule and prerequisites. Two workers may execute different tasks, with one active/queued run per task. An OS lock prevents multiple controllers for one database.

Objective proposals validate local/existing dependency references and cycles before review. An approved plan commits tasks and resolves forward dependency IDs in one transaction after live project/budget/deadline revalidation. Plan commit is idempotent. Batch preparation calls the shared transactional runtime preparation path; one invalid member rolls back all run/checkpoint/event/reservation writes. One dispatch gate binds every member's exact start payload; approval queues all members atomically. Workers compare either an individual start payload or their exact entry in an approved batch before execution. Capacity admission skips busy identities so independent work on another identity can proceed. Aborted dependencies, expired approval and changed contracts pause unusable queued work.

Plans do not run hidden models or generate a task decomposition automatically. Dependency acceptance does not imply file inheritance: every run uses an explicitly approved snapshot or an ordinary reviewed continuation. Batch cancellation retains completed output and accepted work while cancelling unfinished starts/tools and requesting controlled active-run stop. Provider calls already in flight still settle. Objective-plan/batch progress appears in completion exports without treating a model-finished run as an accepted task.

Direct provider SDK calls occur in the controller against fixed official endpoints; native bridges use their isolated trusted harness processes against fixed official endpoints. Keys never enter tool containers. Request retries are configured off where exposed. Before each query, a conservative input byte/token-history estimate plus requested output allowance is priced using owner-supplied rates; native internal output/SDK budgets remain advisory and require explicit consent. Rejected requests can release the reservation; ambiguous requests retain the reserved estimate and stop. Reported usage is recorded even if it reveals an overrun. These are local admission/accounting controls, not provider-side billing guarantees.

Docker runners have no network, no host repository or secret mount, no daemon socket, nonroot UID/GID, dropped capabilities, no-new-privileges, read-only root, CPU/memory/PID bounds and limited tmpfs writable space. Images must already exist locally. Host subprocesses are the fixed-argument Docker CLI and, when selected, trusted native bridge/harness processes and protocol introspection. All use shell=False; model-proposed code/check commands execute through Docker rather than a host shell. Native harness software is an additional trusted component, not a separate OS jail. Tools are list/read/write/delete and a check index selecting an owner-approved argument array. Writes may be preauthorized per run; deletions always request an individual action approval. Checks run inside the container with process/time/output limits.

Native queries use empty temporary working/config directories and selected API-key authentication. Codex must advertise restricted-read controls; inherited MCP/instructions and unexpected native tool requests reject. Claude disables builtin tools/settings/plugins/MCP, with only a schema-checked output formatter allowed. Validated proposed actions return to the normal Torus tool loop; no native session internals are imported. Windows Job Objects/POSIX process groups bound query lifetimes. Native limits are advisory, usage uncertainty stops without replay, and known malformed output pauses after accounting. See [NATIVE.md](NATIVE.md) for the exact trust and storage limits.

Selected-file snapshots deliberately precede full Git/worktree management. Project dependencies must be prepared in the runner image; execution has no package-download path. UTF-8 text limits apply; binary and oversized changes are not exported. The last durable safe snapshot survives cancellation, worker failure and controller restart. Pause is cooperative between operations; cancel removes the container to stop an active check, while an in-flight provider request still has to settle.

Every resume prepares another exact start approval. Start consent binds the acceptance contract and file checkpoint as well as caps, schedule, image, checks and write policy. Old pending tool calls are discarded when resuming a changed contract. Approved scheduled starts have a bounded expiry extending through their intended schedule.

## Review, handoff and integration

Task transitions are planned -> running (lease) -> review -> done (owner + latest verified evidence). Pause/renew and owner abort/change-request paths are explicit. Dependencies exist before task creation and cannot be edited, making cycles impossible. Changes requested increment the acceptance revision. Earlier evidence cannot accept a revised task, and a newer pending/rejected source cannot be bypassed by an older verified artifact.

Agent profiles and task policies constrain capabilities, complexity and concurrency. Recommendations use declared limits, configured costs and owner-reviewed outcomes with visible missing history. They do not initiate execution. Optional independent review grants an exact evidence/file packet to non-executor identities. All selected reviewers respond once, peer votes remain hidden, dissent blocks consensus, and acceptance rechecks the live packet material. New evidence, files, policy or revision invalidates old votes. Only the owner still verifies artifacts and accepts the task. See [ORCHESTRATION.md](ORCHESTRATION.md) for scoring, grants and limits.

Final sandbox checks create pending evidence matching check index to acceptance criterion index. A run ending does not prove task completion. Stop a managed source run before checkpointing. A handoff records the paused task, target-filtered passport, source run ID and file hash. Acceptance rejects changed task/context/files, revoked agents, missing prerequisites or exhausted budgets. Cross-agent continuation from a managed run requires its accepted file-bound handoff. A same-provider explicit resume may retain its encrypted private SDK state, while current instructions/passport override stale context.

Source integration requires an accepted task, exact reviewed diff/source-root hash, current-file preconditions, a separate approval, and an explicit execute action. File writes use temporary files plus replacement; an exception attempts rollback only if it would not overwrite concurrent edits. This is not a filesystem transaction across files or other editors. A committed executing approval acts as a recovery marker. Interrupted integration produces an incident and requires observed-file reconciliation. Confirmation checks exact baseline/output contents without writing files; abandonment records uncertainty and invalidates affected memory. Project settings freeze while integration intent is pending or unresolved.

## Memory and events

Claims remain pending until an owner verifies both source and proposition. Scopes filter before packing. Source hashes, expiry, supersession and stale flags are checked. Context includes task/transitive-prerequisite facts, hard constraints, file references and provenance; it never ingests raw provider sessions. UTF-8 serialization is a conservative byte budget rather than a model-specific tokenizer. Too-small budgets reject the request rather than truncate acceptance contracts.

Referenced file imports/integration invalidate affected claims. Historical claims remain recorded and must be superseded using fresh evidence. Integrity checks cover source/expiry/hash/stale conditions, not semantic truth or arbitrary repository impact. Full contradiction inference and embedding retrieval are not implemented.

The authenticated browser event stream carries only invalidation metadata; payloads stay in owner-authorized snapshots. It rechecks credentials and reconnects by sequence cursor. UI polling remains a fallback. MCP is an official-SDK stdio bridge using an agent token, with no generic HTTP, shell, network, provider-key or approval tool.

Remote hosting needs identity/membership design, TLS, limits, hosted key custody, retention, deployment policy, and operational verification. The default application container does not receive a Docker socket. Running the API directly on the trusted workstation is the documented managed-run setup.
