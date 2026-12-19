import type { EventRecord, Frame } from "./events";
import { pageRecords } from "./paging";

/** 唯一投影状态：durable 记录按 seq 递增，游标是无游标初值 -1。 */
export interface ProjectionState {
  lastSeq: number;
  records: EventRecord[];
  foldedTurns: number;
}

export const initialProjection: ProjectionState = { lastSeq: -1, records: [], foldedTurns: 0 };

/** 唯一投影入口：按 `seq` 去重，`seq <= lastSeq` 的帧丢弃；ephemeral 不移动游标。 */
export function reduce(state: ProjectionState, frame: Frame): ProjectionState {
  if (frame.kind !== "durable" || frame.seq <= state.lastSeq) return state;
  const records = [...state.records, frame.record];
  if (frame.record.type === "assistant/chunk") {
    return { lastSeq: frame.seq, records, foldedTurns: state.foldedTurns };
  }
  const paged = pageRecords(records);
  return { lastSeq: frame.seq, records: paged.records, foldedTurns: paged.foldedTurns };
}

/**
 * 一批帧的投影：一串流式 chunk 到达时不逐帧复制数组、不逐帧分页。
 * 语义与逐帧 `reduce` 相同（去重、游标只增、分页是记录的纯函数），只是为了
 * 把「每来一条 chunk 就整棵树重算」压成一次（UAT-Bug9）。
 */
export function reduceMany(state: ProjectionState, frames: readonly Frame[]): ProjectionState {
  let lastSeq = state.lastSeq;
  const accepted: EventRecord[] = [];
  for (const frame of frames) {
    if (frame.kind !== "durable" || frame.seq <= lastSeq) continue;
    lastSeq = frame.seq;
    accepted.push(frame.record);
  }
  if (accepted.length === 0) return state;
  const paged = pageRecords([...state.records, ...accepted]);
  return { lastSeq, records: paged.records, foldedTurns: paged.foldedTurns };
}
