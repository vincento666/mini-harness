import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import { transcript } from "../../src/core/transcript";

let seq = 0;
function record(
  type: string,
  payload: Record<string, unknown>,
  ts = "2026-12-10T00:00:00Z",
): EventRecord {
  return {
    schema_version: 2,
    type,
    session_id: "s-1",
    seq: seq++,
    ts,
    payload,
  };
}

function chunk(payload: Record<string, unknown>): EventRecord {
  return record("assistant/chunk", payload);
}

describe("stream projection", () => {
  it("按 block_index 累积 stream text 并显示一条流式消息", () => {
    seq = 0;
    const rows = transcript([
      record("turn/start", { turn_id: "t1" }),
      chunk({ type: "block-start", step_id: "t1", block_index: 0, kind: "text" }),
      chunk({ type: "text-delta", step_id: "t1", block_index: 0, text: "你好" }),
      chunk({ type: "text-delta", step_id: "t1", block_index: 0, text: "，世界" }),
    ]);

    expect(rows.filter((row) => row.kind === "message")).toEqual([
      {
        kind: "message",
        role: "assistant",
        text: "你好，世界",
        seq: 2,
        interrupted: false,
        streaming: true,
      },
    ]);
  });

  it("model/response 原子替换流式缓冲，不追加副本", () => {
    seq = 0;
    const rows = transcript([
      record("turn/start", { turn_id: "t1" }),
      chunk({ type: "text-delta", step_id: "t1", block_index: 0, text: "你好，世" }),
      record("model/response", {
        step_id: "t1",
        content: "你好，世界",
        blocks: [{ type: "text", text: "你好，世界" }],
      }),
    ]);

    const messages = rows.filter((row) => row.kind === "message");
    expect(messages).toEqual([
      {
        kind: "message",
        role: "assistant",
        text: "你好，世界",
        seq: 2,
        interrupted: false,
      },
    ]);
  });

  it("定稿后迟到的 chunk 不再进入画布", () => {
    seq = 0;
    const rows = transcript([
      record("turn/start", { turn_id: "t1" }),
      chunk({ type: "text-delta", step_id: "t1", block_index: 0, text: "答案" }),
      record("model/response", {
        step_id: "t1",
        blocks: [{ type: "text", text: "答案" }],
      }),
      chunk({ type: "text-delta", step_id: "t1", block_index: 0, text: "重复" }),
    ]);

    expect(rows.filter((row) => row.kind === "message")).toEqual([
      {
        kind: "message",
        role: "assistant",
        text: "答案",
        seq: 2,
        interrupted: false,
      },
    ]);
  });

  it("思考增量单独投影，定稿后按 blocks 收口", () => {
    seq = 0;
    const rows = transcript([
      record("turn/start", { turn_id: "t1" }),
      chunk({ type: "reasoning-delta", step_id: "t1", block_index: 0, text: "先想" }),
      chunk({ type: "reasoning-delta", step_id: "t1", block_index: 0, text: "再答" }),
      record("model/response", {
        step_id: "t1",
        blocks: [
          { type: "reasoning", text: "先想再答" },
          { type: "text", text: "答案" },
        ],
      }),
    ]);

    expect(rows.filter((row) => row.kind === "reasoning")).toEqual([
      { kind: "reasoning", text: "先想再答", running: false, seq: 3 },
    ]);
  });

  it("只有工具调用、没有正文时移除流式占位", () => {
    seq = 0;
    const rows = transcript([
      record("turn/start", { turn_id: "t1" }),
      chunk({ type: "block-start", step_id: "t1", block_index: 0, kind: "text" }),
      chunk({ type: "text-delta", step_id: "t1", block_index: 0, text: "准备" }),
      record("model/response", {
        step_id: "t1",
        blocks: [{ type: "tool-call", id: "c1", name: "bash", arguments: {} }],
      }),
    ]);

    expect(rows.filter((row) => row.kind === "message")).toEqual([]);
  });

  it("attempt 的部分内容在重试后被移除，不与最终回答重复", () => {
    seq = 0;
    const rows = transcript([
      record("turn/start", { turn_id: "t1" }),
      chunk({ type: "text-delta", step_id: "t1", block_index: 0, text: "半截" }),
      record("model/attempt", {
        step_id: "t1",
        status: "error",
        partial_blocks: [{ type: "text", text: "半截" }],
      }),
      record("model/attempt", { step_id: "t1", status: "started" }),
      record("model/response", {
        step_id: "t1",
        blocks: [{ type: "text", text: "完整回答" }],
      }),
    ]);

    expect(rows.filter((row) => row.kind === "attempt")).toEqual([]);
    expect(rows.filter((row) => row.kind === "message")).toEqual([
      {
        kind: "message",
        role: "assistant",
        text: "完整回答",
        seq: 4,
        interrupted: false,
      },
    ]);
  });

  it("流式思考行在定稿前是 running", () => {
    seq = 0;
    const rows = transcript([
      record("turn/start", { turn_id: "t1" }),
      chunk({ type: "reasoning-delta", step_id: "t1", block_index: 0, text: "第一行\n第二行" }),
    ]);

    expect(rows.filter((row) => row.kind === "reasoning")).toEqual([
      { kind: "reasoning", text: "第一行\n第二行", running: true, seq: 1 },
    ]);
  });

  it("连续重试成功后只留一条静态已重试行", () => {
    seq = 0;
    const rows = transcript([
      record("turn/start", { turn_id: "t1" }),
      record("model/request", { step_id: "t1" }),
      record("model/retry", { step_id: "t1", attempt: 1, status: "started" }),
      record("model/retry", { step_id: "t1", attempt: 2, status: "started" }),
      record("model/response", {
        step_id: "t1",
        blocks: [{ type: "text", text: "好了" }],
      }),
    ]);

    expect(rows.filter((row) => row.kind === "retry")).toEqual([
      { kind: "retry", attempt: 2, state: "retried", seq: 4 },
    ]);
  });

  it("任务摘要在最前，统计整段过程（默认不收起过程行）", () => {
    seq = 0;
    const rows = transcript([
      record("turn/start", { turn_id: "t1" }),
      chunk({ type: "reasoning-delta", step_id: "t1", block_index: 0, text: "想" }),
      record("tool/call", {
        step_id: "t1",
        tool_call_id: "c1",
        name: "write",
        arguments: { path: "a.ts" },
      }),
      record("tool/call", {
        step_id: "t1",
        tool_call_id: "c2",
        name: "write",
        arguments: { path: "a.ts" },
      }),
      record("tool/call", {
        step_id: "t1",
        tool_call_id: "c3",
        name: "read",
        arguments: { path: "b.ts" },
      }),
      record("tool/call", {
        step_id: "t1",
        tool_call_id: "c4",
        name: "bash",
        arguments: { command: "ls" },
      }),
      record("model/response", {
        step_id: "t1",
        blocks: [{ type: "text", text: "完成" }],
      }),
      record("turn/end", { turn_id: "t1", steps: 3, tool_calls: 4 }, "2026-12-10T00:00:07Z"),
    ]);

    expect(rows.filter((row) => row.kind === "reasoning")).toHaveLength(1);
    expect(rows.filter((row) => row.kind === "message")).toHaveLength(1);
    expect(rows[0]).toEqual({
      kind: "task-summary",
      durationS: 7,
      steps: 3,
      toolCalls: 4,
      stats: { editedFiles: 1, readFiles: 1, commands: 1 },
      seq: 7,
      running: false,
      startedAt: null,
    });
    expect(rows.filter((row) => row.kind === "task-summary")).toHaveLength(1);
  });

  it("收起任务头只去掉过程行，消息与回答留着", () => {
    seq = 0;
    const rows = transcript(
      [
        record("turn/start", { turn_id: "t1" }),
        chunk({ type: "reasoning-delta", step_id: "t1", block_index: 0, text: "想" }),
        record("tool/call", { step_id: "t1", tool_call_id: "c1", name: "read", arguments: { path: "a" } }),
        record("model/response", { step_id: "t1", blocks: [{ type: "text", text: "答" }] }),
        record("turn/end", { turn_id: "t1", steps: 1, tool_calls: 1 }),
      ],
      true,
    );

    expect(rows.map((row) => row.kind)).toEqual(["task-summary", "message"]);
    expect(rows[0]).toMatchObject({ kind: "task-summary", running: false, steps: 1, toolCalls: 1 });
  });

  it("收起时已办完的轮收起，进行中的轮保留过程行", () => {
    seq = 0;
    const rows = transcript(
      [
        record("turn/start", { turn_id: "t1" }),
        record("tool/call", { step_id: "s1", tool_call_id: "c1", name: "read", arguments: { path: "a" } }),
        record("model/response", { step_id: "s1", blocks: [{ type: "text", text: "第一轮" }] }),
        record("turn/end", { turn_id: "t1", steps: 1, tool_calls: 1 }),
        record("turn/start", { turn_id: "t2" }),
        record("tool/call", { step_id: "s2", tool_call_id: "c2", name: "bash", arguments: { command: "ls" } }),
      ],
      true,
    );

    expect(rows[0]).toMatchObject({ kind: "task-summary", running: true });
    expect(rows.filter((row) => row.kind === "tool").map((row) => row.kind)).toHaveLength(1);
    expect(rows.filter((row) => row.kind === "turn").map((row) => row.kind)).toHaveLength(1);
    expect(rows.filter((row) => row.kind === "message")).toHaveLength(1);
  });

  it("未收尾的轮把任务头标为进行中并给出起点", () => {
    seq = 0;
    const rows = transcript([
      record("turn/start", { turn_id: "t1" }, "2026-12-10T00:00:05Z"),
      record("model/request", { step_id: "t1" }),
    ]);

    expect(rows[0]).toMatchObject({
      kind: "task-summary",
      running: true,
      durationS: null,
      steps: 1,
      startedAt: "2026-12-10T00:00:05Z",
    });
  });
});
