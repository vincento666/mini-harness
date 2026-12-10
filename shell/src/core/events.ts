/** 帧与快照的已冻结形状（host-protocol / host-stream-sync）。核心层只读，不扩展。 */

export interface EventRecord {
  schema_version: number;
  type: string;
  session_id: string;
  seq: number;
  ts: string;
  payload: Record<string, unknown>;
}

/** durable 帧：SSE 带 `id`，`data` 是整条事件的 JSON。 */
export interface DurableFrame {
  kind: "durable";
  type: string;
  seq: number;
  record: EventRecord;
}

/** ephemeral 帧：无 `id`，不落日志（snapshot / stream/end / delta）。 */
export interface EphemeralFrame {
  kind: "ephemeral";
  type: string;
  data: unknown;
}

export type Frame = DurableFrame | EphemeralFrame;

export interface Snapshot {
  session_id: string;
  status: string;
  last_seq: number;
  messages: unknown[];
}

export function isEventRecord(value: unknown): value is EventRecord {
  if (typeof value !== "object" || value === null) return false;
  const record = value as Record<string, unknown>;
  return (
    typeof record.schema_version === "number" &&
    typeof record.type === "string" &&
    typeof record.session_id === "string" &&
    typeof record.seq === "number" &&
    typeof record.ts === "string" &&
    typeof record.payload === "object" &&
    record.payload !== null
  );
}

export function isSnapshot(value: unknown): value is Snapshot {
  if (typeof value !== "object" || value === null) return false;
  const snapshot = value as Record<string, unknown>;
  return (
    typeof snapshot.session_id === "string" &&
    typeof snapshot.status === "string" &&
    typeof snapshot.last_seq === "number" &&
    Array.isArray(snapshot.messages)
  );
}
