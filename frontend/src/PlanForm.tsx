import { useRef, useState, type FormEvent } from "react";
import { type ApiCall, type PlanNode, type Snapshot } from "./api";
import { Field } from "./components";
import { money } from "./format";

type DraftNode = Omit<PlanNode, "acceptance"> & { criteria: string };
const node = (key: string): DraftNode => ({
  key,
  title: "",
  description: "",
  criteria: "",
  budget_usd: 1,
  depends_on: [],
  dependencies: [],
});

export default function PlanForm({
  data,
  call,
  saved,
}: {
  data: Snapshot;
  call: ApiCall;
  saved: (message: string) => void;
}) {
  const [nodes, setNodes] = useState<DraftNode[]>([node("task1")]);
  const sequence = useRef(1);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const available =
    data.project.budget_usd -
    data.tasks.reduce((sum, task) => sum + task.budget_usd, 0);
  const allocation = nodes.reduce((sum, task) => sum + task.budget_usd, 0);
  const update = (key: string, changes: Partial<DraftNode>) =>
    setNodes((items) =>
      items.map((item) => (item.key === key ? { ...item, ...changes } : item)),
    );

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      await call(`/projects/${data.project.id}/plans`, {
        name: String(form.get("name")),
        objective: String(form.get("objective")),
        tasks: nodes.map(({ criteria, ...task }) => ({
          ...task,
          acceptance: criteria
            .split("\n")
            .map((line) => line.trim())
            .filter(Boolean),
        })),
      });
      saved(
        "Plan proposed. Review its exact graph in Approvals, then commit it here. No tasks or paid runs have started.",
      );
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <form className="mission-form" onSubmit={(event) => void submit(event)}>
      <Field label="Plan name">
        <input
          name="name"
          required
          maxLength={100}
          placeholder="e.g. Authentication milestone"
        />
      </Field>
      <Field label="Objective">
        <textarea
          name="objective"
          required
          maxLength={4000}
          placeholder="What verifiable project outcome should these tasks achieve?"
        />
      </Field>
      <p className="form-help">
        Proposed task allocations: {money(allocation)} · currently unallocated:{" "}
        {money(available)}. Drafts do not reserve budget. Dependencies may point
        forward; cycles are rejected before review.
      </p>
      {nodes.map((task, index) => (
        <section className="mission-node" key={task.key}>
          <div className="mission-node-heading">
            <h3>Task {index + 1}</h3>
            <button
              type="button"
              className="text-button"
              disabled={busy || nodes.length === 1}
              onClick={() =>
                setNodes((items) =>
                  items
                    .filter((item) => item.key !== task.key)
                    .map((item) => ({
                      ...item,
                      depends_on: item.depends_on.filter(
                        (key) => key !== task.key,
                      ),
                    })),
                )
              }
            >
              Remove
            </button>
          </div>
          <Field label="Task title">
            <input
              required
              maxLength={160}
              value={task.title}
              onChange={(e) => update(task.key, { title: e.target.value })}
            />
          </Field>
          <Field label="Work description">
            <textarea
              maxLength={4000}
              value={task.description}
              onChange={(e) =>
                update(task.key, { description: e.target.value })
              }
            />
          </Field>
          <Field
            label="Acceptance criteria"
            hint="One independently verifiable criterion per line."
          >
            <textarea
              required
              value={task.criteria}
              onChange={(e) => update(task.key, { criteria: e.target.value })}
            />
          </Field>
          <Field label="Task allocation (USD)">
            <input
              type="number"
              min={0}
              max={100000}
              step="any"
              required
              value={task.budget_usd}
              onChange={(e) =>
                update(task.key, { budget_usd: Number(e.target.value) })
              }
            />
          </Field>
          <fieldset className="reviewer-options">
            <legend>Wait for tasks in this plan</legend>
            {nodes
              .filter((item) => item.key !== task.key)
              .map((dependency) => (
                <label className="check-field" key={dependency.key}>
                  <input
                    type="checkbox"
                    checked={task.depends_on.includes(dependency.key)}
                    onChange={(e) =>
                      update(task.key, {
                        depends_on: e.target.checked
                          ? [...task.depends_on, dependency.key]
                          : task.depends_on.filter(
                              (key) => key !== dependency.key,
                            ),
                      })
                    }
                  />
                  {dependency.title || dependency.key}
                </label>
              ))}
            {nodes.length === 1 && (
              <p className="form-help">
                Add another task to define internal dependencies.
              </p>
            )}
          </fieldset>
          {!!data.tasks.length && (
            <Field
              label="Existing project prerequisites"
              hint="Select any existing tasks this task also requires."
            >
              <select
                multiple
                value={task.dependencies}
                onChange={(e) =>
                  update(task.key, {
                    dependencies: Array.from(
                      e.target.selectedOptions,
                      (option) => option.value,
                    ),
                  })
                }
              >
                {data.tasks
                  .filter((item) => item.state !== "aborted")
                  .map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.title} · {item.state}
                    </option>
                  ))}
              </select>
            </Field>
          )}
        </section>
      ))}
      {error && (
        <p className="alert error" role="alert">
          {error}
        </p>
      )}
      <div className="heading-actions">
        <button
          type="button"
          className="button secondary"
          disabled={busy || nodes.length >= 20}
          onClick={() => {
            sequence.current += 1;
            setNodes((items) => [...items, node(`task${sequence.current}`)]);
          }}
        >
          Add task
        </button>
        <button
          className="button primary"
          disabled={busy || data.project.state === "archived"}
        >
          {busy ? "Preparing…" : "Request graph approval"}
        </button>
      </div>
    </form>
  );
}
