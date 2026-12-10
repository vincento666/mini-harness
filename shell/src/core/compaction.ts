import type { EventRecord } from "./events";

/** `compaction/summary` 的展示投影；非法区间时 `expandable=false`、数值为 null。 */
export interface CompactionSummaryView {
  seq: number;
  start: number | null;
  end: number | null;
  count: number | null;
  tokensBefore: number | null;
  tokensAfter: number | null;
  summary: string | null;
  expandable: boolean;
}

export interface ContextErrorView {
  seq: number;
  code: string;
  detail: string;
}

function intOf(value: unknown): number | null {
  return typeof value === "number" && Number.isInteger(value) ? value : null;
}

function numberOrNull(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function rangeOf(payload: Record<string, unknown>): { start: number; end: number } | null {
  const range = payload.shadowed_range;
  if (typeof range !== "object" || range === null) return null;
  const record = range as Record<string, unknown>;
  const start = intOf(record.start);
  const end = intOf(record.end);
  if (start === null || end === null || start > end) return null;
  return { start, end };
}

/** `shadowed_range` 是 seq 闭区间；条数只数区间内实际存在的 durable 记录。 */
export function compactionSummaries(records: readonly EventRecord[]): CompactionSummaryView[] {
  const views: CompactionSummaryView[] = [];
  for (const record of records) {
    if (record.type !== "compaction/summary") continue;
    const range = rangeOf(record.payload);
    const summary = typeof record.payload.summary === "string" && record.payload.summary !== ""
      ? record.payload.summary
      : null;
    if (range === null) {
      views.push({
        seq: record.seq,
        start: null,
        end: null,
        count: null,
        tokensBefore: numberOrNull(record.payload.tokens_before),
        tokensAfter: numberOrNull(record.payload.tokens_after),
        summary,
        expandable: false,
      });
      continue;
    }
    let count = 0;
    for (const other of records) {
      if (other.seq >= range.start && other.seq <= range.end) count += 1;
    }
    views.push({
      seq: record.seq,
      start: range.start,
      end: range.end,
      count,
      tokensBefore: numberOrNull(record.payload.tokens_before),
      tokensAfter: numberOrNull(record.payload.tokens_after),
      summary,
      expandable: summary !== null,
    });
  }
  return views;
}

/** `error/context` 专用横幅；不再复用通用 error-row。 */
export function contextErrors(records: readonly EventRecord[]): ContextErrorView[] {
  const views: ContextErrorView[] = [];
  for (const record of records) {
    if (record.type !== "error/context") continue;
    views.push({
      seq: record.seq,
      code: typeof record.payload.code === "string" ? record.payload.code : "CONTEXT_WINDOW_EXCEEDED",
      detail: typeof record.payload.detail === "string" ? record.payload.detail : "",
    });
  }
  return views;
}
