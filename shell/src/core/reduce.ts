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
