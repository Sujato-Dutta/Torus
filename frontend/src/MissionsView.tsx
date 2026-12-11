import { useEffect, useState } from "react";
import {
  download,
  type ApiCall,
  type Dispatch,
  type ObjectivePlan,
  type Snapshot,
} from "./api";
import { Status } from "./components";
import { money } from "./format";
import PlanForm from "./PlanForm";
import DispatchForm from "./DispatchForm";

export default function MissionsView({
  data,
  call,
}: {
  data: Snapshot;
  call: ApiCall;
}) {
  const [plans, setPlans] = useState<ObjectivePlan[]>([]);
  const [dispatches, setDispatches] = useState<Dispatch[]>([]);
  const [form, setForm] = useState<"plan" | "dispatch" | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [reload, setReload] = useState(0);
  const base = `/projects/${data.project.id}`;
  const taskName = (id: string) =>
    data.tasks.find((task) => task.id === id)?.title || id.slice(0, 8);
  useEffect(() => {
    let current = true;
    Promise.all([
      call<ObjectivePlan[]>(`${base}/plans`),
      call<Dispatch[]>(`${base}/dispatches`),
    ])
      .then(([plans, dispatches]) => {
        if (current) {
          setPlans(plans);
          setDispatches(dispatches);
        }
      })
      .catch((reason) => {
        if (current) setError((reason as Error).message);
      });
    return () => {
      current = false;
    };
  }, [base, call, data.events.length, reload]);
  function saved(message: string) {
    setNotice(message);
    setForm(null);
    setReload((value) => value + 1);
  }
  async function action(path: string, message: string) {
    setBusy(true);
    setError("");
    try {
      await call(path, {});
      saved(message);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="orchestration-stack">
      {error && (
        <div className="alert error" role="alert">
          {error}
        </div>
      )}
      {notice && (
        <div className="info-note" role="status">
          {notice}
        </div>
      )}
      <section className="panel settings-panel">
        <div className="panel-heading">
          <div>
            <h2>Objective plans & dispatch</h2>
            <p>
              Review a task graph, commit its allocations, then approve a
              bounded batch of executions.
            </p>
          </div>
          <div className="heading-actions">
            <button
              className="button secondary"
              disabled={busy}
              onClick={() => setForm(form === "plan" ? null : "plan")}
            >
              Propose a plan
            </button>
            <button
              className="button primary"
              disabled={busy}
              onClick={() => setForm(form === "dispatch" ? null : "dispatch")}
            >
              Prepare dispatch
            </button>
          </div>
        </div>
        {form === "plan" && <PlanForm data={data} call={call} saved={saved} />}
        {form === "dispatch" && (
          <DispatchForm data={data} call={call} saved={saved} />
        )}
        {!form && (
          <p className="form-help">
            Plan approval creates no tasks until you commit. Dispatch approval
            queues all members atomically. Review both in the Approvals tab.
            Existing evidence, consensus, capacity and integration gates still
            apply.
          </p>
        )}
      </section>
      <section className="panel settings-panel">
        <h2>Objective plans</h2>
        {!plans.length && (
          <p className="form-help">
            No objective plans yet. Split a verifiable milestone into tasks and
            explicit prerequisites.
          </p>
        )}
        {plans
          .slice()
          .reverse()
          .map((plan) => (
            <article className="mission-record" key={plan.id}>
              <div className="run-card-heading">
                <div>
                  <h3>{plan.definition.name}</h3>
                  <p>
                    {money(plan.budget_usd)} allocation ·{" "}
                    {plan.progress.accepted}/{plan.progress.total} tasks
                    accepted
                  </p>
                </div>
                <Status
                  value={
                    plan.progress.complete
                      ? "done"
                      : plan.state === "waiting_approval"
                        ? plan.approval_state
                        : plan.state
                  }
                />
              </div>
              <p className="coordination-message">
                {plan.definition.objective}
              </p>
              <ol className="mission-graph">
                {plan.order.map((key) => {
                  const task = plan.definition.tasks.find(
                    (task) => task.key === key,
                  )!;
                  const actual = data.tasks.find(
                    (item) => item.id === plan.task_ids[key],
                  );
                  return (
                    <li key={key}>
                      <div>
                        <strong>{task.title}</strong>
                        {actual && <Status value={actual.state} />}
                      </div>
                      <p>{task.acceptance.join(" · ")}</p>
                      {(!!task.depends_on.length ||
                        !!task.dependencies.length) && (
                        <small>
                          Waits for:{" "}
                          {[
                            ...task.depends_on.map(
                              (dependency) =>
                                plan.definition.tasks.find(
                                  (item) => item.key === dependency,
                                )?.title || dependency,
                            ),
                            ...task.dependencies.map(taskName),
                          ].join(", ")}
                        </small>
                      )}
                    </li>
                  );
                })}
              </ol>
              <div className="run-actions">
                <button
                  className="button secondary"
                  onClick={() => download(`torus-plan-${plan.id}.json`, plan)}
                >
                  Export plan
                </button>
                {plan.state === "waiting_approval" &&
                  plan.approval_state === "approved" && (
                    <button
                      className="button primary"
                      disabled={busy}
                      onClick={() =>
                        void action(
                          `${base}/plans/${plan.id}/commit`,
                          "Approved task graph committed atomically. Its tasks are now available for dispatch.",
                        )
                      }
                    >
                      Commit approved graph
                    </button>
                  )}
                {plan.state === "waiting_approval" && (
                  <button
                    className="button secondary"
                    disabled={busy}
                    onClick={() =>
                      void action(
                        `${base}/plans/${plan.id}/cancel`,
                        "Objective plan cancelled; no tasks were created.",
                      )
                    }
                  >
                    Cancel draft
                  </button>
                )}
              </div>
            </article>
          ))}
      </section>
      <section className="panel settings-panel">
        <h2>Execution batches</h2>
        {!dispatches.length && (
          <p className="form-help">
            No dispatches prepared. Select existing tasks and explicit
            provider/snapshot/cap settings to create one.
          </p>
        )}
        {dispatches
          .slice()
          .reverse()
          .map((dispatch) => (
            <article className="mission-record" key={dispatch.id}>
              <div className="run-card-heading">
                <div>
                  <h3>{dispatch.name}</h3>
                  <p>
                    {money(dispatch.progress.spent_usd)} spent /{" "}
                    {money(dispatch.max_cost_usd)} total caps ·{" "}
                    {dispatch.progress.accepted}/{dispatch.progress.total} tasks
                    accepted
                  </p>
                </div>
                <Status value={dispatch.phase} />
              </div>
              <p className="form-help">
                {dispatch.progress.active} outstanding run(s) ·{" "}
                {dispatch.progress.needs_attention} stopped/cancelled run(s)
                needing inspection. Run completion alone does not accept its
                task.
              </p>
              <ul className="review-votes">
                {dispatch.run_ids.map((id) => {
                  const run = data.runs.find((item) => item.id === id);
                  return (
                    <li key={id}>
                      {run ? (
                        <>
                          <strong>
                            {taskName(run.task_id)} · {run.provider}/{run.model}
                          </strong>
                          <p>
                            {run.state}
                            {run.blocked_reason && ` · ${run.blocked_reason}`}
                          </p>
                        </>
                      ) : (
                        id.slice(0, 8)
                      )}
                    </li>
                  );
                })}
              </ul>
              <div className="run-actions">
                <button
                  className="button secondary"
                  onClick={() =>
                    download(`torus-dispatch-${dispatch.id}.json`, dispatch)
                  }
                >
                  Export dispatch
                </button>
                {!["cancelled", "rejected"].includes(dispatch.state) &&
                  dispatch.progress.accepted < dispatch.progress.total && (
                    <button
                      className="button secondary"
                      disabled={busy}
                      onClick={() =>
                        void action(
                          `${base}/dispatches/${dispatch.id}/cancel`,
                          "Dispatch cancellation recorded. In-flight provider calls settle before stopping; accepted work is retained.",
                        )
                      }
                    >
                      Cancel unfinished batch work
                    </button>
                  )}
              </div>
            </article>
          ))}
      </section>
    </div>
  );
}
