import type { EventRecord } from "./events";

/** 与内核 `MemoryState` 可见口径一致：每 scope 取最新 `memory/loaded`。 */
export interface MemoryScopeView {
  scope: string;
  path: string | null;
  kind: string | null;
  /** 索引模式下 `content` 里去重后的 `topics/<slug>.md`；非索引恒为空。 */
  topics: string[];
  truncated: boolean;
}

const TOPIC_LINK = /\(topics\/[^)\s]+\.md\)/g;

function topicsOf(content: unknown): string[] {
  if (typeof content !== "string") return [];
  const matches = content.match(TOPIC_LINK) ?? [];
  const seen = new Set<string>();
  for (const match of matches) {
    seen.add(match.slice(1, -1));
  }
  return [...seen];
}

function textOf(value: unknown): string | null {
  return typeof value === "string" && value !== "" ? value : null;
}

/**
 * durable `memory/loaded` → 每 scope 最新值。`removed: true` 删除该 scope；
 * 压缩后内核重发的记录按后写替换，不累加。
 */
export function memoryInjections(records: readonly EventRecord[]): MemoryScopeView[] {
  const order: string[] = [];
  const byScope = new Map<string, MemoryScopeView>();
  for (const record of records) {
    if (record.type !== "memory/loaded") continue;
    const scope = record.payload.scope;
    if (typeof scope !== "string" || scope === "") continue;
    if (record.payload.removed === true) {
      byScope.delete(scope);
      continue;
    }
    if (!byScope.has(scope)) order.push(scope);
    byScope.set(scope, {
      scope,
      path: textOf(record.payload.path),
      kind: textOf(record.payload.kind),
      topics: record.payload.kind === "index" ? topicsOf(record.payload.content) : [],
      truncated: record.payload.truncated === true,
    });
  }
  return order.filter((scope) => byScope.has(scope)).map((scope) => byScope.get(scope) as MemoryScopeView);
}
