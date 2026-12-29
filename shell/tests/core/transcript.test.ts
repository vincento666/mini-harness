import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import { initialProjection, reduce } from "../../src/core/reduce";
import {
  snapshotRows,
  transcript,
  visibleCanvas,
  type Baseline,
} from "../../src/core/transcript";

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
      {
        kind: "turn-group",
        turn: 1,
        seq: 0,
        running: false,
        startedAt: "2026-12-10T00:00:00Z",
        endedAt: "2026-12-10T00:00:00Z",
        steps: 0,
        toolCalls: 0,
        counts: {},
        stats: { editedPaths: [], readFiles: 0, commands: 0 },
        liveCategory: null,
        blocked: false,
        stopReason: null,
      },
      { kind: "message", role: "user", text: "你好", seq: 1, interrupted: false, ts: "2026-12-10T00:00:00Z" },
      { kind: "message", role: "assistant", text: "在", seq: 2, interrupted: false, ts: "2026-12-10T00:00:00Z" },
    ]);
  });

  it("用户消息带落盘时间，快照行没有时间", () => {
    seq = 0;
    const rows = transcript([
      record("turn/start", { turn_id: "t1" }),
      record("user/message", { content: "你好", source: { kind: "user" } }),
    ]);
    const user = rows.find((row) => row.kind === "message");
    expect(user?.kind === "message" ? user.ts : null).toBe("2026-12-10T00:00:00Z");
    expect(snapshotRows([{ role: "user", content: "嗨" }])[0]).toMatchObject({ ts: null });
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
      { kind: "message", role: "user", text: "真人", seq: 3, interrupted: false, ts: "2026-12-10T00:00:00Z" },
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

    expect(rows.find((row) => row.kind === "message" && row.role === "assistant")).toEqual({
      kind: "message",
      role: "assistant",
      text: "半截",
      seq: 2,
      interrupted: true,
      ts: "2026-12-10T00:00:00Z",
    });
    expect(rows.filter((row) => row.kind === "turn-group")).toEqual([
      expect.objectContaining({ turn: 1, seq: 0, running: false }),
      expect.objectContaining({ turn: 2, seq: 4, running: true, endedAt: null }),
    ]);
  });

  it("按轮累加分类计数、统计与在跑工具分类", () => {
    seq = 0;
    const records = [
      record("turn/start", { turn_id: "t1" }),
      record("model/request", { step_id: "s1" }),
      record("tool/call", { step_id: "s1", tool_call_id: "c1", name: "write", arguments: { path: "a.ts" } }),
      record("tool/call", { step_id: "s1", tool_call_id: "c2", name: "write", arguments: { path: "a.ts" } }),
      record("tool/call", { step_id: "s1", tool_call_id: "c3", name: "read", arguments: { path: "b.ts" } }),
      record("tool/call", { step_id: "s1", tool_call_id: "c4", name: "bash", arguments: { command: "ls" } }),
    ];
    const running = transcript(records).find((row) => row.kind === "turn-group");

    expect(running).toMatchObject({
      kind: "turn-group",
      running: true,
      steps: 1,
      toolCalls: 4,
      counts: { write: 2, read: 1, commands: 1 },
      stats: { editedPaths: ["a.ts"], readFiles: 1, commands: 1 },
      liveCategory: "commands",
    });

    const settled = transcript([
      ...records,
      record("tool/result", { step_id: "s1", tool_call_id: "c4", outcome: "OK", content: "a.ts" }),
      record("turn/end", { turn_id: "t1", steps: 3, tool_calls: 9 }),
    ]).find((row) => row.kind === "turn-group");

    expect(settled).toMatchObject({
      kind: "turn-group",
      running: false,
      steps: 3,
      toolCalls: 9,
      liveCategory: null,
      endedAt: "2026-12-10T00:00:00Z",
    });
  });

  it("step/start 投影成步骤行：轮内编号、工具计数、正文标记与收尾", () => {
    seq = 0;
    const live = transcript([
      record("turn/start", { turn_id: "t1" }),
      record("step/start", { step_id: "s1" }),
      record("tool/call", { step_id: "s1", tool_call_id: "c1", name: "read", arguments: { path: "a.ts" } }),
      record("step/end", { step_id: "s1", stop_reason: "TOOL_CALLS" }),
      record("step/start", { step_id: "s2" }),
      record("model/response", { step_id: "s2", blocks: [{ type: "text", text: "好了" }] }),
      record("step/end", { step_id: "s2", stop_reason: "MODEL_COMPLETED" }),
      record("step/start", { step_id: "s3" }),
      record("tool/call", { step_id: "s3", tool_call_id: "c2", name: "bash", arguments: { command: "ls" } }),
    ]);
    const steps = live.filter((row) => row.kind === "step-group");

    expect(steps).toMatchObject([
      { kind: "step-group", step: 1, turn: 1, running: false, toolCalls: 1, hasText: false },
      { kind: "step-group", step: 2, turn: 1, running: false, toolCalls: 0, hasText: true },
      { kind: "step-group", step: 3, turn: 1, running: true, toolCalls: 1, hasText: false },
    ]);
    // 步骤行排在它那一步的动作行之前。
    expect(live.map((row) => row.kind).slice(0, 3)).toEqual([
      "turn-group",
      "step-group",
      "tool",
    ]);

    // 轮收口把最后一步也标成收尾，不会挂着「执行中」。
    const done = transcript([
      record("turn/start", { turn_id: "t2" }),
      record("step/start", { step_id: "s4" }),
      record("turn/end", { turn_id: "t2", steps: 1 }),
    ]);
    expect(done.filter((row) => row.kind === "step-group")).toMatchObject([
      { step: 1, turn: 1, running: false },
    ]);
  });

  it("error/* 投影成画布错误横幅，缺字段回落到类型", () => {
    seq = 0;
    const rows = transcript([
      record("error/model", { code: "PROVIDER_EXHAUSTED", detail: "mock 已耗尽" }),
      record("error/internal", {}),
    ]);

    expect(rows).toEqual([
      { kind: "error", code: "PROVIDER_EXHAUSTED", text: "mock 已耗尽", seq: 0 },
      { kind: "error", code: "error/internal", text: "", seq: 1 },
    ]);
  });

  it("snapshotRows 只留 user/assistant 的非空正文", () => {
    expect(
      snapshotRows([
        { role: "system", content: "系统" },
        { role: "user", content: "问" },
        { role: "tool", content: "工具结果" },
        { role: "assistant", content: "答" },
        { role: "user", content: "" },
      ]),
    ).toEqual([
      { kind: "message", role: "user", text: "问", seq: null, interrupted: false, ts: null },
      { kind: "message", role: "assistant", text: "答", seq: null, interrupted: false, ts: null },
    ]);
  });

  it("审批超时的工具行显示超时拒绝，不显示已批准", () => {
    seq = 0;
    const rows = transcript([
      record("tool/call", { step_id: "s1", tool_call_id: "c1", name: "write", arguments: {} }),
      record("approval/request", { step_id: "s1", tool_call_id: "c1", name: "write", arguments: {} }),
      record("approval/response", { step_id: "s1", tool_call_id: "c1", decision: "UNAVAILABLE" }),
      record("tool/result", {
        step_id: "s1",
        tool_call_id: "c1",
        outcome: "DENIED_BY_APPROVAL",
        content: "没有获得批准",
      }),
    ]);
    const tool = rows.find((row) => row.kind === "tool");
    expect(tool?.kind).toBe("tool");
    if (tool?.kind === "tool") {
      expect(tool.card.approval).toBe("UNAVAILABLE");
      expect(tool.card.summary).toBe("审批已超时，工具被拒");
    }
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

    expect(
      rows.filter((row) => row.kind === "message").map((row) => (row.kind === "message" ? row.text : null)),
    ).toEqual([
      "第一段\n第二段",
      "只有正文",
    ]);
  });
});

describe("visibleCanvas", () => {
  function project(records: EventRecord[]) {
    let state = initialProjection;
    for (const item of records) {
      state = reduce(state, {
        kind: "durable",
        type: item.type,
        seq: item.seq,
        record: item,
      });
    }
    return state;
  }

  it("未追平基线时显示 snapshot，追平后原子切到投影", () => {
    seq = 0;
    const first = record("turn/start", { turn_id: "t1" });
    const question = record("user/message", { content: "你", source: { kind: "user" } });
    const answer = record("model/response", { content: "答" });
    const baseline: Baseline = {
      lastSeq: 2,
      rows: snapshotRows([
        { role: "user", content: "快照问" },
        { role: "assistant", content: "快照答" },
      ]),
    };

    const partial = project([first, question]);
    expect(visibleCanvas(partial, baseline)).toMatchObject({ source: "snapshot" });
    expect(
      visibleCanvas(partial, baseline).rows.map((row) =>
        row.kind === "message" ? row.text : null,
      ),
    ).toEqual(["快照问", "快照答"]);

    const caughtUp = project([first, question, answer]);
    expect(visibleCanvas(caughtUp, baseline)).toMatchObject({ source: "projection" });
    expect(
      visibleCanvas(caughtUp, baseline).rows.flatMap((row) =>
        row.kind === "message" ? [row.text] : [],
      ),
    ).toEqual(["你", "答"]);

    expect(visibleCanvas(caughtUp, null).source).toBe("projection");
  });
});
