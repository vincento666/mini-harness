import type { EventRecord } from "./events";
import type { ProjectionState } from "./reduce";

/** 画布行：S0 只有轮分隔、消息与错误。来源 seq 在 snapshot 基线里还没有。 */
export type TranscriptRow =
  | { kind: "turn"; turn: number; seq: number }
  | {
      kind: "message";
      role: "user" | "assistant";
      text: string;
      seq: number | null;
      interrupted: boolean;
    }
  | { kind: "error"; code: string; text: string; seq: number };

/** 首屏 snapshot 基线：只用于回放追平前的骨架，追平后原子丢弃。 */
export interface Baseline {
  lastSeq: number;
  rows: TranscriptRow[];
}

export interface CanvasView {
  source: "snapshot" | "projection";
  rows: TranscriptRow[];
  foldedTurns: number;
}

const INJECTED_SOURCES = new Set(["workspace-instructions", "skill-catalog"]);

function textOf(record: EventRecord): string {
  const blocks = record.payload.blocks;
  if (Array.isArray(blocks)) {
    const texts = blocks
      .filter(
        (block): block is { type: "text"; text: string } =>
          typeof block === "object" &&
          block !== null &&
          (block as Record<string, unknown>).type === "text" &&
          typeof (block as Record<string, unknown>).text === "string",
      )
      .map((block) => block.text);
    if (texts.length > 0) return texts.join("\n");
  }
  const content = record.payload.content;
  return typeof content === "string" ? content : "";
}

/**
 * 首屏 snapshot → 画布骨架。只留对话角色，system / tool 不进画布；
 * 追平 `lastSeq` 之前显示它，追平后由 `visibleCanvas` 原子切换到回放投影。
 */
export function snapshotRows(messages: readonly unknown[]): TranscriptRow[] {
  const rows: TranscriptRow[] = [];
  for (const message of messages) {
    if (typeof message !== "object" || message === null) continue;
    const { role, content } = message as Record<string, unknown>;
    if (role !== "user" && role !== "assistant") continue;
    if (typeof content !== "string" || content === "") continue;
    rows.push({ kind: "message", role, text: content, seq: null, interrupted: false });
  }
  return rows;
}

/** 画布的唯一取数口径：回放未追平基线时显示基线，追平后只显示 reducer 投影。 */
export function visibleCanvas(
  projection: ProjectionState,
  baseline: Baseline | null,
): CanvasView {
  if (baseline !== null && projection.lastSeq < baseline.lastSeq) {
    return { source: "snapshot", rows: baseline.rows, foldedTurns: 0 };
  }
  return {
    source: "projection",
    rows: transcript(projection.records),
    foldedTurns: projection.foldedTurns,
  };
}

/** durable 记录 → 画布行。只做展示投影，不移动游标、不写日志。 */
export function transcript(records: readonly EventRecord[]): TranscriptRow[] {
  const rows: TranscriptRow[] = [];
  let turn = 0;

  for (const record of records) {
    switch (record.type) {
      case "turn/start":
        turn += 1;
        rows.push({ kind: "turn", turn, seq: record.seq });
        break;
      case "user/message": {
        const source = record.payload.source;
        if (typeof source === "string" && INJECTED_SOURCES.has(source)) break;
        rows.push({
          kind: "message",
          role: "user",
          text: textOf(record),
          seq: record.seq,
          interrupted: false,
        });
        break;
      }
      case "model/response": {
        if (record.payload.purpose !== undefined) break;
        rows.push({
          kind: "message",
          role: "assistant",
          text: textOf(record),
          seq: record.seq,
          interrupted: record.payload.interrupted === true,
        });
        break;
      }
      default:
        if (record.type.startsWith("error/")) {
          const code =
            typeof record.payload.code === "string" ? record.payload.code : record.type;
          const detail = typeof record.payload.detail === "string" ? record.payload.detail : "";
          rows.push({ kind: "error", code, text: detail, seq: record.seq });
        }
        break;
    }
  }
  return rows;
}
