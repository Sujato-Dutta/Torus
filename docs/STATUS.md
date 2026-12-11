# Delivery status

Updated 28 October 2026. The expanded 23-feature direction and delivery gates are recorded in [PRODUCT.md](PRODUCT.md). This increment adds constrained native coding-agent adapters on top of reviewed plans, dispatch, routing and independent consensus. The product remains a **single-owner local alpha**, not certified production-ready. Manual browser, Docker, provider and end-to-end testing is deferred as requested.

| Capability | Implementation |
| --- | --- |
| Project workspace | Persistent goals, local source roots, budgets, settings, archive state, multiple projects |
| Source import | Explicit selected-file inventory/import, encrypted snapshots, pending source evidence, credential/path/symlink exclusions |
| Agent identities | Project/task scopes, provider distinctions, revocation, one-time token rotation |
| Managed providers | Official OpenAI Responses, Anthropic Messages and Gemini Interactions adapters; explicit account model and API-key billing |
| Native coding agents | Codex App Server and Claude Code Agent SDK in constrained structured-action mode; explicit API-key connections, isolated configuration, strict action schemas, existing Docker tool gates and encrypted explicit continuation |
| Native compatibility and limits | Owner setup status, Codex protocol/restricted-read checks, bounded process trees/streams, native advisory-limit consent, unknown-usage interruption; this workspace's older Codex executable is refused until updated |
| Isolation | Network-disabled, nonroot, read-only-root Docker runners; ephemeral writable workspace; no host repository/key mounts or shell fallback |
| Execution | Reviewed starts, bounded tool loop, queued schedules, prerequisite/deadline admission, pause/resume/cancel, durable files and private provider state |
| Budgets and usage | Task/run reservations, conservative call estimates, usage accounting, owner-defined pricing, ambiguous-call interruption |
| Approvals | Exact action payloads, expiry, run starts, scoped writes/deletions, reviewed integration and cancellation |
| Task orchestration | Immutable prerequisite DAG, leases, role/deadline edits, dependency map, acceptance revisions and latest-evidence requirements |
| Objective plans | Explicit milestone/task proposals, local and existing prerequisites, cycle/reference validation, exact graph approval, atomic/idempotent task commit, live budget/deadline revalidation and accepted-task progress |
| Reviewed dispatch | Up to 20 distinct tasks per batch, per-run provider/snapshot/commands/caps, shared exact approval, transactional preparation/reservations/queueing, controlled cancellation and progress exports |
| Queue admission | Accepted prerequisite and identity/global capacity gates; busy identities do not starve other ready agents; expired consent, changed contracts and aborted prerequisites pause queued work |
| Capability admission | Owner-declared tags, complexity limits, enablement and per-agent concurrency; enforced on leases, accepted handoffs and managed starts |
| Routing baseline | Explainable quality/speed/cost preferences, eligibility reasons, owner-reviewed outcomes, visible missing history, audit; advisory selection in the run form |
| Independent consensus | Non-executor reviewer identities, exact evidence/file packets, scoped MCP/HTTP votes, quorum/vendor diversity, hidden peer votes, dissent/staleness/revocation gates and owner acceptance; native/direct adapters from one vendor count together |
| Coordination | Typed proposal/accept/refuse/prerequisite/conflict/escalation requests and owner resolutions |
| Verified memory | Evidence provenance, review, visibility, expiry, supersession, file references and stale-claim invalidation |
| Project Passport | Task/transitive-prerequisite context, source hashes/references, permission filtering, conservative packing, exact delivery audit |
| Handoff | Paused checkpoint, prospective agent context, prerequisite/budget checks, stale-context and managed file-hash validation |
| Evidence and closeout | Approved sandbox checks produce unverified artifacts; owner accepts each criterion; completion-report export |
| Change review | Unified diffs, current-source conflicts, overlapping-run paths, separately approved integration and guarded rollback |
| Recovery | Single-controller lock, interrupted-run checkpoints, conservative uncertain usage, orphan-container cleanup, integration incident/reconciliation |
| Mission Control | Overview, board/map, memory, handoffs, sources, runs, approvals/coordination/orchestration/plans-and-dispatch, settings, audit; authenticated event updates with polling fallback |
| Checkpoint storage | Namespaced private companion IDs prevent run/review primary-key collisions; missing earlier checkpoints cannot be reconstructed |
| Encryption | New record/event and provider-key encryption; explicit legacy migration with encrypted rollback backup |
| External agents | Local official-SDK MCP stdio bridge and scoped HTTP API; owner credentials refused by the bridge |
| Evaluation | Controlled fixture evaluator plus reviewed real paired-record aggregation and bootstrap intervals; no real results fabricated |
| Development | Modular frontend/backend, unpinned pip requirements in venv/, frontend build, CI definition, application and runner Dockerfiles |

## Next implementation steps, in priority order

1. **Finish orchestration depth.** Next implement explicit local-model execution adapters and managed reviewer execution, then automatic objective decomposition, provider quota reporting and safe failover selection. Native Codex/Claude process bridges are coded in constrained API-key mode; permitted consumer/OAuth flows, richer native sessions and broader CLI-version support remain separate work. Native generation uses schema-validated proposals and Torus tools, not unrestricted native repository access. Explicitly authored objective graphs and reviewed multi-task dispatch are implemented; automatic upstream file inheritance is not. Extend integration toward Git branches/worktrees and binary/large artifacts. Current parallel execution supports two isolated managed tasks; routing remains advisory. External agents can still use MCP/HTTP; A2A and ACP transports remain separate work.
2. **Persistent project intelligence.** Add explicit typed knowledge-graph relationships, conversations/experiments as scoped records, portable validated memory import/export, branches, merge/rollback and richer retrieval/impact analysis. The existing verified claims, provenance, supersession and Passports are the foundation, not full memory branching. Add automatic Git-history import and embeddings only when justified by measured retrieval limits.
3. **Verification.** Expand objective-level acceptance, automated recovery/escalation and integration simulation; gather actual paired real-provider measurements and reconcile usage with billing. Existing check evidence, independent review and owner acceptance remain mandatory where configured. No real performance advantage has been measured yet.
4. **Security depth.** Add policy compilation, sensitivity-aware sanitization/blind execution, outbound DLP, temporary grants, retention/deletion and incident workflows. Extend current isolation, encryption, scopes and approvals without silently weakening required controls for speed. Measure privacy/performance tradeoffs.
5. **Adaptive intelligence.** Learn routing/retrieval policy changes only from verified outcomes, with evaluation, versioning and rollback. The new deterministic scores and project-local observations are the baseline; they do not constitute a learned optimizer.
6. **Enterprise scale and ecosystem.** Add team/SaaS memberships and independent human reviewer accounts, hosted/on-prem/customer-cloud operations, request limits, enterprise key custody, external audit anchoring and hardware-attested confidential workloads. Define plugin/adapter contracts, SDK/public standards and open-core licensing boundaries explicitly. Docker isolation and encrypted records do not provide confidential computing.

Brand clearance remains required before public launch. The roadmap describes future implementation, not hidden or placeholder platform support. [ORCHESTRATION.md](ORCHESTRATION.md) documents the current scoring, grants and review limits.

## Verification handoff

Python syntax compilation, dependency consistency (`pip check`) and the TypeScript/production frontend build passed. The complete backend suite passed **50 tests** after the build finished. Fourteen native cases cover protocol compatibility, environment isolation, strict action proposals, RPC/SDK configuration, process cancellation, exact limit consent, vendor diversity, and runtime success/invalid-output/unknown-usage handling. Existing mission/orchestration/core cases also passed. These tests use fake harness/SDK responses and harmless Python subprocesses, without Docker or paid provider generation.

Installed `claude-agent-sdk` through pip inside `venv/`; `jsonschema` is now an explicit unpinned requirement. The installed Codex executable's exported schema lacks the required restricted-read controls, so native Codex execution remains blocked until a compatible official executable is configured. This is an enforced prerequisite, not a successful live interoperability test. See [NATIVE.md](NATIVE.md).

No browser walkthrough, Docker build/run, migration against the existing database, paid provider request, real MCP-client session or benchmark experiment was executed for this pass. Existing user data was not migrated or used as a test fixture. Automated checks do not validate actual provider interoperability, production isolation or task quality.

Use [MANUAL_QA.md](MANUAL_QA.md) for the consolidated workflow/checklist. Provider keys, current prices, a reviewed runner image, and local Docker availability are configuration prerequisites for managed execution, not code placeholders. The application remains local and single-owner.
