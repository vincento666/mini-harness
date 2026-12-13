import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import type { PhaseView } from "../../src/core/phases";
import { deriveSessionHeader, sessionBadge } from "../../src/core/session-view";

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
      label: "已结束",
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

  it("provider 与 model 缺一即为空", () => {
    const records = [record("session/start", 0, { provider: "mock" })];
    expect(deriveSessionHeader(records, session).model).toBeNull();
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
