import type { EventRecord } from "./events";

/** 计划条单项：durable `todo/updated` 的 `items` 原样投影。 */
export type TodoStatus = "pending" | "in_progress" | "completed";

export interface TodoItem {
  id: string;
  text: string;
  status: TodoStatus;
}

function parseItems(value: unknown): TodoItem[] {
  if (!Array.isArray(value)) return [];
  const items: TodoItem[] = [];
  for (const raw of value) {
    if (typeof raw !== "object" || raw === null) continue;
    const record = raw as Record<string, unknown>;
    const id = typeof record.id === "string" ? record.id : null;
    const text = typeof record.text === "string" ? record.text : null;
    if (id === null || text === null) continue;
    const status =
      record.status === "in_progress" || record.status === "completed"
        ? record.status
        : "pending";
    items.push({ id, text, status });
  }
  return items;
}

/**
 * Todo 的唯一真源：durable `todo/updated` 整表替换，`turn/start` 清空。
 * `session/projection` 是 ephemeral，不会进入 records，因此不参与竞争。
 */
export function deriveTodos(records: readonly EventRecord[]): TodoItem[] {
  let todos: TodoItem[] = [];
  for (const record of records) {
    if (record.type === "turn/start") {
      todos = [];
    } else if (record.type === "todo/updated") {
      todos = parseItems(record.payload.items);
    }
  }
  return todos;
}

export interface TodoCounts {
  pending: number;
  inProgress: number;
  completed: number;
}

export function todoCounts(items: readonly TodoItem[]): TodoCounts {
  const counts: TodoCounts = { pending: 0, inProgress: 0, completed: 0 };
  for (const item of items) {
    if (item.status === "completed") counts.completed += 1;
    else if (item.status === "in_progress") counts.inProgress += 1;
    else counts.pending += 1;
  }
  return counts;
}

/** 折叠头文案：计数为 0 的段省略；空表返回空串。 */
export function todoSummary(counts: TodoCounts): string {
  const parts: string[] = [];
  if (counts.completed > 0) parts.push(`${counts.completed} 完成`);
  if (counts.inProgress > 0) parts.push(`${counts.inProgress} 进行中`);
  if (counts.pending > 0) parts.push(`${counts.pending} 待办`);
  return parts.join(" · ");
}
