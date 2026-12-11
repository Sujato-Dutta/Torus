import { type Task } from "./api";
import { Status } from "./components";

export default function DependencyMap({
  tasks,
  select,
}: {
  tasks: Task[];
  select: (task: Task) => void;
}) {
  const depths = new Map<string, number>();
  const depth = (task: Task, seen = new Set<string>()): number => {
    if (depths.has(task.id)) return depths.get(task.id)!;
    if (seen.has(task.id)) return 0;
    const next = new Set([...seen, task.id]);
    const level = task.dependencies.reduce((maximum, id) => {
      const parent = tasks.find((t) => t.id === id);
      return Math.max(maximum, parent ? depth(parent, next) + 1 : 0);
    }, 0);
    depths.set(task.id, level);
    return level;
  };
  const lanes = new Map<number, number>();
  const coordinates = new Map(
    tasks.map((task) => {
      const level = depth(task);
      const lane = lanes.get(level) || 0;
      lanes.set(level, lane + 1);
      return [task.id, { x: 24 + level * 270, y: 28 + lane * 120 }];
    }),
  );
  const width = Math.max(
    660,
    ...[...coordinates.values()].map((point) => point.x + 250),
  );
  const height = Math.max(
    260,
    ...[...coordinates.values()].map((point) => point.y + 110),
  );
  return (
    <div className="dependency-map">
      <div className="dependency-canvas" style={{ width, height }}>
        <svg width={width} height={height} aria-hidden="true">
          <defs>
            <marker
              id="dependency-arrow"
              viewBox="0 0 10 10"
              refX="9"
              refY="5"
              markerWidth="5"
              markerHeight="5"
              orient="auto"
            >
              <path d="M 0 0 L 10 5 L 0 10 z" fill="#9bad8b" />
            </marker>
          </defs>
          {tasks.flatMap((task) =>
            task.dependencies.map((id) => {
              const a = coordinates.get(id);
              const b = coordinates.get(task.id);
              if (!a || !b) return null;
              return (
                <path
                  key={`${id}-${task.id}`}
                  d={`M ${a.x + 214} ${a.y + 37} C ${a.x + 242} ${a.y + 37}, ${b.x - 28} ${b.y + 37}, ${b.x} ${b.y + 37}`}
                  fill="none"
                  stroke="#b5c4a7"
                  strokeWidth="1.3"
                  markerEnd="url(#dependency-arrow)"
                />
              );
            }),
          )}
        </svg>
        {tasks.map((task) => {
          const point = coordinates.get(task.id)!;
          return (
            <button
              key={task.id}
              className="dependency-node"
              style={{ left: point.x, top: point.y }}
              onClick={() => select(task)}
            >
              <strong>{task.title}</strong>
              <Status value={task.state} />
              <small>
                {task.dependencies.length
                  ? `${task.dependencies.length} prerequisite(s)`
                  : "Starting task"}
              </small>
            </button>
          );
        })}
      </div>
    </div>
  );
}
