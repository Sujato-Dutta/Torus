import { useEffect, useState, type FormEvent } from "react";
import { Check, LoaderCircle } from "lucide-react";
import { Field, Modal } from "./components";
import { type ApiCall, type Connection, type Snapshot } from "./api";
import { type Action, type ControlAction } from "./ui-types";
import { localDateTime } from "./format";
import RunRouting from "./RunRouting";

const titles: Record<ControlAction, string> = {
  connection: "Configure an API provider",
  run: "Prepare an isolated run",
  import: "Import selected project files",
  settings: "Project settings",
  "task-settings": "Task schedule & role",
  coordinate: "Coordinate work",
};
export function isControlAction(value: Action): value is ControlAction {
  return value !== null && value in titles;
}

type Props = {
  action: ControlAction;
  data: Snapshot;
  initialTask: string;
  call: ApiCall;
  close: () => void;
  saved: () => void;
};

export default function ControlForms({
  action,
  data,
  initialTask,
  call,
  close,
  saved,
}: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [connections, setConnections] = useState<Connection[]>([]);
  const [connectionId, setConnectionId] = useState("");
  const [agentId, setAgentId] = useState("");
  const [taskId, setTaskId] = useState(initialTask || data.tasks[0]?.id || "");
  const [files, setFiles] = useState<{ path: string; bytes: number }[]>([]);
  const [search, setSearch] = useState("");
  const [loaded, setLoaded] = useState(action !== "run" && action !== "import");
  const base = `/projects/${data.project.id}`;
  const task = data.tasks.find((t) => t.id === taskId);
  const connection = connections.find((c) => c.id === connectionId);
  const agents = data.agents.filter(
    (a) => !a.revoked && (!connection || a.provider === connection.provider),
  );
  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        if (action === "run") {
          const records = await call<Connection[]>(`${base}/connections`);
          if (active) {
            const enabled = records.filter((c) => !c.revoked);
            setConnections(enabled);
            setConnectionId(enabled[0]?.id || "");
          }
        }
        if (action === "import") {
          const inventory = await call<{
            files: { path: string; bytes: number }[];
            truncated: boolean;
          }>(`${base}/files`);
          if (active) {
            setFiles(inventory.files);
            if (inventory.truncated)
              setError(
                "File listing is limited. Import in smaller project directories if needed.",
              );
          }
        }
      } catch (reason) {
        if (active) setError((reason as Error).message);
      } finally {
        if (active) setLoaded(true);
      }
    };
    void load();
    return () => {
      active = false;
    };
  }, [action, base, call]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const value = (key: string) => String(form.get(key) || "");
    const number = (key: string) => Number(value(key));
    setBusy(true);
    setError("");
    try {
      if (action === "connection") {
        await call(`${base}/connections`, {
          name: value("name"),
          provider: value("provider"),
          model: value("model"),
          api_key: value("key"),
          input_usd_per_million: number("inputPrice"),
          output_usd_per_million: number("outputPrice"),
        });
      } else if (action === "run") {
        const commands = value("commands")
          .split("\n")
          .filter((line) => line.trim())
          .map((line) => {
            const command: unknown = JSON.parse(line);
            if (
              !Array.isArray(command) ||
              !command.length ||
              command.some((part) => typeof part !== "string")
            )
              throw new Error("Each check must be a JSON array of strings.");
            return command;
          });
        await call(`${base}/runs`, {
          task_id: taskId,
          agent_id: value("agent"),
          connection_id: connectionId,
          import_id: value("import") || null,
          resume_from: value("resume") || null,
          max_cost_usd: number("cost"),
          max_turns: number("turns"),
          max_output_tokens: number("output"),
          timeout_minutes: number("timeout"),
          image: value("image"),
          test_commands: commands,
          auto_write: form.has("autoWrite"),
          native_limit_consent: form.has("nativeLimits"),
          scheduled_at: value("schedule")
            ? new Date(value("schedule")).toISOString()
            : null,
        });
      } else if (action === "import") {
        await call(`${base}/imports`, {
          paths: form.getAll("paths"),
          task_id: value("task") || null,
        });
      } else if (action === "settings") {
        await call(`${base}/settings`, {
          name: value("name"),
          goal: value("goal"),
          root: value("root"),
          budget_usd: number("budget"),
          state: value("state"),
        });
      } else if (action === "task-settings") {
        await call(`${base}/tasks/${taskId}/settings`, {
          role: value("role"),
          deadline: value("deadline")
            ? new Date(value("deadline")).toISOString()
            : null,
          note: value("note"),
        });
      } else if (action === "coordinate") {
        await call(`${base}/negotiations`, {
          task_id: taskId,
          kind: value("kind"),
          message: value("message"),
          related_task_ids: form.getAll("related"),
        });
      }
      saved();
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const taskSelect = (
    <Field label="Task">
      <select
        value={taskId}
        onChange={(e) => setTaskId(e.target.value)}
        required
      >
        {data.tasks
          .filter((t) => !["done", "aborted"].includes(t.state))
          .map((t) => (
            <option key={t.id} value={t.id}>
              {t.title}
            </option>
          ))}
      </select>
    </Field>
  );
  return (
    <Modal
      title={titles[action]}
      close={() => {
        if (!busy) close();
      }}
    >
      <form className="dialog-form" onSubmit={(e) => void submit(e)}>
        {action === "connection" && (
          <>
            <div className="info-note">
              API usage is billed separately by your provider. Use a restricted
              API key. Torus encrypts the key locally and never sends it into
              the execution container.
            </div>
            <Field label="Connection name">
              <input
                name="name"
                required
                maxLength={80}
                placeholder="e.g. Development API"
                autoFocus
              />
            </Field>
            <Field label="Provider">
              <select name="provider">
                <option value="openai">OpenAI Responses API</option>
                <option value="anthropic">Anthropic Messages API</option>
                <option value="gemini">Google Gemini API</option>
                <option value="codex">Codex App Server · OpenAI API key</option>
                <option value="claude">
                  Claude Code Agent SDK · Anthropic API key
                </option>
              </select>
            </Field>
            <Field
              label="Model ID"
              hint="Use a model available to your API account. Model choice is explicit; Torus does not substitute it."
            >
              <input
                name="model"
                required
                maxLength={120}
                placeholder="Provider model identifier"
              />
            </Field>
            <Field label="API key">
              <input
                name="key"
                type="password"
                autoComplete="off"
                required
                minLength={16}
                maxLength={1000}
              />
            </Field>
            <div className="form-columns">
              <Field label="USD / million input tokens">
                <input
                  name="inputPrice"
                  type="number"
                  min="0.000001"
                  max="10000"
                  step="any"
                  required
                />
              </Field>
              <Field label="USD / million output tokens">
                <input
                  name="outputPrice"
                  type="number"
                  min="0.000001"
                  max="100000"
                  step="any"
                  required
                />
              </Field>
            </div>
            <p className="form-help">
              Enter your model's current rates. Cap calculations depend on these
              values; reconcile usage with provider billing. Subscription
              entitlements are not assumed. Gemini's stateful API retains
              provider-side interactions under its data policy.
            </p>
          </>
        )}
        {action === "run" && (
          <>
            <div className="info-note">
              This prepares a run for review. It starts only after you approve
              it in Control. Workspace tools run in a network-disabled Docker
              container. Imported task context is shared with your selected API
              provider.
            </div>
            {taskSelect}
            {connection &&
              ["codex", "claude"].includes(connection.provider) && (
                <label className="check-field">
                  <input name="nativeLimits" type="checkbox" required />I
                  understand native output and SDK budget limits are advisory
                  and internal usage can exceed estimates. This uses API-key
                  billing; native tools/logins are not imported.
                </label>
              )}
            <RunRouting
              key={taskId}
              base={base}
              taskId={taskId}
              call={call}
              choose={(connection, agent) => {
                setConnectionId(connection);
                setAgentId(agent);
              }}
            />
            <Field label="Provider connection">
              <select
                required
                value={connectionId}
                onChange={(e) => {
                  setConnectionId(e.target.value);
                  setAgentId("");
                }}
              >
                {connections.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} · {c.model}
                  </option>
                ))}
              </select>
            </Field>
            {!connections.length && loaded && (
              <p className="form-help">
                Configure an API connection in Settings first.
              </p>
            )}
            <Field label="Agent identity">
              <select
                name="agent"
                required
                value={
                  agents.some((a) => a.id === agentId)
                    ? agentId
                    : agents[0]?.id || ""
                }
                onChange={(e) => setAgentId(e.target.value)}
              >
                {agents.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name} · {a.provider}
                  </option>
                ))}
              </select>
            </Field>
            {!agents.length && loaded && (
              <p className="form-help">
                Enroll an agent matching this API provider first.
              </p>
            )}
            <Field label="Imported workspace">
              <select name="import">
                <option value="">Start with an empty isolated workspace</option>
                {data.imports
                  .filter((i) => i.root === data.project.root)
                  .map((i) => (
                    <option key={i.id} value={i.id}>
                      {Object.keys(i.files).length} files ·{" "}
                      {new Date(i.created_at).toLocaleString()}
                    </option>
                  ))}
              </select>
            </Field>
            <Field
              label="Continue from a stopped run"
              hint="Transfers its explicit files and public checkpoint. Private provider state is kept separate."
            >
              <select name="resume" key={taskId}>
                <option value="">New execution</option>
                {data.runs
                  .filter(
                    (r) =>
                      r.task_id === taskId &&
                      [
                        "completed",
                        "failed",
                        "paused",
                        "interrupted",
                        "cancelled",
                      ].includes(r.state),
                  )
                  .map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.id.slice(0, 8)} · {r.provider} · {r.state}
                    </option>
                  ))}
              </select>
            </Field>
            <div className="form-columns">
              <Field
                label="Run cap (USD)"
                hint={`Task remaining: ${((task?.budget_usd || 0) - (task?.spent_usd || 0)).toFixed(4)} USD`}
              >
                <input
                  key={taskId}
                  name="cost"
                  required
                  type="number"
                  min="0.000001"
                  max="10000"
                  step="any"
                  defaultValue={Math.min(
                    1,
                    Math.max(
                      0,
                      (task?.budget_usd || 0) - (task?.spent_usd || 0),
                    ),
                  )}
                />
              </Field>
              <Field label="Maximum turns">
                <input
                  name="turns"
                  required
                  type="number"
                  min="1"
                  max="100"
                  defaultValue="20"
                />
              </Field>
            </div>
            <div className="form-columns">
              <Field label="Output token cap / call">
                <input
                  name="output"
                  required
                  type="number"
                  min="128"
                  max="16000"
                  defaultValue="2048"
                />
              </Field>
              <Field label="Time limit (minutes)">
                <input
                  name="timeout"
                  required
                  type="number"
                  min="1"
                  max="120"
                  defaultValue="30"
                />
              </Field>
            </div>
            <Field
              label="Local runner image"
              hint="Build cloud/Runner.Dockerfile first, or supply your own prepared local image. Images are never pulled automatically."
            >
              <input name="image" required defaultValue="torus-runner:local" />
            </Field>
            <Field
              label="Approved checks"
              hint="One JSON argument array per line, in acceptance criterion order. Checks have no network access; prepare dependencies in your runner image."
            >
              <textarea
                name="commands"
                rows={4}
                placeholder={'["python3", "-m", "pytest", "-q"]'}
              />
            </Field>
            <Field label="Schedule (optional)">
              <input name="schedule" type="datetime-local" />
            </Field>
            <label className="check-field">
              <input name="autoWrite" type="checkbox" />
              Allow file writes inside this isolated run without approving each
              one
            </label>
            <p className="form-help">
              Deletion always needs an individual approval. Source repository
              changes require a separate reviewed integration.
            </p>
          </>
        )}
        {action === "import" && (
          <>
            <p className="form-help">
              Select UTF-8 source files explicitly. Imports are encrypted
              snapshots and pending evidence, not verified truth. Maximum 200
              files / 2 MB.
            </p>
            <Field label="Attach evidence to">
              <select name="task">
                <option value="">Create a context-validation task</option>
                {data.tasks
                  .filter((t) => !["done", "aborted"].includes(t.state))
                  .map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.title}
                    </option>
                  ))}
              </select>
            </Field>
            <Field label="Filter files">
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search relative paths"
              />
            </Field>
            <div className="file-picker">
              {files.map((file) => (
                <label
                  key={file.path}
                  className="check-field"
                  hidden={
                    !file.path.toLowerCase().includes(search.toLowerCase())
                  }
                >
                  <input type="checkbox" name="paths" value={file.path} />
                  <span>{file.path}</span>
                  <small>{file.bytes} B</small>
                </label>
              ))}
            </div>
            {loaded && !files.length && (
              <p className="form-help">
                No eligible files found. Set an existing local root in Project
                settings.
              </p>
            )}
          </>
        )}
        {action === "settings" && (
          <>
            <Field label="Project name">
              <input
                name="name"
                required
                maxLength={100}
                defaultValue={data.project.name}
              />
            </Field>
            <Field label="Target outcome">
              <textarea
                name="goal"
                required
                maxLength={2000}
                defaultValue={data.project.goal}
              />
            </Field>
            <Field
              label="Local repository directory"
              hint="Torus reads only files you later select for import. Accepted integration can write reviewed changes here."
            >
              <input
                name="root"
                maxLength={1000}
                defaultValue={data.project.root}
              />
            </Field>
            <Field label="Project budget (USD)">
              <input
                name="budget"
                type="number"
                min="0"
                max="100000"
                step="any"
                required
                defaultValue={data.project.budget_usd}
              />
            </Field>
            <Field label="Project state">
              <select
                name="state"
                defaultValue={data.project.state || "active"}
              >
                <option value="active">Active</option>
                <option value="archived">Archived</option>
              </select>
            </Field>
            <p className="form-help">
              Stop queued/active runs before editing. Existing task allocations
              set the minimum project budget.
            </p>
          </>
        )}
        {action === "task-settings" && (
          <>
            {taskSelect}
            <Field label="Role">
              <input
                name="role"
                key={taskId}
                required
                maxLength={60}
                defaultValue={task?.role || "executor"}
              />
            </Field>
            <Field label="Deadline">
              <input
                name="deadline"
                key={taskId}
                type="datetime-local"
                defaultValue={localDateTime(task?.deadline)}
              />
            </Field>
            <Field label="Change note">
              <textarea name="note" maxLength={2000} />
            </Field>
            <p className="form-help">
              Leaving the deadline blank clears it. Execution pauses when a
              deadline is reached.
            </p>
          </>
        )}
        {action === "coordinate" && (
          <>
            {taskSelect}
            <Field label="Request type">
              <select name="kind">
                {[
                  "proposal",
                  "accept",
                  "refuse",
                  "prerequisite",
                  "conflict",
                  "escalation",
                ].map((kind) => (
                  <option key={kind}>{kind}</option>
                ))}
              </select>
            </Field>
            <Field label="Message">
              <textarea name="message" required maxLength={4000} />
            </Field>
            <fieldset>
              <legend>Related tasks</legend>
              {data.tasks
                .filter((t) => t.id !== taskId)
                .map((t) => (
                  <label className="check-field" key={t.id}>
                    <input name="related" type="checkbox" value={t.id} />
                    {t.title}
                  </label>
                ))}
            </fieldset>
          </>
        )}
        {error && (
          <div className="alert error" role="alert">
            {error}
          </div>
        )}
        <div className="dialog-actions">
          <button
            type="button"
            className="button secondary"
            onClick={close}
            disabled={busy}
          >
            Cancel
          </button>
          <button
            className="button primary"
            disabled={
              busy ||
              !loaded ||
              (action === "run" && (!connections.length || !agents.length))
            }
          >
            {busy ? (
              <LoaderCircle className="spin" size={15} />
            ) : (
              <Check size={15} />
            )}{" "}
            {action === "run" ? "Prepare for approval" : "Save to project"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
