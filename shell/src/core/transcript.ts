import type { EventRecord } from "./events";

/** 画布行：S0 只有轮分隔与消息。每条都带来源 seq，可跳回事件时间线。 */
export type TranscriptRow =
  | { kind: "turn"; turn: number; seq: number }
  | {
      kind: "message";
      role: "user" | "assistant";
      text: string;
      seq: number;
      interrupted: boolean;
    };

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
        break;
    }
  }
  return rows;
}
