import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import { transcript } from "../../src/core/transcript";

let seq = 0;
function record(type: string, payload: Record<string, unknown>): EventRecord {
  return {
    schema_version: 2,
    type,
    session_id: "s-1",
    seq: seq++,
    ts: "2026-12-10T00:00:00Z",
    payload,
  };
}

describe("transcript", () => {
  it("把一轮的用户消息与助手回复投影成画布行", () => {
    seq = 0;
    const rows = transcript([
      record("turn/start", { turn_id: "t1" }),
      record("user/message", { content: "你好", source: { kind: "user" } }),
      record("model/response", { content: "在", blocks: [{ type: "text", text: "在" }] }),
      record("turn/end", { turn_id: "t1" }),
    ]);

    expect(rows).toEqual([
      { kind: "turn", turn: 1, seq: 0 },
      { kind: "message", role: "user", text: "你好", seq: 1, interrupted: false },
      { kind: "message", role: "assistant", text: "在", seq: 2, interrupted: false },
    ]);
  });

  it("过滤 workspace-instructions / skill-catalog 注入消息", () => {
    seq = 0;
    const rows = transcript([
      record("turn/start", { turn_id: "t1" }),
      record("user/message", { content: "契约", source: "workspace-instructions" }),
      record("user/message", { content: "目录", source: "skill-catalog" }),
      record("user/message", { content: "真人", source: { kind: "user" } }),
    ]);

    expect(rows.filter((row) => row.kind === "message")).toEqual([
      { kind: "message", role: "user", text: "真人", seq: 3, interrupted: false },
    ]);
  });

  it("过滤带 purpose 的 model/response", () => {
    seq = 0;
    const rows = transcript([
      record("turn/start", { turn_id: "t1" }),
      record("model/response", { content: "摘要", purpose: "compaction" }),
      record("model/response", { content: "回答", blocks: [{ type: "text", text: "回答" }] }),
    ]);

    expect(rows.filter((row) => row.kind === "message").map((row) => row.text)).toEqual([
      "回答",
    ]);
  });

  it("interrupted 回复带标记，轮序号按 turn/start 依次递增", () => {
    seq = 0;
    const rows = transcript([
      record("turn/start", { turn_id: "t1" }),
      record("user/message", { content: "a" }),
      record("model/response", { content: "半截", interrupted: true }),
      record("turn/end", { turn_id: "t1" }),
      record("turn/start", { turn_id: "t2" }),
      record("user/message", { content: "b" }),
    ]);

    expect(rows[2]).toEqual({
      kind: "message",
      role: "assistant",
      text: "半截",
      seq: 2,
      interrupted: true,
    });
    expect(rows.filter((row) => row.kind === "turn")).toEqual([
      { kind: "turn", turn: 1, seq: 0 },
      { kind: "turn", turn: 2, seq: 4 },
    ]);
  });

  it("assistant 文本按 blocks 顺序拼接，无文本块时回落到 content", () => {
    seq = 0;
    const rows = transcript([
      record("model/response", {
        content: "整体",
        blocks: [
          { type: "reasoning", text: "想" },
          { type: "text", text: "第一段" },
          { type: "tool-call", id: "c1", name: "bash", arguments: {} },
          { type: "text", text: "第二段" },
        ],
      }),
      record("model/response", { content: "只有正文", blocks: [] }),
    ]);

    expect(rows.map((row) => (row.kind === "message" ? row.text : null))).toEqual([
      "第一段\n第二段",
      "只有正文",
    ]);
  });
});
