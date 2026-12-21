import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import { derivePhase, sessionProgress, waitHint } from "../../src/core/phases";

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

describe("phase derivation", () => {
  it("等首 token → 思考 → 生成", () => {
    seq = 0;
    expect(derivePhase([record("model/request", { step_id: "s1" })])).toEqual({
      phase: "awaiting",
      text: "正在等待模型响应",
      detail: null,
      seq: 0,
    });
    const thinking = derivePhase([
      record("model/request", { step_id: "s1" }),
      record("assistant/chunk", { type: "reasoning-delta", step_id: "s1", block_index: 0, text: "想" }),
    ]);
    expect(thinking?.phase).toBe("thinking");
    const generating = derivePhase([
      record("model/request", { step_id: "s1" }),
      record("assistant/chunk", { type: "reasoning-delta", step_id: "s1", block_index: 0, text: "想" }),
      record("assistant/chunk", { type: "text-delta", step_id: "s1", block_index: 1, text: "答" }),
    ]);
    expect(generating?.phase).toBe("generating");
  });

  it("运行中工具压过等首 token，并按工具名给相位", () => {
    seq = 0;
    const phase = derivePhase([
      record("model/request", { step_id: "s1" }),
      record("tool/call", {
        step_id: "s1",
        tool_call_id: "c1",
        name: "bash",
        arguments: { command: "pytest -q" },
      }),
    ]);
    expect(phase).toEqual({
      phase: "tool",
      text: "正在运行命令",
      detail: "pytest -q",
      seq: 1,
    });
  });

  it("重试压过运行中的旧事实", () => {
    seq = 0;
    const phase = derivePhase([
      record("model/request", { step_id: "s1" }),
      record("model/retry", { step_id: "s1", attempt: 2, status: "started" }),
    ]);
    expect(phase?.phase).toBe("retry");
    expect(phase?.text).toContain("第 2 次");
  });

  it("审批/问答优先级最高", () => {
    seq = 0;
    const phase = derivePhase([
      record("model/request", { step_id: "s1" }),
      record("tool/call", { step_id: "s1", tool_call_id: "c1", name: "bash", arguments: {} }),
      record("approval/request", {
        step_id: "s1",
        tool_call_id: "c1",
        name: "bash",
        arguments: {},
      }),
    ]);
    expect(phase?.phase).toBe("approval");
    expect(derivePhase([
      record("question/asked", { question_id: "q1", question: "选哪个？\nA 或 B", options: [] }),
    ])?.phase).toBe("question");
  });

  it("定稿后没有未完成事实时返回 null", () => {
    seq = 0;
    expect(
      derivePhase([
        record("model/request", { step_id: "s1" }),
        record("tool/call", { step_id: "s1", tool_call_id: "c1", name: "bash", arguments: {} }),
        record("tool/result", { step_id: "s1", tool_call_id: "c1", outcome: "OK", content: "" }),
        record("model/response", { step_id: "s1", blocks: [{ type: "text", text: "好" }] }),
      ]),
    ).toBeNull();
  });

  it("取消/收尾后 turn/end 让状态行退场", () => {
    seq = 0;
    // 取消发生在等首 token 时：只有 model/request 与 turn/end，没有 model/response。
    expect(
      derivePhase([
        record("turn/start", { turn_id: "t1" }),
        record("model/request", { step_id: "s1" }),
        record("turn/end", { turn_id: "t1", stop_reason: "cancelled" }),
      ]),
    ).toBeNull();
  });

  it("取消时挂在审批上的相位也随 turn/end 退场", () => {
    seq = 0;
    expect(
      derivePhase([
        record("turn/start", { turn_id: "t1" }),
        record("tool/call", { step_id: "s1", tool_call_id: "c1", name: "bash", arguments: {} }),
        record("approval/request", { step_id: "s1", tool_call_id: "c1", name: "bash", arguments: {} }),
        record("turn/end", { turn_id: "t1", stop_reason: "cancelled" }),
      ]),
    ).toBeNull();
  });

  it("取消时正在跑的工具也随 turn/end 退场", () => {
    seq = 0;
    expect(
      derivePhase([
        record("turn/start", { turn_id: "t1" }),
        record("tool/call", { step_id: "s1", tool_call_id: "c1", name: "bash", arguments: {} }),
        record("turn/end", { turn_id: "t1", stop_reason: "cancelled" }),
      ]),
    ).toBeNull();
  });

  it("本地已裁决的审批不再算等待，相位落回工具", () => {
    seq = 0;
    const records = [
      record("turn/start", { turn_id: "t1" }),
      record("tool/call", { step_id: "s1", tool_call_id: "c1", name: "bash", arguments: {} }),
      record("approval/request", { step_id: "s1", tool_call_id: "c1", name: "bash", arguments: {} }),
    ];

    expect(derivePhase(records)?.phase).toBe("approval");
    expect(derivePhase(records, new Set(["c1"]))?.phase).toBe("tool");
  });

  it("等首 token 提示阈值", () => {
    expect(waitHint(9_999)).toBeNull();
    expect(waitHint(10_000)).toContain("仍在等待");
    expect(waitHint(30_000)).toContain("检查端点");
  });
});

describe("sessionProgress", () => {
  it("报最近一轮与其中最近一步，未开轮时为空", () => {
    seq = 0;
    expect(sessionProgress([])).toBeNull();
    const records = [
      record("turn/start", {}),
      record("turn/start", {}),
      record("step/start", {}),
      record("step/start", {}),
      record("turn/start", {}),
      record("step/start", {}),
    ];
    expect(sessionProgress(records)).toBe("第 3 轮 · 第 1 步");
  });

  it("轮已开但还没有 step 时按第 1 步报，不出现第 0 步", () => {
    seq = 0;
    expect(sessionProgress([record("turn/start", {})])).toBe("第 1 轮 · 第 1 步");
  });
});
