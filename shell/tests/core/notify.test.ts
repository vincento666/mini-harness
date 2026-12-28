import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import { attentionEvents, attentionSnapshot } from "../../src/core/notify";

let seq = 0;
function event(type: string, payload: Record<string, unknown>): EventRecord {
  return {
    schema_version: 2,
    type,
    session_id: "s-1",
    seq: seq++,
    ts: "2026-12-10T00:00:00Z",
    payload,
  };
}

function records(): EventRecord[] {
  seq = 0;
  return [
    event("approval/request", {
      tool_call_id: "call-1",
      step_id: "step-1",
      name: "bash",
      arguments: { command: "rm -rf /tmp/x" },
    }),
    event("question/asked", { question_id: "q-1", question: "要继续吗？", options: ["是"] }),
    event("turn/end", { steps: 1, tool_calls: 1, stop_reason: "MODEL_COMPLETED" }),
  ];
}

const ctx = { sessionId: "s-1", title: "我的会话" };

describe("attentionSnapshot", () => {
  it("把未闭合审批与问答按 seq 升序收成 pending，并记录最后轮尾", () => {
    const snapshot = attentionSnapshot(records());
    expect(snapshot.pending).toEqual([
      { key: "approval:call-1", kind: "approval", detail: "bash" },
      { key: "question:q-1", kind: "question", detail: "要继续吗？" },
    ]);
    expect(snapshot.lastTurnEndSeq).toBe(2);
    expect(snapshot.lastStopReason).toBe("MODEL_COMPLETED");
  });

  it("已闭合的审批与问答不进入 pending", () => {
    const list = records();
    list.push(event("approval/response", { tool_call_id: "call-1", decision: "approve" }));
    list.push(event("question/answered", { question_id: "q-1", answer: "是" }));
    expect(attentionSnapshot(list).pending).toEqual([]);
  });

  it("计划复核审批的 detail 用「计划复核」而不是工具名", () => {
    seq = 0;
    const list = [
      event("approval/request", {
        tool_call_id: "plan-1",
        name: "exit_plan_mode",
        arguments: {},
        purpose: "plan-review",
      }),
    ];
    expect(attentionSnapshot(list).pending).toEqual([
      { key: "approval:plan-1", kind: "approval", detail: "计划复核" },
    ]);
  });

  it("记录被分页截头后仍取最后一条轮尾", () => {
    const list = records().slice(-1);
    expect(attentionSnapshot(list).lastTurnEndSeq).toBe(2);
  });

  it("空记录返回空快照", () => {
    expect(attentionSnapshot([])).toEqual({
      pending: [],
      lastTurnEndSeq: null,
      lastStopReason: null,
    });
  });
});

describe("attentionEvents", () => {
  it("只报新增未闭合审批与问答，同一事件第二次调用不再报", () => {
    const empty = attentionSnapshot([]);
    const first = attentionSnapshot(records().slice(0, 2));
    const events = attentionEvents(empty, first, ctx);
    expect(events.map((item) => item.key)).toEqual(["approval:call-1", "question:q-1"]);
    expect(attentionEvents(first, first, ctx)).toEqual([]);
  });

  it("轮尾 seq 变化时在末尾追加一条，同一轮尾不重复", () => {
    seq = 0;
    const base = attentionSnapshot([event("turn/end", { stop_reason: "MODEL_COMPLETED" })]);
    const next = attentionSnapshot([
      { ...event("turn/end", { stop_reason: "MODEL_COMPLETED" }), seq: base.lastTurnEndSeq! + 1 },
      { ...event("turn/end", { stop_reason: "MAX_STEPS" }), seq: base.lastTurnEndSeq! + 2 },
    ]);
    const events = attentionEvents(base, next, ctx);
    expect(events).toHaveLength(1);
    expect(events[0].kind).toBe("turn-end");
    expect(events[0].key).toBe(`turn-end:${base.lastTurnEndSeq! + 2}`);
    expect(events[0].body).toContain("达到步数上限");
    expect(attentionEvents(next, next, ctx)).toEqual([]);
  });

  it("批量事件保持 seq 升序，轮尾排在最后", () => {
    seq = 0;
    const empty = attentionSnapshot([]);
    const list = [
      event("question/asked", { question_id: "q-2", question: "第二个", options: [] }),
      event("approval/request", { tool_call_id: "a-1", name: "write", arguments: {} }),
      event("turn/end", { stop_reason: "MODEL_COMPLETED" }),
    ];
    const events = attentionEvents(empty, attentionSnapshot(list), ctx);
    expect(events.map((item) => item.key)).toEqual([
      "question:q-2",
      "approval:a-1",
      "turn-end:2",
    ]);
  });

  it("替换键按会话与类型分组，正文含事件语义", () => {
    const empty = attentionSnapshot([]);
    const events = attentionEvents(empty, attentionSnapshot(records()), ctx);
    expect(events[0]).toMatchObject({
      tag: "s-1:approval",
      title: "我的会话",
      body: "需要审批：bash",
    });
    expect(events[1]).toMatchObject({ tag: "s-1:question", body: "需要回答：要继续吗？" });
  });

  it("标题为空时回退到 session_id 前 8 位", () => {
    const empty = attentionSnapshot([]);
    const events = attentionEvents(empty, attentionSnapshot(records()), { ...ctx, title: "" });
    expect(events[0].title).toBe("s-1");
  });

  it("stop_reason 文案表覆盖完成、失败、取消、未知", () => {
    const cases: [string | null, string][] = [
      ["MODEL_COMPLETED", "本轮已完成"],
      ["PROVIDER_ERROR", "本轮已停止：模型请求失败"],
      ["ABORTED", "本轮已停止：已取消"],
      ["MAX_STEPS", "本轮已停止：达到步数上限"],
      ["FENCE_DENIED", "本轮已停止：被围栏拒绝"],
      ["CONTEXT_WINDOW_EXCEEDED", "本轮已停止：上下文超出窗口"],
      ["TEAM_BUDGET_EXCEEDED", "本轮已停止：团队预算超限"],
      [null, "本轮已停止"],
    ];
    for (const [reason, body] of cases) {
      seq = 0;
      const base = attentionSnapshot([]);
      const turn =
        reason === null
          ? event("turn/end", {})
          : event("turn/end", { stop_reason: reason });
      const events = attentionEvents(base, attentionSnapshot([turn]), ctx);
      expect(events[0].body, String(reason)).toBe(body);
    }
  });
});
