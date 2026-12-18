import type { TranscriptRow } from "./transcript";

/** 时间轴刻度：一次交互 = 一条用户消息 + 它之后、下一条用户消息之前的最后一条回答。 */
export interface TimelineTick {
  /** 用户消息的 seq：点击刻度按它定位画布行。 */
  seq: number;
  ts: string | null;
  /** 用户消息摘要（正常字重）。 */
  user: string;
  /** agent 最终回答摘要（弱化）；该段还没有回答时为 null。 */
  answer: string | null;
}

const USER_LIMIT = 30;
const ANSWER_LIMIT = 50;

function squash(text: string): string {
  return text.replace(/\s+/g, " ").trim();
}

function clip(text: string, limit: number): string {
  const flat = squash(text);
  return flat.length > limit ? `${flat.slice(0, limit)}…` : flat;
}

/**
 * 从画布行派生时间轴刻度。只认用户消息作段起点；助手消息一直覆写当前段的
 * 回答，所以拿到的总是这一段的最终回答。没有 seq 的基线行不参与（定位不到）。
 */
export function deriveTimeline(rows: readonly TranscriptRow[]): TimelineTick[] {
  const ticks: TimelineTick[] = [];
  for (const row of rows) {
    if (row.kind !== "message" || row.seq === null) continue;
    if (row.role === "user") {
      ticks.push({
        seq: row.seq,
        ts: row.ts ?? null,
        user: clip(row.text, USER_LIMIT),
        answer: null,
      });
      continue;
    }
    const last = ticks.at(-1);
    if (last === undefined) continue;
    last.answer = clip(row.text, ANSWER_LIMIT);
  }
  return ticks;
}
