export type View =
  | "overview"
  | "tasks"
  | "memory"
  | "handoffs"
  | "activity"
  | "runs"
  | "sources"
  | "control"
  | "settings";
export type CoreAction =
  | "project"
  | "agent"
  | "task"
  | "evidence"
  | "claim"
  | "handoff"
  | "passport"
  | "spend";
export type ControlAction =
  "connection" | "run" | "import" | "settings" | "task-settings" | "coordinate";
export type Action = CoreAction | ControlAction | null;
export type Inspection = { title: string; body: string };
