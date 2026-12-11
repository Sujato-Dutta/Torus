import { useEffect, useState, type FormEvent } from "react";
import {
  ArrowDownToLine,
  ArrowRight,
  Check,
  Code2,
  Fingerprint,
  FolderOpen,
  GitMerge,
  KeyRound,
  Pause,
  Play,
  Plus,
  ShieldCheck,
  Square,
  Users,
} from "lucide-react";
import {
  download,
  type ApiCall,
  type ChangePreview,
  type Connection,
  type Snapshot,
} from "./api";
import { Empty, Modal, Status } from "./components";
import { money, date } from "./format";
import { type Action, type Inspection, type View } from "./ui-types";
import OrchestrationView from "./OrchestrationView";
import MissionsView from "./MissionsView";
import NativeSetup from "./NativeSetup";

type Props = {
  view: View;
  data: Snapshot;
  call: ApiCall;
  busy: boolean;
  open: (action: Action) => void;
  mutate: (path: string, body: unknown, message: string) => Promise<void>;
  inspect: (value: Inspection) => void;
  secret: (value: string) => void;
};

const stopped = ["completed", "paused", "failed", "cancelled", "interrupted"];
export default function ControlViews({
  view,
  data,
  call,
  busy,
  open,
  mutate,
  inspect,
  secret,
}: Props) {
  const [connections, setConnections] = useState<Connection[]>([]);
  const [error, setError] = useState("");
  const [preview, setPreview] = useState<ChangePreview | null>(null);
  const [tab, setTab] = useState("approvals");
  const base = `/projects/${data.project.id}`;
  const taskName = (id: string) =>
    data.tasks.find((t) => t.id === id)?.title || id.slice(0, 8);
  const agentName = (id: string) =>
    data.agents.find((a) => a.id === id)?.name || id.slice(0, 8);
  useEffect(() => {
    if (view !== "settings") return;
    let active = true;
    call<Connection[]>(`${base}/connections`)
      .then((value) => {
        if (active) setConnections(value);
      })
      .catch((reason) => {
        if (active) setError((reason as Error).message);
      });
    return () => {
      active = false;
    };
  }, [view, base, call, data.events.length]);

  async function changes(runId: string) {
    setError("");
    try {
      setPreview(await call<ChangePreview>(`${base}/runs/${runId}/changes`));
    } catch (reason) {
      setError((reason as Error).message);
    }
  }
  async function exportFiles(runId: string) {
    try {
      download(
        `torus-run-${runId}.json`,
        await call(`${base}/runs/${runId}/files`),
      );
    } catch (reason) {
      setError((reason as Error).message);
    }
  }
  async function rotate(agentId: string) {
    try {
      const result = await call<{ token: string }>(
        `${base}/agents/${agentId}/rotate`,
        { confirmation: "rotate" },
      );
      secret(result.token);
    } catch (reason) {
      setError((reason as Error).message);
    }
  }
  async function resolve(event: FormEvent<HTMLFormElement>, id: string) {
    event.preventDefault();
    const text = String(
      new FormData(event.currentTarget).get("resolution") || "",
    );
    await mutate(
      `${base}/negotiations/${id}/resolve`,
      { resolution: text },
      "Coordination request resolved.",
    );
  }
  async function report() {
    try {
      download(
        `torus-completion-${data.project.id}.json`,
        await call(`${base}/completion-report`),
      );
    } catch (reason) {
      setError((reason as Error).message);
    }
  }
  return (
    <>
      {error && (
        <div className="alert error" role="alert">
          {error}
          <button onClick={() => setError("")} aria-label="Dismiss">
            ×
          </button>
        </div>
      )}
      {view === "runs" && (
        <>
          <div className="section-toolbar">
            <span className="subtle">
              <Code2 size={16} />
              {data.runs.length} execution records · Docker isolation required
            </span>
            <button
              className="button secondary"
              onClick={() => open("run")}
              disabled={!data.tasks.length}
            >
              <Plus size={14} /> Prepare run
            </button>
          </div>
          {!data.runs.length ? (
            <section className="panel">
              <Empty
                title="Put the shared context to work"
                text="Configure an API provider, import selected files, and prepare a capped run. You approve execution before any paid call."
                action={() => open("connection")}
                label="Configure a provider"
              />
            </section>
          ) : (
            <div className="run-list">
              {data.runs
                .slice()
                .reverse()
                .map((run) => (
                  <article className="panel run-card" key={run.id}>
                    <div className="run-card-heading">
                      <div>
                        <span className="eyebrow">
                          {run.provider} / {run.id.slice(0, 8)}
                        </span>
                        <h3>{taskName(run.task_id)}</h3>
                        <p>
                          {agentName(run.agent_id)} · {run.model}
                        </p>
                      </div>
                      <Status value={run.state} />
                    </div>
                    <div className="run-metrics">
                      <span>
                        <strong>{money(run.spent_usd)}</strong> /{" "}
                        {money(run.max_cost_usd)} cap
                      </span>
                      <span>
                        {run.turns} / {run.max_turns} turns
                      </span>
                      <span>
                        {run.input_tokens.toLocaleString()} input ·{" "}
                        {run.output_tokens.toLocaleString()} output tokens
                      </span>
                    </div>
                    {run.scheduled_at && (
                      <p className="form-help">
                        Scheduled for {date(run.scheduled_at)}; accepted
                        prerequisites and budget are required.
                      </p>
                    )}
                    {run.blocked_reason && (
                      <div className="info-note">{run.blocked_reason}</div>
                    )}
                    {run.billing_uncertain && (
                      <div className="alert error">
                        Provider usage is uncertain. The reserved estimate was
                        retained; reconcile billing before preparing another
                        run.
                      </div>
                    )}
                    {run.summary && (
                      <details>
                        <summary>
                          Agent result (awaiting human verification)
                        </summary>
                        <pre className="run-summary">{run.summary}</pre>
                      </details>
                    )}
                    {!!run.checks.length && (
                      <div className="check-results">
                        {run.checks.map((check, i) => (
                          <span
                            key={i}
                            className={
                              check.passed ? "check-pass" : "check-fail"
                            }
                          >
                            {check.passed ? "✓" : "!"} Criterion{" "}
                            {check.index + 1}:{" "}
                            {check.passed
                              ? "check passed"
                              : "review failed check"}
                          </span>
                        ))}
                      </div>
                    )}
                    <div className="run-actions">
                      {["queued", "running", "waiting_tool_approval"].includes(
                        run.state,
                      ) && (
                        <button
                          className="button secondary"
                          disabled={busy}
                          onClick={() =>
                            void mutate(
                              `${base}/runs/${run.id}/pause`,
                              {},
                              "Pause requested.",
                            )
                          }
                        >
                          <Pause size={13} /> Pause
                        </button>
                      )}
                      {["paused", "interrupted", "failed"].includes(
                        run.state,
                      ) && (
                        <button
                          className="button secondary"
                          disabled={busy || run.billing_uncertain}
                          onClick={() =>
                            void mutate(
                              `${base}/runs/${run.id}/resume`,
                              {},
                              "Resume prepared for a fresh approval in Control.",
                            )
                          }
                        >
                          <Play size={13} /> Resume
                        </button>
                      )}
                      {!["completed", "cancelled"].includes(run.state) && (
                        <button
                          className="button secondary"
                          disabled={busy}
                          onClick={() =>
                            void mutate(
                              `${base}/runs/${run.id}/cancel`,
                              {},
                              "Cancellation requested.",
                            )
                          }
                        >
                          <Square size={12} /> Cancel
                        </button>
                      )}
                      {stopped.includes(run.state) && (
                        <>
                          <button
                            className="button secondary"
                            onClick={() => void changes(run.id)}
                          >
                            <GitMerge size={13} /> Review changes
                          </button>
                          <button
                            className="text-button"
                            onClick={() => void exportFiles(run.id)}
                          >
                            <ArrowDownToLine size={13} /> Export snapshot
                          </button>
                        </>
                      )}
                      {run.applied_at && (
                        <span className="audit-badge">
                          <Check size={14} /> Applied {date(run.applied_at)}
                        </span>
                      )}
                    </div>
                  </article>
                ))}
            </div>
          )}
        </>
      )}
      {view === "sources" && (
        <>
          <div className="section-toolbar">
            <span className="subtle">
              <FolderOpen size={16} />
              {data.project.root || "Set a repository directory in Settings"}
            </span>
            <button
              className="button secondary"
              onClick={() => open("import")}
              disabled={!data.project.root}
            >
              <Plus size={14} /> Import selected files
            </button>
          </div>
          {!data.imports.length ? (
            <section className="panel">
              <Empty
                title="Bring in the project, deliberately"
                text="Choose source files and documentation from your local project. Review imported evidence before promoting facts into trusted memory."
                action={() => open(data.project.root ? "import" : "settings")}
                label={
                  data.project.root ? "Select files" : "Set project directory"
                }
              />
            </section>
          ) : (
            <div className="source-list">
              {data.imports
                .slice()
                .reverse()
                .map((source) => (
                  <article className="panel source-card" key={source.id}>
                    <div className="run-card-heading">
                      <div>
                        <span className="eyebrow">
                          SNAPSHOT / {source.id.slice(0, 8)}
                        </span>
                        <h3>
                          {Object.keys(source.files).length} selected files
                        </h3>
                        <p>
                          {date(source.created_at)} · {taskName(source.task_id)}
                        </p>
                      </div>
                      <Fingerprint size={22} />
                    </div>
                    <div className="source-files">
                      {Object.entries(source.files).map(([path, content]) => (
                        <button
                          key={path}
                          onClick={() =>
                            inspect({
                              title: path,
                              body:
                                content + "\n\nSHA-256: " + source.hashes[path],
                            })
                          }
                        >
                          <span>{path}</span>
                          <code>{source.hashes[path].slice(0, 12)}</code>
                          <ArrowRight size={13} />
                        </button>
                      ))}
                    </div>
                  </article>
                ))}
            </div>
          )}
        </>
      )}
      {view === "control" && (
        <>
          <div className="section-toolbar">
            <div className="control-tabs">
              <button
                className={tab === "missions" ? "selected" : ""}
                onClick={() => setTab("missions")}
              >
                Plans & dispatch
              </button>
              <button
                className={tab === "orchestration" ? "selected" : ""}
                onClick={() => setTab("orchestration")}
              >
                Orchestration
              </button>
              <button
                className={tab === "approvals" ? "selected" : ""}
                onClick={() => setTab("approvals")}
              >
                Approvals{" "}
                <span>
                  {data.approvals.filter((a) => a.state === "pending").length}
                </span>
              </button>
              <button
                className={tab === "coordination" ? "selected" : ""}
                onClick={() => setTab("coordination")}
              >
                Coordination{" "}
                <span>
                  {data.negotiations.filter((n) => n.state === "open").length}
                </span>
              </button>
            </div>
            <button
              className="button secondary"
              onClick={() => open("coordinate")}
              disabled={!data.tasks.length}
            >
              <Users size={14} /> New request
            </button>
          </div>
          {tab === "orchestration" && (
            <OrchestrationView
              data={data}
              call={call}
              busy={busy}
              mutate={mutate}
            />
          )}
          {tab === "missions" && (
            <MissionsView key={data.project.id} data={data} call={call} />
          )}
          {tab === "approvals" &&
            (!data.approvals.length ? (
              <section className="panel">
                <Empty
                  title="You hold the controls"
                  text="Run starts, scoped file operations, and source integration appear here for explicit approval. Unapproved actions do not execute."
                />
              </section>
            ) : (
              <div className="approval-list">
                {data.approvals
                  .slice()
                  .reverse()
                  .map((gate) => {
                    const expired =
                      new Date(gate.expires_at).getTime() <= Date.now();
                    return (
                      <article className="panel approval-card" key={gate.id}>
                        <div className="run-card-heading">
                          <div>
                            <span className="eyebrow">
                              {gate.kind.replaceAll("_", " ")}
                            </span>
                            <h3>
                              {gate.kind === "run_start"
                                ? "Start a capped provider run"
                                : gate.kind === "dispatch"
                                  ? "Queue a capped batch of provider runs"
                                  : gate.kind === "objective_plan"
                                    ? "Approve an objective task graph"
                                    : gate.kind === "apply"
                                      ? "Apply reviewed repository changes"
                                      : "Allow a scoped file operation"}
                            </h3>
                            <p>
                              {date(gate.created_at)} · Expires{" "}
                              {date(gate.expires_at)}
                            </p>
                          </div>
                          <Status
                            value={
                              gate.state === "pending" && expired
                                ? "expired"
                                : gate.state
                            }
                          />
                        </div>
                        <details>
                          <summary>Inspect exact action & permissions</summary>
                          <pre className="json-view">
                            {JSON.stringify(gate.payload, null, 2)}
                          </pre>
                        </details>
                        {gate.note && <p className="form-help">{gate.note}</p>}
                        {gate.kind === "apply" &&
                          ["pending", "approved"].includes(gate.state) && (
                            <button
                              className="text-button"
                              disabled={busy}
                              onClick={() =>
                                void mutate(
                                  `${base}/approvals/${gate.id}/cancel`,
                                  {},
                                  "Integration cancelled.",
                                )
                              }
                            >
                              Cancel this integration
                            </button>
                          )}
                        {gate.kind === "apply" &&
                          ["interrupted", "failed"].includes(gate.state) && (
                            <form
                              className="approval-review"
                              onSubmit={(e) => {
                                e.preventDefault();
                                const form = new FormData(e.currentTarget);
                                const button = (e.nativeEvent as SubmitEvent)
                                  .submitter as HTMLButtonElement | null;
                                void mutate(
                                  `${base}/approvals/${gate.id}/reconcile`,
                                  {
                                    decision: button?.value || "abandon",
                                    note: String(form.get("note")),
                                  },
                                  "Integration outcome reconciled.",
                                );
                              }}
                            >
                              <div className="info-note">
                                Inspect the actual source files first.
                                Confirmation checks their contents without
                                writing files. Abandoning records an unresolved
                                outcome and invalidates affected memory.
                              </div>
                              <label className="field">
                                <span>Reconciliation note</span>
                                <textarea
                                  name="note"
                                  required
                                  maxLength={2000}
                                />
                              </label>
                              <div className="run-actions">
                                <button
                                  className="button secondary"
                                  value="confirm_rolled_back"
                                  disabled={busy}
                                >
                                  Confirm baseline restored
                                </button>
                                <button
                                  className="button primary"
                                  value="confirm_applied"
                                  disabled={busy}
                                >
                                  Confirm files applied
                                </button>
                                <button
                                  className="button secondary"
                                  value="abandon"
                                  disabled={busy}
                                >
                                  Abandon integration
                                </button>
                              </div>
                            </form>
                          )}
                        {gate.state === "pending" && !expired && (
                          <form
                            className="approval-review"
                            onSubmit={(e) => {
                              e.preventDefault();
                              const form = new FormData(e.currentTarget);
                              const submitter = (e.nativeEvent as SubmitEvent)
                                .submitter as HTMLButtonElement | null;
                              void mutate(
                                `${base}/approvals/${gate.id}/review`,
                                {
                                  verdict: submitter?.value || "rejected",
                                  note: String(form.get("note")),
                                },
                                "Decision recorded.",
                              );
                            }}
                          >
                            <label className="field">
                              <span>Review note</span>
                              <textarea
                                name="note"
                                required
                                maxLength={2000}
                                placeholder="Reason for your decision"
                              />
                            </label>
                            <div className="review-actions">
                              <button
                                name="verdict"
                                value="rejected"
                                className="button secondary"
                                disabled={busy}
                              >
                                Reject
                              </button>
                              <button
                                name="verdict"
                                value="approved"
                                className="button primary"
                                disabled={busy}
                              >
                                <ShieldCheck size={14} />
                                {["run_start", "dispatch"].includes(gate.kind)
                                  ? "Approve & queue"
                                  : "Approve action"}
                              </button>
                            </div>
                          </form>
                        )}
                        {gate.kind === "apply" &&
                          gate.state === "approved" &&
                          !expired && (
                            <div className="review-actions">
                              <button
                                className="button primary"
                                disabled={busy}
                                onClick={() =>
                                  void mutate(
                                    `${base}/approvals/${gate.id}/execute`,
                                    {},
                                    "Reviewed changes applied.",
                                  )
                                }
                              >
                                <GitMerge size={14} /> Apply approved changes
                              </button>
                            </div>
                          )}
                      </article>
                    );
                  })}
              </div>
            ))}
          {tab === "coordination" &&
            (!data.negotiations.length ? (
              <section className="panel">
                <Empty
                  title="Make blockers explicit"
                  text="Agents can accept, refuse, request prerequisites, report conflicts, or escalate. Decisions stay attached to the task."
                  action={() => open("coordinate")}
                  label="Create a request"
                />
              </section>
            ) : (
              <div className="approval-list">
                {data.negotiations
                  .slice()
                  .reverse()
                  .map((request) => (
                    <article className="panel approval-card" key={request.id}>
                      <div className="run-card-heading">
                        <div>
                          <span className="eyebrow">
                            {request.kind} /{" "}
                            {request.actor === "owner"
                              ? "human owner"
                              : agentName(request.actor)}
                          </span>
                          <h3>{taskName(request.task_id)}</h3>
                          <p>{date(request.created_at)}</p>
                        </div>
                        <Status value={request.state} />
                      </div>
                      <p className="coordination-message">{request.message}</p>
                      {!!request.related_task_ids.length && (
                        <p className="form-help">
                          Related:{" "}
                          {request.related_task_ids.map(taskName).join(", ")}
                        </p>
                      )}
                      {request.state === "open" ? (
                        <form onSubmit={(e) => void resolve(e, request.id)}>
                          <label className="field">
                            <span>Owner resolution</span>
                            <textarea
                              name="resolution"
                              required
                              maxLength={4000}
                            />
                          </label>
                          <button className="button primary" disabled={busy}>
                            <Check size={14} /> Resolve request
                          </button>
                        </form>
                      ) : (
                        <p className="info-note">{request.resolution}</p>
                      )}
                    </article>
                  ))}
              </div>
            ))}
        </>
      )}
      {view === "settings" && (
        <div className="settings-stack">
          <NativeSetup call={call} />
          <section className="panel settings-panel">
            <div className="panel-heading">
              <div>
                <h2>Project configuration</h2>
                <p>Goal, source directory, budget, and archive state.</p>
              </div>
              <button
                className="button secondary"
                onClick={() => open("settings")}
              >
                Edit project
              </button>
            </div>
            <dl className="settings-facts">
              <div>
                <dt>Directory</dt>
                <dd>{data.project.root || "Not set"}</dd>
              </div>
              <div>
                <dt>Budget</dt>
                <dd>{money(data.project.budget_usd)}</dd>
              </div>
              <div>
                <dt>State</dt>
                <dd>{data.project.state || "active"}</dd>
              </div>
            </dl>
            <div className="settings-actions">
              <button
                className="button secondary"
                onClick={() => void report()}
              >
                <ArrowDownToLine size={14} /> Completion report
              </button>
            </div>
          </section>
          <section className="panel settings-panel">
            <div className="panel-heading">
              <div>
                <h2>API provider connections</h2>
                <p>Encrypted credentials. Explicit models and pricing.</p>
              </div>
              <button
                className="button secondary"
                onClick={() => open("connection")}
              >
                <Plus size={14} /> Add provider
              </button>
            </div>
            {!connections.length ? (
              <p className="settings-empty">No API providers configured.</p>
            ) : (
              connections.map((connection) => (
                <div className="connection-row" key={connection.id}>
                  <div>
                    <strong>{connection.name}</strong>
                    <small>
                      {connection.provider} · {connection.model} ·{" "}
                      {money(connection.input_usd_per_million)} /{" "}
                      {money(connection.output_usd_per_million)} per million
                      tokens
                    </small>
                  </div>
                  {connection.revoked ? (
                    <Status value="revoked" />
                  ) : (
                    <button
                      className="button secondary"
                      disabled={busy}
                      onClick={() =>
                        void mutate(
                          `${base}/connections/${connection.id}/revoke`,
                          {},
                          "Provider access revoked; queued and active runs are cancelled.",
                        )
                      }
                    >
                      Revoke key
                    </button>
                  )}
                </div>
              ))
            )}
          </section>
          <section className="panel settings-panel">
            <div className="panel-heading">
              <div>
                <h2>Agent access</h2>
                <p>
                  Rotate a token if it was shared incorrectly. Revocation
                  prevents future access.
                </p>
              </div>
              <button
                className="button secondary"
                onClick={() => open("agent")}
              >
                <Plus size={14} /> Enroll
              </button>
            </div>
            {data.agents.map((agent) => (
              <div className="connection-row" key={agent.id}>
                <div>
                  <strong>{agent.name}</strong>
                  <small>
                    {agent.provider} ·{" "}
                    {agent.execution_available
                      ? "Managed execution or scoped external identity"
                      : "External API identity"}
                  </small>
                </div>
                {agent.revoked ? (
                  <Status value="revoked" />
                ) : (
                  <div className="heading-actions">
                    <button
                      className="button secondary"
                      onClick={() => void rotate(agent.id)}
                    >
                      <KeyRound size={13} /> Rotate token
                    </button>
                    <button
                      className="button secondary"
                      disabled={busy}
                      onClick={() =>
                        void mutate(
                          `${base}/agents/${agent.id}/revoke`,
                          {},
                          "Agent access revoked.",
                        )
                      }
                    >
                      Revoke
                    </button>
                  </div>
                )}
              </div>
            ))}
          </section>
          <section className="panel storage-panel">
            <ShieldCheck size={23} />
            <div>
              <h3>Local encrypted records</h3>
              <p>
                New project, evidence, event and credential records use
                authenticated encryption. Protect and back up{" "}
                <code>.data/storage.key</code> separately. Earlier records
                require the explicit encryption migration described in the
                README.
              </p>
              <p>
                Runs require a local Docker engine and prepared runner image.
                Torus never falls back to executing commands on the host.
              </p>
            </div>
          </section>
        </div>
      )}
      {preview && (
        <Modal
          title="Review proposed repository changes"
          close={() => setPreview(null)}
        >
          <div className="dialog-form">
            <p className="form-help">
              {preview.files.length} changed file(s) · {preview.conflicts}{" "}
              source conflict(s). Integration also requires accepted task
              evidence and a separate approval.
            </p>
            {!!preview.overlapping_runs.length && (
              <div className="info-note">
                Other runs changed overlapping paths:{" "}
                {preview.overlapping_runs
                  .map(
                    (run) =>
                      `${run.run_id.slice(0, 8)} (${run.paths.join(", ")})`,
                  )
                  .join("; ")}
                . Review interactions before integrating.
              </div>
            )}
            {preview.files.map((file) => (
              <section className="diff-file" key={file.path}>
                <h3>
                  {file.path}
                  {file.conflict && <Status value="conflict" />}
                </h3>
                <pre>{file.patch}</pre>
              </section>
            ))}
            {!preview.files.length && (
              <p className="form-help">
                This run has no text changes to apply.
              </p>
            )}
            <button
              className="button primary"
              disabled={
                busy ||
                !preview.files.length ||
                !!preview.conflicts ||
                preview.applied
              }
              onClick={() => {
                void mutate(
                  `${base}/runs/${preview.run_id}/request-apply`,
                  {},
                  "Integration request added to Control.",
                );
                setPreview(null);
              }}
            >
              <GitMerge size={14} /> Request integration approval
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}
