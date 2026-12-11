# Running and reviewing agent work

## Execution modes

**Managed API agents:** configure an OpenAI, Anthropic or Gemini API key and explicit model in Settings; enroll a matching identity; run in a prepared local Docker image. APIs are independently billed. Torus does not redeem a consumer coding-agent subscription for these calls.

**Existing external coding agents:** connect the scoped [MCP/HTTP bridge](MCP.md). The external client keeps its own supported provider authentication, execution permissions and isolation. Torus coordinates explicit task records; it does not wrap a browser login or silently launch that client.

**Constrained native harnesses:** select Codex App Server or Claude Code Agent SDK with a matching identity and explicit API-key connection. The harness proposes schema-validated actions, while existing Torus Docker tools and approvals execute them. Native starts require advisory-limit acknowledgement. Setup/compatibility is shown in Settings; unsupported Codex restricted-read schemas reject before generation. Existing CLI logins and private native history are not imported. [NATIVE.md](NATIVE.md) describes authentication, costs and process boundaries.

Provider schema references used for implementation: [OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling), [Anthropic tool results](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls), [Gemini function calling](https://ai.google.dev/gemini-api/docs/function-calling). Models and account access are selected/configured by the owner rather than inferred from a subscription. Gemini uses its stateful Interactions API; review its [provider storage policy](https://ai.google.dev/gemini-api/docs/interactions-overview#data-storage-and-retention).

## Prepare the sandbox

Run the API on the local workstation, with Docker available to that trusted owner account. Build the supplied image:

```powershell
docker build -f cloud/Runner.Dockerfile -t torus-runner:local .
```

The image supplies Python 3.12, Node 24, Git and pytest. Add project-specific test dependencies to a reviewed derived image. Because runs have no network, `npm install`/`pip install` inside a run cannot fetch missing dependencies. Dependency trees and binary artifacts are not part of selected-file import/export. Use a prepared image with modules in an image path if needed. No image is pulled implicitly.

Containers run with no host directory/credential/socket mount, no network, nonroot UID 10001, read-only root, dropped capabilities, no-new-privileges, 512 MB memory, one CPU, 128 PIDs, bounded tmpfs workspace/tmp and 120-second checks. These choices use documented [Docker execution controls](https://docs.docker.com/engine/containers/run/); they still require engine/OS verification. Docker daemon access itself is privileged and belongs only to the trusted local controller.

## Configure checks

Enter one JSON argv array per line, in acceptance-criterion order. Example for criterion 0:

```json
["python3", "-m", "pytest", "-q"]
```

The model chooses a check index, not arbitrary host command text. Commands execute only inside the sandbox. At the end, the controller reruns all configured checks against final files and submits their observed results as pending evidence. A passing process can still be misleading; inspect its output and actual acceptance meaning before verification.

## Stop and switch

Pause is cooperative between paid calls/tool operations. Cancel removes the container to stop running checks. A provider request already sent may still complete or have uncertain usage; the controller settles it and does not automatically replay it. Active runs interrupted by controller restart stay stopped; approved queued/scheduled intents retain their schedule.

Resume prepares a fresh start approval in Control. The remaining cap, current acceptance contract, file checkpoint and execution policy are reviewed again before it queues. An approval for a scheduled start expires 24 hours after the later of its creation or intended schedule. Changing the task contract invalidates the prior start intent; old pending tool calls are discarded when a new contract is explicitly resumed.

For a provider switch:

1. Pause the source run and wait for a stopped checkpoint.
2. Open the task and create a handoff to the receiving identity.
3. Inspect/approve the handoff. Its task, verified context and source files are hash-bound.
4. Prepare a receiving run for the same task, select the stopped source run as continuation, and approve the new provider disclosure/cap.

Files, explicit checkpoint, public result and current Passport transfer. Native SDK messages, provider opaque state and hidden reasoning do not transfer. A direct resume of the same run retains its own private encrypted SDK state, with freshly compiled task instructions.

Constrained native adapters specifically retain explicit Torus action/result history, not native opaque threads. Each decision creates a fresh native query. Interrupted or ambiguous native usage requires reconciliation/new reviewed continuation; it is not silently replayed.

## Integrate

Accept latest evidence and task completion first. In Agent runs, inspect Review changes. Current-source mismatches block integration; overlapping-run paths are surfaced for review, not presented as a complete merge-risk prediction. Request a separate integration approval, approve it in Control, then execute. No automatic Git commit, branch merge, deployment, external communication or billing operation exists.

File application uses preconditions and guarded rollback, not a multi-file filesystem transaction. If the controller stops during integration, Control records an interrupted intent/incident. Inspect real files, then confirm they match the full baseline or output. Confirmation never rewrites files. If neither outcome applies, repair manually or abandon the integration with an explicit uncertainty note. Abandonment invalidates affected memory and leaves files untouched.

## Limits

- Selected UTF-8 snapshots: imports up to 200 files / 2 MB, individual files up to 100 KB; runner export up to 400 text files / 2 MB. Imported files becoming binary/oversized stop safe export. New binary/oversized artifacts are omitted.
- Source roots and selected paths reject symlinks/junctions and credential/dependency directories. Concurrent editors outside Torus do not share a filesystem lock, so races cannot be eliminated entirely.
- Prices are supplied by the owner. Usage is an estimate at those rates, with conservative handling of missing usage, thoughts/caches and failures. Provider invoices and external agent spend are not controlled.
- Generic credential shapes and known provider keys are screened/redacted; secret detection is not perfect. Never intentionally put credentials in shared context.
- A run ending is not acceptance. Team identity, remote protocols, full Git/worktree workflows, package provisioning, public hosting and enterprise controls are later work.
