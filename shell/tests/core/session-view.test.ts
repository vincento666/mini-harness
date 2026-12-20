import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import type { PhaseView } from "../../src/core/phases";
import {
  currentSelection,
  deriveSessionHeader,
  sessionBadge,
} from "../../src/core/session-view";

function record(
  type: string,
  seq: number,
  payload: Record<string, unknown> = {},
  sessionId = "0123456789abcdef",
): EventRecord {
  return {
    schema_version: 2,
    type,
    session_id: sessionId,
    seq,
    ts: "2026-12-13T00:00:00Z",
    payload,
  };
}

function phase(value: PhaseView["phase"], detail: string | null = null): PhaseView {
  return { phase: value, text: "", detail, seq: 1 };
}

const session = {
  session_id: "0123456789abcdef",
  title: "多轮任务",
  status: "running",
  workspace: "/tmp/fallback",
};

describe("sessionBadge", () => {
  it("待决审批压过运行中，并带工具名", () => {
    expect(sessionBadge("running", phase("approval", "write /tmp/a.txt"))).toEqual({
      tone: "pending",
      label: "等待审批",
      detail: "write /tmp/a.txt",
    });
  });

  it("待决问答", () => {
    expect(sessionBadge("running", phase("question", "继续吗"))).toEqual({
      tone: "pending",
      label: "等待回答",
      detail: "继续吗",
    });
  });

  it("已结束优先于任何待决相位", () => {
    expect(sessionBadge("ended", phase("approval", "write /tmp/a.txt"))).toEqual({
      tone: "ended",
      label: "可继续",
      detail: null,
    });
  });

  it("运行中与空闲", () => {
    expect(sessionBadge("running", phase("tool", "read"))).toMatchObject({
      tone: "running",
      label: "运行中",
    });
    expect(sessionBadge("idle", null)).toMatchObject({ tone: "idle", label: "空闲" });
  });

  it("非待决相位不给 detail", () => {
    expect(sessionBadge("running", phase("tool", "read")).detail).toBeNull();
  });
});

describe("deriveSessionHeader", () => {
  it("五字段齐全时逐项取值", () => {
    const records = [
      record("session/start", 0, {
        provider: "mock",
        model: "mock",
        sandbox: "workspace-write",
        approval: "ask",
        workspace: "/tmp/ws",
      }),
    ];
    expect(deriveSessionHeader(records, session)).toEqual({
      title: "多轮任务",
      shortId: "01234567",
      workspace: "/tmp/ws",
      model: "mock/mock",
      approval: "ask",
      sandbox: "workspace-write",
      badge: { tone: "running", label: "运行中", detail: null },
    });
  });

  it("工作区回退到会话条目", () => {
    const records = [record("session/start", 0, { provider: "mock", model: "mock" })];
    expect(deriveSessionHeader(records, session).workspace).toBe("/tmp/fallback");
  });

  it("无 session/start 时不猜模型与权限", () => {
    const view = deriveSessionHeader([record("user/message", 1)], session);
    expect(view).toMatchObject({
      title: "多轮任务",
      workspace: "/tmp/fallback",
      model: null,
      approval: null,
      sandbox: null,
      badge: { tone: "running" },
    });
  });

  it("标题两档回退", () => {
    expect(deriveSessionHeader([], { ...session, title: "" }).title).toBe("01234567");
    expect(deriveSessionHeader([], null)).toMatchObject({ title: "会话", shortId: "" });
  });

  it("只有 provider 时显示 provider（mock 没有 model）", () => {
    const records = [record("session/start", 0, { provider: "mock" })];
    expect(deriveSessionHeader(records, session).model).toBe("mock");
  });

  it("已结束会话即使有未闭合审批也显示已结束", () => {
    const records = [
      record("session/start", 0, { provider: "mock", model: "mock" }),
      record("approval/request", 1, { tool_call_id: "c1", name: "write", args: {} }),
    ];
    expect(deriveSessionHeader(records, { ...session, status: "ended" }).badge.tone).toBe(
      "ended",
    );
  });
});

describe("currentSelection", () => {
  const selection = {
    provider: "deepseek",
    model: "deepseek-chat",
    base_url: "https://api.deepseek.com",
    api_key_env: "DEEPSEEK_API_KEY",
    window: 64000,
    reserve: 2048,
  };

  it("取最后一条带 provider 的请求", () => {
    const records = [
      record("session/start", 0, { provider: "mock", window: 128000, reserve: 8192 }),
      record("model/request", 1, { step_id: "t1", ...selection }),
      record("model/response", 2, { step_id: "t1", content: "好" }),
      record("model/request", 3, {
        step_id: "t2",
        ...selection,
        model: "deepseek-reasoner",
        window: 32000,
      }),
    ];
    expect(currentSelection(records)).toEqual({
      provider: "deepseek",
      model: "deepseek-reasoner",
      base_url: "https://api.deepseek.com",
      api_key_env: "DEEPSEEK_API_KEY",
      window: 32000,
      reserve: 2048,
      fixture: null,
      // 旧日志没有强度字段：读成 null（未知），不猜一个默认档。
      reasoning_effort: null,
    });
  });

  it("没有带选择的请求时回落 session/start", () => {
    const records = [
      record("session/start", 0, { ...selection, sandbox: "workspace-write" }),
      record("model/request", 1, { step_id: "t1", tools: [] }),
    ];
    expect(currentSelection(records)).toEqual({ ...selection, fixture: null, reasoning_effort: null });
  });

  it("两者都没有时返回 null", () => {
    expect(currentSelection([])).toBeNull();
    expect(currentSelection([record("user/message", 1, { content: "任务" })])).toBeNull();
  });

  it("分页截头后仍从请求推出选择", () => {
    const records = [record("model/request", 40, { step_id: "t9", ...selection })];
    expect(currentSelection(records)?.provider).toBe("deepseek");
  });

  it("mock 请求带 fixture", () => {
    const records = [
      record("session/start", 0, { provider: "mock" }),
      record("model/request", 1, {
        step_id: "t1",
        provider: "mock",
        model: null,
        base_url: null,
        api_key_env: null,
        window: 128000,
        reserve: 8192,
        fixture: "/tmp/a.json",
      }),
    ];
    expect(currentSelection(records)).toMatchObject({
      provider: "mock",
      fixture: "/tmp/a.json",
      model: null,
    });
  });

  it("旧记录不改变 session/start 的解释", () => {
    const records = [
      record("session/start", 0, { ...selection, window: 64000, reserve: 2048 }),
      record("model/request", 1, { step_id: "t1", tools: [] }),
      record("model/request", 2, { step_id: "t2", tools: [], purpose: "compaction" }),
    ];
    expect(currentSelection(records)).toMatchObject({ provider: "deepseek", window: 64000 });
  });
});

describe("deriveSessionHeader 的模型字段", () => {
  it("会话头按最后一条请求派生，而不是 session/start 的旧值", () => {
    const records = [
      record("session/start", 0, { provider: "mock", model: "old" }),
      record("model/request", 1, {
        step_id: "t1",
        provider: "deepseek",
        model: "deepseek-chat",
      }),
    ];
    expect(deriveSessionHeader(records, session).model).toBe("deepseek/deepseek-chat");
  });

  it("mock 没有 model 时只显示 provider", () => {
    const records = [
      record("session/start", 0, { provider: "mock" }),
      record("model/request", 1, {
        step_id: "t1",
        provider: "mock",
        model: null,
        fixture: "/tmp/a.json",
      }),
    ];
    expect(deriveSessionHeader(records, session).model).toBe("mock");
  });

  it("mock 在旧日志里（无请求字段）仍显示 provider/model", () => {
    const records = [record("session/start", 0, { provider: "mock", model: "mock" })];
    expect(deriveSessionHeader(records, session).model).toBe("mock/mock");
  });
});
