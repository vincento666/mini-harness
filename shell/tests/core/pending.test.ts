import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import {
  pendingInteractions,
  reconcilePending,
  remainingSeconds,
  type PendingMessage,
} from "../../src/core/pending";

function message(seq: number, content: string): EventRecord {
  return {
    schema_version: 2,
    type: "user/message",
    session_id: "s-1",
    seq,
    ts: "2026-12-10T00:00:00Z",
    payload: { content },
  };
}

const pending: PendingMessage = { id: 1, content: "你好", queued: false, baselineSeq: 5 };

describe("reconcilePending", () => {
  it("基线之后出现同内容 durable 消息时收口", () => {
    expect(reconcilePending([pending], [message(6, "你好")])).toEqual([]);
  });

  it("基线之前（含基线）的同内容消息不算这一条", () => {
    expect(reconcilePending([pending], [message(5, "你好"), message(4, "你好")])).toEqual([
      pending,
    ]);
  });

  it("内容不同或不是 user/message 时保留", () => {
    const other: EventRecord = { ...message(7, "别的"), type: "tool/result" };
    expect(reconcilePending([pending], [message(7, "别的"), other])).toEqual([pending]);
  });
});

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

describe("pendingInteractions", () => {
  it("审批请求在 response 前保留，response 后移除", () => {
    seq = 0;
    expect(
      pendingInteractions([
        event("approval/request", { tool_call_id: "c1", name: "bash", arguments: { command: "ls" } }),
      ]),
    ).toHaveLength(1);
    expect(
      pendingInteractions([
        event("approval/request", { tool_call_id: "c1", name: "bash", arguments: {} }),
        event("approval/response", { tool_call_id: "c1", decision: "APPROVED" }),
      ]),
    ).toEqual([]);
  });

  it("问答在 answered 或 QUESTION_UNAVAILABLE 后移除，并按 seq 排序", () => {
    seq = 0;
    const both = pendingInteractions([
      event("question/asked", { question_id: "q1", question: "选？", options: ["A"] }),
      event("approval/request", { tool_call_id: "c1", name: "bash", arguments: {} }),
    ]);
    expect(both.map((item) => item.kind)).toEqual(["question", "approval"]);
    expect(
      pendingInteractions([
        event("question/asked", { question_id: "q1", question: "选？", options: [] }),
        event("tool/result", { tool_call_id: "q1", outcome: "QUESTION_UNAVAILABLE", content: "" }),
      ]),
    ).toEqual([]);
  });

  it("审批简报（A-7）随请求带进来；没有就是 null", () => {
    seq = 0;
    const [withBrief] = pendingInteractions([
      event("approval/request", {
        tool_call_id: "c1",
        name: "schedule_update_item",
        arguments: { id: "T03" },
        brief: "【状态】version=3\n【schema】title\n【上下文】无\n【改动理由】改标题",
      }),
    ]);
    expect(withBrief.kind === "approval" && withBrief.brief).toBe(
      "【状态】version=3\n【schema】title\n【上下文】无\n【改动理由】改标题",
    );
    const [withoutBrief] = pendingInteractions([
      event("approval/request", { tool_call_id: "c2", name: "bash", arguments: { command: "ls" } }),
    ]);
    expect(withoutBrief.kind === "approval" && withoutBrief.brief).toBeNull();
  });
});

describe("remainingSeconds", () => {
  it("正整数倒计时，0 为无限", () => {
    const received = 1_000_000;
    expect(remainingSeconds(5, received, received)).toBe(5);
    expect(remainingSeconds(5, received, received + 4_100)).toBe(1);
    expect(remainingSeconds(5, received, received + 9_000)).toBe(0);
    expect(remainingSeconds(0, received, received + 9_000)).toBeNull();
  });
});
