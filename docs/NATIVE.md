# Native coding-agent adapters

Torus includes constrained Codex App Server and Claude Code Agent SDK adapters alongside the direct OpenAI, Anthropic and Gemini API adapters. This is a structured-action bridge: the native harness proposes the next actions as validated data, and Torus executes authorized actions through its existing Docker tools. It does not expose an unrestricted native coding session against the host repository.

The integration uses the documented [Codex App Server RPC and structured-output interface](https://learn.chatgpt.com/docs/app-server) and [Claude Agent SDK Python configuration](https://code.claude.com/docs/en/agent-sdk/python). These are coded integrations awaiting real-provider interoperability testing, not certified support for every CLI/SDK release.

## Setup and authentication

1. Install Python dependencies using the existing environment:

   ```powershell
   .\venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

   `claude-agent-sdk` includes its native CLI inside the environment. `jsonschema` validates action proposals. Requirements remain unpinned; there is no `pyproject.toml`.

2. For Codex, use an already-installed supported official executable on PATH, or set `TORUS_CODEX_PATH` to its absolute executable path before starting Torus. The backend does not download/install a Codex executable or run a shell wrapper. `.cmd`, `.bat` and PowerShell wrappers are rejected.
3. Open **Settings → Native coding-agent setup**. Codex protocol introspection exports its JSON schema without account login or paid generation. The required restricted-read fields must be present. An older schema is rejected; unknown fields must never silently turn into broader read access. Update the official executable if necessary, then refresh setup. This workspace's installed Codex executable failed that compatibility check during implementation.
4. Configure a connection for **Codex App Server · OpenAI API key** or **Claude Code Agent SDK · Anthropic API key**. Enter the exact model available to the API account, restricted API key and current rates. Enroll an identity of the matching provider.
5. Prepare an individual or batch run, acknowledge the advisory native limits, then approve its exact start permissions as usual. Docker must start successfully before native paid generation begins.

Only explicit API-key authentication is implemented in this mode. Existing CLI logins, browser sessions, OAuth/subscription tokens and private native chat histories are not imported. An existing external coding agent can still use the [MCP bridge](MCP.md) with its own supported authentication and isolation. No subscription entitlement is assumed.

## Tool and process boundaries

- Native workers receive an empty temporary working directory, isolated HOME/config/cache directories, and only the selected provider key. They receive the current task Passport and explicit Torus action/result history as prompt data. The host repository, other project records, user CLI settings, inherited cloud credentials, proxies and interpreter-injection variables are not supplied.
- Codex uses an ephemeral thread, a fixed official API endpoint, disabled shell/multi-agent/web/image/app features, no project instruction files, and restricted read roots for the empty directory. Inherited MCP servers or instruction sources cause setup refusal. Unexpected server requests are rejected and unexpected execution items stop the query. Compatibility is checked against the executable's exported protocol before this path can run.
- Claude uses `tools=[]`, strict empty MCP configuration, empty setting/skill/plugin lists, deny callbacks and a deny hook. Its only allowed formatter is `StructuredOutput`, validated against the action schema; this carries data and grants no filesystem/command capability. The SDK adds that formatter when using [structured output](https://code.claude.com/docs/en/agent-sdk/structured-outputs).
- Parent/worker protocols have input/output size bounds and a 90-second query timeout. Windows uses a kill-on-close Job Object; POSIX uses a process group. Cancellation/deadline/lease/revocation checks run while waiting. Containment setup failure prevents inference; it never falls back to an uncontained process.
- Up to eight proposed actions per decision are accepted, restricted to Torus's current tool schemas. Unknown tools, extra arguments and malformed proposals do not execute. Torus still validates paths/content, approves writes/deletion where required, captures encrypted checkpoints, runs approved checks, and leaves task acceptance to the owner.

Trusted native executables and SDKs expand the controller's trusted software boundary. Their tool restrictions are not a separate OS jail for the harness itself. Model-proposed code/check commands still execute only in Docker. A compromised local executable, OS administrator or provider SDK is outside the protection offered by these tool gates. Native temporary files are cleaned on ordinary exit; hard crashes can leave OS-protected temporary files. This does not claim forensic erasure or confidential computing.

## Costs, limits and recovery

The ordinary run cap and task budget remain admission/accounting controls. Native output and SDK budget controls are **advisory**: Codex does not expose the same per-request output cap as the direct Responses adapter; Claude's SDK can use internal formatting turns and can pass its [client-side budget estimate](https://code.claude.com/docs/en/agent-sdk/python). The Claude query is bounded to two internal turns and receives the current reserved estimate as its SDK budget. Reported totals include its cache-token usage, priced conservatively with owner-configured rates.

Native starts require `native_limit_consent: true`, bound into the exact individual/batch approval. Reported usage is recorded even if it exceeds a local cap; an overrun stops further work. Unknown usage, interruption or ambiguous process failure retains the reserved estimate and pauses without replay. Setup failures identified before generation release the estimate. Invalid action output with known usage records that usage and pauses instead of masquerading as task completion.

Automatic request/structured-output retries are configured off using provider/native settings where exposed. Native harness behavior can vary by release; the query timeout, usage accounting and explicit advisory consent remain necessary. Use provider-side billing controls and reconcile actual charges.

Each decision starts a fresh native query with current scoped context and explicit action/result history. Only that explicit continuation is encrypted in Torus's private run-state record. Opaque native thread/session internals and hidden reasoning are not retained or transferred. Resuming, handing off and integrating changes use the existing reviewed Torus checkpoints; a history-size bound can require a fresh checkpoint continuation.

## Verification handoff

Automated tests use fake SDK/RPC results and harmless Python process fixtures. They check strict action schemas, restricted-read compatibility, environment isolation, process cancellation, exact start consent, known/unknown usage handling, owner acceptance and provider-diversity aliases. They make no paid model calls and do not launch a real coding-agent generation session. Manual setup, native SDK/CLI interoperability, Docker execution and actual provider billing remain to verify.
