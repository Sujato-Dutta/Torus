import { useEffect, useState, type FormEvent } from "react";
import {
  download,
  type ApiCall,
  type IndependentReview,
  type Snapshot,
} from "./api";
import { Field, Status } from "./components";
import { date } from "./format";

type Props = {
  data: Snapshot;
  call: ApiCall;
  busy: boolean;
  mutate: (path: string, body: unknown, message: string) => Promise<void>;
};

const tags = (value: FormDataEntryValue | null) =>
  String(value || "")
    .split(",")
    .map((x) => x.trim())
    .filter(Boolean);

export default function OrchestrationView({
  data,
  call,
  busy: parentBusy,
  mutate,
}: Props) {
  const [agentId, setAgentId] = useState("");
  const [taskId, setTaskId] = useState("");
  const [reviewTaskId, setReviewTaskId] = useState("");
  const [reviews, setReviews] = useState<IndependentReview[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [reload, setReload] = useState(0);
  const base = `/projects/${data.project.id}`;
  const agents = data.agents.filter((a) => !a.revoked);
  const tasks = data.tasks.filter(
    (t) => !["done", "aborted"].includes(t.state),
  );
  const agent = agents.find((a) => a.id === agentId) || agents[0];
  const task = tasks.find((t) => t.id === taskId) || tasks[0];
  const reviewTasks = tasks.filter((t) => t.state === "review");
  const reviewTask =
    reviewTasks.find((t) => t.id === reviewTaskId) || reviewTasks[0];
  const disabled = busy || parentBusy;
  const agentName = (id: string) =>
    data.agents.find((a) => a.id === id)?.name || id.slice(0, 8);
  const taskName = (id: string) =>
    data.tasks.find((t) => t.id === id)?.title || id.slice(0, 8);

  useEffect(() => {
    let active = true;
    setReviews([]);
    call<IndependentReview[]>(`${base}/reviews`)
      .then((items) => {
        if (active) setReviews(items);
      })
      .catch((reason) => {
        if (active) setError((reason as Error).message);
      });
    return () => {
      active = false;
    };
  }, [base, call, data.events.length, reload]);

  async function save(
    event: FormEvent<HTMLFormElement>,
    kind: "profile" | "policy" | "review",
  ) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const value = (name: string) => String(form.get(name) || "");
    setBusy(true);
    setError("");
    setNotice("");
    try {
      if (kind === "profile" && agent) {
        await call(`${base}/agents/${agent.id}/profile`, {
          capabilities: tags(form.get("capabilities")),
          max_complexity: value("complexity"),
          max_parallel_tasks: Number(value("parallel")),
          enabled: form.has("enabled"),
        });
      } else if (kind === "policy" && task) {
        await call(`${base}/tasks/${task.id}/policy`, {
          required_capabilities: tags(form.get("capabilities")),
          complexity: value("complexity"),
          preference: value("preference"),
          review_quorum: Number(value("quorum")),
          distinct_review_providers: form.has("distinct"),
        });
      } else if (kind === "review" && reviewTask) {
        await call(`${base}/tasks/${reviewTask.id}/reviews`, {
          reviewer_ids: form.getAll("reviewers"),
          instructions: value("instructions"),
        });
      }
      setNotice(
        kind === "review"
          ? "Review assigned. Connect each reviewer using its scoped agent token and the MCP review tools or HTTP API."
          : "Configuration saved.",
      );
      setReload((value) => value + 1);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function packet(id: string) {
    setBusy(true);
    setError("");
    try {
      download(
        `torus-review-${id}.json`,
        await call(`${base}/reviews/${id}/packet`),
      );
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
        <p className="info-note" role="status">
          {notice}
        </p>
      )}
      <div className="orchestration-grid">
        <section className="panel settings-panel">
          <h2>Agent capability registry</h2>
          <p className="form-help">
            Owner-declared limits, separate from measured results. Pause
            assignments and stop queued/active runs before editing.
          </p>
          <Field label="Agent">
            <select
              value={agent?.id || ""}
              onChange={(e) => setAgentId(e.target.value)}
              disabled={!agents.length}
            >
              {agents.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name} · {a.provider}
                </option>
              ))}
            </select>
          </Field>
          {agent ? (
            <form
              className="orchestration-form"
              key={agent.id}
              onSubmit={(e) => void save(e, "profile")}
            >
              <Field
                label="Capabilities"
                hint="Comma-separated lowercase tags, e.g. python, frontend, security_review. These are declarations, not certifications."
              >
                <input
                  name="capabilities"
                  maxLength={1200}
                  defaultValue={agent.profile?.capabilities.join(", ") || ""}
                />
              </Field>
              <div className="form-columns">
                <Field label="Maximum complexity">
                  <select
                    name="complexity"
                    defaultValue={agent.profile?.max_complexity || "high"}
                  >
                    {["low", "medium", "high"].map((c) => (
                      <option key={c}>{c}</option>
                    ))}
                  </select>
                </Field>
                <Field label="Parallel task limit">
                  <input
                    name="parallel"
                    type="number"
                    min={1}
                    max={10}
                    required
                    defaultValue={agent.profile?.max_parallel_tasks || 2}
                  />
                </Field>
              </div>
              <label className="check-field">
                <input
                  name="enabled"
                  type="checkbox"
                  defaultChecked={agent.profile?.enabled ?? true}
                />
                Enable new execution
              </label>
              <button className="button secondary" disabled={disabled}>
                Save capability profile
              </button>
            </form>
          ) : (
            <p className="form-help">
              Enroll agents in Settings to configure their profiles.
            </p>
          )}
        </section>
        <section className="panel settings-panel">
          <h2>Task routing & review policy</h2>
          <p className="form-help">
            Compare eligible managed agents from the Prepare run form. Paid
            execution always uses the existing approval gate.
          </p>
          <Field label="Task">
            <select
              value={task?.id || ""}
              onChange={(e) => setTaskId(e.target.value)}
              disabled={!tasks.length}
            >
              {tasks.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.title}
                </option>
              ))}
            </select>
          </Field>
          {task ? (
            <form
              className="orchestration-form"
              key={task.id}
              onSubmit={(e) => void save(e, "policy")}
            >
              <Field label="Required capabilities">
                <input
                  name="capabilities"
                  maxLength={1200}
                  defaultValue={
                    task.orchestration?.required_capabilities.join(", ") || ""
                  }
                  placeholder="python, backend"
                />
              </Field>
              <div className="form-columns">
                <Field label="Task complexity">
                  <select
                    name="complexity"
                    defaultValue={task.orchestration?.complexity || "medium"}
                  >
                    {["low", "medium", "high"].map((c) => (
                      <option key={c}>{c}</option>
                    ))}
                  </select>
                </Field>
                <Field label="Routing preference">
                  <select
                    name="preference"
                    defaultValue={task.orchestration?.preference || "balanced"}
                  >
                    {["balanced", "quality", "speed", "cost"].map((p) => (
                      <option key={p}>{p}</option>
                    ))}
                  </select>
                </Field>
              </div>
              <Field
                label="Independent approval quorum"
                hint="0 makes review optional. An explicitly requested round still gates completion."
              >
                <input
                  name="quorum"
                  type="number"
                  min={0}
                  max={5}
                  required
                  defaultValue={task.orchestration?.review_quorum || 0}
                />
              </Field>
              <label className="check-field">
                <input
                  name="distinct"
                  type="checkbox"
                  defaultChecked={
                    task.orchestration?.distinct_review_providers || false
                  }
                />
                Count approvals from distinct providers
              </label>
              <button className="button secondary" disabled={disabled}>
                Save task policy
              </button>
              <p className="form-help">
                Policy changes invalidate existing reviews. Pause running work
                and cancel queued runs before editing.
              </p>
            </form>
          ) : (
            <p className="form-help">
              Create an open task to configure routing and review.
            </p>
          )}
        </section>
      </div>
      <section className="panel settings-panel">
        <h2>Assign independent reviewers</h2>
        <p className="form-help">
          Each reviewer receives the exact task, latest criterion evidence and
          latest run file checkpoint. This grants access to those files, not the
          project's other tasks, memory or provider conversations. Executor
          identities cannot review their own work. Identity/provider diversity
          does not prove separate people or accounts.
        </p>
        {reviewTask ? (
          <form
            className="orchestration-form"
            key={reviewTask.id}
            onSubmit={(e) => void save(e, "review")}
          >
            <Field label="Task in review">
              <select
                value={reviewTask.id}
                onChange={(e) => setReviewTaskId(e.target.value)}
              >
                {reviewTasks.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.title}
                  </option>
                ))}
              </select>
            </Field>
            <fieldset className="reviewer-options">
              <legend>Review identities (up to 5)</legend>
              {agents
                .filter((a) => a.id !== reviewTask.agent_id)
                .map((a) => (
                  <label className="check-field" key={a.id}>
                    <input name="reviewers" type="checkbox" value={a.id} />
                    {a.name} · {a.provider}
                  </label>
                ))}
            </fieldset>
            <Field label="Review instructions (optional)">
              <textarea
                name="instructions"
                maxLength={2000}
                placeholder="Review acceptance evidence, inspect changes, and report specific defects or uncertainty."
              />
            </Field>
            <button className="button primary" disabled={disabled}>
              Authorize packet access & assign review
            </button>
            <p className="form-help">
              Submit evidence for every criterion first. One round per
              acceptance revision prevents replacing reviewers to discard
              dissent. Request changes to begin a fresh revision.
            </p>
          </form>
        ) : (
          <p className="form-help">
            Send a task to review after execution and evidence submission.
          </p>
        )}
      </section>
      <section className="panel settings-panel">
        <h2>Independent review rounds</h2>
        <p className="form-help">
          Reviewers use assigned_reviews, review_packet and submit_review
          through the MCP bridge, or the scoped HTTP API. Each submits once;
          other votes stay hidden from reviewers. All selected reviewers must
          respond. Any change request blocks consensus. The owner still verifies
          evidence and accepts completion.
        </p>
        {!reviews.length && (
          <p className="form-help">No independent rounds assigned.</p>
        )}
        {reviews
          .slice()
          .reverse()
          .map((review) => (
            <article className="independent-review" key={review.id}>
              <div className="run-card-heading">
                <div>
                  <h3>{taskName(review.task_id)}</h3>
                  <p>
                    Revision {review.acceptance_revision} ·{" "}
                    {date(review.created_at)} · quorum {review.quorum}
                    {review.distinct_providers
                      ? " distinct providers"
                      : " identities"}
                  </p>
                </div>
                <Status value={review.status.state} />
              </div>
              <p className="form-help">
                Assigned: {review.reviewer_ids.map(agentName).join(", ")}.{" "}
                {review.status.approvals} approval(s).
              </p>
              {review.instructions && (
                <p className="coordination-message">{review.instructions}</p>
              )}
              <ul className="review-votes">
                {review.votes.map((vote) => (
                  <li key={vote.agent_id}>
                    <strong>
                      {agentName(vote.agent_id)} ·{" "}
                      {vote.verdict.replaceAll("_", " ")}
                    </strong>
                    <p>{vote.note}</p>
                  </li>
                ))}
              </ul>
              <details>
                <summary>Packet integrity</summary>
                <code className="review-hash">{review.packet_hash}</code>
              </details>
              <div className="run-actions">
                <button
                  className="button secondary"
                  disabled={disabled || review.status.state === "stale"}
                  onClick={() => void packet(review.id)}
                >
                  Export assigned packet
                </button>
                {data.tasks.find((t) => t.id === review.task_id)?.state ===
                  "review" && (
                  <button
                    className="button secondary"
                    disabled={disabled}
                    onClick={() =>
                      void mutate(
                        `${base}/tasks/${review.task_id}/transition`,
                        {
                          state: "planned",
                          note: "Independent review requires a new acceptance revision.",
                        },
                        "Task returned to planning; previous review is historical.",
                      )
                    }
                  >
                    Request changes / new revision
                  </button>
                )}
              </div>
            </article>
          ))}
      </section>
    </div>
  );
}
