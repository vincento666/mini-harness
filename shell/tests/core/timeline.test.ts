import { describe, expect, it } from "vitest";
import { deriveTimeline } from "../../src/core/timeline";
import type { TranscriptRow } from "../../src/core/transcript";

function user(text: string, seq: number, ts = "2026-12-10T00:00:00Z"): TranscriptRow {
  return { kind: "message", role: "user", text, seq, interrupted: false, ts };
}

function assistant(text: string, seq: number, ts = "2026-12-10T00:00:01Z"): TranscriptRow {
  return { kind: "message", role: "assistant", text, seq, interrupted: false, ts };
}

describe("deriveTimeline", () => {
  it("一条用户消息一个刻度，回答取该段的最后一条助手消息", () => {
    const rows = [
      user("帮我读一下\n笔记", 3),
      assistant("中间稿", 4),
      assistant("读完了", 9),
      user("再写摘要", 20),
    ];
    expect(deriveTimeline(rows)).toEqual([
      { seq: 3, ts: "2026-12-10T00:00:00Z", user: "帮我读一下 笔记", answer: "读完了" },
      { seq: 20, ts: "2026-12-10T00:00:00Z", user: "再写摘要", answer: null },
    ]);
  });

  it("没有用户消息在前时，助手消息不建刻度", () => {
    expect(deriveTimeline([assistant("开场白", 1)])).toEqual([]);
  });

  it("没有 seq 的基线行不进刻度（定位不到真实行）", () => {
    const rows: TranscriptRow[] = [
      { kind: "message", role: "user", text: "基线", seq: null, interrupted: false, ts: null },
    ];
    expect(deriveTimeline(rows)).toEqual([]);
  });

  it("摘要压平换行并按上限截断：用户 30 字、回答 50 字", () => {
    const arrows = "→".repeat(40);
    const [tick] = deriveTimeline([user(arrows, 1), assistant("答".repeat(60), 2)]);
    expect(tick?.user).toBe(`${"→".repeat(30)}…`);
    expect(tick?.answer).toBe(`${"答".repeat(50)}…`);
  });
});
