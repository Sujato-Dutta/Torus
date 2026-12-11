import { type FormEvent } from "react";
import { Check, LoaderCircle } from "lucide-react";
import { Field, Modal } from "./components";
import { type Snapshot, type Task } from "./api";
import { type CoreAction } from "./ui-types";
import { money } from "./format";

const titleFor: Record<CoreAction, string> = {
  project: "Create a project",
  agent: "Enroll an agent",
  task: "Define a task",
  evidence: "Attach evidence",
  claim: "Propose project memory",
  handoff: "Create a verified handoff",
  passport: "Compile Project Passport",
  spend: "Record provider spend",
};

type Props = {
  action: CoreAction;
  data: Snapshot | null;
  busy: boolean;
  draftTask: string;
  setDraftTask: (id: string) => void;
  modalError: string;
  close: () => void;
  submit: (event: FormEvent<HTMLFormElement>) => Promise<void>;
};

export default function ActionForm({
  action,
  data,
  busy,
  draftTask,
  setDraftTask,
  modalError,
  close,
  submit,
}: Props) {
  const tasks: Task[] = data?.tasks || [];
  const agents = data?.agents.filter((a) => !a.revoked) || [];
  const selectedDraft = tasks.find((t) => t.id === draftTask);
  const taskChoices =
    action === "handoff"
      ? tasks.filter(
          (t) => t.agent_id && ["running", "paused"].includes(t.state),
        )
      : action === "evidence"
        ? tasks.filter((t) => !["done", "aborted"].includes(t.state))
        : tasks;
  const receivingAgents =
    action === "handoff"
      ? agents.filter((a) => a.id !== selectedDraft?.agent_id)
      : agents;
  const taskSelect = (
    <Field label="Task">
      <select
        name="task"
        value={draftTask}
        required
        onChange={(e) => setDraftTask(e.target.value)}
      >
        {taskChoices.map((t) => (
          <option key={t.id} value={t.id}>
            {t.title}
          </option>
        ))}
      </select>
    </Field>
  );
  const agentSelect = (
    <Field label="Receiving agent">
      <select
        key={draftTask}
        name="agent"
        required
        defaultValue={receivingAgents[0]?.id}
      >
        {receivingAgents.map((a) => (
          <option value={a.id} key={a.id}>
            {a.name} · {a.provider}
          </option>
        ))}
      </select>
    </Field>
  );
  return (
    <Modal
      title={titleFor[action]}
      close={() => {
        if (!busy) close();
      }}
    >
      <form onSubmit={(e) => void submit(e)} className="dialog-form">
        {action === "project" && (
          <>
            <Field label="Project name">
              <input
                name="name"
                required
                maxLength={100}
                placeholder="e.g. Payments platform"
                autoFocus
              />
            </Field>
            <Field label="Target outcome">
              <textarea
                name="goal"
                required
                maxLength={2000}
                placeholder="What should this project accomplish?"
              />
            </Field>
            <Field
              label="Repository / local directory"
              hint="A reference only. Torus does not read or execute files at this path."
            >
              <input
                name="root"
                placeholder="e.g. F:\work\payments"
                maxLength={1000}
              />
            </Field>
            <Field label="Project budget (USD)">
              <input
                name="budget"
                type="number"
                min="0"
                max="100000"
                step="0.01"
                defaultValue="10"
                required
              />
            </Field>
          </>
        )}
        {action === "agent" && (
          <>
            <div className="info-note">
              Create a scoped identity. API-backed agents can use configured
              provider connections and isolated runs. External agent identities
              use the Torus API.
            </div>
            <Field label="Agent name">
              <input
                name="name"
                required
                maxLength={80}
                placeholder="e.g. Implementation agent"
                autoFocus
              />
            </Field>
            <Field label="Provider identity">
              <select name="provider">
                <option value="local">Local / other</option>
                <option value="openai">OpenAI API</option>
                <option value="anthropic">Anthropic API</option>
                <option value="gemini">Gemini API</option>
                <option value="codex">Codex App Server / external MCP</option>
                <option value="claude">
                  Claude Code Agent SDK / external MCP
                </option>
              </select>
            </Field>
            <p className="form-help">
              The token is shown once. Give it only to your authorized agent. It
              cannot approve work or access other projects.
            </p>
          </>
        )}
        {action === "task" && (
          <>
            <Field label="Task title">
              <input
                name="title"
                required
                maxLength={160}
                placeholder="A specific, reviewable outcome"
                autoFocus
              />
            </Field>
            <Field label="Task description">
              <textarea
                name="description"
                maxLength={4000}
                placeholder="Scope, constraints, and useful context"
              />
            </Field>
            <Field
              label="Acceptance criteria"
              hint="One measurable criterion per line. Each needs verified evidence before acceptance."
            >
              <textarea
                name="acceptance"
                required
                placeholder={
                  "Health endpoint returns 200\nUnauthorized requests return 401"
                }
              />
            </Field>
            <Field
              label="Allocated budget (USD)"
              hint={`${money(data?.project.budget_usd || 0)} total project budget; allocations cannot exceed it.`}
            >
              <input
                name="budget"
                type="number"
                min="0"
                max="100000"
                step="0.01"
                defaultValue="1"
                required
              />
            </Field>
            {!!tasks.length && (
              <fieldset>
                <legend>Dependencies</legend>
                {tasks.map((t) => (
                  <label className="check-field" key={t.id}>
                    <input type="checkbox" name="dependencies" value={t.id} />
                    {t.title}
                  </label>
                ))}
              </fieldset>
            )}
            <Field label="Deadline (optional)">
              <input name="deadline" type="datetime-local" />
            </Field>
          </>
        )}
        {action === "evidence" && (
          <>
            {taskSelect}
            <Field label="Acceptance criterion">
              <select name="criterion" required>
                {selectedDraft?.acceptance.map((c, i) => (
                  <option value={i} key={i}>
                    {i + 1}. {c}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Evidence title">
              <input
                name="title"
                maxLength={160}
                required
                placeholder="e.g. Acceptance test output"
              />
            </Field>
            <Field
              label="Evidence content"
              hint="Use explicit test results or observations. Torus hashes this content; it does not execute tests."
            >
              <textarea
                name="content"
                required
                maxLength={50000}
                rows={6}
                placeholder="Paste the relevant test output or artifact content"
              />
            </Field>
            <Field label="Source reference">
              <input
                name="reference"
                maxLength={1000}
                placeholder="e.g. commit SHA, file path, or test report"
              />
            </Field>
          </>
        )}
        {action === "claim" && (
          <>
            <Field label="Proposition">
              <textarea
                name="proposition"
                required
                maxLength={4000}
                placeholder="A precise claim the source evidence supports"
              />
            </Field>
            <Field label="Claim type">
              <select name="kind">
                {[
                  "fact",
                  "requirement",
                  "decision",
                  "assumption",
                  "issue",
                  "lesson",
                ].map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </select>
            </Field>
            <Field
              label="Source artifact"
              hint="The source must be verified before this claim can become trusted memory."
            >
              <select name="artifact" required>
                {data?.artifacts.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.title} · {a.verification}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Supersedes (optional)">
              <select name="supersedes">
                <option value="">New independent claim</option>
                {data?.claims
                  .filter((c) => !c.superseded_by)
                  .map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.proposition}
                    </option>
                  ))}
              </select>
            </Field>
            <Field label="Expiry (optional)">
              <input name="expires" type="datetime-local" />
            </Field>
            <Field
              label="Referenced project files (optional)"
              hint="One relative path per line. Accepted changes to these files invalidate the claim until it is reviewed against new evidence."
            >
              <textarea
                name="fileRefs"
                rows={3}
                placeholder={"backend/main.py\nREADME.md"}
              />
            </Field>
            <fieldset>
              <legend>Agent visibility</legend>
              <small className="form-help">
                Leave unchecked for project scope. Task relevance is always
                enforced.
              </small>
              {agents.map((a) => (
                <label key={a.id} className="check-field">
                  <input type="checkbox" name="agents" value={a.id} />
                  {a.name}
                </label>
              ))}
            </fieldset>
          </>
        )}
        {action === "handoff" && (
          <>
            <div className="info-note">
              Creating a checkpoint pauses this task. Approval validates its
              state, budget, prerequisites, and current verified context before
              assigning the receiving agent.
            </div>
            {taskSelect}
            {agentSelect}
            <Field label="Checkpoint">
              <textarea
                name="checkpoint"
                required
                maxLength={4000}
                placeholder="What is complete? What exact step comes next?"
              />
            </Field>
            <Field label="Unresolved risks">
              <textarea
                name="risks"
                maxLength={2000}
                placeholder="Open questions, failures, or assumptions to validate"
              />
            </Field>
          </>
        )}
        {action === "passport" && (
          <>
            {taskSelect}
            {agentSelect}
            <Field
              label="Context budget (tokens)"
              hint="Uses a conservative UTF-8 byte upper bound. Verified, relevant, authorized claims only."
            >
              <input
                name="tokens"
                type="number"
                required
                min="256"
                max="16000"
                defaultValue="4000"
              />
            </Field>
          </>
        )}
        {action === "spend" && (
          <>
            {taskSelect}
            <Field label="Amount (USD)">
              <input
                name="amount"
                type="number"
                min="0.000001"
                max="100000"
                step="0.000001"
                required
              />
            </Field>
            <Field label="Billing reference">
              <input
                name="reference"
                required
                maxLength={500}
                placeholder="Provider usage report or run ID"
              />
            </Field>
          </>
        )}
        {modalError && (
          <div role="alert" className="alert error">
            {modalError}
          </div>
        )}
        <div className="dialog-actions">
          <button
            type="button"
            className="button secondary"
            onClick={() => close()}
            disabled={busy}
          >
            Cancel
          </button>
          <button
            className="button primary"
            disabled={
              busy ||
              (action !== "project" &&
                action !== "agent" &&
                action !== "task" &&
                !tasks.length)
            }
          >
            {busy ? (
              <LoaderCircle size={16} className="spin" />
            ) : (
              <Check size={16} />
            )}{" "}
            {action === "passport"
              ? "Compile passport"
              : action === "agent"
                ? "Enroll agent"
                : "Save to project"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
