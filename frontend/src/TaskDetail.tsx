import {
  Check,
  Fingerprint,
  Plus,
  ShieldCheck,
  Users,
  Wallet,
  Waypoints,
  Play,
  Settings2,
} from "lucide-react";
import { Modal, Status } from "./components";
import { type Snapshot, type Task } from "./api";
import { type Action } from "./ui-types";
import { money, date } from "./format";

type Props = {
  selected: Task;
  data: Snapshot;
  base: string;
  busy: boolean;
  error: string;
  close: () => void;
  open: (action: Action, task?: Task) => void;
  mutate: (path: string, body: unknown, message: string) => Promise<void>;
};

export default function TaskDetail({
  selected,
  data,
  base,
  busy,
  error,
  close,
  open,
  mutate,
}: Props) {
  const agents = data.agents.filter((a) => !a.revoked);
  const taskName = (id: string) =>
    data.tasks.find((t) => t.id === id)?.title || id.slice(0, 8);
  const agentName = (id: string | null) =>
    data.agents.find((a) => a.id === id)?.name || "Unassigned";
  return (
    <Modal title={selected.title} close={close}>
      <div className="dialog-form task-detail">
        {error && (
          <div className="alert error" role="alert">
            {error}
          </div>
        )}
        <div className="detail-summary">
          <Status value={selected.state} />
          <span>
            {money(selected.spent_usd)} / {money(selected.budget_usd)}
          </span>
        </div>
        <p>{selected.description || "No additional description."}</p>
        <h3>Acceptance contract</h3>
        <p className="form-help">
          Revision {selected.acceptance_revision || 0}. Completion requires the
          latest evidence for every criterion to be verified. Requesting changes
          starts a new revision.
        </p>
        <ol className="criteria-list">
          {selected.acceptance.map((c, i) => (
            <li key={i}>{c}</li>
          ))}
        </ol>
        <p className="form-help">
          Independent review: {selected.orchestration?.review_quorum || 0}{" "}
          required approval(s)
          {selected.orchestration?.distinct_review_providers
            ? " from distinct providers"
            : ""}
          . Configure capabilities and review policy, then assign reviewers in
          Control → Orchestration. Any requested round must finish without
          change requests before completion.
        </p>
        {!!selected.dependencies.length && (
          <p className="form-help">
            Prerequisites: {selected.dependencies.map(taskName).join(", ")}
          </p>
        )}
        <div className="lease-info">
          <Users size={16} />
          {agentName(selected.agent_id)}
          {selected.lease_until && (
            <small>Lease until {date(selected.lease_until)}</small>
          )}
        </div>
        {["planned", "running", "paused"].includes(selected.state) && (
          <form
            className="inline-form"
            onSubmit={(e) => {
              e.preventDefault();
              const a = String(new FormData(e.currentTarget).get("leaseAgent"));
              void mutate(
                `${base}/tasks/${selected.id}/lease`,
                { agent_id: a, minutes: 30 },
                "Task lease assigned.",
              );
            }}
          >
            <select
              name="leaseAgent"
              required
              aria-label="Assign task agent"
              defaultValue={selected.agent_id || agents[0]?.id || ""}
            >
              {agents.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
            </select>
            <button
              className="button primary"
              disabled={busy || !agents.length}
            >
              Assign / renew lease
            </button>
          </form>
        )}
        <div className="detail-actions">
          {selected.state === "running" && (
            <>
              <button
                className="button secondary"
                disabled={busy}
                onClick={() =>
                  void mutate(
                    `${base}/tasks/${selected.id}/transition`,
                    { state: "paused", note: "Paused by owner." },
                    "Task paused.",
                  )
                }
              >
                Pause
              </button>
              <button
                className="button primary"
                disabled={busy}
                onClick={() =>
                  void mutate(
                    `${base}/tasks/${selected.id}/transition`,
                    { state: "review", note: "Submitted for owner review." },
                    "Task submitted for review.",
                  )
                }
              >
                Send to review
              </button>
            </>
          )}
          {selected.state === "review" && (
            <>
              <button
                className="button secondary"
                disabled={busy}
                onClick={() =>
                  void mutate(
                    `${base}/tasks/${selected.id}/transition`,
                    { state: "planned", note: "Changes requested by owner." },
                    "Task returned to planning.",
                  )
                }
              >
                Request changes
              </button>
              <button
                className="button primary"
                disabled={busy}
                onClick={() =>
                  void mutate(
                    `${base}/tasks/${selected.id}/transition`,
                    {
                      state: "done",
                      note: "Acceptance contract reviewed by owner.",
                    },
                    "Task accepted.",
                  )
                }
              >
                <Check size={15} /> Accept completion
              </button>
            </>
          )}
        </div>
        <div className="detail-links">
          <button
            disabled={["done", "aborted", "review"].includes(selected.state)}
            onClick={() => open("run", selected)}
          >
            <Play size={14} /> Run agent
          </button>
          <button
            disabled={["done", "aborted"].includes(selected.state)}
            onClick={() => open("task-settings", selected)}
          >
            <Settings2 size={14} /> Schedule & role
          </button>
          <button
            onClick={() => open("evidence", selected)}
            disabled={["done", "aborted"].includes(selected.state)}
          >
            <Plus size={14} /> Evidence
          </button>
          <button onClick={() => open("spend", selected)}>
            <Wallet size={14} /> Record spend
          </button>
          <button
            disabled={
              agents.length < 2 ||
              !["running", "paused"].includes(selected.state)
            }
            onClick={() => open("handoff", selected)}
          >
            <Waypoints size={14} /> Handoff
          </button>
          <button
            disabled={!agents.length}
            onClick={() => open("passport", selected)}
          >
            <Fingerprint size={14} /> Passport
          </button>
        </div>
        {selected.deadline && (
          <p className="form-help">
            Deadline: {date(selected.deadline)} · Role:{" "}
            {selected.role || "executor"}
          </p>
        )}
        <h3>Evidence & review</h3>
        {!data?.artifacts.some((a) => a.task_id === selected.id) && (
          <p className="form-help">
            No evidence yet. Attach a source for each acceptance criterion.
          </p>
        )}
        {data?.artifacts
          .filter((a) => a.task_id === selected.id)
          .map((a) => (
            <div className="evidence-item" key={a.id}>
              <div>
                <strong>{a.title}</strong>
                <Status value={a.verification} />
              </div>
              <small>
                Criterion {a.acceptance_index + 1} · Revision{" "}
                {a.acceptance_revision || 0}
                {(a.acceptance_revision || 0) !==
                (selected.acceptance_revision || 0)
                  ? " (historical)"
                  : ""}{" "}
                · {a.reference || "Inline artifact"}
              </small>
              <pre>{a.content}</pre>
              <code>SHA-256 {a.content_hash.slice(0, 24)}…</code>
              {a.verification === "pending" && (
                <div className="review-actions">
                  <button
                    className="button secondary"
                    disabled={busy}
                    onClick={() =>
                      void mutate(
                        `${base}/artifacts/${a.id}/review`,
                        {
                          verdict: "rejected",
                          note: "Evidence rejected by owner.",
                        },
                        "Evidence rejected.",
                      )
                    }
                  >
                    Reject
                  </button>
                  <button
                    className="button primary"
                    disabled={busy}
                    onClick={() =>
                      void mutate(
                        `${base}/artifacts/${a.id}/review`,
                        {
                          verdict: "verified",
                          note: "Evidence inspected and confirmed by owner.",
                        },
                        "Evidence verified.",
                      )
                    }
                  >
                    <ShieldCheck size={14} /> Verify evidence
                  </button>
                </div>
              )}
            </div>
          ))}
        {!["done", "aborted"].includes(selected.state) && (
          <button
            className="text-button danger-text"
            disabled={busy}
            onClick={() =>
              void mutate(
                `${base}/tasks/${selected.id}/transition`,
                { state: "aborted", note: "Aborted by owner." },
                "Task aborted.",
              )
            }
          >
            Abort task
          </button>
        )}
      </div>
    </Modal>
  );
}
