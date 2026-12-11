import { useEffect, useState, type FormEvent } from "react";
import { type ApiCall, type Connection, type Snapshot } from "./api";
import { Field } from "./components";
import { money } from "./format";
import RunRouting from "./RunRouting";

type Selection = {
  connection: string;
  agent: string;
  imported: string;
  cap: number;
  checks: string;
};
const active = new Set([
  "waiting_approval",
  "queued",
  "running",
  "waiting_tool_approval",
  "pausing",
  "cancelling",
]);

export default function DispatchForm({
  data,
  call,
  saved,
}: {
  data: Snapshot;
  call: ApiCall;
  saved: (message: string) => void;
}) {
  const [connections, setConnections] = useState<Connection[]>([]);
  const [selected, setSelected] = useState<Record<string, Selection>>({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const base = `/projects/${data.project.id}`;
  const agents = data.agents.filter(
    (agent) => !agent.revoked && agent.execution_available,
  );
  const tasks = data.tasks.filter((task) =>
    ["planned", "paused", "running"].includes(task.state),
  );
  useEffect(() => {
    let current = true;
    call<Connection[]>(`${base}/connections`)
      .then((items) => {
        if (current) setConnections(items.filter((item) => !item.revoked));
      })
      .catch((reason) => {
        if (current) setError((reason as Error).message);
      });
    return () => {
      current = false;
    };
  }, [base, call, data.events.length]);
  const update = (tid: string, changes: Partial<Selection>) =>
    setSelected((items) => ({
      ...items,
      [tid]: { ...items[tid], ...changes },
    }));
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      await call(`${base}/dispatches`, {
        name: String(form.get("name")),
        runs: Object.entries(selected).map(([task_id, item]) => ({
          task_id,
          agent_id: item.agent,
          connection_id: item.connection,
          import_id: item.imported || null,
          max_cost_usd: item.cap,
          max_turns: Number(form.get("turns")),
          max_output_tokens: Number(form.get("output")),
          timeout_minutes: Number(form.get("timeout")),
          image: String(form.get("image")),
          scheduled_at: form.get("schedule")
            ? new Date(String(form.get("schedule"))).toISOString()
            : null,
          auto_write: form.has("autoWrite"),
          native_limit_consent: form.has("nativeLimits"),
          test_commands: item.checks
            .split("\n")
            .filter((line) => line.trim())
            .map((line) => JSON.parse(line)),
        })),
      });
      setSelected({});
      saved(
        "Dispatch prepared atomically. Review the exact providers, snapshots, commands and caps in Approvals before any run starts.",
      );
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <form className="mission-form" onSubmit={(event) => void submit(event)}>
      <p className="info-note">
        One approval queues the entire batch. Two managed workers execute ready
        tasks within identity limits. Dependencies wait for owner acceptance.
        Each task uses its selected snapshot; upstream file changes are not
        automatically transferred.
      </p>
      <Field label="Dispatch name">
        <input
          name="name"
          required
          maxLength={100}
          placeholder="e.g. Milestone implementation"
        />
      </Field>
      {!tasks.length && (
        <p className="form-help">Commit a plan or create tasks first.</p>
      )}
      {tasks.map((task) => {
        const item = selected[task.id];
        const occupied = data.runs.some(
          (run) => run.task_id === task.id && active.has(run.state),
        );
        const options = agents.filter(
          (agent) =>
            agent.provider ===
            connections.find((connection) => connection.id === item?.connection)
              ?.provider,
        );
        return (
          <section className="mission-node" key={task.id}>
            <label className="check-field">
              <input
                type="checkbox"
                checked={!!item}
                disabled={
                  busy ||
                  (occupied && !item) ||
                  (Object.keys(selected).length >= 20 && !item)
                }
                onChange={(e) => {
                  if (!e.target.checked) {
                    setSelected((items) => {
                      const next = { ...items };
                      delete next[task.id];
                      return next;
                    });
                    return;
                  }
                  const connection = connections.find((entry) =>
                    agents.some((agent) => agent.provider === entry.provider),
                  );
                  update(task.id, {
                    connection: connection?.id || "",
                    agent:
                      agents.find(
                        (agent) => agent.provider === connection?.provider,
                      )?.id || "",
                    imported: "",
                    cap: Math.min(
                      1,
                      Math.max(0, task.budget_usd - task.spent_usd),
                    ),
                    checks: "",
                  });
                }}
              />
              <strong>{task.title}</strong>
            </label>
            <p className="form-help">
              {task.state} · {money(task.budget_usd - task.spent_usd)} task
              balance · {task.dependencies.length} prerequisite(s)
              {occupied ? " · already has outstanding work" : ""}
            </p>
            {item && (
              <div className="mission-form">
                <RunRouting
                  base={base}
                  taskId={task.id}
                  call={call}
                  choose={(connection, agent) =>
                    update(task.id, { connection, agent })
                  }
                />
                <div className="form-columns">
                  <Field label="Provider connection">
                    <select
                      required
                      value={item.connection}
                      onChange={(e) =>
                        update(task.id, {
                          connection: e.target.value,
                          agent:
                            agents.find(
                              (agent) =>
                                agent.provider ===
                                connections.find(
                                  (entry) => entry.id === e.target.value,
                                )?.provider,
                            )?.id || "",
                        })
                      }
                    >
                      <option value="">Select a connection</option>
                      {connections.map((connection) => (
                        <option key={connection.id} value={connection.id}>
                          {connection.name} · {connection.model}
                        </option>
                      ))}
                    </select>
                  </Field>
                  <Field label="Agent">
                    <select
                      required
                      value={item.agent}
                      onChange={(e) =>
                        update(task.id, { agent: e.target.value })
                      }
                    >
                      <option value="">Select an identity</option>
                      {options.map((agent) => (
                        <option key={agent.id} value={agent.id}>
                          {agent.name}
                        </option>
                      ))}
                    </select>
                  </Field>
                </div>
                <div className="form-columns">
                  <Field label="Run cap (USD)">
                    <input
                      type="number"
                      required
                      min={0.000001}
                      max={10000}
                      step="any"
                      value={item.cap}
                      onChange={(e) =>
                        update(task.id, { cap: Number(e.target.value) })
                      }
                    />
                  </Field>
                  <Field label="Reviewed source snapshot">
                    <select
                      value={item.imported}
                      onChange={(e) =>
                        update(task.id, { imported: e.target.value })
                      }
                    >
                      <option value="">Empty workspace</option>
                      {data.imports
                        .filter((entry) => entry.root === data.project.root)
                        .map((entry) => (
                          <option key={entry.id} value={entry.id}>
                            {Object.keys(entry.files).length} files ·{" "}
                            {new Date(entry.created_at).toLocaleString()}
                          </option>
                        ))}
                    </select>
                  </Field>
                </div>
                <Field
                  label="Approved checks"
                  hint="One JSON argument array per line, in acceptance criterion order."
                >
                  <textarea
                    value={item.checks}
                    onChange={(e) =>
                      update(task.id, { checks: e.target.value })
                    }
                    placeholder={'["python3", "-m", "pytest", "-q"]'}
                  />
                </Field>
              </div>
            )}
          </section>
        );
      })}
      <p className="form-help">
        {Object.keys(selected).length} selected · total maximum caps{" "}
        {money(
          Object.values(selected).reduce((sum, item) => sum + item.cap, 0),
        )}
        . If any task fails validation, no batch member is created.
      </p>
      <div className="form-columns">
        <Field label="Maximum turns per run">
          <input
            name="turns"
            type="number"
            min={1}
            max={100}
            defaultValue={20}
            required
          />
        </Field>
        <Field label="Output tokens per call">
          <input
            name="output"
            type="number"
            min={128}
            max={16000}
            defaultValue={2048}
            required
          />
        </Field>
      </div>
      <div className="form-columns">
        <Field label="Minutes per run">
          <input
            name="timeout"
            type="number"
            min={1}
            max={120}
            defaultValue={30}
            required
          />
        </Field>
        <Field label="Schedule (optional)">
          <input name="schedule" type="datetime-local" />
        </Field>
      </div>
      <Field label="Prepared local runner image">
        <input name="image" defaultValue="torus-runner:local" required />
      </Field>
      <label className="check-field">
        <input name="autoWrite" type="checkbox" />
        Preauthorize writes inside these isolated runs; deletion and host
        integration retain separate approvals
      </label>
      {error && (
        <p className="alert error" role="alert">
          {error}
        </p>
      )}
      {Object.values(selected).some((item) =>
        ["codex", "claude"].includes(
          connections.find((entry) => entry.id === item.connection)?.provider ||
            "",
        ),
      ) && (
        <label className="check-field">
          <input name="nativeLimits" type="checkbox" required />I understand
          native output and SDK budget limits are advisory and internal usage
          can exceed estimates. Native runs use API-key billing and
          Torus-controlled tools.
        </label>
      )}
      <button
        className="button primary"
        disabled={
          busy ||
          !Object.keys(selected).length ||
          data.project.state === "archived"
        }
      >
        {busy ? "Preparing…" : "Request dispatch approval"}
      </button>
    </form>
  );
}
