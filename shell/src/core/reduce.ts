import type { EventRecord, Frame } from "./events";

/** 唯一投影状态：durable 记录按 seq 递增，游标是无游标初值 -1。 */
export interface ProjectionState {
  lastSeq: number;
  records: EventRecord[];
}

export const initialProjection: ProjectionState = { lastSeq: -1, records: [] };

/** 唯一投影入口：按 `seq` 去重，`seq <= lastSeq` 的帧丢弃；ephemeral 不移动游标。 */
export function reduce(state: ProjectionState, frame: Frame): ProjectionState {
  if (frame.kind !== "durable" || frame.seq <= state.lastSeq) return state;
  return { lastSeq: frame.seq, records: [...state.records, frame.record] };
}
