# Torus

**Every agent. One project. Continuous context.**

Torus is a local project workspace for durable tasks, verified memory, supervised agent execution, and cross-agent handoffs. The backend uses FastAPI and SQLite; Mission Control uses React and TypeScript. [PRODUCT.md](docs/PRODUCT.md) remains the product direction.

The current implementation is a **single-owner local alpha**. The implementation described below is coded; browser, Docker, provider and feature verification for this pass is deferred to your later testing. It is not a claim of production readiness.

## Start locally

Use Python 3.12+ and Node 24. Python packages stay in `venv/`; frontend packages stay in `frontend/node_modules/`. Dependencies are unpinned, npm lockfiles are disabled, and there is no `pyproject.toml`.

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
cd frontend
npm install
npm run build
cd ..
.\venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. In another terminal at the project root:

```powershell
Get-Content .data/owner.token
```

Paste this token into the owner connection screen. The UI stores it in tab-scoped session storage. On macOS/Linux use `venv/bin/python`. Run **one API worker** per data directory; a controller lock prevents duplicate scheduling.

For frontend development, run `npm run dev` inside `frontend/` and open http://127.0.0.1:5173. It proxies `/api` to port 8000. The backend may use `--reload` in development. Rebuild and restart to serve a changed production frontend. `.env.example` documents shell/container variables; `.env` is not automatically loaded.

## Implemented workflow

1. Create a project with a goal, existing local source directory, and USD budget.
2. Use **Project sources** to select UTF-8 files explicitly. Imports become encrypted snapshots and pending evidence. Review source evidence and propose/verify memory; imported text is not automatically trusted.
3. Define tasks with acceptance criteria, prerequisite tasks, budgets, roles, and optional deadlines. Use the dependency map to inspect the plan.
4. In **Settings**, configure an API connection with an explicit model, restricted API key, and current input/output token rates. Enroll an identity matching that provider. API charges are separate from any coding-agent subscription.
5. Prepare an isolated run with an imported snapshot, spend/turn/output/time caps, optional schedule, and approved check commands. Review and approve its exact permissions in **Control** before execution starts.
6. Watch runs, tool approvals, usage estimates, checkpoints, and coordination requests. Pause/cancel at controlled boundaries. Final checks create pending evidence; they never approve their own result.
7. For a provider switch, stop the source run, create and approve a handoff, then prepare a run for the receiving identity using that stopped run as its checkpoint. Managed cross-agent continuation requires an accepted handoff bound to its file hash.
8. Review the latest evidence for every criterion, accept completion, inspect the proposed diff, request integration approval, and apply approved changes. Current-file hashes and source roots are checked again before writing.
9. Export the Flight recorder or completion report. Changes to referenced files invalidate affected memory. Interrupted integrations have explicit reconciliation controls.

**Control → Orchestration** adds capability profiles, task complexity/routing preferences and independent-review policies. Use **Compare eligible agents** in the run form for explainable quality/speed/cost suggestions. Assign exact evidence/file packets to separate reviewer identities, gather scoped MCP/HTTP responses, resolve disagreement through a new acceptance revision, and then accept the task as owner. Routing recommendations never start paid execution. See [orchestration behavior and limits](docs/ORCHESTRATION.md).

**Control → Plans & dispatch** adds objective task-graph proposals and reviewed batches. Propose a milestone, review its graph approval, then commit every task/dependency atomically. Select tasks with explicit provider/snapshot/cap settings and approve one dispatch to queue the whole batch. Ready tasks run within existing worker/identity limits; prerequisites still require owner acceptance. Snapshots remain explicit, with no automatic upstream file transfer. Invalid members roll back the entire batch; cancellation preserves completed and accepted work.

The **external-agent path** uses scoped HTTP tokens and the [local MCP bridge](docs/MCP.md), suitable for compatible existing coding agents. Torus does not scrape provider sessions or assume subscription entitlements. Direct managed adapters use OpenAI, Anthropic and Gemini APIs. Constrained **Codex App Server** and **Claude Code Agent SDK** adapters propose validated actions for Torus-controlled Docker execution, using explicit API keys. Settings shows native setup/compatibility status. Native output and SDK budget limits require explicit advisory-limit acknowledgement. See [native setup and boundaries](docs/NATIVE.md); the installed Codex executable needs an update before this mode can execute safely.

## Runner setup

Managed execution requires a local Docker engine and a prepared runner image:

```powershell
docker build -f cloud/Runner.Dockerfile -t torus-runner:local .
```

The supplied runner includes Python 3.12, Node 24, Git and pytest. Add project-specific dependencies to a reviewed image before running; execution containers have no network access. There is no host-shell fallback, no host repository/credential mount, and no automatic image pull. Generated text changes remain in encrypted checkpoints until reviewed integration. See [runtime behavior and limits](docs/RUNTIME.md).

## Data and credentials

New project/object/event payloads use authenticated Fernet encryption. Provider keys are encrypted and never returned by read APIs, placed into containers, or put in audit events. Token hashes remain one-way digests. Public object IDs, relationships, event types and timestamps remain indexed metadata. Protect `.data/`, the workstation, and backups with OS access controls and disk encryption.

The generated `.data/storage.key` is the local decryption key. Back it up separately; losing it makes encrypted records unreadable. `TORUS_STORAGE_KEY` can supply an externally managed Fernet key instead. Keeping a key on the same workstation does not protect against an attacker who controls that workstation.

Existing records from the earlier alpha remain readable and may still be plaintext. **Stop Torus before explicitly migrating them**:

```powershell
.\venv\Scripts\python.exe -m backend.storage --encrypt-existing
```

The migration takes an exclusive controller lock, creates an encrypted rollback backup, checks audit hashes before/after, encrypts older payloads, and compacts/checkpoints SQLite. It does not claim forensic erasure from old filesystem snapshots, SSDs or earlier backups. There is no automatic retention/deletion policy or multi-user identity system yet. Never put credentials or private provider transcripts into shared evidence.

Run budgets use owner-configured prices and conservative call admission estimates. They are not provider billing limits. Ambiguous calls retain their reserved estimate and stop for reconciliation. No paid calls or real provider benchmark results were produced during this implementation pass.

## Repository

```text
backend/          API, domain services, persistence, control, imports, runtime, adapters, MCP
  tests/          Core and control regression cases
frontend/src/     Typed API, focused views/forms, shared components and styles
cloud/            Local application and isolated runner Dockerfiles
docs/             Product, implementation, API, MCP, evaluation and manual QA guides
requirements.txt  Unpinned Python dependencies, installed with pip into venv/
venv/             Ignored Python environment
.data/            Ignored database, encryption key, owner token, reports and checkpoints
```

API schemas: http://127.0.0.1:8000/api/docs. See [architecture](docs/ARCHITECTURE.md), [API](docs/API.md), [delivery status](docs/STATUS.md), and [manual verification checklist](docs/MANUAL_QA.md).

Commands available for your later verification:

```powershell
.\venv\Scripts\python.exe -m pytest backend/tests -q
.\venv\Scripts\python.exe -m backend.evaluate --trials 5 --output .data/evaluation.json
```

[Evaluation guidance](docs/EVALUATION.md) also covers aggregation of reviewed real paired experiments. The controlled evaluator uses synthetic HTTP fixtures and makes no model-quality or provider-interoperability claim. Public/team hosting, memory branches, policy compilation and other later product proposals remain separately scoped in `docs/STATUS.md`. Torus remains a working brand subject to the clearance prerequisite in the product specification.
