# Torus — Product Specification

**Status:** Product scope expanded 28 October 2026; implementation status lives in [STATUS.md](STATUS.md). Features below describe the target product, not a claim that every capability has shipped.  
**Vision:** A secure, provider-independent AI operating system enabling multiple agents to collaborate with persistent intelligence, without compromising performance, privacy, or flexibility. “Operating system” describes the project coordination layer; Torus does not replace the host OS.  
**Primary moat:** Verified project intelligence + cross-provider coordination + privacy-preserving execution, while maintaining competitive task performance. This is the product strategy to validate through measured outcomes, not a proven competitive advantage.

## Brand identity and product naming

**Brand:** Torus  
**Meaning:** A *torus* is a continuous ring-shaped surface in mathematics. It suggests continuity, connectedness, and multiple pathways around one persistent core—an appropriate metaphor for different AI agents sharing durable project state. This is brand inspiration, not a technical claim about perfect memory or uninterrupted execution.  
**Primary tagline:** **Every agent. One project. Continuous context.**  
**Homepage hero:** **Your project remembers. Your agents move the work forward.**  
**Category:** Persistent multi-agent project workspace / provider-neutral project coordination infrastructure.  
**Visual direction:** Minimal scientific identity; distinct ring/loop mark, restrained typography, and a professional dark/light interface rather than generic robot imagery.

**Product naming hierarchy (proposed, not separate products yet):**

- **Torus Workspace** — persistent project home and collaboration interface.
- **Torus Memory** — versioned, evidence-linked project memory and task-specific context.
- **Torus Orchestrator** — agent runtime coordination, handoffs, delegation, and approvals.
- **Torus Control** — live status, policy enforcement, budgets, audits, and incident recovery.
- **Project Passport** — a signature feature within Torus Memory, not a separate subscription.

**Brand status:** **Torus is the selected working brand, not legally cleared.** Multiple technology companies already use Torus, including Torus AI (https://www.torus.ai/), an AI infrastructure vendor (https://www.torusai.io/), and a YC-backed agentic engineering company (https://www.ycombinator.com/companies/torus). Conduct qualified trademark, company-name, and domain clearance (including India/US and relevant software classes) before incorporation, domain purchases, or public launch. No ownership or availability of `torus.com`, `torus.ai`, or related domains is assumed.

## 1. Product promise

**Torus is the persistent project workspace for AI agents.** Bring existing compatible coding agents into a shared project; assign work across them; preserve a verifiable record of what happened, what was decided, what changed, and what remains; and keep work moving when a model, session, or tool changes.

**Don't sell:** A multi-LLM chat, unlimited free model usage, magical transfer of private model state, a replacement IDE, or guaranteed correct autonomous work.

**Initial audience:** AI-native developers and 2–20-person engineering teams already using at least two coding-agent systems on projects that run for days or weeks. Expansion: 20–200 developer teams, then enterprise agent governance and noncoding project workflows.

## 2. Core invariants (preserved from original PRODUCT.md)

1. **Project as system of record.** Agents are interchangeable executors; project state is durable.
2. **One logical truth, selective views.** Shared knowledge is versioned; agents only see authorized, task-relevant context.
3. **Provider neutrality and consent.** Adapters use supported official SDKs, protocols, and permitted authentication only.
4. **Supervised by default.** Budgets, permissions, approvals, and auditable tool calls.
5. **Verified memory.** Claims are linked to evidence; unverified inferences are not promoted to ground truth.
6. **Lossless events; lossy working context.** Preserve raw events, compact the prompts—not the record.
7. **Honest portability.** Transfer explicit context, task state, files, and artifacts, *not* model internals, hidden reasoning, or KV cache.

## 3. Core features and competitive differentiators

### A. Multi-agent orchestration

1. **Cross-provider communication.** Codex, Claude Code, Gemini and other supported agents communicate, delegate and collaborate through typed task contracts, scoped messages and explicit checkpoints. Integration availability depends on each adapter and permitted authentication mode.
2. **Parallel execution.** Independent tasks execute simultaneously in isolated workspaces, with dependency admission, leases, concurrency limits, budgets and reviewed integration. A Git worktree alone is not a security boundary.
3. **Intelligent routing.** Select eligible agents using task complexity, required capabilities, quality, speed and cost. Explain recommendations, distinguish configured capabilities from measured results, expose missing data, and retain human control over paid execution. Start with deterministic scoring; learn weights only from verified outcomes.
4. **Agent consensus.** Independent reviewers inspect an exact acceptance revision, evidence and file checkpoint. Quorum and provider-diversity policies, explicit disagreement, revision invalidation and human escalation prevent votes on stale output from completing a task. Agent agreement supplements acceptance evidence; it does not prove correctness or replace owner acceptance.

### B. Persistent project intelligence

5. **Central project memory.** Preserve authorized conversations, decisions, files, tasks, experiments and progress in one durable project record. Do not silently import private provider conversations or hidden reasoning.
6. **Knowledge graph.** Track relationships among requirements, decisions, tasks, artifacts, experiments and outcomes, with provenance and permission checks. Begin with explicit typed links; a separate graph database is optional.
7. **Context-aware retrieval.** Compile task-relevant, permission-filtered Project Passports within explicit token budgets. Prioritize current verified sources, expose omissions, and measure retrieval usefulness before adding embeddings.
8. **Versioned memory.** Branch, compare, merge and roll back project knowledge while preserving provenance. Corrections append history; rollback never erases the audit record or silently broadens access.
9. **Continuous learning.** Improve routing and retrieval from verified execution outcomes, tracked by model/configuration and task class. Use versioned policies, evaluation and rollback. Do not equate this with training foundation models or sharing customer data across projects.

### C. Privacy and enterprise security

10. **Blind execution.** Where feasible, agents use sanitized task information, redacted fixtures and controlled tools. Explicitly disclose what each provider receives. Tasks requiring full source semantics may need authorized unsanitized context; universal blindness is not promised.
11. **Zero-trust permissions.** Granular project, task, tool, file and network grants; temporary credentials; approval gates; revocation and separation of duties. Treat agent output and imported files as untrusted input.
12. **Private deployment.** Local-first execution, on-premises installations and customer-controlled cloud deployments, with documented data flows and key custody. Remote model calls still disclose approved context to the chosen provider.
13. **Confidential computing.** Hardware-backed isolation and attestation for supported sensitive workloads. This requires an explicit hardware/cloud trust model and deployment support; containers or encrypted SQLite do not provide confidential computing. Remote model inference is covered only where the provider offers an appropriate attested service.
14. **Data-loss prevention.** Redaction, outbound filtering, encrypted storage and audit trails, supported by retention and incident workflows. Pattern matching is a baseline, not complete protection against semantic leaks or prompt injection.
15. **Performance-aware privacy.** Apply controls according to sensitivity and task needs. Measure task quality, latency, token cost and disclosure reduction together. Never silently weaken a mandatory security policy to improve performance; escalate when policy makes a task infeasible.

### D. Provider independence

16. **Universal adapters.** Support official APIs, SDKs, MCP, A2A, ACP and local models where applicable. Publish capability/authentication limits per adapter instead of implying every protocol or subscription is interchangeable.
17. **Provider failover.** Switch supported executors while preserving explicit project state, reviewed checkpoints, remaining budgets and authorization. Require fresh provider-disclosure approval when needed; avoid automatic retries of calls with uncertain billing or effects.
18. **Portable memory.** Export and migrate versioned project knowledge, artifacts, typed links and provenance using documented formats. Preserve visibility and verification state on import; validate integrity and reject secrets or incompatible records rather than promoting imported claims automatically.
19. **Open-core ecosystem.** Extensible adapters, plugins, a developer SDK and public integration standards. Establish versioned extension contracts, permission declarations and compatibility checks. Open-core licensing and commercial boundaries must be decided explicitly before publication; this specification does not grant a license.

### E. Autonomous execution

20. **Project-focused completion.** Agents collectively execute complex objectives through a task graph, not just individual prompts. Track blockers, deadlines, dependencies, acceptance criteria and project-level completion; choose a single executor when collaboration adds no value.
21. **Secure sandboxing.** Isolated execution and testing, with separately controlled integration and deployment. No implicit host shell fallback, repository credential mounts or blanket network access.
22. **Self-verification.** Automated checks, evaluations, recovery and human escalation. Bind evidence to the tested revision; distinguish observed check results, independent review and human acceptance. Autonomous completion remains policy-controlled.
23. **Full observability.** Trace agent decisions, context deliveries, tool execution, approvals, performance, costs and reliability. Preserve exact authorized records with selective working context; redact secrets and distinguish reported provider usage from reconciled billing.

### Implementation order and delivery gates

**Orchestration → Memory → Verification → Security → Adaptive Intelligence → Enterprise Scale.**

| Stage | Implementation focus | Gate before claiming completion |
|---|---|---|
| 1. Orchestration | Cross-provider contracts, isolated parallel tasks, capability registry, explainable routing, independent review/consensus, safe failover | Demonstrate scoped collaboration, conflict handling, revision-bound reviews and recovery across supported providers |
| 2. Memory | Unified project records, explicit knowledge graph, relevant retrieval, portable/versioned memory, branch/merge/rollback | Demonstrate provenance, scoped retrieval, migration integrity and reversible knowledge changes |
| 3. Verification | Objective-level acceptance, automated checks/evaluations, recovery and completion reports | Demonstrate evidence-bound acceptance and paired real-task quality/cost/time measurements |
| 4. Security | Broader policy enforcement, sanitization/DLP, temporary grants, retention and deployment controls | Demonstrate threat-model coverage, revocation, outbound restrictions and measured privacy/performance tradeoffs |
| 5. Adaptive intelligence | Verified-outcome routing/retrieval optimization, versioned policies, evaluation and rollback | Show measured improvement over deterministic baselines without unacceptable cost or privacy regression |
| 6. Enterprise scale | Team identity, separation of duties, on-prem/customer cloud operations, attested confidential workloads, ecosystem/SDK governance | Validate tenancy, key custody, operational recovery, extension permissions and supported hardware trust boundaries |

These stages prioritize depth, not permission to postpone baseline security or evidence checks. Authorization, isolation, budget limits, encryption and auditability remain requirements for every stage. [STATUS.md](STATUS.md) separates coded functionality from deferred verification and future work.

## 4. Signature features (incremental proposals)

| Feature | What users experience | Why it matters | Delivery |
|---|---|---|---|
| **Project Passport** | Join any supported agent to a project and it receives the relevant goal, constraints, decisions, unresolved work, and evidence | Differentiates structured continuity from transcript forwarding | MVP |
| **Verified Handoff** | A failing or exhausted agent creates a scoped checkpoint; a new agent resumes after validating prerequisites | Makes switching useful, not merely cosmetic | MVP |
| **Memory Unit Tests** | Changing a decision or implementation triggers checks for stale stored claims and affected dependent tasks | Quality control for shared project knowledge | MVP → V1 |
| **Agent Coordination Contracts** | Agents negotiate delegated work using typed requests, replies, evidence, and status transitions | Reduces handoff ambiguity and duplicate work | V1 |
| **Mission Control** | Live dependency map, agent state, budgets, pending decisions, evidence, failures, and human approvals | Makes many agents manageable without overwhelming the user | V1 |
| **Project Flight Recorder** | Inspect who knew which facts, which tools ran, why actions were taken, and what evidence was available | Debugging and incident accountability; not guaranteed deterministic model replay | V1 |
| **Merge Simulator** | Predict file conflicts, interface mismatches, and integration-test risk before branches merge | Addresses a major parallel-agent failure mode | V1 |
| **Memory Branches** | Fork and compare alternative project choices; merge evidence and decisions deliberately | Parallel experimentation without corrupting the shared source of truth | V2 |
| **Collaboration Evaluator** | Benchmark single-agent, transcript-transfer, and coordinated-memory workflows with cost/quality/time comparisons | Proves rather than asserts advantages | MVP |
| **Project Policy Compiler** | Convert user constraints into enforceable access, budget, approval, and acceptance rules | A credible route into team and enterprise deployments | V2 |
| **Agent Capability Registry** | Recommend eligible agents using declared capabilities, complexity, configured prices and observed outcomes; expose uncertainty | Enables selective cooperation, avoids unnecessary swarm costs | Orchestration baseline → adaptive optimization |

**Do not claim novelty for a feature without competitive validation.** The differentiator is the integrated, *reliable* project-continuity experience and measured performance.

## 5. Product UX: first-run golden path

1. **Create project** → select a repository, local directory, or initially supported project import.
2. **Connect supported agents** → detect permitted login/API mode; explain additional usage charges if relevant.
3. **Import project truth** → extract README, task files, git history, user-selected documentation; ask human to validate assumptions.
4. **Define target** → one sentence goal, success tests, deadline and agent budget.
5. **Plan** → present proposed task graph; human approves risky operations.
6. **Execute** → agents collaborate in scoped worktrees/sandboxes; updates appear in Mission Control.
7. **Switch/handover** → generate and verify Project Passport; resume with a second agent.
8. **Review & close** → run acceptance tests, record decision and evidence, export a verified completion report.

**30-second aha:** Have Agent A implement a small feature, intentionally stop its session, and have Agent B continue from the exact externally documented task state—without reprompting or making the user copy transcripts.

## 6. Technical architecture and boundaries

```text
Desktop / Web Mission Control
    |
Project API + Authorization
    |
Orchestrator (DAG, leases, retry, human approval, budget engine)
    |------------------------------|
Context Broker                  Runtime Adapters
    |                             |-- Codex (approved integration)
Project Memory / Provenance      |-- Claude Code (supported SDK)
    |                             |-- Local / open agents
Append-only Event Log            |-- Gemini API / approved enterprise path
    |                             |
SQLite (MVP) + encrypted blobs  Isolated worktrees / sandbox runners
    |
Evaluator + Tests + Observability + Audit Exports
```

### Minimal core schemas

- `Project`: id, policies, roots, owners, state, target outcomes.
- `Agent`: id, provider, capabilities, authentication mode, allowed scopes.
- `Task`: goal, dependencies, acceptance criteria, owner, lease, deadlines, budget, state.
- `Event`: immutable id, actor, time, type, payload hash, parent event, correlation id.
- `MemoryClaim`: proposition, source event/artifact, validity dates, confidence, verification state, superseded_by, visibility scope.
- `Handoff`: source agent, target agent, task checkpoint, project version, context bundle hash, unresolved risks, verification outcome.
- `Artifact`: reference, content hash, source run, sensitivity, access scope.

### Memory-context assembly

1. Authenticate agent and task scope.
2. Fetch current requirements and hard constraints.
3. Retrieve dependency-relevant decisions, evidence, file references, and unresolved issues.
4. Detect contradictions, superseded claims, poisoned/unverified entries, and access-control violations.
5. Pack to explicit token budget, favoring provenance and concrete files over broad summary.
6. Record bundle hash and delivery event to enable point-in-time reconstruction.

Use hybrid retrieval (metadata/keyword plus embeddings) only once simpler retrieval shows measured limits. Do not expose private provider conversations unless explicitly exported with user permission.

### Protocol strategy

- MCP for tools, resources, and context entry points, with an explicitly documented supported protocol version.
- A2A as an optional interoperability path for truly remote, independently hosted agents.
- ACP for IDE/agent-client integration where available.
- Internal task/event model remains independent of any one protocol.

## 7. Security and provider access

- Never scrape browser sessions, rotate consumer accounts to evade quotas, or claim subscription entitlements that official providers don't permit.
- Codex: app-server / SDK and approved Sign in with ChatGPT pathway where eligible; commercial entitlement requires verification.
- Claude: supported Agent SDK and current subscription/API policy; terms can change.
- Google: use supported Gemini API / SDK and approved enterprise integrations. Verify current terms before introducing consumer-agent wrapping or subscription authentication.
- Sandbox each agent by default. Git worktrees isolate files but **do not** sandbox OS processes.
- Store provider tokens only via OS keychain/provider-managed facilities or encrypted local credentials; redact logs, separate secret access from context sharing.
- Implement project- and role-level authorization, request validation, and opt-in human approval for deployment, billing, data deletion, and external communication.

## 8. Acceptance benchmarks

| Test | Target (hypothesis, not forecast) |
|---|---|
| Successful cross-agent handoff on benchmark tasks | ≥95% on controlled scenarios; report real-task rate separately |
| Critical facts correctly retained after 3 provider handovers | ≥90%, and better than transcript-only baseline |
| Reduction in repeated context requests | ≥50% vs manually handing off transcripts |
| Verified task completion rate | Material gain over baseline without uncontrolled spend increase |
| Time to recover from forced agent interruption | ≥50% lower than manual recovery |
| Contaminated memory promoted to trusted state | Zero on a defined security test set |
| Weekly active design partners by beta end | 20 using actual projects, not just registering |

Run paired comparisons with identical tasks and explicit budgets: one agent; manual transcript transfer; automated raw-context transfer; structured/verified Torus-managed project context. Record failures, reviewer time, token costs, and confidence intervals. Publish negative results.

## 9. What success looks like

The company should track *projects with verified progress*, not number of generated messages or agent invocations. Core product metric: **weekly projects advancing a verifiable milestone without losing continuity across agent/session changes**. Supporting: successful handovers, stale-memory incidents, human interventions per task, time-to-accepted-result, project retention, gross margin, and net revenue retention.

## 10. Explicit risks / non-goals

- Provider access/TOS changes can cripple subscription workflows.
- Project memory can mislead or leak private data; verification and permission scopes are core requirements.
- Multiple agents can increase cost without improving quality; router must sometimes choose a single agent.
- Incumbent IDEs and agent labs can bundle orchestration and memory.
- The chosen Torus brand overlaps with existing software/AI companies; trademark clearance is a prerequisite for external launch.
- Storing complete logs and files may create significant privacy, security, and compliance obligations.
- Exact replay of stochastic remote-model execution is not generally possible; reconstruct history and optionally replay recorded tool/results.
- Not building foundation models, universal replacement IDE, or broad no-code business platform in MVP.
