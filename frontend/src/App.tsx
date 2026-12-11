import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
} from "react";
import {
  Activity,
  ArrowDownToLine,
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  Fingerprint,
  GitBranch,
  KeyRound,
  Layers3,
  LayoutDashboard,
  LoaderCircle,
  LogOut,
  Plus,
  RefreshCw,
  ShieldCheck,
  Terminal,
  Users,
  Waypoints,
  Code2,
  FolderOpen,
  Settings2,
} from "lucide-react";
import {
  download,
  request,
  type Agent,
  type Passport,
  type Project,
  type Snapshot,
  type Task,
} from "./api";
import { Field, Mark, Modal } from "./components";
import { type Action, type View } from "./ui-types";
import Overview from "./Overview";
import ProjectViews from "./ProjectViews";
import TaskDetail from "./TaskDetail";
import ActionForm from "./ActionForm";
import ControlForms, { isControlAction } from "./ControlForms";
import ControlViews from "./ControlViews";
import { useProjectEvents } from "./useProjectEvents";

const navigation = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "tasks", label: "Task board", icon: Layers3 },
  { id: "runs", label: "Agent runs", icon: Code2 },
  { id: "memory", label: "Project memory", icon: BookOpen },
  { id: "handoffs", label: "Handoffs", icon: Waypoints },
  { id: "sources", label: "Project sources", icon: FolderOpen },
  { id: "control", label: "Control", icon: ShieldCheck },
  { id: "activity", label: "Flight recorder", icon: Activity },
  { id: "settings", label: "Settings", icon: Settings2 },
] as const;

export default function App() {
  const [token, setToken] = useState(
    () => sessionStorage.getItem("torus.owner") || "",
  );
  const [connected, setConnected] = useState(false);
  const [connectionAttempt, setConnectionAttempt] = useState(0);
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState("");
  const [data, setData] = useState<Snapshot | null>(null);
  const [view, setView] = useState<View>("overview");
  const [action, setAction] = useState<Action>(null);
  const [selected, setSelected] = useState<Task | null>(null);
  const [error, setError] = useState("");
  const [modalError, setModalError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [filter, setFilter] = useState("");
  const [secret, setSecret] = useState("");
  const [passport, setPassport] = useState<Passport | null>(null);
  const [inspection, setInspection] = useState<{
    title: string;
    body: string;
  } | null>(null);
  const [draftTask, setDraftTask] = useState("");
  const [revision, setRevision] = useState(0);
  const generation = useRef(0);
  const call = useCallback(
    <T,>(path: string, body?: unknown) => request<T>(path, token, body),
    [token],
  );
  const base = `/projects/${projectId}`;
  const agents = data?.agents.filter((a) => !a.revoked) || [];
  const tasks = data?.tasks || [];
  const invalidate = useCallback(() => setRevision((r) => r + 1), []);
  const liveUpdates = useProjectEvents(projectId, token, connected, invalidate);
  const primaryAction: Action =
    view === "memory"
      ? "claim"
      : view === "handoffs"
        ? "handoff"
        : view === "runs"
          ? "run"
          : view === "sources"
            ? "import"
            : view === "control"
              ? "coordinate"
              : view === "settings"
                ? "connection"
                : "task";
  const primaryLabel =
    view === "memory"
      ? "Add memory"
      : view === "handoffs"
        ? "New handoff"
        : view === "runs"
          ? "Prepare run"
          : view === "sources"
            ? "Import files"
            : view === "control"
              ? "New request"
              : view === "settings"
                ? "Add provider"
                : "Create task";

  useEffect(() => {
    if (!token) return;
    let live = true;
    (async () => {
      try {
        const me = await request<{ role: string }>("/me", token);
        if (me.role !== "owner")
          throw new Error(
            "Mission Control requires the human owner token. Agents use the scoped API.",
          );
        const list = await request<Project[]>("/projects", token);
        if (!live) return;
        sessionStorage.setItem("torus.owner", token);
        setProjects(list);
        setProjectId((id) => id || list[0]?.id || "");
        setConnected(true);
        setError("");
      } catch (e) {
        if (live) {
          setConnected(false);
          setError((e as Error).message);
        }
      }
    })();
    return () => {
      live = false;
    };
  }, [token, connectionAttempt]);

  useEffect(() => {
    if (!connected || !projectId) return;
    let live = true;
    const version = ++generation.current;
    const load = async () => {
      try {
        const snapshot = await call<Snapshot>(`/projects/${projectId}`);
        if (live && generation.current === version) {
          setData(snapshot);
          setSelected((old) =>
            old ? snapshot.tasks.find((t) => t.id === old.id) || null : null,
          );
          setError("");
        }
      } catch (e) {
        if (live) setError((e as Error).message);
      }
    };
    void load();
    const timer = setInterval(() => void load(), 30000);
    return () => {
      live = false;
      clearInterval(timer);
    };
  }, [call, connected, projectId, revision]);

  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(""), 6000);
    return () => clearTimeout(timer);
  }, [notice]);

  function open(next: Action, task?: Task) {
    setModalError("");
    setError("");
    const available =
      next === "handoff"
        ? tasks.filter(
            (t) => t.agent_id && ["running", "paused"].includes(t.state),
          )
        : next === "evidence" ||
            next === "task-settings" ||
            next === "coordinate"
          ? tasks.filter((t) => !["done", "aborted"].includes(t.state))
          : next === "run"
            ? tasks.filter((t) =>
                ["planned", "running", "paused"].includes(t.state),
              )
            : tasks;
    if (
      ["handoff", "evidence", "run", "task-settings", "coordinate"].includes(
        next || "",
      ) &&
      !available.length
    ) {
      setError(
        next === "handoff"
          ? "Assign a task to an agent before creating a handoff."
          : "Create an eligible open task before continuing.",
      );
      return;
    }
    setAction(next);
    setDraftTask(task?.id || available[0]?.id || "");
  }
  async function mutate(path: string, body: unknown, message: string) {
    setBusy(true);
    setError("");
    try {
      await call(path, body);
      setNotice(message);
      setRevision((r) => r + 1);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  function logout() {
    sessionStorage.removeItem("torus.owner");
    setToken("");
    setConnected(false);
    setData(null);
    setProjectId("");
    setProjects([]);
  }
  function chooseProject(id: string) {
    generation.current++;
    setData(null);
    setSelected(null);
    setProjectId(id);
    setFilter("");
  }

  function featureSaved() {
    const finished = action;
    setAction(null);
    setSelected(null);
    setRevision((r) => r + 1);
    setNotice("Project record updated.");
    if (finished === "run") setView("control");
    if (finished === "connection") setView("settings");
    if (finished === "import") setView("sources");
    if (finished === "settings")
      void call<Project[]>("/projects")
        .then(setProjects)
        .catch((reason) => setError((reason as Error).message));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const str = (key: string) => String(form.get(key) || "");
    const num = (key: string) => Number(str(key));
    setBusy(true);
    setModalError("");
    try {
      if (action === "project") {
        const project = await call<Project>("/projects", {
          name: str("name"),
          goal: str("goal"),
          root: str("root"),
          budget_usd: num("budget"),
        });
        setProjects((old) => [project, ...old]);
        chooseProject(project.id);
        setView("overview");
      } else if (action === "agent") {
        const agent = await call<Agent & { token: string }>(`${base}/agents`, {
          name: str("name"),
          provider: str("provider"),
        });
        setSecret(agent.token);
      } else if (action === "task") {
        await call(`${base}/tasks`, {
          title: str("title"),
          description: str("description"),
          acceptance: str("acceptance")
            .split("\n")
            .map((s) => s.trim())
            .filter(Boolean),
          dependencies: form.getAll("dependencies"),
          budget_usd: num("budget"),
          deadline: str("deadline")
            ? new Date(str("deadline")).toISOString()
            : null,
        });
      } else if (action === "evidence") {
        await call(`${base}/tasks/${str("task")}/evidence`, {
          title: str("title"),
          content: str("content"),
          reference: str("reference"),
          acceptance_index: num("criterion"),
        });
      } else if (action === "claim") {
        const source = data!.artifacts.find((a) => a.id === str("artifact"))!;
        await call(`${base}/claims`, {
          proposition: str("proposition"),
          kind: str("kind"),
          artifact_id: source.id,
          task_id: source.task_id,
          allowed_agents: form.getAll("agents"),
          supersedes: str("supersedes") || null,
          expires_at: str("expires")
            ? new Date(str("expires")).toISOString()
            : null,
          file_refs: str("fileRefs")
            .split("\n")
            .map((value) => value.trim())
            .filter(Boolean),
        });
      } else if (action === "handoff") {
        await call(`${base}/tasks/${str("task")}/handoffs`, {
          target_agent_id: str("agent"),
          checkpoint: str("checkpoint"),
          risks: str("risks"),
        });
      } else if (action === "passport") {
        const bundle = await call<Passport>(`${base}/passports`, {
          agent_id: str("agent"),
          task_id: str("task"),
          token_budget: num("tokens"),
        });
        setPassport(bundle);
      } else if (action === "spend") {
        await call(`${base}/tasks/${str("task")}/spend`, {
          amount_usd: num("amount"),
          reference: str("reference"),
        });
      }
      setAction(null);
      setRevision((r) => r + 1);
      setNotice("Project record updated.");
    } catch (e) {
      setModalError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function checkMemory() {
    setBusy(true);
    try {
      const result = await call<{
        checked: number;
        passed: boolean;
        issues: unknown[];
      }>(`${base}/memory-check`, {});
      setInspection({
        title: "Memory integrity check",
        body: JSON.stringify(result, null, 2),
      });
      setRevision((r) => r + 1);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (!connected)
    return (
      <main className="connection-page">
        <div className="connection-art">
          <div className="brand">
            <Mark />
            <span>torus</span>
          </div>
          <div>
            <span className="eyebrow">CONTINUITY IS THE ADVANTAGE</span>
            <h1>
              Your project remembers.
              <br />
              <em>
                Your agents move
                <br />
                the work forward.
              </em>
            </h1>
            <p>Every agent. One project. Continuous context.</p>
          </div>
          <span className="mono">
            PROJECT COORDINATION INFRASTRUCTURE / 001
          </span>
          <div className="orbital">
            <i />
            <i />
            <i />
          </div>
        </div>
        <div className="connection-form">
          <span className="eyebrow">YOUR LOCAL WORKSPACE</span>
          <h2>Welcome to Torus</h2>
          <p>
            One durable home for your work, evidence, and the agents carrying it
            forward.
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              setToken(
                String(new FormData(e.currentTarget).get("token") || "").trim(),
              );
              setConnectionAttempt((attempt) => attempt + 1);
            }}
          >
            <Field
              label="Owner access token"
              hint="Stored only for this browser tab's session."
            >
              <input
                name="token"
                type="password"
                required
                autoComplete="off"
                placeholder="Paste your local owner token"
              />
            </Field>
            {error && (
              <div className="alert error" role="alert">
                {error}
              </div>
            )}
            <button className="button primary full">
              Open workspace <ArrowRight size={17} />
            </button>
          </form>
          <div className="setup-note">
            <Terminal size={17} />
            <div>
              <strong>Running locally?</strong>
              <p>Start the API, then read your access token:</p>
              <code>Get-Content .data/owner.token</code>
              <p>Run this command from the Torus folder.</p>
            </div>
          </div>
          <div className="privacy">
            <ShieldCheck size={15} /> Local storage. Explicit access. Human
            oversight.
          </div>
        </div>
      </main>
    );

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a
          className="brand"
          href="#"
          onClick={(e) => {
            e.preventDefault();
            setView("overview");
          }}
        >
          <Mark />
          <span>torus</span>
          <span className="alpha">ALPHA</span>
        </a>
        <div className="workspace-tag">
          <div className="workspace-avatar">T</div>
          <div>
            <strong>Personal workspace</strong>
            <small>Local · Owner</small>
          </div>
          <ChevronDown size={14} />
        </div>
        <span className="nav-label">WORKSPACE</span>
        <nav>
          {navigation.map((item) => (
            <button
              key={item.id}
              aria-label={item.label}
              title={item.label}
              className={view === item.id ? "nav-item active" : "nav-item"}
              onClick={() => {
                setView(item.id);
                setFilter("");
              }}
            >
              <item.icon size={18} />
              <span>{item.label}</span>
              {item.id === "handoffs" &&
                !!data?.handoffs.filter((h) => h.state === "pending")
                  .length && (
                  <b>
                    {data.handoffs.filter((h) => h.state === "pending").length}
                  </b>
                )}
            </button>
          ))}
        </nav>
        <div className="sidebar-note">
          <div className="tiny-orbit">
            <Mark small />
          </div>
          <h4>Context that carries on.</h4>
          <p>
            Keep decisions, evidence, and progress connected across every
            handoff.
          </p>
          <button
            onClick={() => open("passport")}
            disabled={!tasks.length || !agents.length}
          >
            Create a passport <ArrowUpRight size={15} />
          </button>
        </div>
        <div className="sidebar-bottom">
          <span>
            <i className="live-dot" /> Local API connected
          </span>
          <button
            className="icon-button"
            aria-label="Disconnect workspace"
            onClick={logout}
          >
            <LogOut size={16} />
          </button>
        </div>
      </aside>
      <div className="main-shell">
        <header className="topbar">
          <div className="breadcrumbs">
            Workspace <span>/</span>
            <div className="project-picker">
              <select
                aria-label="Current project"
                value={projectId}
                onChange={(e) => chooseProject(e.target.value)}
              >
                {!projects.length && <option value="">No project yet</option>}
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
              <ChevronDown size={13} />
            </div>
          </div>
          <div className="topbar-actions">
            <span className="local-pill">
              <i /> {liveUpdates ? "LIVE UPDATES" : "LOCAL WORKSPACE"}
            </span>
            <button
              className="icon-button"
              aria-label="Refresh project"
              onClick={() => setRevision((r) => r + 1)}
            >
              <RefreshCw size={16} />
            </button>
            <button className="user-avatar" title="Human project owner">
              S
            </button>
          </div>
        </header>
        <main className="workspace-content">
          {error && (
            <div role="alert" className="alert error">
              {error}
              <button onClick={() => setError("")} aria-label="Dismiss error">
                ×
              </button>
            </div>
          )}
          {!projectId ? (
            <div className="first-project">
              <span className="eyebrow">A SHARED CORE. ROOM TO BUILD.</span>
              <h1>
                Good work deserves
                <br />a continuous thread.
              </h1>
              <p>
                Start with a project. Give your agents a shared goal, a
                verifiable record, and a clear next step.
              </p>
              <button
                className="button primary"
                onClick={() => open("project")}
              >
                <Plus size={17} /> Create your first project
              </button>
              <div className="onboarding-grid">
                {[
                  {
                    icon: GitBranch,
                    title: "Define the work",
                    text: "Set your goal, acceptance criteria, and budget.",
                  },
                  {
                    icon: Users,
                    title: "Bring your agents",
                    text: "Issue scoped API access to compatible agents.",
                  },
                  {
                    icon: Fingerprint,
                    title: "Keep the context",
                    text: "Verify evidence and carry it across handoffs.",
                  },
                ].map((s) => (
                  <div key={s.title}>
                    <s.icon size={24} />
                    <h3>{s.title}</h3>
                    <p>{s.text}</p>
                  </div>
                ))}
              </div>
            </div>
          ) : !data ? (
            <div className="loading">
              <LoaderCircle className="spin" size={24} /> Loading project
              record…
            </div>
          ) : (
            <>
              <div className="page-heading">
                <div>
                  <div className="eyebrow">
                    <i className="live-dot" /> PROJECT WORKSPACE{" "}
                    <span> / </span>{" "}
                    {view === "overview"
                      ? "MISSION CONTROL"
                      : navigation
                          .find((n) => n.id === view)
                          ?.label.toUpperCase()}
                  </div>
                  <h1>
                    {view === "overview"
                      ? "Mission Control"
                      : navigation.find((n) => n.id === view)?.label}
                  </h1>
                  <p>
                    {view === "overview"
                      ? "One shared goal. Every moving part, in view."
                      : view === "tasks"
                        ? "Clear contracts, scoped ownership, verifiable progress."
                        : view === "memory"
                          ? "What your project knows, and the evidence behind it."
                          : view === "handoffs"
                            ? "Carry the work forward. Keep the context intact."
                            : view === "runs"
                              ? "Supervised execution. Explicit budgets. Isolated workspaces."
                              : view === "sources"
                                ? "Selected files, durable snapshots, and reviewable project truth."
                                : view === "control"
                                  ? "Approvals, prerequisites, conflicts, and human decisions."
                                  : view === "settings"
                                    ? "Project policy, provider connections, and scoped access."
                                    : "The durable record of what happened, and who was involved."}
                  </p>
                </div>
                <div className="heading-actions">
                  <button
                    className="button secondary"
                    onClick={() => open("project")}
                  >
                    <Plus size={15} /> Project
                  </button>
                  <button
                    className="button primary"
                    onClick={() => open(primaryAction)}
                    disabled={
                      view === "memory"
                        ? !data.artifacts.length
                        : view === "handoffs"
                          ? agents.length < 2 || !tasks.length
                          : view === "sources"
                            ? !data.project.root
                            : view === "runs" || view === "control"
                              ? !tasks.length
                              : false
                    }
                  >
                    <Plus size={16} />
                    {primaryLabel}
                  </button>
                </div>
              </div>
              {view === "overview" && (
                <Overview
                  data={data}
                  open={open}
                  setView={setView}
                  setSelected={setSelected}
                  setInspection={setInspection}
                />
              )}
              {["tasks", "memory", "handoffs", "activity"].includes(view) && (
                <ProjectViews
                  data={data}
                  view={view}
                  base={base}
                  busy={busy}
                  filter={filter}
                  setFilter={setFilter}
                  open={open}
                  setSelected={setSelected}
                  setPassport={setPassport}
                  setInspection={setInspection}
                  mutate={mutate}
                  checkMemory={checkMemory}
                />
              )}
              {["runs", "sources", "control", "settings"].includes(view) && (
                <ControlViews
                  view={view}
                  data={data}
                  call={call}
                  busy={busy}
                  open={open}
                  mutate={mutate}
                  inspect={setInspection}
                  secret={setSecret}
                />
              )}
              <footer className="workspace-footer">
                <span>
                  <Mark small /> Every agent. One project. Continuous context.
                </span>
                <span>
                  TORUS / LOCAL ALPHA <i />
                </span>
              </footer>
            </>
          )}
        </main>
      </div>
      {notice && (
        <div role="status" className="toast">
          <CheckCircle2 size={17} />
          {notice}
        </div>
      )}
      {action && !isControlAction(action) && (
        <ActionForm
          action={action}
          data={data}
          busy={busy}
          draftTask={draftTask}
          setDraftTask={setDraftTask}
          modalError={modalError}
          close={() => setAction(null)}
          submit={submit}
        />
      )}
      {action && isControlAction(action) && data && (
        <ControlForms
          action={action}
          data={data}
          initialTask={draftTask}
          call={call}
          close={() => setAction(null)}
          saved={featureSaved}
        />
      )}
      {secret && (
        <Modal title="Agent access token" close={() => setSecret("")}>
          <div className="dialog-form">
            <div className="info-note">
              <KeyRound size={18} /> This token is shown once. Store it securely
              and give it only to the intended agent.
            </div>
            <code className="secret-value">{secret}</code>
            <p className="form-help">
              Use as Authorization: Bearer &lt;token&gt; against the Torus API.
              Agent access is limited to this project and assigned tasks.
            </p>
            <button className="button primary" onClick={() => setSecret("")}>
              I have saved the token
            </button>
          </div>
        </Modal>
      )}
      {passport && (
        <Modal title="Project Passport" close={() => setPassport(null)}>
          <div className="dialog-form">
            <div className="passport-summary">
              <ShieldCheck size={18} />
              {passport.claims.length} verified claim(s) ·{" "}
              {passport.omitted_claims} omitted for budget
            </div>
            <pre className="json-view">{JSON.stringify(passport, null, 2)}</pre>
            <button
              className="button primary"
              onClick={() =>
                download(
                  `torus-passport-${passport.hash.slice(0, 8)}.json`,
                  passport,
                )
              }
            >
              <ArrowDownToLine size={15} /> Download passport
            </button>
          </div>
        </Modal>
      )}
      {inspection && (
        <Modal title={inspection.title} close={() => setInspection(null)}>
          <div className="dialog-form">
            <pre className="json-view">
              {inspection.body.split("\nAGENT_ID:")[0]}
            </pre>
            {inspection.body.includes("\nAGENT_ID:") && (
              <button
                className="button danger"
                disabled={busy}
                onClick={() => {
                  const id = inspection.body.split("\nAGENT_ID:")[1];
                  void mutate(
                    `${base}/agents/${id}/revoke`,
                    {},
                    "Agent access revoked.",
                  );
                  setInspection(null);
                }}
              >
                Revoke agent access
              </button>
            )}
          </div>
        </Modal>
      )}
      {selected && data && !action && !passport && !inspection && (
        <TaskDetail
          selected={selected}
          data={data}
          base={base}
          busy={busy}
          close={() => setSelected(null)}
          error={error}
          open={open}
          mutate={mutate}
        />
      )}
    </div>
  );
}
