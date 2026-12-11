import {
  ArrowRight,
  ArrowUpRight,
  Check,
  CheckCircle2,
  CircleDot,
  Command,
  Fingerprint,
  GitBranch,
  MoreHorizontal,
  Plus,
  Radio,
  ShieldCheck,
  Users,
  Wallet,
} from "lucide-react";
import { Empty, Status } from "./components";
import { type Action, type View, type Inspection } from "./ui-types";
import { type Snapshot, type Task } from "./api";
import { money, date } from "./format";

type Props = {
  data: Snapshot;
  open: (action: Action, task?: Task) => void;
  setView: (view: View) => void;
  setSelected: (task: Task) => void;
  setInspection: (value: Inspection) => void;
};

export default function Overview({
  data,
  open,
  setView,
  setSelected,
  setInspection,
}: Props) {
  const tasks = data.tasks;
  const agents = data.agents.filter((a) => !a.revoked);
  const agentName = (id: string | null) =>
    data.agents.find((a) => a.id === id)?.name || "Unassigned";
  const done = tasks.filter((t) => t.state === "done").length;
  const running = tasks.filter(
    (t) =>
      t.state === "running" &&
      t.lease_until &&
      t.lease_until > new Date().toISOString(),
  ).length;
  const pending =
    data.artifacts.filter((a) => a.verification === "pending").length +
    data.claims.filter((c) => c.verification === "pending").length +
    data.handoffs.filter((h) => h.state === "pending").length +
    data.approvals.filter((a) => a.state === "pending").length;
  const spent = tasks.reduce((n, t) => n + t.spent_usd, 0);
  return (
    <>
      <section className="goal-banner">
        <div className="goal-copy">
          <span className="eyebrow">
            <CircleDot size={13} /> CURRENT OBJECTIVE
          </span>
          <h2>{data.project.goal}</h2>
          <div>
            <span>
              <GitBranch size={13} />
              {data.project.root || "No repository reference"}
            </span>
            <span className="goal-divider" />
            <span>
              Created{" "}
              {new Date(data.project.created_at).toLocaleDateString(undefined, {
                month: "short",
                day: "numeric",
                year: "numeric",
              })}
            </span>
          </div>
        </div>
        <div className="goal-visual" aria-hidden="true">
          <div className="ring r1" />
          <div className="ring r2" />
          <div className="ring r3" />
          <span className="ring-point" />
          <small>CONTINUOUS CONTEXT</small>
        </div>
      </section>
      <section className="stats-grid">
        <div className="stat">
          <span>
            Verified progress <CheckCircle2 size={17} />
          </span>
          <strong>
            {done}
            <small> / {tasks.length}</small>
          </strong>
          <div className="progress-track">
            <i
              style={{
                width: `${tasks.length ? (done / tasks.length) * 100 : 0}%`,
              }}
            />
          </div>
          <small>Tasks accepted by owner</small>
        </div>
        <div className="stat">
          <span>
            Active leases <Radio size={17} />
          </span>
          <strong>{running.toString().padStart(2, "0")}</strong>
          <small>
            {agents.length} enrolled agent{agents.length !== 1 ? "s" : ""} · API
            access only
          </small>
        </div>
        <div className="stat">
          <span>
            Needs your review <ShieldCheck size={17} />
          </span>
          <strong>
            {pending.toString().padStart(2, "0")}
            <i className={pending ? "amber-dot" : "neutral-dot"} />
          </strong>
          <small>Evidence, memory & handoffs</small>
        </div>
        <div className="stat">
          <span>
            Recorded spend <Wallet size={17} />
          </span>
          <strong>
            {money(spent)}
            <small> / {money(data.project.budget_usd)}</small>
          </strong>
          <small>API estimates + manual records · USD</small>
        </div>
      </section>
      <div className="overview-columns">
        <div>
          <section className="panel">
            <div className="panel-heading">
              <div>
                <h2>
                  Work in motion{" "}
                  <span className="count">
                    {
                      tasks.filter(
                        (t) => !["done", "aborted"].includes(t.state),
                      ).length
                    }
                  </span>
                </h2>
                <p>From first step to verified outcome.</p>
              </div>
              <button className="text-button" onClick={() => setView("tasks")}>
                View board <ArrowUpRight size={14} />
              </button>
            </div>
            {!tasks.length ? (
              <Empty
                title="The next move starts here"
                text="Turn your goal into a task with a clear acceptance contract."
                action={() => open("task")}
                label="Define a task"
              />
            ) : (
              <div className="task-list">
                {tasks
                  .filter((t) => t.state !== "aborted")
                  .slice(0, 5)
                  .map((t) => (
                    <button
                      className="task-row"
                      key={t.id}
                      onClick={() => setSelected(t)}
                    >
                      <div className={`task-state-icon ${t.state}`}>
                        {t.state === "done" ? (
                          <Check size={14} />
                        ) : (
                          <CircleDot size={15} />
                        )}
                      </div>
                      <div>
                        <strong>{t.title}</strong>
                        <small>
                          {agentName(t.agent_id)} <span>·</span>{" "}
                          {t.acceptance.length} acceptance check
                          {t.acceptance.length !== 1 ? "s" : ""}
                        </small>
                      </div>
                      <Status value={t.state} />
                      <ArrowUpRight size={15} />
                    </button>
                  ))}
              </div>
            )}
          </section>
          <section className="panel agents-panel">
            <div className="panel-heading">
              <div>
                <h2>
                  Agent roster <span className="count">{agents.length}</span>
                </h2>
                <p>Different capabilities. One project core.</p>
              </div>
              <button className="text-button" onClick={() => open("agent")}>
                <Plus size={14} /> Enroll agent
              </button>
            </div>
            {!agents.length ? (
              <div className="roster-empty">
                <Users size={25} />
                <div>
                  <strong>Your project is ready for company.</strong>
                  <p>Enroll a scoped identity to begin coordinating work.</p>
                </div>
              </div>
            ) : (
              <div className="agent-grid">
                {agents.map((a) => (
                  <div className="agent-card" key={a.id}>
                    <div className={`provider-icon ${a.provider}`}>
                      {a.provider === "claude" ? (
                        "✳"
                      ) : a.provider === "gemini" ? (
                        "✦"
                      ) : (
                        <Command size={19} />
                      )}
                    </div>
                    <strong>{a.name}</strong>
                    <small>{a.provider} · Scoped API</small>
                    <div>
                      <span className="agent-access">● Enrolled</span>
                      <button
                        className="icon-button"
                        aria-label={`Revoke ${a.name}`}
                        onClick={() =>
                          setInspection({
                            title: `Revoke ${a.name}?`,
                            body: `Revoking stops this token from accessing the API and pauses its active tasks. Revoke using the button below.\nAGENT_ID:${a.id}`,
                          })
                        }
                      >
                        <MoreHorizontal size={16} />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
            <div className="integration-note">
              <ShieldCheck size={13} /> API-backed agents use configured
              providers and isolated runs. External agents use scoped API
              access.
            </div>
          </section>
        </div>
        <div>
          <section className="passport-card">
            <div className="passport-top">
              <Fingerprint size={24} />
              <span>PROJECT PASSPORT</span>
              <ArrowUpRight size={17} />
            </div>
            <h2>
              Let the next agent
              <br />
              pick up the thread.
            </h2>
            <p>
              A scoped brief of your goal, task, verified decisions, and
              evidence. Ready for the next handoff.
            </p>
            <button
              className="button"
              onClick={() => open("passport")}
              disabled={!tasks.length || !agents.length}
            >
              Compile passport <ArrowRight size={16} />
            </button>
            <div className="passport-footer">
              <ShieldCheck size={13} /> Permission-filtered. Evidence-linked.
            </div>
          </section>
          <section className="panel recent-panel">
            <div className="panel-heading">
              <h2>Latest signals</h2>
              <span className="live-label">
                <i /> LIVE
              </span>
            </div>
            <div className="event-mini">
              {data.events
                .slice(-4)
                .reverse()
                .map((e) => (
                  <div key={e.id}>
                    <span className="event-dot" />
                    <div>
                      <strong>
                        {e.type.replaceAll(".", " ").replaceAll("_", " ")}
                      </strong>
                      <small>
                        {e.actor === "owner" ? "You" : agentName(e.actor)} ·{" "}
                        {date(e.time)}
                      </small>
                    </div>
                  </div>
                ))}
            </div>
            <button
              className="text-button recorder-link"
              onClick={() => setView("activity")}
            >
              Open flight recorder <ArrowRight size={14} />
            </button>
          </section>
        </div>
      </div>
    </>
  );
}
