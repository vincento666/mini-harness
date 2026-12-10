import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import { compactionSummaries, contextErrors } from "../../src/core/compaction";
import { transcript } from "../../src/core/transcript";

let seq = 0;
function record(type: string, payload: Record<string, unknown> = {}): EventRecord {
  return { schema_version: 2, type, session_id: "s", seq: seq++, ts: "2026-12-10T00:00:00Z", payload };
}

function summary(payload: Record<string, unknown>): EventRecord {
  return record("compaction/summary", payload);
}

describe("compactionSummaries", () => {
  it("合法闭区间：条数只数区间内的 durable 记录，token 前后照 payload", () => {
    const records = [
      record("turn/start"),
      record("user/message", { blocks: [{ type: "text", text: "a" }] }),
      record("model/request", { step_id: "s1" }),
      record("model/response", { step_id: "s1" }),
      summary({ shadowed_range: { start: 1, end: 3 }, tokens_before: 1000, tokens_after: 220, summary: "摘要" }),
    ];
    const [view] = compactionSummaries(records);
    expect(view).toMatchObject({
      start: 1,
      end: 3,
      count: 3,
      tokensBefore: 1000,
      tokensAfter: 220,
      summary: "摘要",
      expandable: true,
    });
  });

  it("非法区间显示「已压缩」且禁止展开", () => {
    const invalid = [
      summary({ shadowed_range: { start: 5, end: 2 }, summary: "x" }),
      summary({ shadowed_range: { start: 1.5, end: 2 }, summary: "x" }),
      summary({ shadowed_range: null, summary: "x" }),
      summary({ shadowed_range: [1, 2], summary: "x" }),
    ];
    for (const view of compactionSummaries(invalid)) {
      expect(view.expandable).toBe(false);
      expect(view.start).toBeNull();
      expect(view.count).toBeNull();
    }
  });
});

describe("compaction 与 context 接入 transcript", () => {
  it("压缩行按 seq 插入、不吞掉上方 transcript、轮末折叠后仍在", () => {
    seq = 0;
    const records = [
      record("turn/start"),
      record("user/message", { blocks: [{ type: "text", text: "第一句" }] }),
      record("model/request", { step_id: "s1" }),
      record("assistant/chunk", { step_id: "s1", delta: { text: "过程" } }),
      record("model/response", { step_id: "s1", blocks: [{ type: "text", text: "回答" }] }),
      summary({ shadowed_range: { start: 1, end: 4 }, tokens_before: 1000, tokens_after: 220, summary: "摘要正文" }),
      record("turn/end", { steps: 1, tool_calls: 0 }),
    ];
    const rows = transcript(records);
    expect(rows.filter((row) => row.kind === "message" && row.text === "第一句")).toHaveLength(1);
    const compaction = rows.find((row) => row.kind === "compaction");
    expect(compaction).toMatchObject({ kind: "compaction", count: 4, expandable: true });
  });

  it("error/context 生成专用行，通用 error 行为 0", () => {
    seq = 0;
    const records = [record("error/context", { code: "CONTEXT_WINDOW_EXCEEDED", detail: "超出 128000" })];
    const rows = transcript(records);
    expect(rows.filter((row) => row.kind === "context-error")).toHaveLength(1);
    expect(rows.filter((row) => row.kind === "error")).toHaveLength(0);
    expect(contextErrors(records)).toEqual([
      { seq: 0, code: "CONTEXT_WINDOW_EXCEEDED", detail: "超出 128000" },
    ]);
  });
});
