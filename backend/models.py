"""Validated API contracts. Runtime state transitions live in the service layer."""

from typing import Annotated, Literal
from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

ContentText = Annotated[str, StringConstraints(strip_whitespace=False)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ProjectCreate(Input):
    name: str = Field(min_length=1, max_length=100)
    goal: str = Field(min_length=1, max_length=2000)
    root: str = Field(default="", max_length=1000)
    budget_usd: float = Field(default=10, ge=0, le=100000, allow_inf_nan=False)


class ProjectEdit(ProjectCreate):
    state: Literal["active", "archived"] = "active"


class AgentCreate(Input):
    name: str = Field(min_length=1, max_length=80)
    provider: Literal["codex", "claude", "gemini", "local", "openai", "anthropic"] = "local"


class TaskCreate(Input):
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=4000)
    acceptance: list[str] = Field(min_length=1, max_length=20)
    dependencies: list[str] = Field(default_factory=list, max_length=50)
    budget_usd: float = Field(default=1, ge=0, le=100000, allow_inf_nan=False)
    deadline: datetime | None = None

    @field_validator("deadline")
    @classmethod
    def valid_deadline(cls, value):
        if value is not None and (value.tzinfo is None or value <= datetime.now(timezone.utc)):
            raise ValueError("Deadline must be a future timezone-aware timestamp")
        return value

    @field_validator("acceptance")
    @classmethod
    def valid_criteria(cls, values: list[str]) -> list[str]:
        values = [v.strip() for v in values]
        if any(not v or len(v) > 1000 for v in values) or len(set(values)) != len(values):
            raise ValueError("Acceptance criteria must be unique, nonempty, and at most 1000 characters")
        return values


class LeaseRequest(Input):
    agent_id: str
    minutes: int = Field(default=30, ge=1, le=120)


class Transition(Input):
    state: Literal["paused", "review", "done", "planned", "aborted"]
    note: str = Field(default="", max_length=2000)


class EvidenceCreate(Input):
    title: str = Field(min_length=1, max_length=160)
    content: ContentText = Field(min_length=1, max_length=50000)
    reference: str = Field(default="", max_length=1000)
    acceptance_index: int = Field(ge=0)


class EvidenceReview(Input):
    verdict: Literal["verified", "rejected"]
    note: str = Field(min_length=1, max_length=2000)


class ClaimCreate(Input):
    proposition: str = Field(min_length=1, max_length=4000)
    kind: Literal["requirement", "decision", "fact", "assumption", "issue", "lesson"] = "fact"
    artifact_id: str
    task_id: str
    allowed_agents: list[str] = Field(default_factory=list, max_length=100)
    expires_at: str | None = None
    supersedes: str | None = None
    file_refs: list[str] = Field(default_factory=list, max_length=50)


class ImportRequest(Input):
    paths: list[str] = Field(min_length=1, max_length=200)
    task_id: str | None = None


class ConnectionCreate(Input):
    name: str = Field(min_length=1, max_length=80)
    provider: Literal["openai", "anthropic", "gemini", "codex", "claude"]
    model: str = Field(min_length=1, max_length=120, pattern=r"^[A-Za-z0-9._:/-]+$")
    api_key: str = Field(min_length=16, max_length=1000)
    input_usd_per_million: float = Field(gt=0, le=10000, allow_inf_nan=False)
    output_usd_per_million: float = Field(gt=0, le=100000, allow_inf_nan=False)


class RunCreate(Input):
    task_id: str
    agent_id: str
    connection_id: str
    import_id: str | None = None
    resume_from: str | None = None
    max_cost_usd: float = Field(gt=0, le=10000, allow_inf_nan=False)
    max_turns: int = Field(default=20, ge=1, le=100)
    max_output_tokens: int = Field(default=2048, ge=128, le=16000)
    timeout_minutes: int = Field(default=30, ge=1, le=120)
    image: str = Field(default="torus-runner:local", pattern=r"^[A-Za-z0-9][A-Za-z0-9._/:@-]{0,200}$")
    test_commands: list[list[ContentText]] = Field(default_factory=list, max_length=20)
    scheduled_at: datetime | None = None
    auto_write: bool = False
    native_limit_consent: bool = False

    @field_validator("test_commands")
    @classmethod
    def valid_commands(cls, commands):
        for command in commands:
            if not command or len(command) > 40 or any(not x or len(x) > 2000 or "\x00" in x for x in command):
                raise ValueError("Checks must be nonempty argument arrays, at most 40 arguments")
        return commands

    @field_validator("scheduled_at")
    @classmethod
    def valid_schedule(cls, value):
        if value is not None and value.tzinfo is None:
            raise ValueError("Schedule must include a timezone")
        return value


class ApprovalReview(Input):
    verdict: Literal["approved", "rejected"]
    note: str = Field(min_length=1, max_length=2000)


class ApprovalReconcile(Input):
    decision: Literal["confirm_applied", "confirm_rolled_back", "abandon"]
    note: str = Field(min_length=1, max_length=2000)


class NegotiationCreate(Input):
    task_id: str
    kind: Literal["proposal", "accept", "refuse", "prerequisite", "conflict", "escalation"]
    message: str = Field(min_length=1, max_length=4000)
    related_task_ids: list[str] = Field(default_factory=list, max_length=20)


class NegotiationResolve(Input):
    resolution: str = Field(min_length=1, max_length=4000)


class TaskEdit(Input):
    deadline: datetime | None = None
    role: str = Field(default="executor", min_length=1, max_length=60)
    note: str = Field(default="", max_length=2000)

    @field_validator("deadline")
    @classmethod
    def valid_deadline(cls, value):
        return TaskCreate.valid_deadline(value)


class RotateToken(Input):
    confirmation: Literal["rotate"]


Capability = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{0,39}$")]


class AgentProfile(Input):
    capabilities: list[Capability] = Field(default_factory=list, max_length=30)
    max_complexity: Literal["low", "medium", "high"] = "high"
    max_parallel_tasks: int = Field(default=2, ge=1, le=10)
    enabled: bool = True

    @field_validator("capabilities")
    @classmethod
    def unique_capabilities(cls, values):
        if len(values) != len(set(values)):
            raise ValueError("Capabilities must be unique")
        return values


class TaskPolicy(Input):
    required_capabilities: list[Capability] = Field(default_factory=list, max_length=30)
    complexity: Literal["low", "medium", "high"] = "medium"
    preference: Literal["balanced", "quality", "speed", "cost"] = "balanced"
    review_quorum: int = Field(default=0, ge=0, le=5)
    distinct_review_providers: bool = False

    @field_validator("required_capabilities")
    @classmethod
    def unique_capabilities(cls, values):
        return AgentProfile.unique_capabilities(values)


class RoutingRequest(Input):
    estimated_input_tokens: int = Field(default=16000, ge=1, le=1000000)
    estimated_output_tokens: int = Field(default=2048, ge=1, le=16000)


class ReviewCreate(Input):
    reviewer_ids: list[str] = Field(min_length=1, max_length=5)
    instructions: str = Field(default="", max_length=2000)

    @field_validator("reviewer_ids")
    @classmethod
    def unique_reviewers(cls, values):
        if len(values) != len(set(values)):
            raise ValueError("Reviewers must be distinct identities")
        return values


class ReviewVote(Input):
    packet_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    verdict: Literal["approve", "request_changes", "abstain"]
    note: str = Field(min_length=1, max_length=4000)


class ClaimReview(Input):
    verdict: Literal["verified", "rejected"]
    note: str = Field(min_length=1, max_length=2000)


class PassportRequest(Input):
    agent_id: str
    task_id: str
    token_budget: int = Field(default=2000, ge=256, le=16000)


class HandoffCreate(Input):
    target_agent_id: str
    checkpoint: str = Field(min_length=1, max_length=4000)
    risks: str = Field(default="", max_length=2000)


class SpendCreate(Input):
    amount_usd: float = Field(gt=0, le=100000, allow_inf_nan=False)
    reference: str = Field(min_length=1, max_length=500)


class PlanTask(TaskCreate):
    key: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,39}$")
    depends_on: list[str] = Field(default_factory=list, max_length=20)
    role: str = Field(default="executor", min_length=1, max_length=60)
    orchestration: TaskPolicy = Field(default_factory=TaskPolicy)


class PlanCreate(Input):
    name: str = Field(min_length=1, max_length=100)
    objective: str = Field(min_length=1, max_length=4000)
    tasks: list[PlanTask] = Field(min_length=1, max_length=20)


class DispatchCreate(Input):
    name: str = Field(min_length=1, max_length=100)
    runs: list[RunCreate] = Field(min_length=1, max_length=20)

    @field_validator("runs")
    @classmethod
    def unique_tasks(cls, values):
        if len({run.task_id for run in values}) != len(values):
            raise ValueError("A dispatch can contain only one run per task")
        return values
