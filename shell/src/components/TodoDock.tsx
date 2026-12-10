import { useMemo, useState } from "react";
import { deriveTodos, todoCounts, todoSummary, type TodoStatus } from "../core/todos";
import { useAppStore } from "../stores/app";

const ICON_LABEL: Record<TodoStatus, string> = {
  pending: "待办",
  in_progress: "进行中",
  completed: "已完成",
};

const ICON_CLASS: Record<TodoStatus, string> = {
  pending: "h-3 w-3 rounded-full border border-neutral-600",
  in_progress: "h-3 w-3 animate-spin rounded-full border border-neutral-300 border-t-transparent",
  completed: "h-3 w-3 rounded-full bg-neutral-400",
};

const TEXT_CLASS: Record<TodoStatus, string> = {
  pending: "text-neutral-300",
  in_progress: "font-medium text-neutral-100",
  completed: "font-normal text-neutral-500",
};

/** composer 上方的计划条：空表整条隐藏，折叠头按状态计数。 */
export default function TodoDock() {
  const records = useAppStore((state) => state.projection.records);
  const todos = useMemo(() => deriveTodos(records), [records]);
  const [expanded, setExpanded] = useState(false);

  if (todos.length === 0) return null;
  const counts = todoCounts(todos);
  const summary = todoSummary(counts);

  return (
    <section
      data-testid="todo-dock"
      className="border-t border-neutral-800 px-3 py-2 text-xs text-neutral-400"
    >
      <button
        type="button"
        data-testid="todo-dock-toggle"
        aria-expanded={expanded}
        onClick={() => setExpanded((value) => !value)}
        className="flex w-full items-center gap-2 text-left hover:text-neutral-200"
      >
        <span aria-hidden="true">{expanded ? "▾" : "▸"}</span>
        <span className="font-medium text-neutral-300">计划</span>
        <span data-testid="todo-dock-summary">{summary}</span>
      </button>
      {expanded ? (
        <ul className="mt-2 space-y-1">
          {todos.map((item) => (
            <li
              key={item.id}
              data-testid="todo-item"
              data-status={item.status}
              className="flex items-start gap-2"
            >
              <span
                role="img"
                aria-label={ICON_LABEL[item.status]}
                className={`mt-0.5 shrink-0 ${ICON_CLASS[item.status]}`}
              />
              <span className={TEXT_CLASS[item.status]}>
                <span className="pr-2 text-neutral-600">{item.id}</span>
                {item.text}
              </span>
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}
