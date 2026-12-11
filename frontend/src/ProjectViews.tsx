import { useState } from "react";
import DependencyMap from "./DependencyMap";
import {
  Activity,
  ArrowDownToLine,
  ArrowRight,
  ArrowUpRight,
  Check,
  ClipboardList,
  Command,
  Fingerprint,
  GitBranch,
  Layers3,
  Plus,
  RefreshCw,
  ShieldCheck,
  Users,
  CircleDot,
} from "lucide-react";
import { download } from "./api";
import { Empty, Status } from "./components";
import { type Action, type View, type Inspection } from "./ui-types";
import { type Snapshot, type Task, type Passport } from "./api";
import { money, date, claimState } from "./format";

type Props = {
  data: Snapshot;
  view: View;
  base: string;
  busy: boolean;
  filter: string;
  setFilter: (value: string) => void;
  open: (action: Action, task?: Task) => void;
  setSelected: (task: Task) => void;
  setPassport: (passport: Passport) => void;
  setInspection: (value: Inspection) => void;
  mutate: (path: string, body: unknown, message: string) => Promise<void>;
  checkMemory: () => Promise<void>;
};

export default function ProjectViews({
  data,
  view,
  base,
  busy,
  filter,
  setFilter,
  open,
  setSelected,
  setPassport,
  setInspection,
  mutate,
  checkMemory,
}: Props) {
  const [layout, setLayout] = useState("board");
  const tasks = data.tasks;
  const agents = data.agents.filter((a) => !a.revoked);
  const visibleTasks = tasks.filter((t) =>
    `${t.title} ${t.description}`.toLowerCase().includes(filter.toLowerCase()),
  );
  const taskName = (id: string) =>
    tasks.find((t) => t.id === id)?.title || id.slice(0, 8);
  const agentName = (id: string | null) =>
    data.agents.find((a) => a.id === id)?.name || "Unassigned";
  return (
    <>
      {view === "tasks" && (
        <>
          <div className="section-toolbar">
            <div className="tabs">
              <button
                className={
                  layout === "board" ? "text-button chosen" : "text-button"
                }
                onClick={() => setLayout("board")}
              >
                <Layers3 size={14} /> Board
              </button>
              <button
                className={
                  layout === "map" ? "text-button chosen" : "text-button"
                }
                onClick={() => setLayout("map")}
              >
                <GitBranch size={14} /> Dependencies
              </button>
              <span>{tasks.length} tasks</span>
            </div>
            <input
              aria-label="Search tasks"
              className="search"
              placeholder="Search tasks…"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            />
          </div>
          {layout === "map" ? (
            <DependencyMap tasks={visibleTasks} select={setSelected} />
          ) : (
            <div className="board">
              {[
                { label: "Planned", states: ["planned"], color: "gray" },
                {
                  label: "In progress",
                  states: ["running", "paused"],
                  color: "green",
                },
                { label: "In review", states: ["review"], color: "amber" },
                {
                  label: "Accepted",
                  states: ["done", "aborted"],
                  color: "blue",
                },
              ].map((column) => (
                <section className="board-column" key={column.label}>
                  <h2>
                    <i className={`column-dot ${column.color}`} />
                    {column.label}
                    <span>
                      {
                        visibleTasks.filter((t) =>
                          column.states.includes(t.state),
                        ).length
                      }
                    </span>
                  </h2>
                  {visibleTasks
                    .filter((t) => column.states.includes(t.state))
                    .map((t) => (
                      <button
                        className="board-card"
                        key={t.id}
                        onClick={() => setSelected(t)}
                      >
                        <div className="card-top">
                          <span className="mono">
                            TRS-{tasks.indexOf(t) + 1}
                          </span>
                          <Status value={t.state} />
                        </div>
                        <h3>{t.title}</h3>
                        <p>{t.description || "Acceptance contract defined."}</p>
                        {!!t.dependencies.length && (
                          <span className="dependency-label">
                            <GitBranch size={12} />
                            {t.dependencies.length} prerequisite
                            {t.dependencies.length > 1 ? "s" : ""}
                          </span>
                        )}
                        <div className="card-bottom">
                          <span>
                            <CircleDot size={12} />
                            {t.acceptance.length} checks
                          </span>
                          <span>{money(t.budget_usd)}</span>
                        </div>
                        <div className="card-owner">
                          <span className="mini-avatar">
                            {t.agent_id ? agentName(t.agent_id)[0] : "–"}
                          </span>
                          {agentName(t.agent_id)}
                        </div>
                      </button>
                    ))}
                  {column.states[0] === "planned" && (
                    <button className="board-add" onClick={() => open("task")}>
                      <Plus size={15} /> Add task
                    </button>
                  )}
                </section>
              ))}
            </div>
          )}
        </>
      )}
      {view === "memory" && (
        <>
          <div className="section-toolbar">
            <div className="subtle">
              <ShieldCheck size={16} />
              {
                data.claims.filter((c) => claimState(c) === "verified").length
              }{" "}
              verified claims ·{" "}
              {data.claims.filter((c) => c.verification === "pending").length}{" "}
              awaiting review
            </div>
            <button
              className="button secondary"
              disabled={busy}
              onClick={() => void checkMemory()}
            >
              <RefreshCw size={15} /> Check integrity
            </button>
          </div>
          {!data.claims.length ? (
            <section className="panel">
              <Empty
                title="Memory begins with evidence"
                text="Attach evidence to a task, then propose a fact, requirement, or decision. Human review promotes it into trusted context."
                action={() => open("evidence")}
                label="Attach evidence"
              />
            </section>
          ) : (
            <div className="memory-grid">
              {data.claims.map((c) => (
                <article className="panel memory-card" key={c.id}>
                  <div>
                    <span className="eyebrow">{c.kind}</span>
                    <Status value={claimState(c)} />
                  </div>
                  <h3>{c.proposition}</h3>
                  <small>
                    <ClipboardList size={13} />
                    {taskName(c.task_id)}
                  </small>
                  <p>
                    {c.allowed_agents.length
                      ? `Restricted to ${c.allowed_agents.length} agent(s)`
                      : "Project scope"}
                    {c.expires_at ? ` · Expires ${date(c.expires_at)}` : ""}
                  </p>
                  <button
                    className="text-button"
                    onClick={() => {
                      const a = data.artifacts.find(
                        (a) => a.id === c.artifact_id,
                      );
                      setInspection({
                        title: "Source evidence",
                        body: a
                          ? `${a.title}\n\n${a.content}\n\nSHA-256: ${a.content_hash}`
                          : "Source not found",
                      });
                    }}
                  >
                    Inspect source <ArrowUpRight size={13} />
                  </button>
                  {c.verification === "pending" && (
                    <div className="review-actions">
                      <button
                        disabled={busy}
                        className="button secondary"
                        onClick={() =>
                          void mutate(
                            `${base}/claims/${c.id}/review`,
                            {
                              verdict: "rejected",
                              note: "Rejected by owner in Mission Control.",
                            },
                            "Claim rejected.",
                          )
                        }
                      >
                        Reject
                      </button>
                      <button
                        disabled={busy}
                        className="button primary"
                        onClick={() =>
                          void mutate(
                            `${base}/claims/${c.id}/review`,
                            {
                              verdict: "verified",
                              note: "Source reviewed and proposition confirmed by owner.",
                            },
                            "Memory verified.",
                          )
                        }
                      >
                        <Check size={14} /> Verify claim
                      </button>
                    </div>
                  )}
                </article>
              ))}
            </div>
          )}
        </>
      )}
      {view === "handoffs" && (
        <>
          {!data.handoffs.length ? (
            <section className="panel">
              <Empty
                title="A clean handoff, every time"
                text="Enroll two agents and start a task. Checkpoint the work for the next agent, then validate and approve the transfer."
                action={
                  agents.length < 2
                    ? () => open("agent")
                    : () => open("handoff")
                }
                label={agents.length < 2 ? "Enroll an agent" : "Create handoff"}
              />
            </section>
          ) : (
            <div className="handoff-list">
              {data.handoffs
                .slice()
                .reverse()
                .map((h) => (
                  <article className="panel handoff-card" key={h.id}>
                    <div className="handoff-route">
                      <span className="provider-icon local">
                        <Command size={17} />
                      </span>
                      <strong>{agentName(h.source_agent_id)}</strong>
                      <ArrowRight size={20} />
                      <span className="provider-icon claude">
                        <Users size={17} />
                      </span>
                      <strong>{agentName(h.target_agent_id)}</strong>
                      <Status value={h.state} />
                    </div>
                    <h3>{taskName(h.task_id)}</h3>
                    <p>{h.checkpoint}</p>
                    {h.risks && (
                      <div className="risk-note">
                        Unresolved risks: {h.risks}
                      </div>
                    )}
                    <div className="handoff-bottom">
                      <small>
                        <Fingerprint size={14} />
                        {h.passport.hash.slice(0, 16)}… · {date(h.created_at)}
                      </small>
                      <div>
                        <button
                          className="button secondary"
                          onClick={() => setPassport(h.passport)}
                        >
                          Inspect passport
                        </button>
                        {h.state === "pending" && (
                          <button
                            className="button primary"
                            disabled={busy}
                            onClick={() =>
                              void mutate(
                                `${base}/handoffs/${h.id}/accept`,
                                {},
                                "Handoff validated and accepted.",
                              )
                            }
                          >
                            <ShieldCheck size={15} /> Validate & approve
                          </button>
                        )}
                      </div>
                    </div>
                  </article>
                ))}
            </div>
          )}
        </>
      )}
      {view === "activity" && (
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h2>Project flight recorder</h2>
              <p>Append-only history · {data.events.length} events</p>
            </div>
            <div className="heading-actions">
              <span
                className={`audit-badge ${data.audit_valid ? "" : "invalid"}`}
              >
                <ShieldCheck size={14} />
                {data.audit_valid ? "Hash chain valid" : "Integrity failure"}
              </span>
              <button
                className="button secondary"
                onClick={() =>
                  download(`torus-${data.project.id}-audit.json`, data)
                }
              >
                <ArrowDownToLine size={15} /> Export audit
              </button>
            </div>
          </div>
          <div className="timeline">
            {data.events
              .slice()
              .reverse()
              .map((e) => (
                <button
                  key={e.id}
                  onClick={() =>
                    setInspection({
                      title: e.type,
                      body: JSON.stringify(e, null, 2),
                    })
                  }
                >
                  <div className="timeline-icon">
                    <Activity size={15} />
                  </div>
                  <div>
                    <strong>{e.type}</strong>
                    <small>
                      {e.actor === "owner" ? "Human owner" : agentName(e.actor)}{" "}
                      · {date(e.time)}
                    </small>
                  </div>
                  <code>{e.hash.slice(0, 12)}</code>
                  <ArrowUpRight size={15} />
                </button>
              ))}
          </div>
        </section>
      )}
    </>
  );
}
