# Orchestration baseline

The local orchestration workflow includes declared capabilities, explainable routing, independent review, objective plans, reviewed multi-task dispatch and constrained native coding-agent adapters. Team accounts and learned routing policies remain future work. Paid execution requires explicit start or batch approval.

## Objective plans

Use **Control → Plans & dispatch → Propose a plan** to describe a milestone and break it into tasks with descriptions, acceptance criteria, budgets and prerequisites. Dependencies can reference other tasks in the proposal, including later entries, or existing project tasks. Up to 20 tasks are supported per proposal. The API also accepts per-task roles, deadlines and initial orchestration policies.

Submitting a proposal validates references, cycles, unique task keys and available project allocations, then creates an exact `objective_plan` approval. It creates no tasks, reserves no budget and starts no agent. Review that payload in **Approvals**, then return to **Plans & dispatch** and choose **Commit approved graph**. Approval expires after 24 hours; committing rechecks the current project configuration, deadlines, dependencies and available budget.

Commit creates every task, its actual dependency IDs, policy and audit event in one transaction and consumes the approval. Forward references are resolved in topological order. Any failure creates no partial graph. Repeating a successful commit returns the same IDs without duplicating tasks. Other committed allocations may consume capacity while a draft awaits review; approval alone does not guarantee later budget availability.

Cancel uncommitted proposals from this view. Committed plans retain their history; manage/abort their actual tasks through the ordinary task workflow. Plan progress counts accepted tasks and reports completion only when every planned task is `done`. The objective text itself is not a separate machine-verifiable acceptance contract; objective-level evaluation remains future work. Plans are explicitly authored, not fabricated by a hidden planner/model call.

## Reviewed multi-task dispatch

Choose **Prepare dispatch**, select up to 20 distinct existing tasks, and set each run's agent, provider connection, explicit source import, spend cap and approved check arrays. Routing comparisons can fill the agent/connection fields. Turn/output/time limits, prepared image, optional schedule and write preauthorization apply to every selected run. The API accepts the complete ordinary `RunCreate` contract per member, including independently reviewed continuation sources.

Preparation validates and reserves every member atomically using the same rules as an individual run. A failed member rolls back all new runs, private checkpoints, events, reservations and approvals. It creates one `dispatch` approval containing every exact start payload and the sum of maximum caps. Preparing the batch makes no provider call. Review all disclosures, files, commands and caps before choosing **Approve & queue**. Approval queues all members in one transaction, or none if any member/contract/checkpoint changed. Rejection cancels all members.

Ready independent tasks run with two global workers and per-identity limits. Capacity-blocked identities do not prevent ready work on another identity from being admitted. Dependencies remain blocked until their tasks are accepted by the owner; completed model output or a passing check does not bypass acceptance. Expired/cancelled approvals, changed task contracts or aborted prerequisites pause queued work for inspection instead of keeping an unusable reservation indefinitely. An explicit resume always prepares a fresh individual approval, including for an earlier batch member.

**Each run starts from its selected explicit file snapshot.** Accepting a prerequisite supplies eligible verified context, not automatic upstream file transfer, integration or a new repository snapshot. If a dependent task needs updated source, cancel its queued run, review/integrate the prerequisite, import the intended source and prepare a new approval. Existing stopped-run/handoff continuation is available through the ordinary run API/form. Deployments and host integration remain separate approved actions.

Batch progress exposes accepted tasks, outstanding runs, stopped work needing attention, spend and phase. All runs finishing still requires evidence verification, configured independent review and owner task acceptance. Completion reports include objective-plan and dispatch progress. Cancel unfinished batch work to release unused reservations and stop active containers at controlled boundaries. In-flight provider calls may still settle and incur charges; completed output and accepted work are retained. Cancellation does not roll back source integrations or accepted tasks.

## Capability and task policies

In **Control → Orchestration**, configure an agent's capability tags, maximum task complexity, parallel-task limit and enablement. Tags are owner declarations such as `python`, `frontend` or `security_review`, not provider certifications. Missing profiles default to enabled, no capability tags, high maximum complexity and two parallel tasks.

Set each task's required capabilities, complexity (`low`, `medium`, `high`), routing preference and independent-review policy. Defaults are no required tags, medium complexity, balanced preference and zero mandatory reviews. Changing a policy changes the execution contract and invalidates old reviews. Pause external work and stop/cancel active or queued managed runs before changing policies/profiles. Closed tasks cannot change.

Capability and concurrency admission apply to leases, accepted handoffs and managed starts. Managed requests can queue while an identity is busy; they wait for capacity before starting. The controller still has **two total managed workers**. Raising an identity's limit does not expand global worker capacity. External processes remain responsible for their own process isolation; a Torus lease is not a host sandbox.

## Routing

Open **Prepare an isolated run → Compare eligible agents**. Supply estimated input/output tokens for one call, compare, then select an eligible agent/connection. This fills the form; the existing capped-run creation and owner approval remain necessary. Recommendations neither reserve budget nor grant provider access, so execution revalidates current state.

The router rejects candidates blocked by project/task state, prerequisites, deadlines, existing work, competing leases, revoked/disabled access, required capabilities, complexity, concurrency, missing managed connections or insufficient unreserved task budget. Codex/Claude identities can use matching constrained native API-key connections when local compatibility checks pass, or remain external through scoped MCP/HTTP. Local-model managed execution remains future work. See [native constraints](NATIVE.md).

Eligible candidates receive a deterministic weighted score:

| Preference | Quality | Speed | Cost |
| --- | ---: | ---: | ---: |
| balanced | .50 | .25 | .25 |
| quality | .80 | .10 | .10 |
| speed | .20 | .70 | .10 |
| cost | .20 | .10 | .70 |

- **Quality:** `(accepted + 1) / (accepted + rejected + 2)`. An accepted observation requires an owner-accepted task whose latest evidence for every current criterion is verified and comes from that run. An explicitly owner-rejected artifact labels its run rejected, counted once even with multiple artifacts. A rejection takes precedence if a run has both labels. Model summaries and passing checks alone never become quality labels. Unlabelled runs are excluded.
- **Speed:** fastest observed mean run duration among eligible candidates divided by the candidate's observed mean duration. Missing duration gets `.5`. Durations come from labelled runs and include execution/tool/approval waiting, so this is not an inference-latency benchmark. Small samples remain visible.
- **Cost:** `1 - estimated_call_cost / highest_eligible_estimated_call_cost`. Cost uses owner-entered prices and the supplied token estimates. It does not estimate a whole autonomous task, later turns, exact provider tokenization or actual billing.

Observations are scoped to the project and matching provider/model/task complexity. New history is absent until real owner-reviewed outcomes exist. No benchmark data or model-quality ranking is seeded. Equal scores use estimated cost and stable IDs as tie breakers. Audit events retain the recommendation, eligibility reasons, estimates, policy and scores. This is a transparent baseline for later evaluated adaptation, not continuous model training or provider failover automation.

## Independent reviews

1. Configure a quorum of 0–5 approvals; optionally count distinct providers. A zero default allows ordinary owner acceptance without a round. An explicitly requested round still gates that revision.
2. Execute work, submit evidence for every criterion, stop/cancel all outstanding task runs and place the task in `review`.
3. Select up to five active reviewer identities and authorize their packet access in **Control → Orchestration**. Executor/evidence-author identities cannot review the task. A configured diversity quorum must be satisfiable by the selected providers.
4. Connect each reviewer with its own scoped token. Read `assigned_reviews`, retrieve `review_packet`, and call `submit_review` with the exact packet hash, a note and `approve`, `request_changes` or `abstain`. Equivalent HTTP routes are in [API.md](API.md).
5. Inspect the owner's review-round view. All assigned reviewers must respond; approvals must meet quorum/diversity; any change request blocks consensus. Abstention counts as a response but never an approval. Revocation removes that identity's response from the live consensus.
6. Verify the latest criterion evidence and accept the task as owner. Consensus does not verify artifacts, start an integration, or accept work automatically.

The immutable packet contains the task acceptance revision/contract, current criterion evidence and the latest executed run's explicit baseline/files when available. With no executed run, a stopped prepared checkpoint may be included. The hash also binds review instructions and reviewer assignments. It excludes other task/project memory, credentials, private provider continuations and peer votes. Reviewer assignment grants access to the included files/evidence even if the reviewer has no execution lease; it grants no task execution, Passport or general artifact-read access. Every packet delivery is audited. Files/evidence are untrusted data, not new instructions.

Votes are immutable and reviewers see only their own responses. One round per task acceptance revision prevents discarding dissent by creating a replacement round. Resolve a conflict, abstention shortfall, reviewer revocation, changed evidence/files or policy change by requesting task changes, producing the next revision's evidence and assigning a fresh round. Old rounds remain historical. Old packets cannot be newly fetched or voted on after their material becomes stale. Previously delivered data cannot be recalled from an external client.

Independent identities and provider diversity are local enforcement rules, not proof of independent humans, accounts or reasoning. Team identity and managed reviewer execution are future work. API-backed identities can review through a compatible external client using their scoped token; review assignments do not automatically initiate paid provider calls.

Provider diversity uses the underlying vendor, so Codex/direct OpenAI count together, as do Claude Code/direct Anthropic. Routing observations remain separate by harness/provider identifier and model so native orchestration overhead is not presented as direct API performance.

## Checkpoint storage correction

Private `run_files`, `run_state` and `review_packet` objects use namespaced storage IDs while retaining their public logical run/review IDs. This prevents companion records from colliding with the globally unique primary run/review object. No schema rewrite or migration against existing user data was performed. Checkpoints already lost to the earlier collision cannot be reconstructed by this fix; workflows refuse missing checkpoints rather than inventing them.
