export type Project = {
  id: string;
  name: string;
  goal: string;
  root: string;
  budget_usd: number;
  created_at: string;
  state?: "active" | "archived";
};
export type Agent = {
  id: string;
  name: string;
  provider: string;
  revoked?: boolean;
  execution_available: boolean;
  profile?: AgentProfile;
};
export type Task = {
  id: string;
  title: string;
  description: string;
  acceptance: string[];
  dependencies: string[];
  state: string;
  agent_id: string | null;
  lease_until: string | null;
  budget_usd: number;
  spent_usd: number;
  created_at: string;
  deadline?: string | null;
  role?: string;
  acceptance_revision?: number;
  orchestration?: TaskPolicy;
  plan_id?: string;
  plan_key?: string;
};
export type AgentProfile = {
  capabilities: string[];
  max_complexity: "low" | "medium" | "high";
  max_parallel_tasks: number;
  enabled: boolean;
};
export type TaskPolicy = {
  required_capabilities: string[];
  complexity: "low" | "medium" | "high";
  preference: "balanced" | "quality" | "speed" | "cost";
  review_quorum: number;
  distinct_review_providers: boolean;
};
export type RoutingCandidate = {
  agent_id: string;
  agent_name: string;
  connection_id: string | null;
  model: string | null;
  provider: string;
  eligible: boolean;
  reasons: string[];
  estimated_call_usd: number | null;
  score: number | null;
  observations: {
    samples: number;
    accepted: number;
    rejected: number;
    quality_score: number;
    mean_run_seconds: number | null;
  } | null;
};
export type RoutingResult = {
  candidates: RoutingCandidate[];
  recommended: RoutingCandidate | null;
  notice: string;
  policy: TaskPolicy;
  budget_remaining_usd: number;
};
export type IndependentReview = {
  id: string;
  task_id: string;
  acceptance_revision: number;
  reviewer_ids: string[];
  instructions: string;
  quorum: number;
  distinct_providers: boolean;
  packet_hash: string;
  created_at: string;
  votes: { agent_id: string; verdict: string; note: string }[];
  status: {
    state: string;
    approvals: number;
    responses?: number;
    requested?: number;
  };
};
export type Artifact = {
  id: string;
  title: string;
  task_id: string;
  content: string;
  reference: string;
  content_hash: string;
  acceptance_index: number;
  verification: string;
  acceptance_revision?: number;
};
export type Claim = {
  id: string;
  proposition: string;
  kind: string;
  artifact_id: string;
  task_id: string;
  verification: string;
  allowed_agents: string[];
  expires_at: string | null;
  superseded_by: string | null;
  stale?: boolean;
  stale_reason?: string;
  file_refs?: string[];
};
export type Passport = {
  hash: string;
  claims: { id: string; proposition: string }[];
  omitted_claims: number;
  token_budget: number;
  [key: string]: unknown;
};
export type Handoff = {
  id: string;
  task_id: string;
  source_agent_id: string;
  target_agent_id: string;
  checkpoint: string;
  risks: string;
  state: string;
  created_at: string;
  passport: Passport;
};
export type Event = {
  sequence: number;
  id: string;
  actor: string;
  type: string;
  time: string;
  hash: string;
  payload: Record<string, unknown>;
};
export type Connection = {
  id: string;
  name: string;
  provider: string;
  model: string;
  revoked: boolean;
  input_usd_per_million: number;
  output_usd_per_million: number;
};
export type NativeStatus = {
  provider: string;
  available: boolean;
  installed?: boolean;
  integration: string;
  authentication: string;
  setup: string;
};
export type Run = {
  id: string;
  task_id: string;
  agent_id: string;
  connection_id: string;
  provider: string;
  model: string;
  state: string;
  created_at: string;
  spent_usd: number;
  max_cost_usd: number;
  turns: number;
  max_turns: number;
  summary: string;
  blocked_reason: string;
  billing_uncertain?: boolean;
  applied_at?: string;
  checks: {
    index: number;
    artifact_id: string;
    exit_code: number | null;
    passed: boolean;
  }[];
  input_tokens: number;
  output_tokens: number;
  scheduled_at?: string;
  test_commands: string[][];
  image: string;
};
export type Approval = {
  id: string;
  kind: string;
  state: string;
  run_id: string | null;
  created_at: string;
  expires_at: string;
  payload: Record<string, unknown>;
  note?: string;
};
export type ImportSnapshot = {
  id: string;
  files: Record<string, string>;
  hashes: Record<string, string>;
  task_id: string;
  root: string;
  created_at: string;
};
export type Negotiation = {
  id: string;
  task_id: string;
  kind: string;
  message: string;
  actor: string;
  state: string;
  created_at: string;
  resolution?: string;
  related_task_ids: string[];
};
export type ChangePreview = {
  run_id: string;
  hash: string;
  conflicts: number;
  applied: boolean;
  files: {
    path: string;
    before_hash: string | null;
    after_hash: string | null;
    conflict: boolean;
    patch: string;
  }[];
  overlapping_runs: { run_id: string; paths: string[] }[];
};
export type ApiCall = <T>(path: string, body?: unknown) => Promise<T>;
export type PlanNode = {
  key: string;
  title: string;
  description: string;
  acceptance: string[];
  budget_usd: number;
  depends_on: string[];
  dependencies: string[];
};
export type ObjectivePlan = {
  id: string;
  definition: { name: string; objective: string; tasks: PlanNode[] };
  order: string[];
  state: string;
  approval_state: string;
  task_ids: Record<string, string>;
  budget_usd: number;
  created_at: string;
  progress: {
    accepted: number;
    total: number;
    aborted: number;
    complete: boolean;
  };
};
export type Dispatch = {
  id: string;
  name: string;
  state: string;
  approval_state: string;
  phase: string;
  run_ids: string[];
  max_cost_usd: number;
  progress: {
    accepted: number;
    total: number;
    spent_usd: number;
    active: number;
    needs_attention: number;
  };
};
export type Snapshot = {
  project: Project;
  agents: Agent[];
  tasks: Task[];
  artifacts: Artifact[];
  claims: Claim[];
  handoffs: Handoff[];
  events: Event[];
  audit_valid: boolean;
  imports: ImportSnapshot[];
  runs: Run[];
  approvals: Approval[];
  negotiations: Negotiation[];
};

export async function request<T>(
  path: string,
  token: string,
  body?: unknown,
): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      ...(body === undefined ? {} : { "Content-Type": "application/json" }),
    },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    const detail =
      typeof data.detail === "string"
        ? data.detail
        : Array.isArray(data.detail)
          ? data.detail.map((e: { msg: string }) => e.msg).join("; ")
          : `Request failed (${response.status})`;
    throw new Error(detail);
  }
  return response.json() as Promise<T>;
}

export function download(name: string, data: unknown) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
  );
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  URL.revokeObjectURL(url);
}
