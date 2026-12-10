import type { EventRecord } from "./events";

/** 分页阈值：durable 业务事件数（`assistant/chunk` 不计）。 */
export const PAGE_LIMIT = 2000;

export interface PagedRecords {
  records: EventRecord[];
  foldedTurns: number;
}

function isBusiness(record: EventRecord): boolean {
  return record.type !== "assistant/chunk";
}

function countBusiness(records: readonly EventRecord[]): number {
  let count = 0;
  for (const record of records) {
    if (isBusiness(record)) count += 1;
  }
  return count;
}

/** 超过阈值时从最早的 `turn/start` 起整轮截头，保留至少最新一轮；不动 seq 与游标。 */
export function pageRecords(
  records: readonly EventRecord[],
  limit: number = PAGE_LIMIT,
): PagedRecords {
  const unchanged: PagedRecords = { records: [...records], foldedTurns: 0 };
  if (countBusiness(records) <= limit) return unchanged;

  const turnStarts: number[] = [];
  records.forEach((record, index) => {
    if (record.type === "turn/start") turnStarts.push(index);
  });
  if (turnStarts.length === 0) return unchanged;

  const first = turnStarts[0] ?? 0;
  const preamble = countBusiness(records.slice(0, first));
  const turnCounts = turnStarts.map((start, index) => {
    const end = turnStarts[index + 1] ?? records.length;
    return countBusiness(records.slice(start, end));
  });

  let kept = preamble + turnCounts.reduce((sum, count) => sum + count, 0);
  let dropped = 0;
  while (kept > limit && turnStarts.length - dropped > 1) {
    kept -= turnCounts[dropped] ?? 0;
    dropped += 1;
  }
  if (dropped === 0) return unchanged;

  return {
    records: [
      ...records.slice(0, first),
      ...records.slice(turnStarts[dropped] ?? records.length),
    ],
    foldedTurns: dropped,
  };
}
